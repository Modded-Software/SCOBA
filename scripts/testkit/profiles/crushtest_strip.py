"""The walk strip of the crushtest foot group: candidates by the terrain, the pick by the engine.

Every footfall walker walks the same strip of dry open ground, one after
another. The host names candidate strips from the built map's terrain
flags; the probe asks the engine about each (gf_CtStripTry) and uses the
dry one with the fewest cells that are not passable.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from flora import scene as scene_mod
from flora import terrain as terrain_mod
from flora.build import built_inputs
from mapbuild.terrain import built_ground_offset
from testkit.checks import Checks

from .crushtest_pace import Spot

EDGE = 16  # keep clear of the unplayable border


class NoStrip(ValueError):
    def __init__(self) -> None:
        super().__init__("crush test: no dry open strip for the footfall walkers")


# Run crushtest/20261208-160153: the Queen covered 29.9 in the 6.5 s (0.5 s
# lead, 6 s sampled), reached the old walk end at 30 and left the old strip
# (24 long, 2 rows each side) by up to 3.5 rows.
# Run crushtest/20261208-170653: unit scale makes the Thor and the Ultralisk
# six times as wide and as fast (radius 6, speed 11.25 and 17.7). They did
# not fit a strip 36 long with 4 rows each side: the Thor spawned beside it
# and stood, the Ultralisk ran 70 rows off. So the strip is as wide as the
# widest walker with room to spare, and each walker is sampled only while
# its own speed keeps it short of the walk's end (gf_CtFootTicks).
# Run crushtest/20261208-171616: the Ultralisk's speed in the game was 23.03
# (17.72 times 1.3). At that speed a walk of 52 gives 12 ticks: 2 s walked
# with the lead, two of its walk cycles (1 s at the scaled pace, less when faster).
FOOT_WALK = 52.0  # the move order ends this far east: no walker arrives while sampled
FOOT_STRIP = 54  # cells east of the spawn kept dry and open: longer than the walk
FOOT_HALF = 8  # rows each side of the walk line: room for the widest walker (radius 6)
FOOT_BACK = FOOT_HALF  # cells west of the spawn kept dry and open: the walker stands where it is made


def open_boxes(cells: np.ndarray, width: int, height: int) -> np.ndarray:
    """[y, x] true where the `width` by `height` box with its low corner there is all true in `cells`."""
    total = np.zeros((cells.shape[0] + 1, cells.shape[1] + 1), dtype=np.int64)
    total[1:, 1:] = cells.astype(np.int64).cumsum(axis=0).cumsum(axis=1)
    inside = total[height:, width:] - total[:-height, width:] - total[height:, :-width] + total[:-height, :-width]
    found: np.ndarray = inside == width * height
    return found


# Run crushtest/20261208-171616: the first strip by the terrain flags began
# at 24.5 24.5, beside rim rocks. Their footprints block the game's pathing
# and are not in the flags: every walker was made about 20 away. So several
# strips are named, spread over the map, and the probe uses the first one the
# engine calls passable and dry (gf_CtStripTry).
# Runs crushtest/20261208-172633 and 20261208-173025: the engine called all
# 24 candidates closed. None was wet. Each had cells that are not passable,
# from 2 to 672, the first ones at the border of what the flags call open
# (84.5 212.5: 2 cells, at the strip's corner 76.5 205.5). The flags are a
# few cells too wide at their borders. So candidates with open cells around
# the strip too are named first (FOOT_MARGINS).
#
# Run crushtest/20261208-173435: with 3 open cells around each, all 40 were
# still closed (5 to 523 cells). Small walkers had walked such ground in a
# straight line (run 20261208-162938). The map is strewn with small
# blockers: no strip has every cell passable. So the probe uses the dry
# candidate with the fewest cells that are not passable, FOOT_BLOCKED_MAX at
# most, and the checks hold the walker to the strip's bounds instead.
FOOT_CANDIDATES = 120  # strips named to the probe at most
FOOT_CANDIDATE_GAP = 10.0  # between the spawn points of two candidates
FOOT_MARGINS = (3, 2, 1, 0)  # cells open by the flags around a strip: the widest margin is named first
FOOT_BLOCKED_MAX = 12  # cells of the strip used that the engine may call not passable (of 1071)
FOOT_SPAWN_OFF = 4.0  # a walker is made this near the strip's spawn point: half the strip's half width


def strip_spawns(
    cells: np.ndarray, count: int = FOOT_CANDIDATES, taken: Sequence[Spot] = (), margin: int = 0
) -> list[Spot]:
    """Spawn points of strips that are all true in `cells`: lowest row first, `count` at most.

    Each is FOOT_CANDIDATE_GAP from the others and from the `taken` ones.
    `margin`: cells around the strip that are true too.
    """
    out: list[Spot] = []
    if count <= 0:
        return out
    width, height = FOOT_BACK + FOOT_STRIP + 1 + 2 * margin, 2 * FOOT_HALF + 1 + 2 * margin
    for by, bx in np.argwhere(open_boxes(cells, width, height)):
        spot = (int(bx) + margin + FOOT_BACK + 0.5, int(by) + margin + FOOT_HALF + 0.5)
        if all(math.hypot(spot[0] - x, spot[1] - y) >= FOOT_CANDIDATE_GAP for x, y in (*taken, *out)):
            out.append(spot)
        if len(out) == count:
            break
    return out


def candidates(
    tiers: Sequence[np.ndarray], count: int = FOOT_CANDIDATES, margins: Sequence[int] = FOOT_MARGINS
) -> list[Spot]:
    """Candidate spawn points: the strictest tier of open cells first, and in it the widest margin first.

    Run crushtest/20261208-173025: the strictest tier named the two best strips (2 and 4 cells not passable).
    """
    out: list[Spot] = []
    for tier, cells in enumerate(tiers):
        for margin in margins:
            found = strip_spawns(cells, count - len(out), out, margin)
            print(f"foot strip candidates, tier {tier} margin {margin}: {found}")
            out += found
    if not out:
        raise NoStrip
    return out


def open_tiers(built: Path) -> list[np.ndarray]:
    """Open cells of the built map `built`, the strictest reading first.

    Pathable, dry and off the border in all three; then off placed units and
    trees, off trees alone, and by the terrain alone. No tier knows every
    footprint: the engine has the last word (gf_CtStripTry).
    """
    t = terrain_mod.load(built, built_ground_offset())
    scene = scene_mod.load(built, built_inputs(built).halls)
    n = t.pathable.shape[0]
    trees = scene.tree_block.reshape(n, scene_mod.FINE, n, scene_mod.FINE).any(axis=(1, 3))
    land = np.zeros((n, n), dtype=bool)
    inner = slice(EDGE, n - EDGE)
    land[inner, inner] = (t.pathable & ~t.wet)[inner, inner]
    return [land & ~scene.keepout & ~trees, land & ~trees, land]


def foot_strips(built: Path) -> list[Spot]:
    """Candidate spawn points: open ground around each and on a strip east of it."""
    return candidates(open_tiers(built))


STRIP = "footStrip"  # the bank section of gf_CtStripTry and gf_CtStripDone


def check_strip(checks: Checks) -> Spot | None:
    """The engine found a dry strip with few cells that are not passable. Returns its spawn point."""
    named, used = checks.whole(STRIP, "", "named"), checks.whole(STRIP, "", "used")
    for i in range(named or 0):
        where = (f"blocked{i}", f"blockedX{i}", f"blockedY{i}", f"wet{i}", f"wetX{i}", f"wetY{i}")
        checks.raw(STRIP, "", (f"x{i}", f"y{i}", f"cut{i}", *where))
    cells = checks.whole(STRIP, "", "cells") or 0
    closed = [(checks.num(STRIP, "", f"cellX{k}"), checks.num(STRIP, "", f"cellY{k}")) for k in range(cells)]
    print(f"{STRIP} raw cells not passable in the strip used: {closed}")
    spot = None
    if used is not None and used >= 0:
        x, y = checks.num(STRIP, "", f"x{used}"), checks.num(STRIP, "", f"y{used}")
        spot = None if x is None or y is None else (x, y)
    blocked = checks.whole(STRIP, "", "usedBlocked")
    ok = spot is not None and blocked is not None and 0 <= blocked <= FOOT_BLOCKED_MAX
    detail = f"named={named} used={used} at={spot} blocked={blocked} want<={FOOT_BLOCKED_MAX}"
    checks.report(STRIP, "the engine found an open dry strip", ok, detail)
    return spot if ok else None


def inside_strip(path: list[Spot], spawn: Spot) -> bool:
    """Every place of the path is in the strip of `spawn`: its length east, FOOT_BACK west, FOOT_HALF each side."""
    return all(spawn[0] - FOOT_BACK <= x <= spawn[0] + FOOT_STRIP and abs(y - spawn[1]) <= FOOT_HALF for x, y in path)
