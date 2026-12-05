"""Progression checks, groups `weapon` and `floater`.

The damage of Tosh's shot (R-PROG-40) and the arc of a damage number
(R-PROG-41 to 43). Harness: testkit/galaxy/progress/progress_floater.galaxy.
"""

from __future__ import annotations

import math
from functools import partial
from itertools import pairwise

from pydantic import BaseModel, ConfigDict

from hitvolumes import galaxy as hit_volumes
from hitvolumes.records import HitVolumes
from testkit.checks import Checks

from .progress_base import TOL_1000
from .progress_base import ints as _ints
from .progress_base import near as _near
from .progress_base import report as _ok

TOSH_MIN_1000 = 1000  # R-PROG-40: the base
TOSH_MAX_1000 = 4000  # R-PROG-40: the base and the whole random part
TOSH_HITS = 60  # c_PG_HITS
# 60 hits reach the lowest and the highest sixth of 1..4 (thousandths).
TOSH_SIXTH_1000 = 500
# R-PROG-41, as core/constants.galaxy c_FLOATER_ARC_*: game units and seconds.
ARC_GRAVITY = 9.81
ARC_OLD_HEIGHT_1000 = 1600  # the fixed start height before the hit volume middle
ARC_MATH_STARTS = (0.5, 3.0)  # gf_PgArcMath: a low and a high start height
ARC_MATH_UP = 4.0  # gf_PgArcMath: the up speed
ARC_UP = (3.5, 4.5)
ARC_SIDE = (1.0, 2.0)
ARC_POOL = 48
ARC_BURST_EXTRA = 12  # the burst: this many hits more than slots
ARC_LOOP = 0.0625  # c_PG_TICK: one height sample per game loop
ARC_MANY = 24  # c_PG_ARC_MANY
# A Marine's start stands this far off the old 1.6, a Thor's this far above a Marine's.
ARC_OLD_APART_1000 = 500
ARC_THOR_ABOVE_1000 = 1000
# The arc trace: samples it needs; the top may sit a loop under the true top;
# the rise above the start; the share of the top left at the last flying sample.
ARC_MIN_SAMPLES = 4
ARC_TOP_UNDER_1000 = 50
ARC_RISE_1000 = 400
ARC_LAST_SHARE = 0.6
ARC_LAND_LOOPS = 3
# The side push: share along the view allowed, share to the side wanted.
SIDE_ALONG = 0.02
SIDE_ACROSS = 0.98
# The start point: within the random offset, 0.5 in x and in y (thousandths).
START_OFFSET_1000 = 710


class Counts(BaseModel):
    """The damage number counters at one step: numbers started, landed, in flight."""

    model_config = ConfigDict(frozen=True)

    count: float
    landed: float
    flying: float


# --- Tosh weapon damage -------------------------------------------------


def check_weapon(checks: Checks) -> None:
    """R-PROG-40: every hit of Tosh's shot effect takes 1 to 4 life."""
    s = "tosh_damage"
    v = partial(checks.value, s, "")
    hits = _ints(v("raw"))
    print(
        f"{s} raw: heroWeapon={v('heroWeapon')} weaponEffect={v('weaponEffect')} shotEffect={v('shotEffect')} "
        f"amount={v('amount')} random={v('random')} victim armor1000={v('armor1000')} regen1000={v('regen1000')} "
        f"min={v('min1000')} max={v('max1000')} out={v('out')} air={v('air1000')}"
    )
    print(f"{s} raw hits: {sorted(hits)}")
    # The effect tested is the one the hero's weapon fires.
    checks.eq(s, "", "weaponEffect", "SCOBAToshShot")
    checks.eq(s, "", "shotEffect", "ToshU")
    # The victim adds nothing of its own to a hit.
    checks.eq(s, "", "armor1000", 0)
    checks.eq(s, "", "regen1000", 0)
    checks.true(s, "", "alive")
    _ok(
        checks,
        s,
        "every hit recorded",
        len(hits) == TOSH_HITS == checks.whole(s, "", "hits"),
        f"hits={len(hits)} want={TOSH_HITS}",
    )
    # Negative: no hit below 1 and none above 4.
    checks.eq(s, "", "out", 0)
    _ok(
        checks,
        s,
        "every hit is 1 to 4",
        bool(hits) and all(TOSH_MIN_1000 <= d <= TOSH_MAX_1000 for d in hits),
        f"min={min(hits, default=None)} max={max(hits, default=None)}",
    )
    # The random part is there, and it spans the range: 60 hits reach the
    # lowest and the highest sixth of 1..4.
    checks.between(s, "", "min1000", TOSH_MIN_1000, TOSH_MIN_1000 + TOSH_SIXTH_1000)
    checks.between(s, "", "max1000", TOSH_MAX_1000 - TOSH_SIXTH_1000, TOSH_MAX_1000)
    _ok(checks, s, "the hits differ", len(set(hits)) > 1, f"distinct={len(set(hits))}")
    # Negative: the air shot's effect deals nothing.
    checks.eq(s, "", "air1000", 0)


# --- damage number arc --------------------------------------------------


def arc_height(start: float, up: float, age: float) -> float:
    """gf_FloaterArcHeight: the start height, the up speed, gravity down."""
    return max(start + up * age - ARC_GRAVITY * age * age / 2.0, 0.0)


def arc_flight(start: float, up: float) -> float:
    """gf_FloaterArcFlight: seconds from the start to the ground."""
    return (up + math.sqrt(up * up + 2.0 * ARC_GRAVITY * start)) / ARC_GRAVITY


def arc_top(start: float, up: float) -> float:
    return start + up * up / (2.0 * ARC_GRAVITY)


def volume_mid(unit_type: str, data: HitVolumes | None = None) -> float | None:
    """The z middle of a unit type's measured hit volume, or None without one.

    From scripts/data/hit_volumes.json, the data the map's volumes are made of.
    """
    rec = (hit_volumes.load_json() if data is None else data).units.get(unit_type)
    if rec is None or not rec.shapes or unit_type in hit_volumes.HV_UNPICKABLE:
        return None
    return hit_volumes.mid_z(rec.shapes)


def check_floater_math(checks: Checks) -> None:
    s = "floater_math"
    tol = 4 * TOL_1000
    for t, start in zip(("low", "high"), ARC_MATH_STARTS, strict=True):
        v = partial(checks.value, s, t)
        print(
            f"{s} raw {t}: start={v('Start1000')} flight={v('Flight1000')} top={v('Top1000')} "
            f"back={v('Back1000')} land={v('Land1000')} late={v('Late1000')}"
        )
        for key, want in (
            ("Start1000", start),
            ("Flight1000", arc_flight(start, ARC_MATH_UP)),
            ("Top1000", arc_top(start, ARC_MATH_UP)),
            ("Back1000", start),
            ("Land1000", 0.0),
        ):
            got = checks.num(s, t, key)
            want_1000 = want * 1000.0
            _ok(checks, s, f"{t} {key}", _near(got, want_1000, tol), f"got={got} want={want_1000:.0f} tol={tol}")
        # Negative: never below the ground.
        checks.eq(s, t, "Late1000", 0)
    # A higher start falls longer.
    low, high = checks.num(s, "low", "Flight1000"), checks.num(s, "high", "Flight1000")
    _ok(
        checks,
        s,
        "a higher start flies longer",
        low is not None and high is not None and high > low,
        f"low={low} high={high}",
    )


def check_start_of(checks: Checks, k: str, unit_type: str, data: HitVolumes | None) -> float | None:
    """One victim of floater_start: its number starts at its volume middle. The start read."""
    s = "floater_start"
    tol = 4 * TOL_1000
    v = partial(checks.value, s, k)
    want = volume_mid(unit_type, data)
    want_1000 = None if want is None else round(want * 1000)
    print(
        f"{s} raw {k}: type={v('Type')} known={v('Known')} shapes={v('Shapes')} mid={v('Mid1000')} "
        f"unitHeight={v('UnitHeight1000')} start={v('Start1000')} missing={v('Missing')} want mid={want_1000}"
    )
    checks.true(s, k, "Valid")
    checks.eq(s, k, "Type", unit_type)
    checks.true(s, k, "Known")
    mid, height, start = (checks.num(s, k, key) for key in ("Mid1000", "UnitHeight1000", "Start1000"))
    _ok(
        checks,
        s,
        f"{k} middle of the hit volume",
        want is not None and _near(mid, want * 1000.0, tol),
        f"got={mid} want={want_1000} tol={tol}",
    )
    _ok(
        checks,
        s,
        f"{k} start = unit height + middle",
        mid is not None and height is not None and _near(start, height + mid, TOL_1000),
        f"start={start} unitHeight={height} mid={mid}",
    )
    # Negative: the lookup does not count a type as missing for the TPS pick.
    checks.eq(s, k, "Missing", 0)
    return start


def check_floater_start(checks: Checks, data: HitVolumes | None = None) -> None:
    """R-PROG-41: a number starts at the z middle of the victim's hit volume."""
    s = "floater_start"
    marine = check_start_of(checks, "marine", "Marine", data)
    thor = check_start_of(checks, "thor", "Thor", data)
    check_start_of(checks, "flyer", "Mutalisk", data)
    # A flyer's number starts at its body, not on the ground under it.
    checks.gt(s, "flyer", "UnitHeight1000", 0)
    checks.eq(s, "marine", "UnitHeight1000", 0)
    checks.eq(s, "thor", "UnitHeight1000", 0)
    # Negative: not the old fixed 1.6, and not one height for every unit.
    _ok(
        checks,
        s,
        "a Marine's number does not start at 1.6",
        marine is not None and abs(marine - ARC_OLD_HEIGHT_1000) > ARC_OLD_APART_1000,
        f"start={marine}",
    )
    _ok(
        checks,
        s,
        "a Thor's number starts higher than a Marine's",
        marine is not None and thor is not None and thor > marine + ARC_THOR_ABOVE_1000,
        f"marine={marine} thor={thor}",
    )
    # No hit volume: the unit's origin.
    v = partial(checks.value, s, "none")
    print(
        f"{s} raw none: type={v('Type')} known={v('Known')} unitHeight={v('UnitHeight1000')} "
        f"start={v('Start1000')} missing={v('Missing')}"
    )
    checks.true(s, "none", "Valid")
    checks.false(s, "none", "Known")
    kind = checks.text(s, "none", "Type")
    _ok(
        checks,
        s,
        "no volume in the data either",
        kind is not None and volume_mid(kind, data) is None,
        f"type={kind}",
    )
    start, height = checks.num(s, "none", "Start1000"), checks.num(s, "none", "UnitHeight1000")
    _ok(
        checks,
        s,
        "no volume: the unit's origin",
        start is not None and start == height,
        f"start={start} unitHeight={height}",
    )
    checks.eq(s, "none", "Missing", 0)


def check_arc_start(checks: Checks, s: str, data: HitVolumes | None) -> None:
    """The number starts where its victim's number starts: the middle of a Marine."""
    want_start = volume_mid("Marine", data)
    start, victim = checks.num(s, "", "start1000"), checks.num(s, "", "victimStart1000")
    _ok(
        checks,
        s,
        "it starts where its victim's number starts",
        start is not None and start == victim,
        f"start={start} victim={victim}",
    )
    _ok(
        checks,
        s,
        "it starts at the middle of the Marine's hit volume",
        want_start is not None and _near(start, want_start * 1000.0, 4 * TOL_1000),
        f"got={start} want={None if want_start is None else round(want_start * 1000)}",
    )


def check_arc_shape(checks: Checks, s: str, trace: list[int], start: float, up: float) -> int:
    """The trace rises to the top of the arc, then only falls. The index of the top."""
    top = max(trace)
    at = trace.index(top)
    # The top is the start height plus up^2 / 2g. A sample can miss it by one loop.
    want_top = arc_top(start, up) * 1000.0
    _ok(
        checks,
        s,
        "top of the arc",
        want_top - ARC_TOP_UNDER_1000 <= top <= want_top + 2 * TOL_1000,
        f"got={top} want={want_top:.0f}",
    )
    _ok(
        checks,
        s,
        "it rises above its start",
        top >= start * 1000 + ARC_RISE_1000,
        f"start={start * 1000:.0f} top={top}",
    )
    _ok(checks, s, "it rises to the top", all(a <= b for a, b in pairwise(trace[: at + 1])), f"rise={trace[: at + 1]}")
    # Negative: it never rises again after the top.
    _ok(checks, s, "it only falls after the top", all(a >= b for a, b in pairwise(trace[at:])), f"fall={trace[at:]}")
    return at


def check_arc_landing(checks: Checks, s: str, trace: list[int], on: list[int], flight: float) -> None:
    """It falls most of the way, lands at its flight time, and stays gone."""
    flying = [h for h, flag in zip(trace, on, strict=True) if flag]
    top = max(trace)
    # The last height read in flight is up to two loops before the ground.
    _ok(
        checks,
        s,
        "it falls most of the way before it ends",
        bool(flying) and flying[-1] < top * ARC_LAST_SHARE,
        f"top={top} last height in flight={flying[-1] if flying else None}",
    )
    # It lands when its flight time is over: the samples in flight, +-3 loops.
    got = len(flying) * ARC_LOOP
    _ok(
        checks,
        s,
        "it lands at its flight time",
        abs(got - flight) <= ARC_LAND_LOOPS * ARC_LOOP,
        f"in flight={got:.2f} s want={flight:.2f} s",
    )
    _ok(
        checks,
        s,
        "it is on the ground and gone at the end",
        on[-1] == 0 and trace[-1] == 0,
        f"on={on[-1]} height={trace[-1]}",
    )
    # Negative: it does not come back after it landed.
    first_off = on.index(0) if 0 in on else len(on)
    _ok(checks, s, "it stays gone", not any(on[first_off:]), f"on={on}")


def _arc_trace(checks: Checks, s: str, data: HitVolumes | None = None) -> None:
    """One number: it rises, turns once, falls most of the way, and lands."""
    v = partial(checks.value, s, "")
    trace, on = _ints(v("trace")), _ints(v("on"))
    start1000, up1000, flight1000 = (checks.num(s, "", key) for key in ("start1000", "up1000", "flight1000"))
    print(
        f"{s} raw: damage1000={v('damage1000')} start1000={start1000} victimStart1000={v('victimStart1000')} "
        f"up1000={up1000} flight1000={flight1000} side=({v('sideX1000')}, {v('sideY1000')}) "
        f"sign={v('sign')} yaw1000={v('yaw1000')} startDist1000={v('startDist1000')}"
    )
    print(f"{s} raw trace: {trace}")
    print(f"{s} raw on: {on}")
    checks.gt(s, "", "damage1000", 0)
    check_arc_start(checks, s, data)
    checks.between(s, "", "up1000", int(ARC_UP[0] * 1000) - TOL_1000, int(ARC_UP[1] * 1000) + TOL_1000)
    if start1000 is None or up1000 is None or flight1000 is None:
        _ok(checks, s, "arc values recorded", False, f"start={start1000} up={up1000} flight={flight1000}")
        return
    start, up, flight = start1000 / 1000.0, up1000 / 1000.0, flight1000 / 1000.0
    _ok(
        checks,
        s,
        "flight time of its start and up speed",
        _near(flight1000, arc_flight(start, up) * 1000.0, 4 * TOL_1000),
        f"got={flight1000} want={arc_flight(start, up) * 1000.0:.0f}",
    )
    if len(trace) < ARC_MIN_SAMPLES or len(trace) != len(on):
        _ok(checks, s, "height trace", False, f"samples={len(trace)} flags={len(on)}")
        return
    check_arc_shape(checks, s, trace, start, up)
    check_arc_landing(checks, s, trace, on, flight)


def _arc_side(checks: Checks, s: str) -> None:
    """The side push: level, across the player's view, at the side speed."""
    x, y, sign, yaw = (checks.num(s, "", key) for key in ("sideX1000", "sideY1000", "sign", "yaw1000"))
    if x is None or y is None or sign is None or yaw is None:
        _ok(checks, s, "side push recorded", False, f"x={x} y={y} sign={sign} yaw={yaw}")
        return
    speed = math.hypot(x, y)
    _ok(
        checks,
        s,
        "side speed",
        ARC_SIDE[0] * 1000 - TOL_1000 <= speed <= ARC_SIDE[1] * 1000 + TOL_1000,
        f"got={speed:.0f} want={ARC_SIDE[0] * 1000:.0f}..{ARC_SIDE[1] * 1000:.0f}",
    )
    look = math.radians(yaw / 1000.0)
    along = (x * math.cos(look) + y * math.sin(look)) / max(speed, 1.0)
    # Screen right of a view along `look` is the look direction turned 90 degrees clockwise.
    right = (x * math.sin(look) - y * math.cos(look)) / max(speed, 1.0)
    _ok(checks, s, "the push is across the view", abs(along) <= SIDE_ALONG, f"share along the view={along:.3f}")
    _ok(
        checks,
        s,
        "the push is to its side",
        sign in (1, -1) and right * sign >= SIDE_ACROSS,
        f"sign={sign} share to the right={right:.3f}",
    )
    # The start point is the victim, within the random offset (0.5 in x and in y).
    checks.between(s, "", "startDist1000", 0, START_OFFSET_1000)


def read_counts(checks: Checks, s: str) -> dict[str, Counts] | None:
    """The counters at each step, or None when one is missing (raw values printed)."""
    steps = ("t0", "none", "one", "done", "many", "manyDone", "burst", "burstDone")
    raw = {t: tuple(checks.num(s, t, key) for key in ("Count", "Landed", "Flying")) for t in steps}
    print(
        f"{s} raw (count, landed, flying): {raw} otherDamage1000={checks.value(s, '', 'otherDamage1000')} "
        f"airDamage1000={checks.value(s, '', 'airDamage1000')} right={checks.value(s, '', 'right')} "
        f"left={checks.value(s, '', 'left')} up={checks.value(s, '', 'upMin1000')}..{checks.value(s, '', 'upMax1000')}"
    )
    out: dict[str, Counts] = {}
    for t, (count, landed, flying) in raw.items():
        if count is None or landed is None or flying is None:
            _ok(checks, s, "rows recorded", False, f"rows={raw}")
            return None
        out[t] = Counts(count=count, landed=landed, flying=flying)
    return out


def check_many(checks: Checks, s: str, rows: dict[str, Counts]) -> None:
    """24 hits: one number each, to both sides, each up speed in its range, all landed."""
    count0, landed0 = rows["t0"].count, rows["t0"].landed
    right, left = checks.num(s, "", "right"), checks.num(s, "", "left")
    _ok(checks, s, "one number per hit", rows["many"].count == count0 + 1 + ARC_MANY, f"count={rows['many'].count}")
    _ok(
        checks,
        s,
        "numbers fly to both sides",
        right is not None and left is not None and right > 0 and left > 0 and right + left == ARC_MANY,
        f"right={right} left={left}",
    )
    checks.between(s, "", "upMin1000", int(ARC_UP[0] * 1000) - TOL_1000, int(ARC_UP[1] * 1000) + TOL_1000)
    checks.between(s, "", "upMax1000", int(ARC_UP[0] * 1000) - TOL_1000, int(ARC_UP[1] * 1000) + TOL_1000)
    low, high = checks.num(s, "", "upMin1000"), checks.num(s, "", "upMax1000")
    _ok(checks, s, "the up speed varies", low is not None and high is not None and high > low, f"up={low}..{high}")
    # Negative: none flies on. All 25 landed.
    want = Counts(count=count0 + 1 + ARC_MANY, landed=landed0 + 1 + ARC_MANY, flying=0)
    _ok(checks, s, "all numbers landed", rows["manyDone"] == want, f"got={rows['manyDone']}")


def check_burst(checks: Checks, s: str, rows: dict[str, Counts]) -> None:
    """More hits at once than slots: every hit counted, never more in flight
    than slots, the oldest ended early (not landed), none left after."""
    count0, landed0 = rows["t0"].count, rows["t0"].landed
    checks.eq(s, "", "pool", ARC_POOL)
    total = count0 + 1 + ARC_MANY + ARC_POOL + ARC_BURST_EXTRA
    _ok(
        checks,
        s,
        "burst: every hit counted, the pool full",
        rows["burst"].count == total and rows["burst"].flying == ARC_POOL,
        f"got={rows['burst']} want count={total} flying={ARC_POOL}",
    )
    want = Counts(count=total, landed=landed0 + 1 + ARC_MANY + ARC_POOL, flying=0)
    _ok(checks, s, "burst: all in flight landed, none left", rows["burstDone"] == want, f"got={rows['burstDone']}")


def check_floater(checks: Checks, data: HitVolumes | None = None) -> None:
    """R-PROG-41: a damage number starts at its victim's middle, flies an arc and lands.

    `data`: the hit volume data; the committed JSON when not given.
    """
    volumes = hit_volumes.load_json() if data is None else data
    check_floater_math(checks)
    check_floater_start(checks, volumes)
    s = "floater_arc"
    rows = read_counts(checks, s)
    if rows is None:
        return
    count0, landed0 = rows["t0"].count, rows["t0"].landed
    checks.eq(s, "t0", "Flying", 0)
    # Negative: a hit by a unit that is no hero starts no number, though it
    # did damage. A hit of 0 starts none.
    checks.gt(s, "", "otherDamage1000", 0)
    checks.eq(s, "", "airDamage1000", 0)
    _ok(
        checks,
        s,
        "no number for another unit's hit or a hit of 0",
        rows["none"] == rows["t0"],
        f"before={rows['t0']} after={rows['none']}",
    )
    # One hit of the hero: one number, in flight.
    one = Counts(count=count0 + 1, landed=landed0, flying=1)
    _ok(checks, s, "one hit, one number in flight", rows["one"] == one, f"got={rows['one']}")
    _arc_trace(checks, s, volumes)
    _arc_side(checks, s)
    done = Counts(count=count0 + 1, landed=landed0 + 1, flying=0)
    _ok(checks, s, "the number landed", rows["done"] == done, f"got={rows['done']}")
    check_many(checks, s, rows)
    check_burst(checks, s, rows)
