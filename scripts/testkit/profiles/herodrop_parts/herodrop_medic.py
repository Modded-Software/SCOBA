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
# The harness's (herodrop_medic.galaxy).
AHEAD = 9.0  # c_HDM_AHEAD
NEAR_100 = round((TRAIL + SLACK) * 100)  # a Medic this close stands behind its friend
LEFT_AHEAD_100 = 500  # the Medic left the point ahead by at least this
HOME_GAIN_100 = 200  # going home: at least this much closer in 3 s
FOLLOW = "medic_follow"
HURT = "medic_hurt"
CAST = "medic_cast"
ALONE = "medic_alone"
LANE = "medic_lane"
SNAP_RAW = ("Alive", "Order", "Home100", "Energy", "Listed", "Orders", "HomeOrders", "HurtFollows")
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
    checks.at_most(s, "t1", "MarineDist100", NEAR_100)
    checks.true(s, "t1", "MarineLast")
    checks.rose(s, _step("Orders", "t0", "t1"), 0)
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
    checks.decrease(s, "t0", "t1", "Energy")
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


def check_medic(checks: Checks) -> None:
    check_lane(checks)
    check_follow(checks)
    check_cast(checks)
    check_hurt(checks)
    check_alone(checks)
