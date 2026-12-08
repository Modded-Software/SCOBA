"""Flora and lane hazards, measured in game.

From the deterministic plan of the built map (flora.build.plan):

- plants: up to PLANTS_PER_FAMILY plants per family on pathable ground.
  The point under each must be passable (plants never block). Negative
  case: a probe on a tree trunk next to them must be blocked, so a
  passable reading is not just a broken probe.
- hazards: the point under each hazard is read raw. Each pair must read
  the same on both faction sides (the engine treats both sides alike).
- lanes: the hero (invulnerable) walks each lane from the Zerg end to the
  Terran end through waypoints. Every waypoint must be reached. The time
  for each half is recorded raw.

Control: SC2_FLORA_CONTROL=1 runs the same probes and walks on the same
build with every flora doodad stripped, and saves the readings with the
build stamp. A normal run needs a control of the same build. A plant probe
fails only where the control reads passable; a probe the terrain already
blocks is reported, not judged. A lane must be reached as far as in the
control.
"""

from __future__ import annotations

import hashlib
import itertools
import math
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict

import workpaths
from flora import config as flora_config
from flora import scene as scene_mod
from flora import terrain as terrain_mod
from flora.build import built_inputs, placed_doodads, plan
from mapbuild.terrain import built_ground_offset
from project_root import project_root
from testkit.bank import BankData, BankValue
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .registry import PROFILE_BANKS, profile_output
from .treepath import edge_distance, inside

if TYPE_CHECKING:
    from flora.build import Plan
    from flora.lanes import Lane
    from flora.terrain import Terrain

ROOT = project_root()


def built_path() -> Path:
    return workpaths.path("SC2_BUILT_MAP")


def targets_galaxy_path() -> Path:
    return workpaths.path("SC2_TESTKIT") / "flora" / "flora_targets.galaxy"


def control_json() -> Path:
    return workpaths.path("SC2_TESTKIT") / "flora" / "control.json"


def stamp_path() -> Path:
    return workpaths.path("SC2_BUILD_STAMP")


def control_mode() -> bool:
    return os.environ.get("SC2_FLORA_CONTROL") == "1"


class NoFloraDoodad(ValueError):
    """The control map has no flora doodad to strip."""

    def __init__(self, objects: Path) -> None:
        super().__init__(f"control: no flora doodad found in {objects}")


def strip_flora(map_dir: Path) -> None:
    """Control map: remove every flora and hazard doodad from Objects."""
    kinds = set(flora_config.FAMILIES) | set(flora_config.HAZARD_VARIATIONS)
    objects = map_dir / "Objects"
    text = objects.read_text(encoding="utf-8")
    pattern = re.compile(
        r'[ \t]*<ObjectDoodad\b[^>]*\bType="(' + "|".join(sorted(kinds)) + r')"[^>]*?(?:/>|>.*?</ObjectDoodad>)\n',
        re.DOTALL,
    )
    stripped, count = pattern.subn("", text)
    if count == 0:
        raise NoFloraDoodad(objects)
    objects.write_text(stripped, encoding="utf-8")
    print(f"flora control: stripped {count} doodads")


PLANTS_PER_FAMILY = 4
# Waypoints this far apart along each lane. flora.galaxy counts one as reached
# within c_FL_REACH = 2.5 (hero collision, crowding).
WAYPOINT_STEP = 20.0
GROUND_SAMPLES = 8  # per kind
GROUND_TOLERANCE_CU = 25  # 0.25 units, in centi-units
TRUNKS = 8  # largest trees probed as blocked
TRUNK_DEPTH = 1.0  # a trunk probe this far inside its blocker
HEIGHT_REFS = 4  # per group: HeightAbsolute doodads, relative trees


class _Frozen(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Probe(_Frozen):
    """One pathing probe point: a plant kind or a tree ident."""

    kind: str
    x: float
    y: float


class Sample(_Frozen):
    """One placed doodad with the z written to Objects."""

    kind: str
    x: float
    y: float
    z: float


class Hazard(_Frozen):
    """One planned hazard: its lane, pair and faction side."""

    x: float
    y: float
    lane: int
    pair: int
    side: str


class LaneWalk(_Frozen):
    """One walked lane: waypoint count and the waypoint nearest the split."""

    count: int
    split: int


class Targets(_Frozen):
    """The generated Galaxy targets and what each probe stands for."""

    text: str
    heights: list[Sample]
    ground: list[Sample]
    plants: list[Probe]
    trunks: list[Probe]
    hazards: list[Hazard]
    lanes: dict[int, LaneWalk]


class Control(_Frozen):
    """Readings of a control run on the same build, flora stripped."""

    stamp: str
    plants: dict[str, bool]
    reached: dict[str, int]


def _plant_probes(p: Plan, terrain: Terrain) -> list[Probe]:
    by_kind: defaultdict[str, list[Probe]] = defaultdict(list)
    for plant in p.plants:
        x, y = int(plant.x), int(plant.y)
        if terrain.pathable[y, x] and terrain.depth[y, x] < flora_config.SHALLOW:
            by_kind[plant.kind].append(Probe(kind=plant.kind, x=plant.x, y=plant.y))
    out: list[Probe] = []
    for kind in sorted(by_kind):
        items = by_kind[kind]
        stride = max(1, len(items) // PLANTS_PER_FAMILY)
        out += items[::stride][:PLANTS_PER_FAMILY]
    return out


def _waypoints(lane: Lane) -> list[tuple[float, float]]:
    points, walked = [lane.points[0]], 0.0
    for a, b in itertools.pairwise(lane.points):
        walked += math.hypot(b[0] - a[0], b[1] - a[1])
        if walked >= WAYPOINT_STEP:
            points.append(b)
            walked = 0.0
    if points[-1] != lane.points[-1]:
        points.append(lane.points[-1])
    return points


def _split_waypoint(lane: Lane, waypoints: list[tuple[float, float]]) -> int:
    sx, sy = lane.points[lane.split]
    return min(range(len(waypoints)), key=lambda i: math.hypot(waypoints[i][0] - sx, waypoints[i][1] - sy))


def _ground_samples() -> list[Sample]:
    """Up to GROUND_SAMPLES placed doodads per flora/hazard kind, with the z written to Objects."""
    by_kind: dict[str, list[Sample]] = {}
    for kind, x, y, z, _abs in placed_doodads(built_path()):
        by_kind.setdefault(kind, []).append(Sample(kind=kind, x=x, y=y, z=z))
    out: list[Sample] = []
    for kind in sorted(by_kind):
        items = by_kind[kind]
        step = max(1, len(items) // GROUND_SAMPLES)
        out.extend(items[::step][:GROUND_SAMPLES])
    return out


def targets_galaxy() -> Targets:
    offset = built_ground_offset()
    p = plan(built_path(), offset, built_inputs(built_path()).halls)
    terrain = terrain_mod.load(built_path(), offset)
    lines = ["// Generated by scripts/testkit/profiles/flora.py from the built map.", "void gf_FloraTargets () {"]
    plants = _plant_probes(p, terrain)
    lines += [f'    gf_FlProbe("plants", "p{i:03d}", {pl.x:.3f}, {pl.y:.3f});' for i, pl in enumerate(plants)]
    trunks = _trunks()
    lines += [f'    gf_FlProbe("plants", "trunk{i:03d}", {t.x:.3f}, {t.y:.3f});' for i, t in enumerate(trunks)]
    hazards = [Hazard(x=h.x, y=h.y, lane=h.lane, pair=h.pair, side=h.side) for h in p.hazards]
    lines += [f'    gf_FlProbe("hazards", "h{i:03d}", {h.x:.3f}, {h.y:.3f});' for i, h in enumerate(hazards)]
    ground = _ground_samples()
    lines += [f'    gf_FlGround("g{i:03d}", {g.x:.3f}, {g.y:.3f});' for i, g in enumerate(ground)]
    lanes: dict[int, LaneWalk] = {}
    for lane in p.lanes:
        waypoints = _waypoints(lane)
        lanes[lane.index] = LaneWalk(count=len(waypoints), split=_split_waypoint(lane, waypoints))
        section = f"lane{lane.index}"
        lines.append(f'    gf_FlLaneBegin("{section}", {waypoints[0][0]:.3f}, {waypoints[0][1]:.3f});')
        for k, (x, y) in enumerate(waypoints[1:], start=1):
            lines.append(f'    gf_FlLaneStep("{section}", {k}, {x:.3f}, {y:.3f});')
        lines.append(f'    gf_FlLaneEnd("{section}", {len(waypoints) - 1});')
    lines.append("}")
    heights = _height_refs()
    lines.append("void gf_FloraHeightTargets () {")
    lines += [
        f'    gf_FlHeights("r{i:02d}", Point({r.x:.3f}, {r.y:.3f}));  // {r.kind} editor z {r.z}'
        for i, r in enumerate(heights)
    ]
    lines.append("}")
    return Targets(
        text="\n".join(lines) + "\n",
        heights=heights,
        ground=ground,
        plants=plants,
        trunks=trunks,
        hazards=hazards,
        lanes=lanes,
    )


def _height_refs() -> list[Sample]:
    """Editor-placed (non-flora) doodads: 4 with HeightAbsolute, 4 trees without it."""
    text = (built_path() / "Objects").read_text(encoding="utf-8")
    flora = set(flora_config.FAMILIES) | set(flora_config.HAZARD_VARIATIONS)
    absolute: list[Sample] = []
    trees: list[Sample] = []
    pattern = r'<ObjectDoodad\b[^>]*\bPosition="([^"]+)"[^>]*\bType="([^"]+)"[^>]*?(/>|>(.*?)</ObjectDoodad>)'
    for m in re.finditer(pattern, text, re.DOTALL):
        kind = m.group(2)
        if kind in flora:
            continue
        x, y, z = (float(v) for v in m.group(1).split(",")[:3])
        body = m.group(4)
        if body is not None and 'HeightAbsolute" Value="1"' in body:
            absolute.append(Sample(kind=kind + "/abs", x=x, y=y, z=z))
        elif kind.startswith("ZerusTree"):
            trees.append(Sample(kind=kind + "/rel", x=x, y=y, z=z))
    return _spread(absolute) + _spread(trees)


def _spread(items: list[Sample]) -> list[Sample]:
    return items[:: max(1, len(items) // HEIGHT_REFS)][:HEIGHT_REFS]


def _trunks() -> list[Probe]:
    """Shape centres of the largest trees: deep inside their blocker."""
    trees = scene_mod.load(built_path(), built_inputs(built_path()).halls).trees
    out: list[Probe] = []
    for tree in sorted(trees, key=lambda t: (-t.scale, t.ident)):
        xs = [x for x, _ in tree.polygon]
        ys = [y for _, y in tree.polygon]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        if inside(tree.polygon, cx, cy) and edge_distance(tree.polygon, cx, cy) >= TRUNK_DEPTH:
            out.append(Probe(kind=tree.ident, x=cx, y=cy))
        if len(out) == TRUNKS:
            break
    return out


def map_spec() -> TestMapSpec:
    targets = targets_galaxy()
    lanes = {k: (v.count, v.split) for k, v in targets.lanes.items()}
    print(
        f"flora targets: plants={len(targets.plants)} trunks={len(targets.trunks)} "
        f"hazards={len(targets.hazards)} lanes={lanes}"
    )
    targets_galaxy_path().parent.mkdir(parents=True, exist_ok=True)
    targets_galaxy_path().write_text(targets.text, encoding="utf-8")
    return TestMapSpec(
        profile="flora",
        source=built_path(),
        output=profile_output("flora"),
        bank_names=PROFILE_BANKS["flora"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "flora.galaxy",
            targets_galaxy_path(),
        ),
        galaxy_includes=(
            "scripts/test/flora/common",
            "scripts/test/flora/flora",
            "scripts/test/flora/flora_targets",
        ),
        init_calls=("gt_Flora_Init();",),
        patch=strip_flora if control_mode() else None,
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def _heights(data: BankData, targets: Targets) -> None:
    readings = data.get("heights", {})
    print(f"heights hero: {readings.get('hero')} unit: {readings.get('heroUnit')}")
    for i, r in enumerate(targets.heights):
        print(
            f"heights r{i:02d} {r.kind} ({r.x},{r.y}) objects z {r.z}"
            f" | ground|air|glide|cliff|point: {readings.get(f'r{i:02d}')}"
        )


def _ground(checks: Checks, data: BankData, targets: Targets) -> None:
    """Recorded only: WorldHeight reads 0 at every point in this map (run 20261115-163513),
    so ground fit is an operator check (scripts/flora/probe.py)."""
    ground = data.setdefault("ground", {})
    off: list[tuple[Sample, float | None]] = []
    for i, g in enumerate(targets.ground):
        engine = checks.num("ground", "", f"g{i:03d}")
        if engine is None or abs(int(engine) - round(g.z * 100)) > GROUND_TOLERANCE_CU:
            off.append((g, None if engine is None else int(engine) / 100))
    print("ground control (centi-units): " + str({k: v for k, v in sorted(ground.items()) if k.startswith("lane")}))
    ground["sampled"] = len(targets.ground)
    ground["offGround"] = len(off)
    print(f"ground: off by more than {GROUND_TOLERANCE_CU / 100} (written sample, engine z): {off}")


def _reached(data: BankData, targets: Targets) -> dict[str, int]:
    reached: dict[str, int] = {}
    for index in targets.lanes:
        raw = data.get(f"lane{index}", {})
        reached[str(index)] = sum(1 for k, v in raw.items() if k.startswith("reach") and v)
    return reached


def _load_control() -> Control | None:
    path = control_json()
    return Control.model_validate_json(path.read_text(encoding="utf-8")) if path.exists() else None


def _judge_plants(checks: Checks, data: BankData, targets: Targets, raw_p: dict[str, bool], stamp: str) -> None:
    """A plant probe fails only where the control reads passable."""
    plants = data.setdefault("plants", {})
    control = _load_control()
    plants["controlStampMatches"] = control is not None and control.stamp == stamp
    checks.true("plants", "", "controlStampMatches")
    base = {} if control is None else control.plants
    by_flora = [targets.plants[int(k[1:])] for k, v in sorted(raw_p.items()) if not v and base.get(k) is True]
    by_terrain = [targets.plants[int(k[1:])] for k, v in sorted(raw_p.items()) if not v and base.get(k) is False]
    plants["blockedByFlora"] = len(by_flora)
    plants["judged"] = sum(1 for k in raw_p if base.get(k) is True)
    print(f"plants blocked by flora: {by_flora}")
    print(f"plants on ground the control already blocks (not judged): {by_terrain}")
    checks.eq("plants", "", "blockedByFlora", 0)
    checks.gt("plants", "", "judged", len(targets.plants) // 2)
    for index in targets.lanes:
        section = f"lane{index}"
        got = None if control is None else control.reached.get(str(index))
        if got is None:
            checks.report(section, "controlReached", False, f"control={control_json()} has no lane {index}")
        else:
            data.setdefault(section, {})["controlReached"] = got


def _hazards(checks: Checks, data: BankData, targets: Targets) -> None:
    hazards = data.setdefault("hazards", {})
    pairs: defaultdict[tuple[int, int], dict[str, BankValue | None]] = defaultdict(dict)
    for i, h in enumerate(targets.hazards):
        pairs[(h.lane, h.pair)][h.side] = hazards.get(f"h{i:03d}")
    hazards["hazardCount"] = sum(1 for i in range(len(targets.hazards)) if f"h{i:03d}" in hazards)
    hazards["pairsUneven"] = sum(1 for sides in pairs.values() if len(set(sides.values())) != 1)
    print(f"hazard pairs (lane, pair) -> passable per side: {dict(pairs)}")
    checks.eq("hazards", "", "hazardCount", len(targets.hazards))
    if not control_mode():
        checks.eq("hazards", "", "pairsUneven", 0)


def _lanes(checks: Checks, data: BankData, targets: Targets, reached: dict[str, int]) -> None:
    for index, walk in sorted(targets.lanes.items()):
        section = f"lane{index}"
        raw = data.setdefault(section, {})
        raw["reachedCount"] = reached[str(index)]
        raw["waypointCount"] = walk.count - 1
        times = [t for k in range(1, walk.count) if isinstance(t := raw.get(f"ms{k:03d}"), int)]
        if len(times) == walk.count - 1:
            raw["zergHalfMs"] = sum(times[: walk.split])
            raw["terranHalfMs"] = sum(times[walk.split :])
        print(f"{section} raw: { {k: v for k, v in sorted(raw.items()) if not k.startswith('ms')} }")
        checks.true(section, "", "startPass")
        if not control_mode():
            # Flora and hazards must not cut a lane the bare map leaves open.
            checks.eq(section, "", "reachedCount", checks.value(section, "", "controlReached"))
            checks.eq(section, "", "reachedCount", walk.count - 1)


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    targets = targets_galaxy()
    _heights(data, targets)
    if not control_mode():
        _ground(checks, data, targets)
    # The build stamp does not cover the flora scripts; the targets do.
    digest = hashlib.sha1(targets.text.encode("utf-8")).hexdigest()[:10]
    stamp = stamp_path().read_text(encoding="utf-8").strip() + "-" + digest
    plants = data.setdefault("plants", {})
    raw_p = {k: bool(v) for k, v in plants.items() if re.fullmatch(r"p\d{3}", k)}
    raw_t = {k: bool(v) for k, v in plants.items() if k.startswith("trunk")}
    plants["plantCount"] = len(raw_p)
    plants["trunkCount"] = len(raw_t)
    plants["trunkOpen"] = sum(1 for v in raw_t.values() if v)
    checks.eq("plants", "", "plantCount", len(targets.plants))
    checks.gt("plants", "", "trunkCount", 0)
    checks.eq("plants", "", "trunkOpen", 0)
    reached = _reached(data, targets)
    if control_mode():
        control = Control(stamp=stamp, plants=raw_p, reached=reached)
        control_json().write_text(control.model_dump_json(indent=1), encoding="utf-8")
        print(f"flora control saved: {control_json()} stamp {stamp}")
    else:
        _judge_plants(checks, data, targets, raw_p, stamp)
    _hazards(checks, data, targets)
    _lanes(checks, data, targets, reached)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="flora",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("flora"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["flora"],
        ready_section="meta",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
