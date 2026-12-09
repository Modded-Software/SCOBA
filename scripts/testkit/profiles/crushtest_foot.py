"""The foot group of the crushtest profile: its walkers and their checks (scripts/footfall/fx.py).

Every unit type of every footfall row walks the strip (crushtest_strip.py),
then the units that must show nothing. Each walker is held to: the dust
actor of its size at every foot, beside the walked path and on its side of
the model; foot 1's sound; no splash on dry ground; nothing of another
size; the engine's walk pace (crushtest_pace.py); and the footfall clock
(crushtest_footstep.py).
"""

from __future__ import annotations

import itertools
import math
import re
import statistics
from collections.abc import Mapping
from pathlib import Path

import workpaths
from footfall.fx import (
    ACTOR_PREFIX,
    FOOTFALL_UNITS,
    MEDIUM,
    SIZES,
    SMALL,
    FootSize,
    FootStep,
    read_clips,
    read_report,
)
from mapgen.unitscale.pace import Pace
from records import Frozen
from testkit.checks import Checks

from .crushtest_footstep import Stepper, check_footstep, check_prints
from .crushtest_pace import TICKS_LEAST, Spot, Steps, check_steps, landing_ticks, paces, speeds, ticks_wanted
from .crushtest_strip import FOOT_HALF, FOOT_SPAWN_OFF, FOOT_WALK, inside_strip

# The place in an actor's text (ActorGetText): x y z, then its facing when the text has one.
POSE_RE = re.compile(r"B\[P\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)(?:\s+R\.F\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+))?")


def built_path() -> Path:
    return workpaths.path("SC2_BUILT_MAP")


class FootWalker(Frozen):
    """One walker of the foot group (gf_CtFoot in crushtest.galaxy)."""

    section: str
    kind: str  # unit type
    own: str  # actor prefix of its footfall size
    other: str  # actor prefix of another size: none of it may show
    feet: int
    plays: bool  # False: a unit without a footfall row; no foot actor may show
    layers: int = 1  # footstep sounds per step of its size (large: 2)
    # Per foot where it lands across the model, left positive (the build's
    # footfall report). One per foot of a walker that plays.
    sides: tuple[float, ...] = ()
    # Walk pace (R-USC-44) of a walker that plays: its unit actor, the length
    # of its walk clip in seconds and the landings per clip of each foot.
    actor: str = ""
    clip_s: float = 0.0
    contacts: tuple[int, ...] = ()
    # The most ticks it is sampled (lp_most of gf_CtFoot): more for a walker
    # that steps slowly (crushtest_pace.ticks_wanted).
    ticks: int = TICKS_LEAST


def size_prefix(size: FootSize) -> str:
    return f"{ACTOR_PREFIX}{size.name}"


def idle_walker(kind: str) -> FootWalker:
    """A unit without a footfall row (negative): no foot actor of any size may show."""
    return FootWalker(
        section=f"foot{kind}", kind=kind, own=size_prefix(SMALL), other=size_prefix(MEDIUM), feet=2, plays=False
    )


# Negative cases: below the rule (Marine), at its edge (the Roach: 2 supply,
# scale x2, neither above 2), and above it but excluded (the Siege Tank has no
# feet; the Predator, 3 supply but drawn 0.8: operator 2026-12-09, no stomp).
IDLE_WALKERS = ("Marine", "Roach", "SiegeTank", "Predator")


def foot_walkers(
    steps: Mapping[str, list[FootStep]] | None = None, clips: Mapping[str, float] | None = None
) -> list[FootWalker]:
    """Every unit type of every footfall row, then the units that must show nothing.

    `steps`: the measured feet per row; None: the built map's footfall report.
    `clips`: the walk clip length per row, seconds; read from the report with the steps.
    A row the report does not have is an error (KeyError), never a skipped check.
    """
    found = read_report(built_path()) if steps is None else steps
    lengths = read_clips(built_path()) if steps is None else (clips or {})
    out: list[FootWalker] = []
    for spec in FOOTFALL_UNITS:
        other = next(size for size in SIZES if size is not spec.size)
        sides = tuple(step.side for step in found[spec.unit])
        out.extend(
            FootWalker(
                section=f"foot{kind}",
                kind=kind,
                own=size_prefix(spec.size),
                other=size_prefix(other),
                feet=len(spec.feet),
                plays=True,
                layers=len(spec.size.sounds),
                sides=sides,
                actor=spec.actor_ids[0],
                clip_s=lengths[spec.unit] if steps is None else lengths.get(spec.unit, 0.0),
                contacts=tuple(len(step.times) for step in found[spec.unit]),
            )
            for kind in spec.unit_types
        )
    return out + [idle_walker(kind) for kind in IDLE_WALKERS]


def timed(walkers: list[FootWalker], found: Mapping[str, Pace | None], speed: Mapping[str, float]) -> list[FootWalker]:
    """Each walker that plays with the ticks its pace needs (ticks_wanted); the others as they are."""
    out: list[FootWalker] = []
    for w in walkers:
        ticks = ticks_wanted(found.get(w.actor), w.clip_s, w.contacts, speed.get(w.kind, 0.0)) if w.plays else w.ticks
        out.append(w.model_copy(update={"ticks": ticks}))
    return out


def built_walkers() -> tuple[list[FootWalker], dict[str, Pace | None]]:
    """The walkers of the built map, timed, and the pace inputs of those that play."""
    walkers = foot_walkers()
    found = paces(built_path(), [w.actor for w in walkers if w.plays])
    speed = speeds(built_path(), [w.kind for w in walkers])
    print(f"foot data speeds: {speed}")
    return timed(walkers, found, speed), found


FOOT_TICKS = TICKS_LEAST  # the most ticks sampled of a walker without a slower pace
FOOT_TICKS_MIN = 12  # 1.5 s sampled at least, 2 s walked: more than one walk cycle of every walker
FOOT_WALKED_MIN = 2.0  # the walker moved east at least this far while sampled
FOOT_SIDE_MIN = 0.1  # every foot's dust is at least this far beside the walked path
FOOT_REACH_MAX = 6.0  # no foot effect further from the walked path (a 2.5x Queen spans about 5)
# A scaled walker's feet stand further out: this many of its radii at most.
# Run crushtest/20261208-170653: the Ultralisk (radius 6) had its feet 4.1 to 4.9 beside the path.
FOOT_REACH_RADII = 1.5
FOOT_TEXT_SHOWN = 200


def reach_limit(radius: float) -> float:
    """How far from the walked path a foot effect of a walker of `radius` may be."""
    return max(FOOT_REACH_MAX, FOOT_REACH_RADII * radius)


def side_of_path(path: list[Spot], spot: Spot) -> float:
    """Signed distance of `spot` from the walked path (left of the walk: positive).

    A dust actor stays where its foot came down while the walker moves on, so
    it is measured against the whole path, not the walker's place at the tick.
    """
    best, signed = math.inf, 0.0
    for (ax, ay), (bx, by) in itertools.pairwise(path):
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        if length == 0.0:
            continue
        along = max(0.0, min(1.0, ((spot[0] - ax) * dx + (spot[1] - ay) * dy) / (length * length)))
        dist = math.hypot(spot[0] - (ax + along * dx), spot[1] - (ay + along * dy))
        if dist < best:
            cross = dx * (spot[1] - ay) - dy * (spot[0] - ax)
            best, signed = dist, math.copysign(dist, cross)
    return signed


MODEL_SIDE_MIN = 0.1  # a foot nearer the model's middle line has no side to compare


def feet_on_model_sides(mids: list[float], sides: tuple[float, ...]) -> bool:
    """Every foot lands in the game on the side its bone lands in the model.

    Left is positive in both (runs crushtest/20261208-162938: the Goliath's
    left foot +0.86, the Queen's six feet in the model's pattern). Negative:
    two attach points swapped, or all feet on one bone.
    """
    if len(mids) != len(sides):
        return False
    return all(mid * side > 0.0 for mid, side in zip(mids, sides, strict=True) if abs(side) >= MODEL_SIDE_MIN)


def side_floors(model: tuple[float, ...], feet: int) -> list[float]:
    """Per foot, how far beside the path its dust must be: FOOT_SIDE_MIN, or half
    the model's own side for a foot nearer the middle (crushtest/20261209-162210:
    the Predator drawn 0.8, hind foot 0.06 beside its middle in the model and in the game)."""
    if len(model) != feet:
        return [FOOT_SIDE_MIN] * feet
    return [min(FOOT_SIDE_MIN, abs(side) / 2) for side in model]


def feet_at_own_places(
    mids: list[float], reach: float, limit: float = FOOT_REACH_MAX, floors: list[float] | None = None
) -> bool:
    """Every foot beside the path, feet on both sides of it, none further off than `limit`.

    Negative: an effect that misses its attach point plays at the unit origin,
    on the path (side 0). `floors`: per foot (side_floors); FOOT_SIDE_MIN each without.
    """
    need = floors if floors is not None and len(floors) == len(mids) else [FOOT_SIDE_MIN] * len(mids)
    off_path = all(abs(mid) >= floor and abs(mid) > 0.0 for mid, floor in zip(mids, need, strict=True))
    both_sides = bool(mids) and min(mids) < 0.0 < max(mids)
    return off_path and both_sides and reach <= limit


class Walk(Frozen):
    """What the probe banked of one walker's walk."""

    section: str
    ticks: int  # ticks sampled (gf_CtFootTicks); 0: none banked
    radius: float  # the walker's radius in the game; 0: none banked
    path: list[Spot]  # where it stood: at the order, then at every tick that banked both coordinates


def _walk(checks: Checks, section: str, most: int) -> Walk:
    """`most`: the most ticks the walker is sampled (FootWalker.ticks)."""
    banked = checks.num(section, "", "ticks")
    ticks = 0 if banked is None else max(0, min(int(banked), most))
    path = []
    for t in range(ticks + 1):
        x, y = checks.num(section, "", f"x{t}"), checks.num(section, "", f"y{t}")
        if x is not None and y is not None:
            path.append((x, y))
    return Walk(section=section, ticks=ticks, radius=checks.num(section, "", "radius") or 0.0, path=path)


def _shown(checks: Checks, walk: Walk, key: str) -> list[tuple[int, str]]:
    """(tick, actor text) of every tick that showed the actor (a missing or empty text: not shown)."""
    found = ((t, checks.text(walk.section, "", f"{key}{t}")) for t in range(1, walk.ticks + 1))
    return [(t, text) for t, text in found if text]


def _count(checks: Checks, walk: Walk, name: str, key: str, shows: bool) -> None:
    """The actor showed in at least one tick (`shows`), or in none."""
    n = len(_shown(checks, walk, key))
    checks.report(walk.section, name, n > 0 if shows else n == 0, f"ticks={n} want={'>0' if shows else '0'}")


def _sides(checks: Checks, walk: Walk, foot: int) -> list[float]:
    """Signed distance from the walked path of each dust actor of the foot (one per place)."""
    places = set()
    for _t, text in _shown(checks, walk, f"d{foot}_"):
        pose = POSE_RE.search(text)
        if pose:
            places.add((float(pose.group(1)), float(pose.group(2))))
    return [side_of_path(walk.path, place) for place in sorted(places)]


def _check_feet_apart(checks: Checks, w: FootWalker, walk: Walk) -> None:
    """REQ-FLORA-CRUSH 15: the dust of each foot stands at its foot, beside the walked path."""
    s = w.section
    sides = [_sides(checks, walk, foot) for foot in range(1, w.feet + 1)]
    name = "feet stand beside the walked path, on both sides"
    print(f"{s} raw sides: {[[round(v, 2) for v in got] for got in sides]}")
    if not all(sides):
        missing = [foot + 1 for foot, got in enumerate(sides) if not got]
        checks.report(s, name, False, f"no position in the dust actor text of feet {missing}")
        return
    mids = [statistics.median(got) for got in sides]
    reach, limit = max(abs(v) for got in sides for v in got), reach_limit(walk.radius)
    floors = side_floors(w.sides, len(mids))
    detail = f"side={[round(v, 2) for v in mids]} want each |side|>={[round(f, 2) for f in floors]}, both signs"
    ok = feet_at_own_places(mids, reach, limit, floors)
    checks.report(s, name, ok, f"{detail}; reach={reach:.2f} want<={limit:.2f}")
    detail = f"side={[round(v, 2) for v in mids]} model={[round(v, 2) for v in w.sides]}"
    checks.report(s, "every foot lands on its side of the model", feet_on_model_sides(mids, w.sides), detail)


def path_length(path: list[Spot]) -> float:
    return sum(math.hypot(bx - ax, by - ay) for (ax, ay), (bx, by) in itertools.pairwise(path))


def _check_walk(checks: Checks, walk: Walk, spawn: Spot | None, most: int) -> None:
    """Arranged: the walker was made on the strip, sampled long enough, walked on and stayed in the strip.

    The strip has a few cells that are not passable: a walker goes round
    them. So it is held to the strip's bounds, not to a straight line.
    """
    s, path = walk.section, walk.path
    name = "walked on inside the strip"
    sampled = FOOT_TICKS_MIN <= walk.ticks <= most
    detail = f"ticks={walk.ticks} want>={FOOT_TICKS_MIN} most={most}"
    checks.report(s, "sampled for more than one walk cycle", sampled, detail)
    made = path[0] if path else None
    off = math.inf if made is None or spawn is None else math.hypot(made[0] - spawn[0], made[1] - spawn[1])
    detail = f"made={made} strip={spawn} off={off:.2f} want<={FOOT_SPAWN_OFF}"
    checks.report(s, "made near the strip's spawn point", off <= FOOT_SPAWN_OFF, detail)
    if not walk.ticks or len(path) != walk.ticks + 1 or spawn is None:
        checks.report(s, name, False, f"positions={len(path)} want={walk.ticks + 1} strip={spawn}")
        return
    ways = [round(path_length([a, b]), 2) for a, b in itertools.pairwise(path)]
    print(f"{s} raw way per tick: {ways}")
    walked = path_length(path[1:])
    east = max(x - path[0][0] for x, _y in path)
    north = max(abs(y - spawn[1]) for _x, y in path)
    ok = walked >= FOOT_WALKED_MIN and east < FOOT_WALK and inside_strip(path, spawn)
    detail = f"walked={walked:.2f} want>={FOOT_WALKED_MIN} east={east:.2f} want<{FOOT_WALK}"
    checks.report(s, name, ok, f"{detail} off the strip's line={north:.2f} want<={FOOT_HALF}")


def _timeline(checks: Checks, walk: Walk, key: str) -> str:
    """The ticks sampled, one mark each: # the actor showed, . it did not."""
    shown = {t for t, _text in _shown(checks, walk, key)}
    return "".join("#" if t in shown else "." for t in range(1, walk.ticks + 1))


def check_foot(checks: Checks, w: FootWalker, spawn: Spot | None) -> None:
    """One walker of the foot group: the foot actors of its size, at its feet, and no others.

    `spawn`: the strip's spawn point (check_strip); None: the engine found no strip.
    """
    s = w.section
    walk = _walk(checks, s, w.ticks)
    last = walk.ticks
    checks.raw(s, "", ("feet", "ticks", "speed", "radius", "x0", "y0", "facing", "slot", "groundLast", "mainText"))
    checks.raw(s, "", (f"x{last}", f"y{last}"))
    for foot in range(1, w.feet + 1):
        first = _shown(checks, walk, f"d{foot}_")[:1]
        print(f"{s} raw dust{foot}: {[(t, text[:FOOT_TEXT_SHOWN]) for t, text in first]}")
    print(f"{s} raw sound1: {[(t, text[:FOOT_TEXT_SHOWN]) for t, text in _shown(checks, walk, 's')[:1]]}")
    # Which ticks showed what: a foot that steps shows again and again.
    for foot in range(1, w.feet + 1):
        print(f"{s} raw ticks dust{foot}:  {_timeline(checks, walk, f'd{foot}_')}")
    print(f"{s} raw ticks sound1: {_timeline(checks, walk, 's')}")
    print(f"{s} raw ticks layer2: {_timeline(checks, walk, 'l')}")
    # Other units near the walker (gf_CtNear): what a swerve walked round.
    print(f"{s} raw units near: {_shown(checks, walk, 'near')}")
    checks.eq(s, "", "feet", w.feet)
    checks.false(s, "", "inWater")  # arranged: dry ground
    _check_walk(checks, walk, spawn, w.ticks)
    for foot in range(1, w.feet + 1):
        _count(checks, walk, f"foot {foot} dust actor {w.own}Dust{foot}", f"d{foot}_", w.plays)
    _count(checks, walk, f"foot 1 sound actor {w.own}Sound1", "s", w.plays)
    # The second sound layer: the large size only (negative: no other size has one).
    layered = w.plays and w.layers > 1
    _count(checks, walk, f"foot 1 second sound layer {w.own}Sound1Layer2", "l", layered)
    _count(checks, walk, "no splash on dry ground", "w", False)  # negative
    _count(checks, walk, f"no actor of another size {w.other}Dust1", "o", False)  # negative
    if w.plays:
        _check_feet_apart(checks, w, walk)
    dust = [_places(checks, walk, foot) for foot in range(1, w.feet + 1)]
    printed = w.plays and w.own != size_prefix(SMALL)
    stepper = Stepper(section=s, plays=w.plays, feet=w.feet, ticks=walk.ticks, radius=walk.radius, printed=printed)
    check_footstep(checks, stepper, dust)
    check_prints(checks, stepper)


def _places(checks: Checks, walk: Walk, foot: int) -> list[tuple[int, Spot]]:
    """(tick, place) of the foot's dust actor, at every tick that showed one with a place."""
    found = ((t, POSE_RE.search(text)) for t, text in _shown(checks, walk, f"d{foot}_"))
    return [(t, (float(pose.group(1)), float(pose.group(2)))) for t, pose in found if pose]


def check_pace(checks: Checks, w: FootWalker, pace: Pace | None) -> None:
    """R-USC-44: a walker that plays steps at the engine's pace for its speed and scale."""
    walk = _walk(checks, w.section, w.ticks)
    landings = tuple(tuple(landing_ticks(_places(checks, walk, foot))) for foot in range(1, w.feet + 1))
    check_steps(checks, w.section, pace, Steps(clip_s=w.clip_s, contacts=w.contacts, landings=landings))
