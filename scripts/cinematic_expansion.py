"""Optional cinematic expansion steps (default on).

A set of map expansion steps for the intro and cinematic scenery, separate
from the regular expansion so it can run on its own against a built map:

- the intro tree clearing (the S2 trees behind the camera are model actors
  placed at map init, systems/visual_tuning; the clearing makes room);
- a sparse scatter of ZerusTallGrassCluster doodads in the bare expansion
  areas of the two Terran jungles (operator 2026-11-29: dense; 2026-11-30:
  severely reduced).

SC2_NO_CINEMATIC_EXPANSION=1 skips the set in the full build. Standalone:
make cinematic-expansion (ARGS="--map <folder>", "--off", "--check").
The full build stays the canonical path: flora plans around the grass.
"""

from __future__ import annotations

import argparse
import math
import random
import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict

import workpaths
from flora import config as flora_config
from flora import terrain as terrain_mod
from flora.build import cine_grass_rows, lift_of, placed_doodads
from flora.lanes import find_lanes
from flora.plant import Doodad, doodad_xml
from flora.scene import load as scene_load
from hitvolumes.intro_shots import JUNGLE_END, JUNGLE_START
from hitvolumes.intro_trees import apply_intro_tree_clearing
from mapgen.resources import config as res_config

MARKER = ".cinematic_expansion"
REPORT = "cinematic_expansion_report.txt"
GRASS = "ZerusTallGrassCluster"
JUNGLES = ("Terran Jungle Left", "Terran Jungle Right")
HALL_PREFIX = "TerranJungle"
PATCH_R = 13.0  # bare expansion area around each jungle hall
# Sparse (operator 2026-11-30: "severely reduce" the tall grass there). 1.5
# gave 215 clusters, 43 to 70 in a patch. 3.5 is the flora plan's own grass
# spacing and leaves about a fifth.
SPACING = 3.5
JITTER = 0.3  # of the spacing, each way: no visible rows (0.4 of 1.5 before)
PATCH_MAX = 20  # build check: all tall grass in one patch, the flora plan's too
PATH_CLEAR = 3.0  # off the S8 camera path
SCALE = (0.8, 1.3)
LIFT_TOL = 0.25  # build check: a cluster's height against its ground lift
HALL_FIELDS = 4  # resource report row: line <name> <kind> <x,y>


class NoResourceReport(ValueError):
    """The resource step has not written its report."""

    def __init__(self) -> None:
        super().__init__(f"no {res_config.REPORT}: run the resource step first")


class NoJungleHall(ValueError):
    """The resource report names no Terran jungle hall."""

    def __init__(self) -> None:
        super().__init__(f"{res_config.REPORT} names no {HALL_PREFIX} hall")


class NoPlacedObjectsEnd(ValueError):
    """The Objects file lacks its closing tag."""

    def __init__(self, objects: Path) -> None:
        super().__init__(f"{objects} has no </PlacedObjects>")


class Hall(BaseModel):
    """A jungle hall from the resource report."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    x: float
    y: float


class Cluster(BaseModel):
    """One planned tall grass cluster, around one jungle hall."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    hall: str
    x: float
    y: float
    rotation: float
    scale: float
    variation: int


class Ground:
    """What a grass spot is tested against: terrain, scene and lane points of one map."""

    def __init__(self, map_dir: Path) -> None:
        self.terrain = terrain_mod.load(map_dir)
        self.scene = scene_load(map_dir)
        lanes = find_lanes(self.terrain, self.scene)
        self.lane_pts = [pt for lane in lanes for pt in lane.points]

    def on_lane(self, x: float, y: float) -> bool:
        return any(math.hypot(x - lx, y - ly) <= flora_config.GRASS_LANE_CLEAR for lx, ly in self.lane_pts)

    def free(self, x: float, y: float) -> bool:
        """Dry pathable ground, no keepout or tree, off the lanes and the S8 path."""
        n = self.terrain.height.shape[0]
        cx, cy = int(x), int(y)
        if not (0 <= cx < n and 0 <= cy < n):
            return False
        if not self.terrain.pathable[cy, cx] or self.terrain.wet[cy, cx]:
            return False
        if self.scene.keepout[cy, cx] or self.scene.tree_block[cy, cx]:
            return False
        return not self.on_lane(x, y) and _path_dist(x, y) > PATH_CLEAR


def jungle_halls(map_dir: Path) -> list[Hall]:
    path = Path(map_dir) / res_config.REPORT
    if not path.exists():
        raise NoResourceReport
    out = []
    for row in path.read_text(encoding="utf-8").splitlines():
        parts = row.split()
        if len(parts) == HALL_FIELDS and parts[0] == "line" and parts[1].startswith(HALL_PREFIX):
            x, y = parts[3].split(",")
            out.append(Hall(name=parts[1], x=float(x), y=float(y)))
    if not out:
        raise NoJungleHall
    return out


def _path_dist(x: float, y: float) -> float:
    ax, ay = JUNGLE_START
    bx, by = JUNGLE_END
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - (ax + t * dx), y - (ay + t * dy))


def grass_plan(map_dir: Path) -> list[Cluster]:
    """One cluster per free jittered grid spot around each jungle hall, deterministic."""
    ground = Ground(map_dir)
    out: list[Cluster] = []
    for hall in jungle_halls(map_dir):
        out.extend(_hall_plan(ground, hall))
    return out


def _hall_plan(ground: Ground, hall: Hall) -> list[Cluster]:
    rng = random.Random(f"{flora_config.SEED}:jungle:{hall.name}")
    region = next(
        r
        for r in ground.scene.regions.values()
        if r.name in JUNGLES and math.hypot(hall.x - r.x, hall.y - r.y) <= r.radius
    )
    shake = SPACING * JITTER
    out = []
    gy = hall.y - PATCH_R
    while gy <= hall.y + PATCH_R:
        gx = hall.x - PATCH_R
        while gx <= hall.x + PATCH_R:
            x = gx + rng.uniform(-shake, shake)
            y = gy + rng.uniform(-shake, shake)
            gx += SPACING
            if math.hypot(x - hall.x, y - hall.y) > PATCH_R or math.hypot(x - region.x, y - region.y) > region.radius:
                continue
            if not ground.free(x, y):
                continue
            out.append(
                Cluster(
                    hall=hall.name,
                    x=x,
                    y=y,
                    rotation=rng.uniform(0.0, 360.0),
                    scale=rng.uniform(*SCALE),
                    variation=rng.randrange(flora_config.FAMILIES[GRASS].variations),
                )
            )
        gy += SPACING
    return out


def patch_counts(map_dir: Path) -> dict[str, tuple[int, int]]:
    """Per jungle hall: (the set's grass, every other tall grass) placed in its patch.

    The other tall grass is the flora plan's. A player sees both as one.
    """
    map_dir = Path(map_dir)
    own = {(f"{x:g}", f"{y:g}") for _i, x, y, _z, _s in cine_grass_rows(map_dir)}
    placed = [(x, y) for kind, x, y, _z, _a in placed_doodads(map_dir) if kind == GRASS]
    out = {}
    for hall in jungle_halls(map_dir):
        inside = [(x, y) for x, y in placed if math.hypot(x - hall.x, y - hall.y) <= PATCH_R]
        mine = sum(1 for x, y in inside if (f"{x:g}", f"{y:g}") in own)
        out[hall.name] = (mine, len(inside) - mine)
    return out


def remove(map_dir: Path) -> int:
    """Drop the set's grass doodads (the tree clearing stays). Ids from the report."""
    map_dir = Path(map_dir)
    rows = cine_grass_rows(map_dir)
    if rows:
        objects = map_dir / "Objects"
        text = objects.read_text(encoding="utf-8")
        for ident, *_ in rows:
            text = re.sub(rf'    <ObjectDoodad Id="{ident}".*?</ObjectDoodad>\n', "", text, flags=re.DOTALL)
        objects.write_text(text, encoding="utf-8")
    for name in (MARKER, REPORT):
        (map_dir / name).unlink(missing_ok=True)
    return len(rows)


def clear(map_dir: Path) -> int:
    """Phase 1, before footprints: make room for the S2 trees."""
    return apply_intro_tree_clearing(map_dir)


def grass(map_dir: Path) -> bool:
    """Phase 2, after footprints (the scene reads them), before flora."""
    map_dir = Path(map_dir)
    if (map_dir / MARKER).exists():
        return False
    terrain = terrain_mod.load(map_dir)
    scene = scene_load(map_dir)
    plan = grass_plan(map_dir)
    entries = []
    lines = [f"grass {len(plan)}"]
    ident = scene.next_id
    for c in plan:
        z = terrain_mod.ground_z(terrain, c.x, c.y) + lift_of(GRASS, c.scale)
        doodad = Doodad(kind=GRASS, variation=c.variation, x=c.x, y=c.y, z=z, rotation=c.rotation, scale=c.scale)
        entries.append(doodad_xml(ident, doodad))
        lines.append(f"grass {ident} {c.x:g} {c.y:g} {z:.4f} {c.scale:g} {c.hall}")
        ident += 1
    objects = map_dir / "Objects"
    text = objects.read_text(encoding="utf-8")
    if "</PlacedObjects>" not in text:
        raise NoPlacedObjectsEnd(objects)
    objects.write_text(text.replace("</PlacedObjects>", "".join(entries) + "</PlacedObjects>", 1), encoding="utf-8")
    (map_dir / REPORT).write_text("\n".join(lines) + "\n", encoding="utf-8")
    (map_dir / MARKER).write_text(f"grass={len(plan)}\n", encoding="utf-8")
    print(f"cinematic expansion: grass {len(plan)} clusters in {len(jungle_halls(map_dir))} jungle patches")
    return True


def apply(map_dir: Path) -> bool:
    """Both phases, for a standalone run on a built map."""
    clear(map_dir)
    return grass(map_dir)


def check(map_dir: Path) -> list[str]:
    map_dir = Path(map_dir)
    if not (map_dir / MARKER).exists():
        return []
    rows = cine_grass_rows(map_dir)
    objects = (map_dir / "Objects").read_text(encoding="utf-8")
    ground = Ground(map_dir)
    problems = [
        p for ident, x, y, z, scale in rows for p in _cluster_problems(ground, objects, (ident, x, y, z, scale))
    ]
    want = grass_plan(map_dir)
    if len(want) != len(rows):
        problems.append(f"grass {len(rows)} placed, {len(want)} planned")
    for name, (own, other) in patch_counts(map_dir).items():
        if own + other > PATCH_MAX:
            problems.append(
                f"jungle patch {name} holds {own + other} tall grass ({own} of the set, {other} other), "
                f"at most {PATCH_MAX}"
            )
    return problems


def _cluster_problems(ground: Ground, objects: str, row: tuple[int, float, float, float, float]) -> list[str]:
    """What is wrong with one placed cluster (report row: id, x, y, z, scale)."""
    ident, x, y, z, scale = row
    at = f"grass {ident} at ({x:g},{y:g})"
    if f'Id="{ident}"' not in objects:
        return [f"{at} is not placed"]
    problems = []
    if abs(z - terrain_mod.ground_z(ground.terrain, x, y) - lift_of(GRASS, scale)) > LIFT_TOL:
        problems.append(f"{at} is off its ground lift")
    if ground.on_lane(x, y):
        problems.append(f"{at} is on a lane")
    if _path_dist(x, y) <= PATH_CLEAR:
        problems.append(f"{at} is on the S8 path")
    if not any(r.name in JUNGLES and math.hypot(x - r.x, y - r.y) <= r.radius for r in ground.scene.regions.values()):
        problems.append(f"{at} is outside the jungles")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", type=Path, help="Map folder (default: the built map)")
    parser.add_argument("--off", action="store_true", help="Remove the set's grass")
    parser.add_argument("--check", action="store_true", help="Check only")
    args = parser.parse_args()
    map_dir = args.map if args.map is not None else workpaths.path("SC2_BUILT_MAP")
    if args.check:
        problems = check(map_dir)
        for p in problems:
            print(f"ERROR: {p}")
        # Per hall: the set's grass and every other tall grass in its patch.
        for name, (mine, other) in sorted(patch_counts(map_dir).items()):
            print(f"jungle patch {name}: set {mine} other {other} (max {PATCH_MAX})")
        return 1 if problems else 0
    if args.off:
        print(f"cinematic expansion: removed {remove(map_dir)} grass clusters")
        return 0
    remove(map_dir)
    apply(map_dir)
    problems = check(map_dir)
    for p in problems:
        print(f"ERROR: {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
