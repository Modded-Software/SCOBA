"""Line-of-fire clear checks (systems/aim_clear, operator 2026-12-11).

Group `clear` of the tps profile (harness: galaxy/tpsclear.galaxy). A friendly
in the hero's line of fire sidesteps 90 degrees off the aim vector, to the
side opposite the hero's lateral movement; a still hero lets it exit to its
own side. Movement is read along the aim normal, on a scene turned until both
sidestep spots are passable. Engine reads: the friendly's position and order.
Script reads: the sidestep counters. How it looks is an operator check.
"""

from __future__ import annotations

from testkit.checks import Change, Checks

# systems/aim_clear.galaxy; tests/test_aim_clear pins them to the source.
STEP = 2.5  # c_AIM_CLEAR_STEP
CORRIDOR = 1.0  # c_AIM_CLEAR_CORRIDOR
LEFT = "clear_left"
RIGHT = "clear_right"
STILL = "clear_still"
LIVE = "clear_live"
CLEAR_GAIN_100 = 150  # the sidestep moves the friendly at least this far (1.5)
OFF_TOL_100 = 50  # a friendly off the line moves at most this (0.5)
ON_LINE_100 = 120  # the friendly starts on the aim line: within corridor + slack


def _step(key: str, before: str, after: str) -> Change:
    return Change(key=key, before=before, after=after)


def _case(checks: Checks, s: str, side: int, rises: bool) -> None:
    checks.raw(s, "", ("angle", "tries"))
    for tag in ("t0", "tcall", "t1"):
        checks.raw(s, tag, ("Perp100", "Order", "Side", "Steps", "LastIsAlly", "Lat100"))
    # The scene found open ground: the side is the logic's, not a pathing flip.
    checks.gt(s, "", "tries", 0)
    checks.eq(s, "tcall", "Side", side)
    checks.eq(s, "tcall", "Order", "move")
    checks.rose(s, _step("Steps", "t0", "tcall"), 0)
    if rises:
        checks.rose(s, _step("Perp100", "t0", "t1"), CLEAR_GAIN_100)
    else:
        checks.decrease(s, "t0", "t1", "Perp100")


def check_clear(checks: Checks) -> None:
    # Hero moving +normal: the friendly sidesteps -normal, opposite.
    _case(checks, LEFT, -1, rises=False)
    # Hero moving -normal: the friendly sidesteps +normal.
    _case(checks, RIGHT, 1, rises=True)
    # Hero still: the friendly exits to its own side (+normal).
    _case(checks, STILL, 1, rises=True)
    # The live tick: the in-line friendly clears the corridor; the off-line
    # one stays. Negative: the off-line one is never the sidestep target.
    s = LIVE
    checks.raw(
        s,
        "",
        (
            "angle",
            "tries",
            "t0Perp100",
            "t1Perp100",
            "t0OffPerp100",
            "t1OffPerp100",
            "t0Steps",
            "t1Steps",
            "offLastIsAlly",
        ),
    )
    checks.gt(s, "", "tries", 0)
    checks.rose(s, _step("Steps", "t0", "t1"), 0)
    d = checks.nums(s, [("t0", "Perp100"), ("t1", "Perp100")])
    ok = d is not None and d[1] - d[0] >= CLEAR_GAIN_100
    checks.report(s, "in-line friendly clears the corridor", ok, f"Perp100={d} want gain >= {CLEAR_GAIN_100}")
    off = checks.nums(s, [("t0", "OffPerp100"), ("t1", "OffPerp100")])
    still = off is not None and abs(off[1] - off[0]) <= OFF_TOL_100
    checks.report(s, "off-line friendly stays", still, f"OffPerp100={off} want move <= {OFF_TOL_100}")
    checks.false(s, "", "offLastIsAlly")
    _fire(checks)


def _fire(checks: Checks) -> None:
    # The real fire path: aiming at a friendly and firing sidesteps it off the
    # aim line (operator 2026-12-11). The side may flip to passable ground.
    s = "clear_fire"
    checks.raw(
        s, "", ("perp0_100", "perp1_100", "steps0", "steps1", "allyAlive", "aimActive", "tpsPressed", "crossType")
    )
    checks.true(s, "", "aimActive")
    checks.true(s, "", "tpsPressed")
    st = checks.nums(s, [("", "steps0"), ("", "steps1")])
    checks.report(s, "fire sidesteps the friendly", st is not None and st[1] > st[0], f"steps={st}")
    p = checks.nums(s, [("", "perp0_100"), ("", "perp1_100")])
    ok = p is not None and abs(p[0]) <= ON_LINE_100 and abs(p[1]) >= CLEAR_GAIN_100
    checks.report(s, "friendly clears the aim line", ok, f"perp100={p} want |t0|<={ON_LINE_100} |t1|>={CLEAR_GAIN_100}")
    _resume(checks)


def _resume(checks: Checks) -> None:
    # A friendly with an attack order sidesteps and resumes it: the sidestep
    # is queued before the kept order (operator 2026-12-11).
    s = "clear_resume"
    for tag in ("t0", "tcall", "t1"):
        checks.raw(s, tag, ("Perp100", "Order", "Orders", "Side", "Steps"))
    checks.eq(s, "t0", "Order", "attack")
    checks.eq(s, "tcall", "Order", "move")
    checks.eq(s, "tcall", "Orders", 2)
    checks.eq(s, "t1", "Order", "attack")
    d = checks.nums(s, [("t0", "Perp100"), ("t1", "Perp100")])
    ok = d is not None and abs(d[1] - d[0]) >= CLEAR_GAIN_100
    checks.report(s, "sidesteps then resumes the attack", ok, f"Perp100={d} want move >= {CLEAR_GAIN_100}")
