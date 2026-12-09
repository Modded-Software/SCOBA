"""Crushable flora table for systems/crush.galaxy.

Goliaths and Queens remove the CRUSH_KINDS doodads they walk into
(libNtve_gf_RemoveDoodadsinRegion) and leave a debris model at each. A
script cannot list placed doodads, so the build writes their positions here,
sorted into BUCKET-sized cells: a walker checks only the 3 x 3 cells around it.

src/ holds an empty copy of the data table so the source map compiles;
apply_flora writes the real one into the built map.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from project_root import project_root

from . import config
from .terrain import Terrain

DATA_FILE = Path("scripts") / "app" / "data" / "flora_crush.galaxy"
CRUSH_KINDS = tuple(config.FAMILIES)  # all generated flora (operator, 2026-11-16)
BUCKET = 8.0
GRID = 32  # 256 / BUCKET
CHUNK = 300  # statements per load function (Galaxy function size)
SIZE_REF = 3.0  # family spacing of a "size 1" plant; effect size = scale * spacing / SIZE_REF

# A placed plant: (kind, x, y, z, scale, doodad id).
type Crushable = tuple[str, float, float, float, float, int]
# A table row: (bucket, kind index, x, y, z, effect size, doodad id, sink depth).
type Row = tuple[int, int, float, float, float, float, int, float]
# Model height by family (flora/heights.py, scripts/data/flora_heights.json).
type Heights = Mapping[str, float]
NO_HEIGHTS: Heights = {}
SINK_MARGIN = 0.2  # a crushed plant ends this far below the ground
SINK_FALLBACK = 5.0  # height of a family not measured: taller than every measured one


def effect_size(kind: str, scale: float) -> float:
    """Crush effect size: the doodad scale times the kind's footprint."""
    return round(scale * config.FAMILIES[kind].spacing / SIZE_REF, 3)


def sink_depth(kind: str, scale: float, heights: Heights) -> float:
    """How far a crushed plant sinks: its model height times its scale, plus a
    margin, so it ends fully under the ground (operator 2026-12-07)."""
    return round(heights.get(kind, SINK_FALLBACK) * scale + SINK_MARGIN, 3)


def bucket(x: float, y: float) -> int:
    return min(GRID - 1, max(0, int(y // BUCKET))) * GRID + min(GRID - 1, max(0, int(x // BUCKET)))


def table(plants: Sequence[Crushable], heights: Heights = NO_HEIGHTS) -> list[Row]:
    """The rows of the crushable plants, in bucket order."""
    rows = [
        (bucket(x, y), CRUSH_KINDS.index(k), x, y, z, effect_size(k, s), ident, sink_depth(k, s, heights))
        for k, x, y, z, s, ident in plants
        if k in CRUSH_KINDS
    ]
    return sorted(rows)


# row y, first x, end x (exclusive), surface height, mean visible depth
# (surface above the visible ground; the splash height above ground, quake.galaxy)
type Water = list[tuple[int, int, int, float, float]]
MAP_CELLS = 256


def water_spans(terrain: Terrain) -> Water:
    """Runs of wet cells per row, for the water effects (systems/quake.galaxy).

    A cell is wet when the water surface is at least WATER_FX_DEPTH above the
    ground the flora sits on (computed ground + GROUND_LIFT). Operator
    2026-11-16: the in-game WorldHeight read 0 everywhere (waterprobe run
    20261116-124538), so the whole water rectangle counted as water and
    dry banks rippled and splashed.
    """
    surface = terrain.depth + terrain.height
    wet = np.isfinite(terrain.depth) & (terrain.depth - config.GROUND_LIFT >= config.WATER_FX_DEPTH)
    spans: Water = []
    n = wet.shape[0]
    for y in range(n):
        x = 0
        while x < n:
            if not wet[y, x]:
                x += 1
                continue
            start = x
            while x < n and wet[y, x]:
                x += 1
            seen = terrain.depth[y, start:x] - config.GROUND_LIFT
            spans.append((y, start, x, round(float(surface[y, start:x].max()), 3), round(float(seen.mean()), 3)))
    return spans


NO_WATER: Water = []
# Placed doodad Rotation (radians, Objects) by doodad id; the crush sink
# turns the doodad from its own facing (systems/crush.galaxy, gf_CrushSinkPose).
type Yaws = Mapping[int, float]
NO_YAWS: Yaws = {}

# Solid doodads: shaken by footfalls, never crushed or tilted (operator
# 2026-12-08: trees and rocks in; waterfalls, rain and fog emitters, tar pits
# and lava out). Every ZerusTree* and ZerusRock* type of the built map;
# RockWaterfall, ZerusWaterfall, the emitters, ZerusTarPit and ZerusLava* do
# not match.
SOLID_PREFIXES = ("ZerusTree", "ZerusRock")
# A placed solid: (x, y, doodad id, yaw in degrees, shake damping).
type Solid = tuple[float, float, int, float, float]
NO_SOLIDS: tuple[Solid, ...] = ()
_DOODAD = re.compile(r'<ObjectDoodad Id="(\d+)"[^>]*? Position="([^,]+),([^,]+),[^"]*"[^>]*? Type="([^"]+)"')
_ROTATION = re.compile(r'<ObjectDoodad Id="(\d+)"[^>]*? Rotation="([^"]+)"')
_SCALE = re.compile(r'<ObjectDoodad Id="(\d+)"[^>]*? Scale="([^,"]+)')
TREE_PREFIX = "ZerusTree"


def shake_damp(kind: str, scale: float) -> float:
    """Shake multiplier of a solid (operator 2026-12-09: larger trees shake
    less): 1 / scale for a tree larger than 1, else 1. Rocks are not damped."""
    if not kind.startswith(TREE_PREFIX) or scale <= 1.0:
        return 1.0
    return round(1.0 / scale, 3)


def solids(objects: str) -> list[Solid]:
    """Every placed solid doodad of an Objects text, by id."""
    yaws = {int(i): float(r) for i, r in _ROTATION.findall(objects)}
    scales = {int(i): float(s) for i, s in _SCALE.findall(objects)}  # absent: 1 (engine default)
    found = [
        (
            float(x),
            float(y),
            int(i),
            round(math.degrees(yaws.get(int(i), 0.0)), 2),
            shake_damp(kind, scales.get(int(i), 1.0)),
        )
        for i, x, y, kind in _DOODAD.findall(objects)
        if kind.startswith(SOLID_PREFIXES)
    ]
    return sorted(found, key=lambda s: s[2])


def solid_lines(found: Sequence[Solid]) -> tuple[list[str], list[str]]:
    """Declarations and load statements of the solid table, by bucket."""
    rows = sorted((bucket(x, y), x, y, ident, yaw, damp) for x, y, ident, yaw, damp in found)
    n = len(rows)
    starts = [0] * (GRID * GRID)
    lens = [0] * (GRID * GRID)
    for i, (b, *_rest) in enumerate(rows):
        if lens[b] == 0:
            starts[b] = i
        lens[b] += 1
    decls = [
        f"const int c_SOLID_COUNT = {n};",
        f"fixed[{max(n, 1)}] gv_solidX;",
        f"fixed[{max(n, 1)}] gv_solidY;",
        f"int[{max(n, 1)}] gv_solidId;",
        f"fixed[{max(n, 1)}] gv_solidYaw;",
        f"fixed[{max(n, 1)}] gv_solidDamp;",
        f"int[{GRID * GRID}] gv_solidStart;",
        f"int[{GRID * GRID}] gv_solidLen;",
    ]
    stmts = [
        f"    gv_solidX[{i}] = {x:.3f}; gv_solidY[{i}] = {y:.3f};"
        f" gv_solidId[{i}] = {ident}; gv_solidYaw[{i}] = {yaw:.2f}; gv_solidDamp[{i}] = {damp:.3f};"
        for i, (_b, x, y, ident, yaw, damp) in enumerate(rows)
    ]
    stmts.extend(
        f"    gv_solidStart[{b}] = {starts[b]}; gv_solidLen[{b}] = {lens[b]};" for b in range(GRID * GRID) if lens[b]
    )
    return decls, stmts


def galaxy(
    plants: Sequence[Crushable],
    water: Water = NO_WATER,
    yaws: Yaws = NO_YAWS,
    heights: Heights = NO_HEIGHTS,
    solid: Sequence[Solid] = NO_SOLIDS,
) -> str:
    rows = table(plants, heights)
    solid_decls, solid_stmts = solid_lines(solid)
    n = len(rows)
    starts = [0] * (GRID * GRID)
    lens = [0] * (GRID * GRID)
    for i, (b, *_rest) in enumerate(rows):
        if lens[b] == 0:
            starts[b] = i
        lens[b] += 1
    stmts = [
        f"    gv_crushX[{i}] = {x:.3f}; gv_crushY[{i}] = {y:.3f}; gv_crushZ[{i}] = {z:.3f};"
        f" gv_crushKind[{i}] = {k}; gv_crushS[{i}] = {s:.3f}; gv_crushId[{i}] = {ident};"
        f" gv_crushYaw[{i}] = {math.degrees(yaws.get(ident, 0.0)):.2f}; gv_crushDepth[{i}] = {depth:.3f};"
        for i, (_b, k, x, y, z, s, ident, depth) in enumerate(rows)
    ]
    stmts.extend(
        f"    gv_crushStart[{b}] = {starts[b]}; gv_crushLen[{b}] = {lens[b]};" for b in range(GRID * GRID) if lens[b]
    )
    out = [
        "// Generated by scripts/flora/crush.py. Do not edit.",
        f"const int c_CRUSH_COUNT = {n};",
        f"const int c_CRUSH_GRID = {GRID};",
        f"const fixed c_CRUSH_BUCKET = {BUCKET:.1f};",
        f"const int c_CRUSH_KINDS = {len(CRUSH_KINDS)};",
        f"const fixed c_CRUSH_SIZE_MAX = {max((r[5] for r in rows), default=0.0):.3f};",
        f"fixed[{max(n, 1)}] gv_crushX;",
        f"fixed[{max(n, 1)}] gv_crushY;",
        f"fixed[{max(n, 1)}] gv_crushZ;",
        f"int[{max(n, 1)}] gv_crushKind;",
        f"fixed[{max(n, 1)}] gv_crushS;",
        f"int[{max(n, 1)}] gv_crushId;",
        f"fixed[{max(n, 1)}] gv_crushYaw;",
        f"fixed[{max(n, 1)}] gv_crushDepth;",
        f"bool[{max(n, 1)}] gv_crushGone;",
        f"int[{GRID * GRID}] gv_crushStart;",
        f"int[{GRID * GRID}] gv_crushLen;",
        f"string[{len(CRUSH_KINDS)}] gv_crushKindName;",
        f"const int c_WATER_SPANS = {len(water)};",
        f"const int c_WATER_ROWS = {MAP_CELLS};",
        f"int[{MAP_CELLS}] gv_waterRowFirst;",
        f"int[{MAP_CELLS}] gv_waterRowCount;",
        f"int[{max(len(water), 1)}] gv_waterX0;",
        f"int[{max(len(water), 1)}] gv_waterX1;",
        f"fixed[{max(len(water), 1)}] gv_waterZ;",
        f"fixed[{max(len(water), 1)}] gv_waterD;",
        *solid_decls,
        "",
    ]
    rows_seen: dict[int, list[int]] = {}
    for i, (y, x0, x1, z, d) in enumerate(water):
        stmts.append(
            f"    gv_waterX0[{i}] = {x0}; gv_waterX1[{i}] = {x1}; gv_waterZ[{i}] = {z:.3f}; gv_waterD[{i}] = {d:.3f};"
        )
        rows_seen.setdefault(y, []).append(i)
    for y, idx in sorted(rows_seen.items()):
        stmts.append(f"    gv_waterRowFirst[{y}] = {idx[0]}; gv_waterRowCount[{y}] = {len(idx)};")
    stmts.extend(solid_stmts)
    chunks = [stmts[i : i + CHUNK] for i in range(0, len(stmts), CHUNK)]
    for c, body in enumerate(chunks):
        out += [f"void gf_CrushLoad{c} () {{", *body, "}", ""]
    out.append("void gf_CrushLoad () {")
    out += [f'    gv_crushKindName[{i}] = "{k}";' for i, k in enumerate(CRUSH_KINDS)]
    out += [f"    gf_CrushLoad{c}();" for c in range(len(chunks))]
    out += ["}", ""]
    return "\n".join(out)


def main() -> int:
    """Write the empty table into src/ (the build writes the real table)."""
    path = project_root() / "src" / "SCOBA.SC2Map" / DATA_FILE
    path.write_text(galaxy([]), encoding="utf-8")
    print(f"wrote empty table {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
