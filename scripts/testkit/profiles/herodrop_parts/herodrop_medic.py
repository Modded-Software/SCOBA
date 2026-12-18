"""Wave Medic checks (REQ-LANE-GATES 4, operator 2026-12-09).

Group `medic` of the herodrop profile (harness: galaxy/herodrop_medic.galaxy).
A wave Medic takes no lane order, stays behind a friend, goes to a hurt
friend and heals it, and goes home when no friend is near. Engine reads:
positions, life, the current order. Script reads: the Medic list and its
counters. How the Medics look while they move is an operator check.
"""

from __future__ import annotations

from testkit.checks import Change, Checks

# systems/wave_medic.galaxy; tests/test_wave_medic pins them to the source.
TRAIL = 2.5  # c_WAVE_MEDIC_TRAIL
SLACK = 1.5  # c_WAVE_MEDIC_SLACK
SAFE = 6.5  # c_WAVE_MEDIC_SAFE
PATROL = 8.0  # c_MEDIC_PATROL_RADIUS
ARRIVE = 1.5  # c_MEDIC_ARRIVE
# The harness's (herodrop_medic.galaxy).
AHEAD = 9.0  # c_HDM_AHEAD
NEAR_100 = round((TRAIL + SLACK + 1.0) * 100)  # a Medic this close heals its friend
PATROL_NEAR_100 = round((PATROL + ARRIVE + 0.5) * 100)  # patrol stays around its anchor
LEFT_AHEAD_100 = 500  # the Medic left the point ahead by at least this
HOME_GAIN_100 = 200  # going home: at least this much closer in 3 s
SAFE_100 = round(SAFE * 100)  # the Medic keeps at least this far from an enemy
SAFE_NEAR_100 = round((SAFE - 1.0) * 100)  # never closer than this (one unit of slack)
SPREAD_NEAR_100 = round((TRAIL + SLACK + 1.0) * 100)  # a Medic this close sits by its Marine
SPREAD_APART_100 = 300  # the two Medics sit by different Marines, at least this far apart
FOLLOW = "medic_follow"
HURT = "medic_hurt"
CAST = "medic_cast"
ALONE = "medic_alone"
LANE = "medic_lane"
BACK = "medic_back"
AVOID = "medic_avoid"
SPREAD = "medic_spread"
FAR = "medic_far"
LEASH = "medic_leash"
START = "medic_start"
SNAP_RAW = (
    "Alive",
    "Order",
    "Home100",
    "Energy",
    "Listed",
    "Orders",
    "HomeOrders",
    "HurtFollows",
    "Backs",
    "HealOrders",
    "PatrolMoves",
    "TargetSwitches",
)
LANE_ORDERS = ("attack", "move")


def _step(key: str, before: str, after: str) -> Change:
    return Change(key=key, before=before, after=after)


def check_follow(checks: Checks) -> None:
    """A Medic ahead of its Marine comes back behind it, and stays off the point ahead."""
    s = FOLLOW
    steps = [f"s{i}{key}" for i in range(1, 6) for key in ("Marine100", "Order")]
    paths = ("openTries", "anchorPassable", "homePassable", "scenePassable", "spotPassable", "spotConnected")
    checks.raw(s, "", ("friends0", "lane", "t0Ahead100", "t1Ahead100", *paths, "marineConnected", *steps))
    for tag in ("t0", "t1"):
        checks.raw(s, tag, (*SNAP_RAW, "MarineDist100", "MarineLife10", "MarineLast"))
    # The scene: open ground was found, the spot behind the Marine is passable.
    checks.gt(s, "", "openTries", 0)
    checks.true(s, "", "spotPassable")
    checks.eq(s, "", "friends0", 0)
    checks.eq(s, "t0", "Listed", 1)
    checks.true(s, "t1", "Alive")
    checks.at_most(s, "t1", "MarineDist100", PATROL_NEAR_100)
    checks.true(s, "t1", "MarineLast")
    checks.rose(s, _step("Orders", "t0", "t1"), 0)
    checks.rose(s, _step("PatrolMoves", "t0", "t1"), 0)
    # Negative: it did not stay ahead, and it did not go home with a friend near.
    checks.at_least(s, "t1", "Ahead100", LEFT_AHEAD_100)
    checks.moved(s, _step("HomeOrders", "t0", "t1"), 0)


def check_hurt(checks: Checks) -> None:
    """The Medic goes to the hurt Marine, past a whole one, heals it with its
    own autocast heal (MedivacHeal) and spends energy on it."""
    s = HURT
    checks.raw(s, "", ("friends0", "hasWaveHeal", "waveHealAuto", "hasHeal", "hurtPassable", "hurtConnected"))
    samples = [f"s{i}{key}" for i in range(1, 7) for key in ("Order", "Target", "Hurt100", "HurtLife10", "Energy")]
    checks.raw(s, "", samples)
    for tag in ("t0", "t1"):
        checks.raw(s, tag, (*SNAP_RAW, "WholeDist100", "WholeLife10", "HurtDist100", "HurtLife10", "HurtLast"))
    checks.eq(s, "", "friends0", 0)
    checks.true(s, "", "hasWaveHeal")
    checks.true(s, "", "waveHealAuto")
    checks.gt(s, "t0", "Energy", 0)
    checks.at_most(s, "t1", "HurtDist100", NEAR_100)
    checks.true(s, "t1", "HurtLast")
    checks.rose(s, _step("HurtFollows", "t0", "t1"), 0)
    checks.rose(s, _step("HurtLife10", "t0", "t1"), 0)
    checks.rose(s, _step("HealOrders", "t0", "t1"), 0)
    checks.decrease(s, "t0", "t1", "Energy")
    # No loiter: one target and a few heal orders over the run, not one per tick.
    checks.at_most(s, "t1", "TargetSwitches", 4)
    # Negative: the whole Marine's life does not move; the Medic has not
    # the hero skill `heal`.
    checks.moved(s, _step("WholeLife10", "t0", "t1"), 0)
    checks.false(s, "", "hasHeal")


def check_cast(checks: Checks) -> None:
    """One direct MedivacHeal order on a hurt Marine heals it and costs energy."""
    s = CAST
    samples = [f"q{i}{key}" for i in range(1, 13) for key in ("Order", "Life10", "Energy")]
    checks.raw(s, "", ("issued", "t0Life10", "t1Life10", "t0Energy", "t1Energy", *samples))
    checks.true(s, "", "issued")
    checks.rose(s, _step("Life10", "t0", "t1"), 0)
    checks.decrease(s, "t0", "t1", "Energy")


def check_alone(checks: Checks) -> None:
    """No friend near: home on a move order. A dead Medic leaves the list."""
    s = ALONE
    checks.raw(s, "", ("friends0", "lane"))
    for tag in ("t0", "t1", "dead"):
        checks.raw(s, tag, SNAP_RAW)
    checks.eq(s, "", "friends0", 0)
    checks.gt(s, "", "lane", 0)
    checks.eq(s, "t0", "Listed", 1)
    checks.rose(s, _step("HomeOrders", "t0", "t1"), 0)
    checks.eq(s, "t1", "HomeOrders", 1)
    checks.eq(s, "t1", "Order", "move")
    home = checks.nums(s, [("t0", "Home100"), ("t1", "Home100")])
    ok = home is not None and home[0] - home[1] >= HOME_GAIN_100
    checks.report(s, "t0->t1 closer to home", ok, f"home100={home} want a gain >= {HOME_GAIN_100}")
    # Negative: no follow order without a friend.
    checks.moved(s, _step("Orders", "t0", "t1"), 0)
    checks.false(s, "dead", "Alive")
    checks.eq(s, "dead", "Listed", 0)


def check_lane(checks: Checks) -> None:
    """The lane order skips the wave Medic; the Marine of its group gets it."""
    s = LANE
    tosh = ("toshHeal", "toshHealAuto", "toshWaveHeal")
    raw = ("gateOrders", "marineOrder", "medicOrder", "medicTarget", "marineLifePct", "medicListed", "marineListed")
    checks.raw(s, "", (*raw, *tosh))
    checks.true(s, "", "medicListed")
    checks.false(s, "", "marineListed")
    checks.eq(s, "", "marineOrder", "attack")
    # Negative: no lane order on the Medic, from the spawn or the X region.
    # A lane order is an attack or a (scan-)move; a heal is the Medic's own.
    order = checks.text(s, "", "medicOrder")
    ok = order is not None and order not in LANE_ORDERS
    checks.report(s, "medicOrder no lane order", ok, f"medicOrder={order} want not one of {LANE_ORDERS}")
    checks.eq(s, "", "gateOrders", 1)
    # Negative: the hero skill `heal` is as it was (R-PROG-85).
    checks.true(s, "", "toshHeal")
    checks.false(s, "", "toshHealAuto")
    checks.false(s, "", "toshWaveHeal")


def check_back(checks: Checks) -> None:
    """An enemy behind the Marine: the Medic stays on the far side of the
    Marine from it, farther from the enemy than the Marine is."""
    s = BACK
    steps = [f"s{i}{key}" for i in range(1, 6) for key in ("MedicEnemy100", "Order")]
    checks.raw(s, "", ("friends0", "t0MedicEnemy100", "t0MarineEnemy100", *steps))
    for tag in ("t0", "t1"):
        checks.raw(s, tag, (*SNAP_RAW, "MedicEnemy100", "MarineEnemy100", "MedicMarine100"))
    checks.eq(s, "", "friends0", 0)
    checks.true(s, "t1", "Alive")
    checks.at_most(s, "t1", "MedicMarine100", NEAR_100)
    checks.rose(s, _step("Backs", "t0", "t1"), 0)
    # The Medic is farther from the enemy than its Marine: behind it.
    d = checks.nums(s, [("t1", "MedicEnemy100"), ("t1", "MarineEnemy100")])
    ok = d is not None and d[0] > d[1]
    checks.report(s, "t1 medic behind marine relative to enemy", ok, f"medicEnemy={d} marineEnemy want medic > marine")
    # Negative: it did not go home with a friend near.
    checks.moved(s, _step("HomeOrders", "t0", "t1"), 0)


def check_avoid(checks: Checks) -> None:
    """An enemy close behind the hurt Marine: the Medic keeps out of weapon
    range yet still heals the Marine in range."""
    s = AVOID
    steps = [f"s{i}{key}" for i in range(1, 7) for key in ("MedicEnemy100", "Life10", "Energy", "Order")]
    checks.raw(s, "", ("friends0", "t0Life10", "t0Energy", *steps))
    for tag in ("t0", "t1"):
        checks.raw(s, tag, (*SNAP_RAW, "MedicEnemy100", "Life10", "Energy"))
    checks.eq(s, "", "friends0", 0)
    # Never within SAFE - 1 of the enemy, at any sample.
    for i in range(1, 7):
        checks.at_least(s, f"s{i}", "MedicEnemy100", SAFE_NEAR_100)
    checks.at_least(s, "t1", "MedicEnemy100", SAFE_NEAR_100)
    # Keep healing at range: the Marine's life rises, the Medic's energy falls.
    checks.rose(s, _step("Life10", "t0", "t1"), 0)
    checks.decrease(s, "t0", "t1", "Energy")


def check_spread(checks: Checks) -> None:
    """Two Medics, two hurt Marines: each takes a different one, both healed."""
    s = SPREAD
    steps = [f"s{i}{key}" for i in range(1, 7) for key in ("M1A100", "M1B100", "M2A100", "M2B100")]
    checks.raw(s, "", ("friends0", "t0ALife10", "t0BLife10", *steps))
    checks.raw(s, "", ("t1M1A100", "t1M1B100", "t1M2A100", "t1M2B100", "t1ALife10", "t1BLife10", "t1M1M2100"))
    checks.eq(s, "", "friends0", 0)
    checks.at_most(s, "t1", "M1A100", SPREAD_NEAR_100)
    checks.at_most(s, "t1", "M2B100", SPREAD_NEAR_100)
    # Each Medic sits by a different Marine.
    m1 = checks.nums(s, [("t1", "M1A100"), ("t1", "M1B100")])
    ok1 = m1 is not None and m1[0] < m1[1]
    checks.report(s, "t1 medic1 by marine A", ok1, f"M1A,M1B={m1} want A < B")
    m2 = checks.nums(s, [("t1", "M2A100"), ("t1", "M2B100")])
    ok2 = m2 is not None and m2[1] < m2[0]
    checks.report(s, "t1 medic2 by marine B", ok2, f"M2A,M2B={m2} want B < A")
    checks.at_least(s, "t1", "M1M2100", SPREAD_APART_100)
    # Both Marines get healed.
    checks.rose(s, _step("ALife10", "t0", "t1"), 0)
    checks.rose(s, _step("BLife10", "t0", "t1"), 0)


def check_far(checks: Checks) -> None:
    """A hurt Marine beyond 10 beats a whole one beside the Medic."""
    s = FAR
    for tag in ("t0", "t1"):
        checks.raw(s, tag, (*SNAP_RAW, "WholeDist100", "WholeLife10", "HurtDist100", "HurtLife10", "HurtLast"))
    checks.true(s, "t1", "HurtLast")
    checks.at_most(s, "t1", "HurtDist100", NEAR_100)
    checks.rose(s, _step("HurtLife10", "t0", "t1"), 0)
    checks.rose(s, _step("HealOrders", "t0", "t1"), 0)
    # Negative: the whole Marine beside the Medic keeps its life.
    checks.moved(s, _step("WholeLife10", "t0", "t1"), 0)


def check_leash(checks: Checks) -> None:
    """A hurt Marine 40 from the anchor is outside the 32 chase reach."""
    s = LEASH
    for tag in ("t0", "t1"):
        checks.raw(s, tag, (*SNAP_RAW, "HurtDist100", "HurtLife10", "HurtLast"))
    checks.raw(s, "t1", ("AnchorDist100",))
    checks.at_most(s, "t1", "AnchorDist100", PATROL_NEAR_100)
    # Negative: the distant hurt Marine is not healed or followed.
    checks.moved(s, _step("HurtLife10", "t0", "t1"), 0)
    checks.moved(s, _step("HurtFollows", "t0", "t1"), 0)


def check_start(checks: Checks) -> None:
    """The start Medic heals a hurt Marine near the healthy hero."""
    s = START
    for tag in ("t0", "t1"):
        checks.raw(s, tag, (*SNAP_RAW, "HurtDist100", "HurtLife10", "HurtLast"))
    checks.rose(s, _step("HurtLife10", "t0", "t1"), 0)
    checks.rose(s, _step("HealOrders", "t0", "t1"), 0)
    checks.decrease(s, "t0", "t1", "Energy")
    checks.at_most(s, "t1", "HurtDist100", NEAR_100)


def check_medic(checks: Checks) -> None:
    check_lane(checks)
    check_follow(checks)
    check_cast(checks)
    check_hurt(checks)
    check_back(checks)
    check_avoid(checks)
    check_spread(checks)
    check_alone(checks)
    check_far(checks)
    check_leash(checks)
    check_start(checks)
