"""Scenery and escort checks (operator 2026-11-20).

Groups of the herodrop profile (harness: galaxy/herodrop_scenery.galaxy).
- scenery (REQ-SCENERY): storms around the Overmind, the S6 foreground
  pods; no orbit Wraiths.
- escort (REQ-HERO-DROP R-DROP-14): the lane wave with a hero drop.
Engine reads. How storms and pods look is an operator check.
"""

from __future__ import annotations

from testkit.checks import Checks
from testkit.profiles.bank_checks import _report

STORM_MIN = 5  # the operator's "at least 5"
STORM_RADIUS_100 = 1600  # c_STORM_RADIUS (operator 2026-11-20: was 32)
S6_PODS = 3
S7_LAND_TOL_MS = 150  # two game ticks and the trigger start
S6_SEARCH_100 = 1600  # the spot search may leave the 3-cell circle (ring search)
ESCORT_TURN_100 = 100  # pods face as the hero pod, within 1 degree
DROP_YAW = 225.0  # c_DROP_YAW: southwest
POD_SPACING_100 = 900  # c_POD_SPOT_SPACING: two pod radii (3.7) and a buffer
GOLIATH_NEAR_100 = 1400  # c_POD_SPOT_HERO_MAX plus the cell snap
S6_GAP_100 = 800  # S6 pods apart on the ground
TRAVEL_TOL = 1.0  # degrees
# One escort wave: always one Goliath (operator 2026-11-20); 6 Marines,
# 2 Firebats (operator 2026-12-09), 1 Medic (operator 2026-12-10, was 2).
WAVE_UNITS = {"Marine": 6, "Marauder": 2, "Firebat": 2, "Medic": 1, "Goliath": 1}
# The escort lag (operator 2026-12-05): c_ESCORT_LAG_MIN, c_ESCORT_LAG_MAX.
LAG_MIN_1000 = 500
LAG_MAX_1000 = 1500
LAG_TOL_1000 = 150  # two game loops and the trigger start, as S7_LAND_TOL_MS


def check_scenery(checks: Checks) -> None:
    s = "scenery"
    print(f"{s} raw storms={checks.value(s, '', 'stormRaw')} far100={checks.value(s, '', 'stormFar100')}")
    # Storms (R-SCN-1).
    checks.true(s, "", "stormHomeValid")
    checks.true(s, "", "stormActorValid")
    checks.at_least(s, "", "stormCount", STORM_MIN)
    count = checks.need_num(s, "", "stormCount")
    if count is not None:
        checks.eq(s, "", "stormActors", count)
        checks.eq(s, "", "stormInMap", count)
    # Negative: none past the radius.
    checks.between(s, "", "stormFar100", 1, STORM_RADIUS_100)
    # S6 pods (R-SCN-2): three on the first call; negative: none more after.
    checks.eq(s, "", "s6Before", 0)
    checks.eq(s, "", "s6Made", S6_PODS)
    # Spread in time (1 s apart): made 1, 2, 3 at 0.5, 1.5, 2.5 s. Negative: not all at once.
    trace = checks.need_text(s, "", "s6MadeTrace")
    if trace is not None:
        _report(
            checks,
            f"{s} S6 pods one by one",
            trace[:1] == "1" and "2" in trace and trace[-1:] == "3",
            f"made every 0.5 s={trace}",
        )
    # Apart on the ground.
    checks.at_least(s, "", "s6Gap100", S6_GAP_100)
    checks.eq(s, "", "s6PodUnits", S6_PODS)
    checks.between(s, "", "s6Off100", 0, S6_SEARCH_100)
    checks.eq(s, "", "s6MadeAgain", S6_PODS)
    # The three S6 pods and the S7 camera pod; negative: no more.
    checks.eq(s, "", "s6PodUnitsAgain", S6_PODS + 1)
    # S7 camera pod (R-SCN-4): one, on the S7 eye, landing at the cut into
    # S7 (the S6 length after the S6 cut). Negative: none in the first 3 s.
    print(
        f"{s} raw s7: "
        + " ".join(
            f"{k}={checks.value(s, '', k)}"
            for k in ("s7MadeEarly", "s7Made", "s7DelayMs", "s7LandMs", "s6LengthMs", "s7Off100", "s7NearUnits")
        )
    )
    checks.eq(s, "", "s7MadeEarly", 0)
    checks.eq(s, "", "s7Made", 1)
    checks.eq(s, "", "s7Off100", 0)
    checks.eq(s, "", "s7NearUnits", 1)
    length = checks.need_num(s, "", "s6LengthMs")
    if length is not None:
        checks.between(s, "", "s7LandMs", length - S7_LAND_TOL_MS, length + S7_LAND_TOL_MS)
    # Negative (R-SCN-3 withdrawn): no neutral Wraith; every Wraith on the
    # map is an air creep of the Terran side.
    checks.eq(s, "", "orbitNeutral", 0)
    air = checks.need_num(s, "", "airAlive")
    if air is not None:
        checks.eq(s, "", "wraithsAll", air)


def check_escort(checks: Checks) -> None:
    s = "drop_escort"
    keys = (
        "aliveWaves",
        "alivePods",
        "waves",
        "heroFacing100",
        "heroTravel100",
        "escortFacing100",
        "podReads",
        "podTurn100",
        "podNear100",
        "podGap100",
        "goliathPodHero100",
        "units",
        "unitsAlive",
        "unitsOwned",
        "unitsHidden",
        "unitsOrdered",
        "medicsListed",
        "unitTypes",
        "podsLeft",
        "goliathsBefore",
        "ownGoliathInWave",
        "podsWithHero",
        "lag1000",
        "lagDrawn1000",
    )
    print(f"{s} raw " + " ".join(f"{k}={checks.value(s, '', k)}" for k in keys))
    # Negative: the hero alive, no escort and no pod.
    checks.eq(s, "", "aliveWaves", 0)
    checks.eq(s, "", "alivePods", 0)
    checks.true(s, "", "podSeen")
    checks.eq(s, "", "waves", 1)
    # The escort pods lag behind the hero pod by 0.5 to 1.5 s (operator
    # 2026-12-05). Negative: none falls with the hero pod.
    checks.eq(s, "", "podsWithHero", 0)
    checks.between(s, "", "lagDrawn1000", LAG_MIN_1000, LAG_MAX_1000)
    checks.between(s, "", "lag1000", LAG_MIN_1000 - LAG_TOL_1000, LAG_MAX_1000 + LAG_TOL_1000)
    # The hero pod travels southwest; the escort pods face as it does.
    travel100 = checks.need_num(s, "", "heroTravel100")
    if travel100 is not None:
        travel = (travel100 / 100.0) % 360.0
        _report(
            checks,
            f"{s} hero pod travels southwest",
            abs(travel - DROP_YAW) <= TRAVEL_TOL,
            f"travel={travel:.2f}",
        )
    checks.gt(s, "", "podReads", 0)
    checks.between(s, "", "podTurn100", 0, ESCORT_TURN_100)
    # Off the hero pod and off each other.
    checks.at_least(s, "", "podNear100", POD_SPACING_100)
    checks.at_least(s, "", "podGap100", POD_SPACING_100)
    # The Goliath pod lands next to the hero (operator 2026-11-30): within
    # c_POD_SPOT_HERO_MAX; negative: not on top of the hero pod.
    checks.between(s, "", "goliathPodHero100", POD_SPACING_100, GOLIATH_NEAR_100)
    checks.true(s, "", "landed")
    checks.true(s, "", "heroAlive")
    # The wave's own units (WAVE_UNITS) and always a Goliath (operator
    # 2026-11-20), here with the seat already owning one (a reinforcement
    # wave would bring none). All alive, the seat's, out of the pods
    # (shown). Every one but the Medics has its lane order; the Medics are
    # on the wave Medic list instead (REQ-LANE-GATES 4).
    checks.at_least(s, "", "goliathsBefore", 1)
    # Negative: the wave's Goliath is not the one the seat had.
    checks.false(s, "", "ownGoliathInWave")
    text = checks.need_text(s, "", "unitTypes")
    if text is None:
        return
    types = text.split()
    counts = {k: types.count(k) for k in WAVE_UNITS}
    _report(
        checks, f"{s} wave units", counts == WAVE_UNITS and len(types) == sum(WAVE_UNITS.values()), f"types={types}"
    )
    n = len(types)
    checks.eq(s, "", "units", n)
    checks.eq(s, "", "unitsAlive", n)
    checks.eq(s, "", "unitsOwned", n)
    checks.eq(s, "", "unitsHidden", 0)
    medics = WAVE_UNITS["Medic"]
    checks.eq(s, "", "medicsListed", medics)
    checks.eq(s, "", "unitsOrdered", n - medics)
    checks.eq(s, "", "podsLeft", 0)
