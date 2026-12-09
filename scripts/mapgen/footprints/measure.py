#!/usr/bin/env python3
"""Slice the models that footprints/ builds blockers for.

For each model file this cuts every mesh triangle with horizontal planes near
the ground and records the cut segments, in model space. A slice's segments
outline the mesh at that height; footprints/ fills the outline at the
height of a walking unit's feet, divided by each placed object's scale.

The result is written to scripts/data/footprint_slices.json and committed, so
the build never reads the game install. Re-run only when the models change.

usage: make measure-footprints [ARGS=--print]
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Protocol, runtime_checkable

import workpaths
from hdtex.sc2.casc import Casc
from hitvolumes.resolve import GameData, stock_entries
from project_root import project_root
from vendor.m3addon import m3

from .config import LEG_UNITS, MEASURED_UNITS
from .slices import Segment, Slices, SliceSet

ROOT = project_root()
STORMEX = ROOT / "tools" / "stormex"


def sc2_path() -> Path:
    return workpaths.path("SC2_INSTALL")


OUT = ROOT / "scripts" / "data" / "footprint_slices.json"
# Model group -> CASC path regex. The number in the file name is the variation.
MODELS = {
    "ZerusTree": r"assets.doodads.zerustree.zerustree_\d+\.m3$",
    "SporeCannon": r"assets.buildings.zerg.sporecannon.sporecannon\.m3$",
    "SporeCrawler": r"assets.buildings.zerg.sporecrawler.sporecrawler\.m3$",
    # Model "CommandCenter": the hall legs (R-BASE-30). The map shows the
    # classic model (scripts/hdtex/sc2/classic_skins.py; operator 2026-11-20: "the
    # legs are a tiny bit off need to recalculate footprint"). Before:
    # commandcenterex1, bones *_Foot_*.
    "CommandCenter": r"assets.buildings.terran.commandcenter_remastered.commandcenter_remastered\.m3$",
}
# Model group -> bone name part: only triangles whose three vertices are
# skinned mostly to such a bone are sliced. The CC body slopes down between
# the feet and crossed the feet height as bars and strips that are not on
# the ground (operator 2026-11-19: "weird flying strip patterns that have
# nothing to do with the round geometry of the 4 feet"). The classic model
# stands on Leg1..3, LegPlate and LegPlate2; Stand does not move them.
MODEL_BONES = {
    "CommandCenter": "Leg",
    # The parts that reach z 0 (make measure-footprints ARGS=--bones,
    # 2026-12-07): the Barracks' four pads, the Starport's six feet.
    "Barracks": "Barracks_Pad_",
    "Starport": "Starport_Foot_",
}
# Hall group -> file name of the sliced model, in lower case. The unit must show it.
HALL_FILES = {"CommandCenter": "commandcenter_remastered.m3"}
# Model-space slice heights. Feet height (world 0.05-0.35) over the placed
# scales (2-8 trees, 3 spores) falls in 0.006-0.175.
SLICE_STEP = 0.0025
SLICE_COUNT = 80
DECIMALS = 4
TRIANGLE = 3  # vertices of a face
CROSSED_EDGES = 2  # a plane that cuts a triangle crosses two of its edges
PLANE_NUDGE = 1e-7  # keeps a slice plane off the vertices

type Point3 = tuple[float, float, float]
type Triangle = tuple[Point3, Point3, Point3]


@runtime_checkable
class SkinnedVertex(Protocol):
    """What this module reads of a vertex (every VertexFormat of the m3 structures has it)."""

    position: m3.VEC3
    boneWeight0: int
    boneWeight1: int
    boneWeight2: int
    boneWeight3: int
    boneLookupIndex0: int
    boneLookupIndex1: int
    boneLookupIndex2: int
    boneLookupIndex3: int


class NoVertexFormat(ValueError):
    def __init__(self, flags: int) -> None:
        super().__init__(f"the m3 reader has no version 0 of VertexFormat{hex(flags)}")


class NotVertices(ValueError):
    def __init__(self, flags: int) -> None:
        super().__init__(f"VertexFormat{hex(flags)} gives no skinned vertices")


class UnnamedBone(ValueError):
    def __init__(self, index: int) -> None:
        super().__init__(f"bone {index} has no name")


class NoBoneTriangle(SystemExit):
    def __init__(self, path: Path, bone: str) -> None:
        super().__init__(f"{path.name}: no triangle skinned to a bone named *{bone}*")


class StormexFailed(SystemExit):
    def __init__(self, error: subprocess.CalledProcessError) -> None:
        super().__init__(f"stormex failed ({error.returncode}): {error.stderr.strip()}")


class NoDataModel(SystemExit):
    def __init__(self, unit: str) -> None:
        super().__init__(f"{unit}: no actor or model in the data stack")


class NotSliced(SystemExit):
    def __init__(self, unit: str, m3_path: str, group: str) -> None:
        super().__init__(f"{unit}: data stack model {m3_path} is not the sliced {MODELS[group]}")


def dominant_bone(model: m3.MODL, region: m3.REGN, vertex: SkinnedVertex) -> str:
    """Name of the bone with the largest skin weight of one vertex."""
    weights = (vertex.boneWeight0, vertex.boneWeight1, vertex.boneWeight2, vertex.boneWeight3)
    lookups = (vertex.boneLookupIndex0, vertex.boneLookupIndex1, vertex.boneLookupIndex2, vertex.boneLookupIndex3)
    lookup = region.firstBoneLookupIndex + lookups[weights.index(max(weights))]
    name = model.bones[model.boneLookup[lookup]].name
    if name is None:
        raise UnnamedBone(model.boneLookup[lookup])
    return name


def triangles(path: Path, bone: str | None = None) -> list[Triangle]:
    """Mesh triangles; with bone, only those whose three vertices share one matching bone."""
    return [t for tris in bone_triangles(path, bone).values() for t in tris]


def skinned_vertices(model: m3.MODL) -> list[SkinnedVertex]:
    description = m3.structures["VertexFormat" + hex(model.vFlags)].getVersion(0)
    if description is None:
        raise NoVertexFormat(model.vFlags)
    read = description.createInstances(buffer=model.vertices, count=len(model.vertices) // description.size)
    if not isinstance(read, list):
        raise NotVertices(model.vFlags)
    vertices: list[SkinnedVertex] = [item for item in read if isinstance(item, SkinnedVertex)]
    if len(vertices) != len(read):
        raise NotVertices(model.vFlags)
    return vertices


def bone_triangles(path: Path, bone: str | None) -> dict[str, list[Triangle]]:
    """Triangles by owning bone name ("0": every triangle when bone is None)."""
    model = m3.loadModel(str(path))
    vertices = skinned_vertices(model)
    points = [(v.position.x, v.position.y, v.position.z) for v in vertices]
    result: dict[str, list[Triangle]] = {}
    for division in model.divisions:
        faces = division.faces
        for region in division.regions:
            start = region.firstFaceVertexIndexIndex
            for k in range(start, start + region.numberOfFaceVertexIndices, TRIANGLE):
                a, b, c = (region.firstVertexIndex + faces[k + i] for i in range(TRIANGLE))
                key = "0"
                if bone is not None:
                    # One matching bone for all three vertices.
                    owners = {dominant_bone(model, region, vertices[v]) for v in (a, b, c)}
                    if len(owners) != 1 or bone not in (key := owners.pop()):
                        continue
                result.setdefault(key, []).append((points[a], points[b], points[c]))
    if bone is not None and not result:
        raise NoBoneTriangle(path, bone)
    return result


def cut(triangle: Triangle, z: float) -> Segment | None:
    """Segment where the plane at height z crosses the triangle, or None."""
    hits = []
    for i in range(TRIANGLE):
        p, q = triangle[i], triangle[(i + 1) % TRIANGLE]
        if (p[2] - z) * (q[2] - z) < 0:
            t = (z - p[2]) / (q[2] - p[2])
            hits.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    if len(hits) != CROSSED_EDGES:
        return None
    (x1, y1), (x2, y2) = hits
    return [round(x1, DECIMALS), round(y1, DECIMALS), round(x2, DECIMALS), round(y2, DECIMALS)]


def slices(tris: list[Triangle]) -> SliceSet:
    out = []
    for k in range(SLICE_COUNT):
        # Offset by a tiny amount so a plane never passes exactly through a vertex.
        z = (k + 1) * SLICE_STEP + PLANE_NUDGE
        out.append([s for t in tris if (s := cut(t, z)) is not None])
    return out


def extract(pattern: str, out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    cmd = [str(STORMEX), "-S", str(sc2_path()), "-I", pattern, "-x", "-o", str(out)]
    try:
        subprocess.run(cmd, capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as error:
        raise StormexFailed(error) from error
    return sorted(out.rglob("*.m3"), key=lambda p: p.name)


def variation_of(path: Path) -> int:
    match = re.search(r"_(\d+)\.m3$", path.name)
    # A model file without a number is the only variation, 0.
    return int(match.group(1)) if match else 0


def m3_pattern(m3_path: str) -> str:
    """The CASC path regex of one data stack model file."""
    name = m3_path.replace("\\", "/").lower()
    return ".".join(re.escape(part) for part in name.split("/")) + "$"


def model_scales(scratch: Path) -> tuple[dict[str, list[float]], dict[str, str]]:
    """ModelData ScaleMax of each measured unit along the Void Story stack,
    and the CASC pattern of each leg group's model.

    The engine draws actor Scale x model scale: the CC model has ScaleMax 0.8
    (liberty CommandCenterBase), so cells at actor scale alone sat 25% too far
    out (operator 2026-11-19). A hall's resolved m3 must be the sliced one;
    a leg group (LEG_UNITS) slices the model the stack resolves.
    """
    casc = Casc()
    stock = scratch / "stock"
    wanted = set(stock_entries())
    casc.extract([p for p in casc.find(sorted(wanted)) if p in wanted], stock)
    game = GameData(stock, workpaths.path("SC2_BUILT_MAP"))
    out: dict[str, list[float]] = {}
    patterns: dict[str, str] = {}
    for unit, group in sorted(MEASURED_UNITS.items()):
        res = game.resolve(unit)
        if res is None:
            raise NoDataModel(unit)
        # The data stack is read without the copies of the HD step (hdtex.sc2.packaged).
        name = res.m3.replace("\\", "/").lower().rsplit("/", 1)[-1]
        if unit in LEG_UNITS:
            patterns[group] = m3_pattern(res.m3)
        elif name != HALL_FILES[group]:
            raise NotSliced(unit, res.m3, group)
        out[group] = [round(s, 4) for s in res.model_scale]
    return out, patterns


def print_bones(group: str, files: list[Path]) -> None:
    """Every bone that owns triangles: count and lowest model-space z (--bones)."""
    for path in files:
        for name, tris in sorted(bone_triangles(path, "").items()):
            low = min(p[2] for t in tris for p in t)
            print(f"{group} {path.name} bone={name} triangles={len(tris)} zmin={low:.4f}")


def _group_slices(group: str, files: list[Path], show: bool) -> dict[str, SliceSet]:
    """Slices of one model group: by variation number, or by bone for a bone group."""
    variations = {}
    for path in files:
        # A bone group: one slice set per bone (each CC foot apart,
        # so one foot's open contour cannot fill across to another).
        for name, tris in sorted(bone_triangles(path, MODEL_BONES.get(group)).items()):
            cuts = slices(tris)
            variations[name if group in MODEL_BONES else str(variation_of(path))] = cuts
            if show:
                counts = [len(c) for c in cuts]
                print(f"{group} {path.name} {name} triangles={len(tris)} segments min={min(counts)} max={max(counts)}")
    return variations


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--print", action="store_true", help="print segment counts per model")
    parser.add_argument("--bones", action="store_true", help="print the bones of each model; write nothing")
    args = parser.parse_args()
    models: dict[str, dict[str, SliceSet]] = {}
    with tempfile.TemporaryDirectory(prefix="fpmeasure-", dir=workpaths.path("SC2_TMP")) as scratch:
        model_scale, leg_patterns = model_scales(Path(scratch))
        if args.print:
            print(f"model_scale {model_scale}")
        for group, pattern in {**MODELS, **leg_patterns}.items():
            files = extract(pattern, Path(scratch) / group)
            if not files:
                print(f"{group}: no model matched {pattern}", file=sys.stderr)
                return 1
            if args.bones:
                print_bones(group, files)
                continue
            models[group] = _group_slices(group, files, args.print)
    if args.bones:
        return 0
    data = Slices(slice_step=SLICE_STEP, slice_count=SLICE_COUNT, models=models, model_scale=model_scale)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data.model_dump(), separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
    print(f"{OUT} bytes={OUT.stat().st_size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
