"""Progression checks, groups `weapon` and `floater`.

The damage of Tosh's shot (R-PROG-40) and the arc of a damage number
(R-PROG-41 to 43). Harness: testkit/galaxy/progress/progress_floater.galaxy.
"""

from __future__ import annotations

import math
from functools import partial
from itertools import pairwise

from hitvolumes import galaxy as hit_volumes

from .progress_base import TOL_1000
from .progress_base import ints as _ints
from .progress_base import near as _near
from .progress_base import report as _ok

TOSH_MIN_1000 = 1000        # R-PROG-40: the base
TOSH_MAX_1000 = 4000        # R-PROG-40: the base and the whole random part
TOSH_HITS = 60              # c_PG_HITS
# R-PROG-41, as core/constants.galaxy c_FLOATER_ARC_*: game units and seconds.
ARC_GRAVITY = 9.81
ARC_OLD_HEIGHT_1000 = 1600  # the fixed start height before the hit volume middle
ARC_MATH_STARTS = (0.5, 3.0)  # gf_PgArcMath: a low and a high start height
ARC_UP = (3.5, 4.5)
ARC_SIDE = (1.0, 2.0)
ARC_POOL = 48
ARC_LOOP = 0.0625           # c_PG_TICK: one height sample per game loop
ARC_MANY = 24               # c_PG_ARC_MANY


# --- Tosh weapon damage -------------------------------------------------


def check_weapon(checks) -> None:
    """R-PROG-40: every hit of Tosh's shot effect takes 1 to 4 life."""
    s = "tosh_damage"
    v = partial(checks.value, s, "")
    hits = _ints(v("raw"))
    print(f"{s} raw: heroWeapon={v('heroWeapon')} weaponEffect={v('weaponEffect')} shotEffect={v('shotEffect')} "
          f"amount={v('amount')} random={v('random')} victim armor1000={v('armor1000')} regen1000={v('regen1000')} "
          f"min={v('min1000')} max={v('max1000')} out={v('out')} air={v('air1000')}")
    print(f"{s} raw hits: {sorted(hits)}")
    # The effect tested is the one the hero's weapon fires.
    checks.eq(s, "", "weaponEffect", "SCOBAToshShot")
    checks.eq(s, "", "shotEffect", "ToshU")
    # The victim adds nothing of its own to a hit.
    checks.eq(s, "", "armor1000", 0)
    checks.eq(s, "", "regen1000", 0)
    checks.true(s, "", "alive")
    _ok(checks, s, "every hit recorded", len(hits) == TOSH_HITS == v("hits"), f"hits={len(hits)} want={TOSH_HITS}")
    # Negative: no hit below 1 and none above 4.
    checks.eq(s, "", "out", 0)
    _ok(checks, s, "every hit is 1 to 4", bool(hits) and all(TOSH_MIN_1000 <= d <= TOSH_MAX_1000 for d in hits),
        f"min={min(hits, default=None)} max={max(hits, default=None)}")
    # The random part is there, and it spans the range: 60 hits reach the
    # lowest and the highest sixth of 1..4.
    checks.between(s, "", "min1000", TOSH_MIN_1000, TOSH_MIN_1000 + 500)
    checks.between(s, "", "max1000", TOSH_MAX_1000 - 500, TOSH_MAX_1000)
    _ok(checks, s, "the hits differ", len(set(hits)) >= 2, f"distinct={len(set(hits))}")
    # Negative: the air shot's effect deals nothing.
    checks.eq(s, "", "air1000", 0)


# --- damage number arc --------------------------------------------------


def arc_height(start: float, up: float, age: float) -> float:
    """gf_FloaterArcHeight: the start height, the up speed, gravity down."""
    return max(start + up * age - ARC_GRAVITY * age * age / 2.0, 0.0)


def arc_flight(start: float, up: float) -> float:
    """gf_FloaterArcFlight: seconds from the start to the ground."""
    return (up + (up * up + 2.0 * ARC_GRAVITY * start) ** 0.5) / ARC_GRAVITY


def arc_top(start: float, up: float) -> float:
    return start + up * up / (2.0 * ARC_GRAVITY)


def volume_mid(unit_type: str, data: dict | None = None) -> float | None:
    """The z middle of a unit type's measured hit volume, or None without one.

    From scripts/data/hit_volumes.json, the data the map's volumes are made of.
    """
    rec = (hit_volumes.load_json() if data is None else data)["units"].get(unit_type) or {}
    if not rec.get("shapes") or unit_type in hit_volumes.HV_UNPICKABLE:
        return None
    return hit_volumes.mid_z(rec["shapes"])


def check_floater_math(checks) -> None:
    s = "floater_math"
    up = 4.0
    tol = 4 * TOL_1000
    for t, start in zip(("low", "high"), ARC_MATH_STARTS):
        v = partial(checks.value, s, t)
        print(f"{s} raw {t}: start={v('Start1000')} flight={v('Flight1000')} top={v('Top1000')} "
              f"back={v('Back1000')} land={v('Land1000')} late={v('Late1000')}")
        for key, want in (("Start1000", start), ("Flight1000", arc_flight(start, up)), ("Top1000", arc_top(start, up)),
                          ("Back1000", start), ("Land1000", 0.0)):
            _ok(checks, s, f"{t} {key}", _near(v(key), want * 1000.0, tol),
                f"got={v(key)} want={want * 1000.0:.0f} tol={tol}")
        # Negative: never below the ground.
        checks.eq(s, t, "Late1000", 0)
    # A higher start falls longer.
    low, high = checks.value(s, "low", "Flight1000"), checks.value(s, "high", "Flight1000")
    _ok(checks, s, "a higher start flies longer", low is not None and high is not None and high > low,
        f"low={low} high={high}")


def check_floater_start(checks, data: dict | None = None) -> None:
    """R-PROG-41: a number starts at the z middle of the victim's hit volume."""
    s = "floater_start"
    tol = 4 * TOL_1000
    got: dict[str, int | None] = {}
    for k, unit_type, flies in (("marine", "Marine", False), ("thor", "Thor", False), ("flyer", "Mutalisk", True)):
        v = partial(checks.value, s, k)
        want = volume_mid(unit_type, data)
        want_1000 = None if want is None else round(want * 1000)
        print(f"{s} raw {k}: type={v('Type')} known={v('Known')} shapes={v('Shapes')} mid={v('Mid1000')} "
              f"unitHeight={v('UnitHeight1000')} start={v('Start1000')} missing={v('Missing')} want mid={want_1000}")
        checks.true(s, k, "Valid")
        checks.eq(s, k, "Type", unit_type)
        checks.true(s, k, "Known")
        _ok(checks, s, f"{k} middle of the hit volume", want is not None and _near(v("Mid1000"), want * 1000.0, tol),
            f"got={v('Mid1000')} want={want_1000} tol={tol}")
        mid, height, start = v("Mid1000"), v("UnitHeight1000"), v("Start1000")
        _ok(checks, s, f"{k} start = unit height + middle",
            None not in (mid, height, start) and abs(start - (height + mid)) <= TOL_1000,
            f"start={start} unitHeight={height} mid={mid}")
        if flies:
            # A flyer's number starts at its body, not on the ground under it.
            checks.gt(s, k, "UnitHeight1000", 0)
        else:
            checks.eq(s, k, "UnitHeight1000", 0)
        # Negative: the lookup does not count a type as missing for the TPS pick.
        checks.eq(s, k, "Missing", 0)
        got[k] = start
    marine, thor = got["marine"], got["thor"]
    # Negative: not the old fixed 1.6, and not one height for every unit.
    _ok(checks, s, "a Marine's number does not start at 1.6",
        marine is not None and abs(marine - ARC_OLD_HEIGHT_1000) > 500, f"start={marine}")
    _ok(checks, s, "a Thor's number starts higher than a Marine's",
        None not in (marine, thor) and thor > marine + 1000, f"marine={marine} thor={thor}")
    # No hit volume: the unit's origin.
    v = partial(checks.value, s, "none")
    print(f"{s} raw none: type={v('Type')} known={v('Known')} unitHeight={v('UnitHeight1000')} "
          f"start={v('Start1000')} missing={v('Missing')}")
    checks.true(s, "none", "Valid")
    checks.false(s, "none", "Known")
    _ok(checks, s, "no volume in the data either", volume_mid(str(v("Type")), data) is None, f"type={v('Type')}")
    _ok(checks, s, "no volume: the unit's origin", v("Start1000") is not None and v("Start1000") == v("UnitHeight1000"),
        f"start={v('Start1000')} unitHeight={v('UnitHeight1000')}")
    checks.eq(s, "none", "Missing", 0)


def _arc_trace(checks, s: str, data: dict | None = None) -> None:
    """One number: it rises, turns once, falls most of the way, and lands."""
    v = partial(checks.value, s, "")
    trace, on = _ints(v("trace")), _ints(v("on"))
    start, up, flight = ((v(key) or 0) / 1000.0 for key in ("start1000", "up1000", "flight1000"))
    print(f"{s} raw: damage1000={v('damage1000')} start={start} victimStart1000={v('victimStart1000')} up={up} "
          f"flight={flight} side=({v('sideX1000')}, {v('sideY1000')}) "
          f"sign={v('sign')} yaw1000={v('yaw1000')} startDist1000={v('startDist1000')}")
    print(f"{s} raw trace: {trace}")
    print(f"{s} raw on: {on}")
    checks.gt(s, "", "damage1000", 0)
    # The number starts at the middle of its victim's hit volume: a Marine.
    want_start = volume_mid("Marine", data)
    _ok(checks, s, "it starts where its victim's number starts",
        v("start1000") is not None and v("start1000") == v("victimStart1000"),
        f"start={v('start1000')} victim={v('victimStart1000')}")
    _ok(checks, s, "it starts at the middle of the Marine's hit volume",
        want_start is not None and _near(v("start1000"), want_start * 1000.0, 4 * TOL_1000),
        f"got={v('start1000')} want={None if want_start is None else round(want_start * 1000)}")
    checks.between(s, "", "up1000", int(ARC_UP[0] * 1000) - TOL_1000, int(ARC_UP[1] * 1000) + TOL_1000)
    _ok(checks, s, "flight time of its start and up speed",
        _near(v("flight1000"), arc_flight(start, up) * 1000.0, 4 * TOL_1000),
        f"got={v('flight1000')} want={arc_flight(start, up) * 1000.0:.0f}")
    if len(trace) < 4 or len(trace) != len(on):
        _ok(checks, s, "height trace", False, f"samples={len(trace)} flags={len(on)}")
        return
    flying = [h for h, flag in zip(trace, on) if flag]
    top = max(trace)
    at = trace.index(top)
    # The top is the start height plus up^2 / 2g. A sample can miss it by one loop.
    want_top = arc_top(start, up) * 1000.0
    _ok(checks, s, "top of the arc", want_top - 50 <= top <= want_top + 2 * TOL_1000,
        f"got={top} want={want_top:.0f}")
    _ok(checks, s, "it rises above its start", top >= start * 1000 + 400, f"start={start * 1000:.0f} top={top}")
    _ok(checks, s, "it rises to the top", all(a <= b for a, b in pairwise(trace[:at + 1])),
        f"rise={trace[:at + 1]}")
    # Negative: it never rises again after the top.
    _ok(checks, s, "it only falls after the top", all(a >= b for a, b in pairwise(trace[at:])),
        f"fall={trace[at:]}")
    # The last height read in flight is up to two loops before the ground.
    _ok(checks, s, "it falls most of the way before it ends", bool(flying) and flying[-1] < top * 0.6,
        f"top={top} last height in flight={flying[-1] if flying else None}")
    # It lands when its flight time is over: the samples in flight, +-3 loops.
    got = len(flying) * ARC_LOOP
    _ok(checks, s, "it lands at its flight time", abs(got - flight) <= 3 * ARC_LOOP, f"in flight={got:.2f} s want={flight:.2f} s")
    _ok(checks, s, "it is on the ground and gone at the end", on[-1] == 0 and trace[-1] == 0,
        f"on={on[-1]} height={trace[-1]}")
    # Negative: it does not come back after it landed.
    first_off = on.index(0) if 0 in on else len(on)
    _ok(checks, s, "it stays gone", not any(on[first_off:]), f"on={on}")


def _arc_side(checks, s: str) -> None:
    """The side push: level, across the player's view, at the side speed."""
    v = partial(checks.value, s, "")
    x, y, sign, yaw = v("sideX1000"), v("sideY1000"), v("sign"), v("yaw1000")
    if None in (x, y, sign, yaw):
        _ok(checks, s, "side push recorded", False, "no value")
        return
    speed = math.hypot(x, y)
    _ok(checks, s, "side speed", ARC_SIDE[0] * 1000 - TOL_1000 <= speed <= ARC_SIDE[1] * 1000 + TOL_1000,
        f"got={speed:.0f} want={ARC_SIDE[0] * 1000:.0f}..{ARC_SIDE[1] * 1000:.0f}")
    look = math.radians(yaw / 1000.0)
    along = (x * math.cos(look) + y * math.sin(look)) / max(speed, 1.0)
    # Screen right of a view along `look` is the look direction turned 90 degrees clockwise.
    right = (x * math.sin(look) - y * math.cos(look)) / max(speed, 1.0)
    _ok(checks, s, "the push is across the view", abs(along) <= 0.02, f"share along the view={along:.3f}")
    _ok(checks, s, "the push is to its side", sign in (1, -1) and right * sign >= 0.98,
        f"sign={sign} share to the right={right:.3f}")
    # The start point is the victim, within the random offset (0.5 in x and in y).
    checks.between(s, "", "startDist1000", 0, 710)


def check_floater(checks, data: dict | None = None) -> None:
    """R-PROG-41: a damage number starts at its victim's middle, flies an arc and lands.

    `data`: the hit volume data; the committed JSON when not given.
    """
    data = hit_volumes.load_json() if data is None else data
    check_floater_math(checks)
    check_floater_start(checks, data)
    s = "floater_arc"

    def row(t: str) -> tuple:
        return tuple(checks.value(s, t, key) for key in ("Count", "Landed", "Flying"))

    rows = {t: row(t) for t in ("t0", "none", "one", "done", "many", "manyDone", "burst", "burstDone")}
    print(f"{s} raw (count, landed, flying): {rows} otherDamage1000={checks.value(s, '', 'otherDamage1000')} "
          f"airDamage1000={checks.value(s, '', 'airDamage1000')} right={checks.value(s, '', 'right')} "
          f"left={checks.value(s, '', 'left')} up={checks.value(s, '', 'upMin1000')}..{checks.value(s, '', 'upMax1000')}")
    if any(None in r for r in rows.values()):
        _ok(checks, s, "rows recorded", False, f"rows={rows}")
        return
    count0, landed0, _ = rows["t0"]
    checks.eq(s, "t0", "Flying", 0)
    # Negative: a hit by a unit that is no hero starts no number, though it
    # did damage. A hit of 0 starts none.
    checks.gt(s, "", "otherDamage1000", 0)
    checks.eq(s, "", "airDamage1000", 0)
    _ok(checks, s, "no number for another unit's hit or a hit of 0", rows["none"] == rows["t0"],
        f"before={rows['t0']} after={rows['none']}")
    # One hit of the hero: one number, in flight.
    _ok(checks, s, "one hit, one number in flight", rows["one"] == (count0 + 1, landed0, 1), f"got={rows['one']}")
    _arc_trace(checks, s, data)
    _arc_side(checks, s)
    _ok(checks, s, "the number landed", rows["done"] == (count0 + 1, landed0 + 1, 0), f"got={rows['done']}")
    # 24 hits: one number each, to both sides, each up speed in its range.
    right, left = checks.value(s, "", "right") or 0, checks.value(s, "", "left") or 0
    _ok(checks, s, "one number per hit", rows["many"][0] == count0 + 1 + ARC_MANY, f"count={rows['many'][0]}")
    _ok(checks, s, "numbers fly to both sides", right > 0 and left > 0 and right + left == ARC_MANY,
        f"right={right} left={left}")
    checks.between(s, "", "upMin1000", int(ARC_UP[0] * 1000) - TOL_1000, int(ARC_UP[1] * 1000) + TOL_1000)
    checks.between(s, "", "upMax1000", int(ARC_UP[0] * 1000) - TOL_1000, int(ARC_UP[1] * 1000) + TOL_1000)
    _ok(checks, s, "the up speed varies", (checks.value(s, "", "upMax1000") or 0) > (checks.value(s, "", "upMin1000") or 0),
        f"up={checks.value(s, '', 'upMin1000')}..{checks.value(s, '', 'upMax1000')}")
    # Negative: none flies on. All 25 landed.
    _ok(checks, s, "all numbers landed", rows["manyDone"] == (count0 + 1 + ARC_MANY, landed0 + 1 + ARC_MANY, 0),
        f"got={rows['manyDone']}")
    # More hits at once than slots: every hit counted, never more in flight
    # than slots, the oldest ended early (not landed), none left after.
    burst = ARC_POOL + 12
    checks.eq(s, "", "pool", ARC_POOL)
    total = count0 + 1 + ARC_MANY + burst
    _ok(checks, s, "burst: every hit counted, the pool full", rows["burst"][0] == total and rows["burst"][2] == ARC_POOL,
        f"got={rows['burst']} want count={total} flying={ARC_POOL}")
    _ok(checks, s, "burst: all in flight landed, none left",
        rows["burstDone"] == (total, landed0 + 1 + ARC_MANY + ARC_POOL, 0), f"got={rows['burstDone']}")
