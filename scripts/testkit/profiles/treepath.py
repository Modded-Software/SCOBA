"""Pathing blockers of scaled trees and the caged ultralisk, measured in game.

Targets come from the built map: the largest tree, the tree whose blocker sits
farthest from its origin (lean), a thin tree, a tree whose rotation is far from
a quarter turn, and the caged ultralisk (HybridUltraliskShackled, 12x12 square
blocker). Spores had round blockers here until 2026-12-01; the map's Spore
Cannons are now drawn at stock scale with the stock footprint.

Per target, from its generated Shape placed the way the fprot probe found
(quarter-turn snap, position rounded to 0.5):

- inner probes: sub-cell centres deep inside the Shape. Must be blocked.
- outer probes: points about one unit outside the Shape, not inside any
  other object's blocker. Must be passable (the negative case).
- walk: the hero walks across the target. Its sampled path must stay out of
  the Shape (with the hero's radius as slack) and reach the far side.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict

import workpaths
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .registry import PROFILE_BANKS, profile_output

ROOT = project_root()


def built_path() -> Path:
    return workpaths.path("SC2_BUILT_MAP")


def targets_galaxy_path() -> Path:
    return workpaths.path("SC2_TESTKIT") / "treepath" / "treepath_targets.galaxy"


MAP_CELLS = 256
# Targets keep this far from the map edge, which is unpathable terrain
# (run 20261115-133213: a tree at x = 9 had no open ground around it).
EDGE = 16.0
SUB = 0.5
# Probes sit this far outside the Shape.
OUTER = 1.0
# Inner probes sit at least this far inside the Shape edge.
INNER_DEPTH = 0.3
# Objects without a known blocker count as a disk of this radius.
OTHER_RADIUS = 1.0
# How far the hero centre may get inside the Shape: its own collision and the
# 0.5 grid rounding of the placed position.
HERO_SLACK = 0.6
WALK_MARGIN = 3.0
MAX_PROBES = 16
SECTIONS = ("tree_large", "tree_lean", "tree_thin", "tree_turned", "cage_ultralisk")

MARCH_MAX = 40.0  # outer probes march out from the centre at most this far
MARCH_STEP = 0.05
OUTER_MIN = 4  # a usable target has at least this many open outer probes
WALK_TRIES = 8  # walk directions tried, half a turn split evenly
NO_ROTATION = 0.0  # Objects omits Rotation on an unrotated object
XY_PARTS = 2  # a path sample is "x100,y100"
BAD_SHOWN = 5
END_DIST_MAX10 = 15  # the walk ends within 1.5 of its goal
PATH_MIN = 10  # fewer samples than this means the walk was not recorded

type Polygon = tuple[tuple[float, float], ...]
type Walk = tuple[tuple[float, float], tuple[float, float]]


class Obstacle(BaseModel):
    """One placed object's blocker in world space."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: str
    ident: str
    polygon: Polygon

    @property
    def centre(self) -> tuple[float, float]:
        xs = [x for x, _ in self.polygon]
        ys = [y for _, y in self.polygon]
        return (sum(xs) / len(xs), sum(ys) / len(ys))

    @property
    def area(self) -> float:
        return abs(signed_area(self.polygon))

    @property
    def reach(self) -> float:
        """Farthest vertex from the centre: the blocker fits in this disk."""
        cx, cy = self.centre
        return max(math.hypot(x - cx, y - cy) for x, y in self.polygon)


class NoAttr(ValueError):
    def __init__(self, name: str, block: str) -> None:
        super().__init__(f"treepath: no {name} in {block}")


class NoUsable(SystemExit):
    def __init__(self, what: str) -> None:
        super().__init__(f"treepath: no usable {what}")


class NoWalk(ValueError):
    def __init__(self, ident: str) -> None:
        super().__init__(f"treepath: no open walk across {ident}")


def signed_area(poly: Polygon) -> float:
    return sum(poly[i - 1][0] * poly[i][1] - poly[i][0] * poly[i - 1][1] for i in range(len(poly))) / 2


def inside(poly: Polygon, x: float, y: float) -> bool:
    hit = False
    for i in range(len(poly)):
        x1, y1 = poly[i - 1]
        x2, y2 = poly[i]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def edge_distance(poly: Polygon, x: float, y: float) -> float:
    best = math.inf
    for i in range(len(poly)):
        x1, y1 = poly[i - 1]
        x2, y2 = poly[i]
        dx, dy = x2 - x1, y2 - y1
        t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)))
        best = min(best, math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)))
    return best


def engine_quarter_turns(rotation: float) -> int:
    return math.ceil(math.degrees(rotation) / 90.0 - 0.5 - 1e-9) % 4


def place(poly: Polygon, x: float, y: float, rotation: float) -> Polygon:
    """Shape in world space as the engine places it (fprot runs 20261115-132312, -132422)."""
    turns = engine_quarter_turns(rotation)
    px = math.floor(x / SUB + 0.5) * SUB
    py = math.floor(y / SUB + 0.5) * SUB
    out: list[tuple[float, float]] = []
    for vertex in poly:
        vx, vy = vertex
        for _ in range(turns):
            vx, vy = -vy, vx
        out.append((px + vx, py + vy))
    return tuple(out)


def _attr(block: str, name: str) -> str | None:
    match = re.search(rf'\b{name}="([^"]*)"', block)
    return match.group(1) if match else None


def _need(block: str, *names: str) -> str:
    """The first of `names` present on the object; none present is an error."""
    for name in names:
        value = _attr(block, name)
        if value is not None:
            return value
    raise NoAttr("/".join(names), block)


def _rotation(block: str) -> float:
    value = _attr(block, "Rotation")
    return NO_ROTATION if value is None else float(value)


def _origin(block: str) -> tuple[float, float]:
    x, y = (float(v) for v in _need(block, "Position").split(",")[:2])
    return x, y


def _shapes(map_dir: Path) -> dict[str, Polygon]:
    text = (map_dir / "Base.SC2Data" / "GameData" / "FootprintData.xml").read_text(encoding="utf-8")
    shapes: dict[str, Polygon] = {}
    for match in re.finditer(
        r'<CFootprint\b[^>]*\bid="(FootprintScoba[0-9a-f]+)"[^>]*>(.*?)</CFootprint>', text, re.DOTALL
    ):
        offsets = re.search(r'<Offsets value="([^"]+)"/>', match.group(2))
        if offsets:
            shapes[match.group(1)] = tuple(
                (float(a), float(b)) for a, b in (pair.split(",") for pair in offsets.group(1).split(";"))
            )
    return shapes


def _links(path: Path, tag: str) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    links: dict[str, str] = {}
    for match in re.finditer(r"<" + tag + r'\b[^>]*\bid="([^"]+)"[^>]*>(.*?)</' + tag + ">", text, re.DOTALL):
        fp = re.search(r'<Footprint value="(FootprintScoba[0-9a-f]+)"/>', match.group(2))
        if fp:
            links[match.group(1)] = fp.group(1)
    return links


def disk(x: float, y: float, r: float) -> Polygon:
    return tuple((x + r * math.cos(a * math.pi / 8), y + r * math.sin(a * math.pi / 8)) for a in range(16))


def obstacles(map_dir: Path) -> list[Obstacle]:
    shapes = _shapes(map_dir)
    game = map_dir / "Base.SC2Data" / "GameData"
    actors = _links(game / "ActorData.xml", "CActorDoodad")
    units = _links(game / "UnitData.xml", "CUnit")
    text = (map_dir / "Objects").read_text(encoding="utf-8")
    found: list[Obstacle] = []
    for match in re.finditer(r"<Object(Doodad|Unit)\b[^>]*>", text):
        block = match.group(0)
        if _attr(block, "Position") is None:
            continue
        x, y = _origin(block)
        kind = _need(block, "Type", "UnitType")
        ident = _need(block, "Id")
        if kind in actors:
            polygon = place(shapes[actors[kind]], x, y, _rotation(block))
            found.append(Obstacle(kind="tree", ident=ident, polygon=polygon))
        elif kind in units:
            # Structures do not turn their footprint.
            polygon = place(shapes[units[kind]], x, y, NO_ROTATION)
            found.append(Obstacle(kind=kind, ident=ident, polygon=polygon))
        else:
            found.append(Obstacle(kind="other", ident=ident, polygon=disk(x, y, OTHER_RADIUS)))
    return found


def blocked_by_other(target: Obstacle, every: list[Obstacle], x: float, y: float, slack: float = 0.5) -> bool:
    for other in every:
        if other is target:
            continue
        if inside(other.polygon, x, y) or edge_distance(other.polygon, x, y) < slack:
            return True
    return False


def in_bounds(o: Obstacle) -> bool:
    xs = [x for x, _ in o.polygon]
    ys = [y for _, y in o.polygon]
    return min(xs) > EDGE and min(ys) > EDGE and max(xs) < MAP_CELLS - EDGE and max(ys) < MAP_CELLS - EDGE


def inner_probes(target: Obstacle) -> list[tuple[float, float]]:
    xs = [x for x, _ in target.polygon]
    ys = [y for _, y in target.polygon]
    points: list[tuple[float, float]] = []
    y = math.floor(min(ys) / SUB) * SUB + SUB / 2
    while y < max(ys):
        x = math.floor(min(xs) / SUB) * SUB + SUB / 2
        while x < max(xs):
            if inside(target.polygon, x, y) and edge_distance(target.polygon, x, y) >= INNER_DEPTH:
                points.append((x, y))
            x += SUB
        y += SUB
    if not points:
        points = [target.centre] if inside(target.polygon, *target.centre) else []
    stride = max(1, len(points) // MAX_PROBES)
    return points[::stride][:MAX_PROBES]


def outer_probes(target: Obstacle, every: list[Obstacle]) -> list[tuple[float, float]]:
    cx, cy = target.centre
    points: list[tuple[float, float]] = []
    for k in range(MAX_PROBES):
        angle = 2 * math.pi * k / MAX_PROBES
        dx, dy = math.cos(angle), math.sin(angle)
        # March out from the centre until OUTER past the Shape edge.
        d = 0.0
        x, y = cx, cy
        while d < MARCH_MAX:
            x, y = cx + dx * d, cy + dy * d
            if not inside(target.polygon, x, y) and edge_distance(target.polygon, x, y) >= OUTER:
                break
            d += MARCH_STEP
        if not blocked_by_other(target, every, x, y):
            points.append((round(x, 3), round(y, 3)))
    return points


def walk(target: Obstacle, every: list[Obstacle]) -> Walk | None:
    cx, cy = target.centre
    reach = target.reach + WALK_MARGIN
    for k in range(WALK_TRIES):
        a = math.pi * k / WALK_TRIES
        start = (cx + reach * math.cos(a), cy + reach * math.sin(a))
        end = (cx - reach * math.cos(a), cy - reach * math.sin(a))
        if not any(blocked_by_other(target, every, *p, slack=1.0) for p in (start, end)):
            return start, end
    return None


def pick_targets(every: list[Obstacle], map_dir: Path | None = None) -> dict[str, Obstacle]:
    text = ((built_path() if map_dir is None else map_dir) / "Objects").read_text(encoding="utf-8")
    blocks = [m.group(0) for m in re.finditer(r"<ObjectDoodad\b[^>]*>", text)]
    rotations = {_need(b, "Id"): _rotation(b) for b in blocks}
    origins = {_need(b, "Id"): _origin(b) for b in blocks if _attr(b, "Position") is not None}
    usable = [
        o
        for o in every
        if o.kind != "other"
        and in_bounds(o)
        and walk(o, every) is not None
        and len(outer_probes(o, every)) >= OUTER_MIN
    ]
    trees = [o for o in usable if o.kind == "tree"]
    if not trees:
        raise NoUsable("tree")

    def lean(o: Obstacle) -> float:
        ox, oy = origins[o.ident]
        cx, cy = o.centre
        return math.hypot(cx - ox, cy - oy)

    def off_quarter(o: Obstacle) -> float:
        degrees = math.degrees(rotations[o.ident]) % 90
        return -abs(degrees - 45)

    def thin(o: Obstacle) -> float:
        return -o.area

    picks = {"tree_large": max(trees, key=lambda o: (o.area, o.ident))}
    for name, key in (("tree_lean", lean), ("tree_thin", thin), ("tree_turned", off_quarter)):
        rest = [o for o in trees if o not in picks.values()]
        picks[name] = max(rest, key=lambda o: (key(o), o.ident))
    for unit, section in (("HybridUltraliskShackled", "cage_ultralisk"),):
        candidates = [o for o in usable if o.kind == unit]
        if not candidates:
            raise NoUsable(unit)
        picks[section] = max(candidates, key=lambda o: (len(outer_probes(o, every)), o.ident))
    return picks


def targets_galaxy(picks: dict[str, Obstacle], every: list[Obstacle]) -> str:
    lines = ["// Generated by scripts/testkit/profiles/treepath.py from the built map.", "void gf_TreePathTargets () {"]
    for section, target in picks.items():
        lines.append(f'    gf_TpBegin("{section}", "{target.ident}");')
        for i, (x, y) in enumerate(inner_probes(target)):
            lines.append(f'    gf_TpProbe("{section}", "in", {i}, {x:.3f}, {y:.3f});')
        for i, (x, y) in enumerate(outer_probes(target, every)):
            lines.append(f'    gf_TpProbe("{section}", "out", {i}, {x:.3f}, {y:.3f});')
        across = walk(target, every)
        if across is None:
            raise NoWalk(target.ident)
        (sx, sy), (ex, ey) = across
        lines.append(f'    gf_TpWalk("{section}", {sx:.3f}, {sy:.3f}, {ex:.3f}, {ey:.3f});')
    lines.append("}")
    return "\n".join(lines) + "\n"


def map_spec() -> TestMapSpec:
    every = obstacles(built_path())
    picks = pick_targets(every)
    for section, target in picks.items():
        print(
            f"treepath target {section}: {target.kind} id={target.ident} area={target.area:.2f}"
            f" centre=({target.centre[0]:.2f},{target.centre[1]:.2f})"
            f" in={len(inner_probes(target))} out={len(outer_probes(target, every))}"
        )
    targets_galaxy_path().parent.mkdir(parents=True, exist_ok=True)
    targets_galaxy_path().write_text(targets_galaxy(picks, every), encoding="utf-8")
    return TestMapSpec(
        profile="treepath",
        source=built_path(),
        output=profile_output("treepath"),
        bank_names=PROFILE_BANKS["treepath"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "treepath.galaxy",
            targets_galaxy_path(),
        ),
        galaxy_includes=(
            "scripts/test/treepath/common",
            "scripts/test/treepath/treepath",
            "scripts/test/treepath/treepath_targets",
        ),
        init_calls=("gt_TreePath_Init();",),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def parse_path(checks: Checks, section: str) -> list[tuple[float, float]]:
    """The banked walk samples ("x100,y100"). A missing count or a malformed sample is a FAIL."""
    count = checks.whole(section, "", "pathCount")
    if count is None:
        checks.report(section, "pathCount recorded", ok=False, detail=f"got={checks.value(section, '', 'pathCount')}")
        return []
    points: list[tuple[float, float]] = []
    bad: list[str] = []
    for i in range(count):
        key = f"path{i:03d}"
        value = checks.text(section, "", key)
        parts = [] if value is None else value.split(",")
        if len(parts) == XY_PARTS and all(p.lstrip("-").isdigit() for p in parts):
            points.append((int(parts[0]) / 100, int(parts[1]) / 100))
        else:
            bad.append(f"{key}={value}")
    checks.report(section, "path samples well formed", not bad, f"bad={bad[:BAD_SHOWN]}")
    return points


def _depth100(target: Obstacle, path: list[tuple[float, float]]) -> int:
    """How far the walk got inside the Shape, x100."""
    depths = [edge_distance(target.polygon, x, y) for x, y in path if inside(target.polygon, x, y)]
    return round(max(depths, default=0.0) * 100)


def _section(checks: Checks, data: BankData, section: str, target: Obstacle) -> None:
    raw = data[section]
    inner = [k for k in raw if k.startswith("in_")]
    outer = [k for k in raw if k.startswith("out_")]
    raw["innerCount"] = len(inner)
    raw["innerOpen"] = sum(1 for k in inner if raw[k])
    raw["outerCount"] = len(outer)
    raw["outerBlocked"] = sum(1 for k in outer if not raw[k])
    checks.gt(section, "", "innerCount", 0)
    checks.eq(section, "", "innerOpen", 0)
    checks.gt(section, "", "outerCount", OUTER_MIN - 1)
    checks.eq(section, "", "outerBlocked", 0)
    checks.true(section, "", "moveIssued")
    checks.lt(section, "", "endDist10", END_DIST_MAX10)
    path = parse_path(checks, section)
    raw["pathPoints"] = len(path)
    raw["pathDepth100"] = _depth100(target, path)
    checks.gt(section, "", "pathPoints", PATH_MIN)
    checks.lt(section, "", "pathDepth100", round(HERO_SLACK * 100) + 1)


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.eq("meta", "", "realClicks", 0)
    every = obstacles(built_path())
    by_id = {o.ident: o for o in every}
    for section in SECTIONS:
        raw = data.setdefault(section, {})
        print(f"{section} raw: { {k: v for k, v in sorted(raw.items()) if not k.startswith('path')} }")
        ident = checks.text(section, "", "ident")
        target = None if ident is None else by_id.get(ident)
        checks.report(section, "target", target is not None, f"ident={ident}")
        if target is not None:
            _section(checks, data, section, target)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="treepath",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("treepath"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["treepath"],
        ready_section="meta",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
