"""The footfall clock checks of the crushtest foot group (systems/footfall/footstep.galaxy).

Operator 2026-12-08: shake, crush and doodad shake fire on the real
footfall. The script's walk clock (unit speed / the engine's pace divisor)
fires each foot's landings. Each walker of the foot group banks, from
gf_CtFoot: fallsStill and falls0 (standing, before and after c_CT_STILL),
then per tick f<t> (footfalls of its slot), per foot cf<f>_<t> (that
foot's footfalls) and cx/cy<f>_<t> (its last place), ph<t> (clock phase),
v<t> (speed). Each dust landing the engine shows must have the clock's
footfall of that foot within one tick, at that dust.
A unit without a footfall row has no slot: every count is -1.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from records import Frozen
from testkit.checks import Checks

from .crushtest_pace import Spot

NO_SLOT = -1
# The predicted place is the foot's mean landing place; the dust stands
# where this landing put it. Allowed gap: this, or this share of the radius.
PLACE_GAP = 1.5
PLACE_GAP_RADII = 0.5
EXTRA_FALLS = 2  # clock footfalls per probe-seen landing at most (handle flicker shows as more)


def place_gap(radius: float) -> float:
    return max(PLACE_GAP, PLACE_GAP_RADII * radius)


def _int(value: float | None) -> int | None:
    return None if value is None else int(value)


def falls_fit(falls: int, seen: int, feet: int) -> bool:
    """The clock saw every landing the probe saw, and not many more."""
    return falls >= max(1, seen) and falls <= EXTRA_FALLS * seen + feet


class Stepper(Frozen):
    """One walker of the foot group, as the clock checks need it."""

    section: str
    plays: bool  # it has a footfall row
    feet: int
    ticks: int  # ticks sampled
    radius: float  # its radius in the game
    printed: bool = False  # its footfalls leave footprints (medium and large sizes)


def check_footstep(checks: Checks, w: Stepper, dust: Sequence[Sequence[tuple[int, Spot]]]) -> None:
    """`dust`: per foot, (tick, place) of each dust actor the probe saw (crushtest_foot._places)."""
    section, plays, feet, ticks = w.section, w.plays, w.feet, w.ticks
    still = _int(checks.num(section, "", "fallsStill"))
    banked = [_int(checks.num(section, "", "falls0"))]
    banked += [_int(checks.num(section, "", f"f{t}")) for t in range(1, ticks + 1)]
    checks.raw(section, "", ("fallsStill", "falls0", f"f{ticks}", f"px{ticks}", f"py{ticks}"))
    print(f"{section} raw falls per tick: {banked}")
    if not plays:
        ok = still == NO_SLOT and all(c == NO_SLOT for c in banked)
        checks.report(section, "no footfall clock for a unit without a row", ok, f"still={still} counts={set(banked)}")
        return
    counts = [c for c in banked if c is not None]
    if still is None or still == NO_SLOT or len(counts) != len(banked):
        checks.report(section, "footfall clock banked", False, f"still={still} counts={banked}")
        return
    detail = f"falls0={counts[0]} fallsStill={still} want equal"
    checks.report(section, "standing still: no footfall", counts[0] == still, detail)
    # Each foot's own landings after the first tick (one shown then may have landed before the walk).
    seen = sum(len([t for t, _p in appearances(foot) if t > 1]) for foot in dust)
    falls = counts[-1] - counts[0]
    detail = f"clock={falls} probe-seen landings={seen} want>={max(1, seen)} and <={EXTRA_FALLS}x+{feet}"
    checks.report(section, "footfall clock sees the landings", falls_fit(falls, seen, feet), detail)
    phases = [checks.num(section, "", f"ph{t}") for t in range(ticks + 1)]
    pairs: list[Pair] = []
    for f in range(1, feet + 1):
        clock = _foot_clock(checks, section, f, ticks)
        landed = appearances(dust[f - 1])
        print(f"{section} raw foot {f}: clock ticks {clock.ticks} dust ticks {[t for t, _p in landed]}")
        print(f"{section} raw foot {f}: clock phase at the dust {[phases[t] for t, _p in landed if t <= ticks]}")
        pairs.extend(match(f, clock, landed, ticks))
    check_pairs(checks, section, pairs, place_gap(w.radius))


def _rise(checks: Checks, section: str, key: str, start: str = "0", end: str = "1") -> int | None:
    """How much counter `key` rose from bank suffix `start` to `end`."""
    a, b = _int(checks.num(section, "", key + start)), _int(checks.num(section, "", key + end))
    return None if a is None or b is None else b - a


def check_prints(checks: Checks, w: Stepper) -> None:
    """Footprints (systems/footfall/footprint) and the walk clip the clock drives (systems/footfall/footstep).

    Banked by gf_CtPrints: suffix 0 before the walk, 1 after it, 2 after a stop.
    """
    s = w.section
    keys = ("prints", "printsWet", "printsSmall", "clipStarts", "clipStops")
    checks.raw(s, "", tuple(k + n for k in keys for n in "012"))
    falls = _rise(checks, s, "falls", "0", "Walk")
    prints, wet, small = (_rise(checks, s, k) for k in keys[:3])
    starts, stops = _rise(checks, s, "clipStarts", "0", "2"), _rise(checks, s, "clipStops", "0", "2")
    if not w.plays:
        ok = prints == 0 and starts == 0
        checks.report(s, "no footprint and no driven clip without a row", ok, f"prints={prints} clipStarts={starts}")
        return
    detail = f"prints={prints} footfalls={falls} wet={wet} small={small}"
    if w.printed:
        ok = falls is not None and falls > 0 and prints == falls and wet == 0
        checks.report(s, "a footprint at every footfall on dry ground", ok, detail + " want prints=footfalls>0, wet=0")
    else:
        ok = prints == 0 and small == falls
        checks.report(s, "no footprint for a small walker", ok, detail + " want prints=0, small=footfalls")
    ok = starts is not None and starts >= 1 and stops == starts
    detail = f"started={starts} cleared={stops} want>=1 and equal (walk, then stop)"
    checks.report(s, "the clock drives the walk clip and clears it at the stop", ok, detail)


class FootClock(Frozen):
    """One foot's clock in the bank: footfall ticks and the place at each."""

    ticks: list[int]
    places: dict[int, Spot]


class Pair(Frozen):
    """A dust landing of one foot and the clock's footfall of that foot nearest it."""

    foot: int
    dust_tick: int
    clock_tick: int | None  # None: the clock has none near it
    gap: float  # place to the dust; inf without a clock footfall


def _foot_clock(checks: Checks, section: str, foot: int, ticks: int) -> FootClock:
    counts = [_int(checks.num(section, "", f"cf{foot}_{t}")) for t in range(1, ticks + 1)]
    fired, places = [], {}
    for t in range(2, ticks + 1):
        now, before = counts[t - 1], counts[t - 2]
        if now is not None and before is not None and now > before:
            fired.append(t)
            x, y = checks.num(section, "", f"cx{foot}_{t}"), checks.num(section, "", f"cy{foot}_{t}")
            if x is not None and y is not None:
                places[t] = (x, y)
    return FootClock(ticks=fired, places=places)


def appearances(seen: Sequence[tuple[int, Spot]]) -> list[tuple[int, Spot]]:
    """(tick, place) where the foot's dust is new: shown first, or at a new place."""
    out: list[tuple[int, Spot]] = []
    last: Spot | None = None
    for t, place in seen:
        if place != last:
            out.append((t, place))
        last = place
    return out


STEP_TICKS = 1  # the dust is sampled at the next tick at the latest: within one tick either way


def match(foot: int, clock: FootClock, landed: Sequence[tuple[int, Spot]], ticks: int) -> list[Pair]:
    """Every dust landing inside the sampled walk paired with the clock's nearest footfall.

    Landings at the first tick or within one tick of the end are left out:
    their footfall may lie outside the ticks banked.
    """
    out = []
    for t, place in landed:
        if t <= 1 or t >= ticks:
            continue
        near = [c for c in clock.ticks if abs(c - t) <= STEP_TICKS]
        if not near:
            out.append(Pair(foot=foot, dust_tick=t, clock_tick=None, gap=math.inf))
            continue
        c = min(near, key=lambda c: abs(c - t))
        at = clock.places.get(c)
        gap = math.inf if at is None else math.hypot(at[0] - place[0], at[1] - place[1])
        out.append(Pair(foot=foot, dust_tick=t, clock_tick=c, gap=round(gap, 2)))
    return out


def check_pairs(checks: Checks, section: str, pairs: Sequence[Pair], limit: float) -> None:
    """Each dust landing has the clock's footfall within a tick (timing), at its dust (place)."""
    print(f"{section} raw pairs (foot, dust tick, clock tick, gap): {[tuple(p.model_dump().values()) for p in pairs]}")
    late = [(p.foot, p.dust_tick) for p in pairs if p.clock_tick is None]
    detail = f"landings={len(pairs)} without a clock footfall within {STEP_TICKS} tick={late}"
    checks.report(section, "footfall clock on time at each dust landing", bool(pairs) and not late, detail)
    gaps = [p.gap for p in pairs if p.clock_tick is not None]
    ok = bool(gaps) and max(gaps) <= limit
    checks.report(section, "footfall place at the foot's dust", ok, f"gaps={gaps} want>0 compared, each<={limit:.2f}")
