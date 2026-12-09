"""Walk pace checks of the crushtest foot group (REQ-UNIT-SCALE R-USC-44).

The engine paces a walk clip by the unit's speed and its scale
(mapgen/unitscale/pace.py). A walker is held to that by the time between
the landings of one foot, from the dust actors of gf_CtFoot. A landing is
a dust actor at a new place.

Not read: the walk clip's own clock. The engine's walk is no named
animation; AnimLengthQueryByProps on it gave an invalid handle for the time
left (crushtest/20261208-183111, a script error that failed the run).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path

import workpaths
from mapgen.unitscale import pace as pace_mod
from mapgen.unitscale.pace import Pace
from records import Frozen
from skillsheet.stack import load
from testkit.checks import Checks

Spot = tuple[float, float]

TICK_S = 0.125  # c_CT_FOOT_EVERY
PLACE_STEP = 0.05  # two dust places nearer than this are one landing
# The engine's rate against the law: 2 % seen (crushtest/20261208-174406);
# a wrong factor is 25 % off at least (the smallest unit factor is 1.25).
PACE_TOLERANCE = 0.12
LANDINGS_MIN = 2  # one interval at least
FIRST_TICK = 1  # gf_CtFoot samples from tick 1, after the lead walked unsampled
# The ticks a walker is sampled at most (lp_most of gf_CtFoot). A ground unit
# keeps its stock speed under unit scale (R-USC-43, 2026-12-08), so a large
# one steps slowly: by the law the Thor's foot lands every 6 s, as long as
# the 48 ticks sampled until then. Each walker is sampled for this many
# landings of its slowest foot: two make the one interval read, one to spare.
STRIDES_SAMPLED = 3.0
TICKS_LEAST = 48  # 6 s: every walker, and one without a pace
TICKS_MOST = 192  # 24 s


def paces(built: Path, actors: Sequence[str]) -> dict[str, Pace | None]:
    """The engine's pace inputs of each unit actor, from the stock data and the built map."""
    extract = workpaths.path("SC2RES") / "extract"
    actor_stack, model_stack = load(extract, built, "actor"), load(extract, built, "model")
    return {actor: pace_mod.read(actor_stack, model_stack, actor) for actor in actors}


def speeds(built: Path, units: Sequence[str]) -> dict[str, float]:
    """The data's ground speed of each unit type (0: none), from the stock data and the built map."""
    stack = load(workpaths.path("SC2RES") / "extract", built, "unit")
    return {unit: float(stack.first(unit, "Speed") or 0.0) for unit in units}


def ticks_wanted(pace: Pace | None, clip_s: float, contacts: Sequence[int], speed: float) -> int:
    """The most ticks to sample a walker: STRIDES_SAMPLED landings of its slowest foot at its data speed.

    TICKS_LEAST at least and when there is nothing to work it out from; TICKS_MOST at most.
    """
    if pace is None or clip_s <= 0 or not contacts or min(contacts) < 1 or speed <= 0:
        return TICKS_LEAST
    longest = clip_s / (min(contacts) * pace.rate(speed))
    return max(TICKS_LEAST, min(TICKS_MOST, math.ceil(STRIDES_SAMPLED * longest / TICK_S)))


def landing_ticks(seen: Sequence[tuple[int, Spot]], first: int = FIRST_TICK) -> list[int]:
    """The ticks at which a foot landed: its dust shows at a new place.

    `seen`: (tick, place of the foot's dust actor) of every tick that showed one.
    A dust that shows at the `first` sampled tick landed before it, at a time
    not sampled: it is no landing (counted, it made the first interval too short).
    """
    out: list[int] = []
    last: tuple[int, Spot] | None = None
    for tick, place in seen:
        moved = last is None or max(abs(place[0] - last[1][0]), abs(place[1] - last[1][1])) > PLACE_STEP
        landed = moved or (last is not None and tick != last[0] + 1)
        if landed and tick > first:
            out.append(tick)
        last = (tick, place)
    return out


class Interval(Frozen):
    """The mean time between the landings of one foot."""

    seconds: float
    ticks: int  # first landing to last: the reading is good to one tick of it


def interval(ticks: Sequence[int]) -> Interval | None:
    """None: fewer than two landings."""
    if len(ticks) < LANDINGS_MIN:
        return None
    span = ticks[-1] - ticks[0]
    return Interval(seconds=span * TICK_S / (len(ticks) - 1), ticks=span)


def within(got: float, want: float, slack: float) -> bool:
    return want > 0 and abs(got - want) <= slack * want


def step_ok(got: Interval, want: float) -> bool:
    """The interval is the wanted one, to the pace tolerance and one tick of its span."""
    return within(got.seconds, want, PACE_TOLERANCE + 1.0 / max(got.ticks, 1))


class Steps(Frozen):
    """The steps of one walker: what the build measured and what the game showed."""

    clip_s: float  # length of its walk clip, seconds (the build's report)
    contacts: tuple[int, ...]  # landings per walk clip of each foot (the build's report)
    landings: tuple[tuple[int, ...], ...]  # the landing ticks of each foot (landing_ticks)


def check_steps(checks: Checks, section: str, pace: Pace | None, steps: Steps) -> None:
    """Every foot lands at the engine's pace for the walker's speed and scale."""
    name = "feet land at the engine's walk pace"
    speed = checks.num(section, "", "speed")
    clip_s = steps.clip_s
    if pace is None or clip_s <= 0 or not speed:
        checks.report(section, name, False, f"pace={pace} clip={clip_s} speed={speed}: nothing to hold it to")
        return
    rate = pace.rate(speed)
    print(f"{section} raw pace: {pace.model_dump()} speed={speed} clip={clip_s}s rate={rate:.3f} clip s per game s")
    print(f"{section} raw landing ticks: {[list(t) for t in steps.landings]}")
    got = [interval(ticks) for ticks in steps.landings]
    want = [clip_s / (n * rate) for n in steps.contacts]
    shown = [None if g is None else round(g.seconds, 3) for g in got]
    detail = f"between landings got={shown} want={[round(w, 3) for w in want]} s"
    read = [(g, w) for g, w in zip(got, want, strict=True) if g is not None]
    ok = len(read) == len(want) and all(step_ok(g, w) for g, w in read)
    checks.report(section, name, ok, f"{detail} (+-{PACE_TOLERANCE:.0%} and one tick)")
