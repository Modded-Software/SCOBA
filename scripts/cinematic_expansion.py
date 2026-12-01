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

import workpaths
from flora import config as flora_config
from flora import terrain as terrain_mod
from flora.build import cine_grass_rows, doodad_xml, lift_of, placed_doodads
from flora.lanes import find_lanes
from flora.scene import load as scene_load
from hitvolumes.intro_shots import JUNGLE_END, JUNGLE_START
from hitvolumes.intro_trees import apply_intro_tree_clearing
from mapgen.resources import config as res_config

MARKER = ".cinematic_expansion"
REPORT = "cinematic_expansion_report.txt"
GRASS = "ZerusTallGrassCluster"
JUNGLES = ("Terran Jungle Left", "Terran Jungle Right")
HALL_PREFIX = "TerranJungle"
PATCH_R = 13.0      # bare expansion area around each jungle hall
# Sparse (operator 2026-11-30: "severely reduce" the tall grass there). 1.5
# gave 215 clusters, 43 to 70 in a patch. 3.5 is the flora plan's own grass
# spacing and leaves about a fifth.
SPACING = 3.5
JITTER = 0.3        # of the spacing, each way: no visible rows (0.4 of 1.5 before)
PATCH_MAX = 20      # build check: all tall grass in one patch, the flora plan's too
PATH_CLEAR = 3.0    # off the S8 camera path
SCALE = (0.8, 1.3)


def jungle_halls(map_dir: Path) -> list[tuple[str, float, float]]:
    path = Path(map_dir) / res_config.REPORT
    if not path.exists():
        raise ValueError(f"no {res_config.REPORT}: run the resource step first")
    out = []
    for row in path.read_text(encoding="utf-8").splitlines():
        parts = row.split()
        if len(parts) == 4 and parts[0] == "line" and parts[1].startswith(HALL_PREFIX):
            x, y = parts[3].split(",")
            out.append((parts[1], float(x), float(y)))
    if not out:
        raise ValueError(f"{res_config.REPORT} names no {HALL_PREFIX} hall")
    return out


def _path_dist(x: float, y: float) -> float:
    ax, ay = JUNGLE_START
    bx, by = JUNGLE_END
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - (ax + t * dx), y - (ay + t * dy))


def grass_plan(map_dir: Path) -> list[tuple[str, float, float, float, float, int]]:
    """(hall, x, y, rotation, scale, variation) per cluster, deterministic."""
    terrain = terrain_mod.load(map_dir)
    scene = scene_load(map_dir)
    lanes = find_lanes(terrain, scene)
    lane_pts = [pt for lane in lanes for pt in lane.points]
    n = terrain.height.shape[0]
    out = []
    for name, hx, hy in jungle_halls(map_dir):
        rng = random.Random(f"{flora_config.SEED}:jungle:{name}")
        region = next(r for r in scene.regions.values() if r.name in JUNGLES and math.hypot(hx - r.x, hy - r.y) <= r.radius)
        step = SPACING
        shake = SPACING * JITTER
        gy = hy - PATCH_R
        while gy <= hy + PATCH_R:
            gx = hx - PATCH_R
            while gx <= hx + PATCH_R:
                x = gx + rng.uniform(-shake, shake)
                y = gy + rng.uniform(-shake, shake)
                gx += step
                if math.hypot(x - hx, y - hy) > PATCH_R:
                    continue
                if math.hypot(x - region.x, y - region.y) > region.radius:
                    continue
                cx, cy = int(x), int(y)
                if not (0 <= cx < n and 0 <= cy < n):
                    continue
                if not terrain.pathable[cy, cx] or terrain.wet[cy, cx]:
                    continue
                if scene.keepout[cy, cx] or scene.tree_block[cy, cx]:
                    continue
                if any(math.hypot(x - lx, y - ly) <= flora_config.GRASS_LANE_CLEAR for lx, ly in lane_pts):
                    continue
                if _path_dist(x, y) <= PATH_CLEAR:
                    continue
                out.append((name, x, y, rng.uniform(0.0, 360.0), rng.uniform(*SCALE), rng.randrange(flora_config.FAMILIES[GRASS].variations)))
            gy += step
    return out


def patch_counts(map_dir: Path) -> dict[str, tuple[int, int]]:
    """Per jungle hall: (the set's grass, every other tall grass) placed in its patch.

    The other tall grass is the flora plan's. A player sees both as one.
    """
    map_dir = Path(map_dir)
    own = {(f"{x:g}", f"{y:g}") for _i, x, y, _z, _s in cine_grass_rows(map_dir)}
    placed = [(x, y) for kind, x, y, _z, _a in placed_doodads(map_dir) if kind == GRASS]
    out = {}
    for name, hx, hy in jungle_halls(map_dir):
        inside = [(x, y) for x, y in placed if math.hypot(x - hx, y - hy) <= PATCH_R]
        mine = sum(1 for x, y in inside if (f"{x:g}", f"{y:g}") in own)
        out[name] = (mine, len(inside) - mine)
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
    for name, x, y, rot, scale, var in plan:
        z = terrain_mod.ground_z(terrain, x, y) + lift_of(GRASS, scale)
        entries.append(doodad_xml(ident, GRASS, x, y, z, rot, scale, var))
        lines.append(f"grass {ident} {x:g} {y:g} {z:.4f} {scale:g} {name}")
        ident += 1
    objects = map_dir / "Objects"
    text = objects.read_text(encoding="utf-8")
    if "</PlacedObjects>" not in text:
        raise ValueError(f"{objects} has no </PlacedObjects>")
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
    problems = []
    objects = (map_dir / "Objects").read_text(encoding="utf-8")
    terrain = terrain_mod.load(map_dir)
    scene = scene_load(map_dir)
    lanes = find_lanes(terrain, scene)
    lane_pts = [pt for lane in lanes for pt in lane.points]
    for ident, x, y, z, scale in rows:
        if f'Id="{ident}"' not in objects:
            problems.append(f"grass {ident} at ({x:g},{y:g}) is not placed")
            continue
        if abs(z - terrain_mod.ground_z(terrain, x, y) - lift_of(GRASS, scale)) > 0.25:
            problems.append(f"grass {ident} at ({x:g},{y:g}) is off its ground lift")
        if any(math.hypot(x - lx, y - ly) <= flora_config.GRASS_LANE_CLEAR for lx, ly in lane_pts):
            problems.append(f"grass {ident} at ({x:g},{y:g}) is on a lane")
        if _path_dist(x, y) <= PATH_CLEAR:
            problems.append(f"grass {ident} at ({x:g},{y:g}) is on the S8 path")
        if not any(r.name in JUNGLES and math.hypot(x - r.x, y - r.y) <= r.radius for r in scene.regions.values()):
            problems.append(f"grass {ident} at ({x:g},{y:g}) is outside the jungles")
    want = grass_plan(map_dir)
    if len(want) != len(rows):
        problems.append(f"grass {len(rows)} placed, {len(want)} planned")
    for name, (own, other) in patch_counts(map_dir).items():
        if own + other > PATCH_MAX:
            problems.append(f"jungle patch {name} holds {own + other} tall grass ({own} of the set, {other} other), at most {PATCH_MAX}")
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