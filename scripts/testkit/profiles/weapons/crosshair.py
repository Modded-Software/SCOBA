"""Drawn crosshair checks (REQ-WEAPONS R-WPN-40 to 44).

Group `crosshair` (harness: galaxy/weapons/weapons_crosshair.galaxy). The hookup
and show, the gap that follows the spread, the kind tint, and the cinematic swap.
"""

from __future__ import annotations

from testkit.checks import Checks

CROSS = "wp_cross"
CROSS_RAW = ("Hooked", "DotHooked", "ArmsHooked", "Shown", "CineShown", "Gap", "GapSets", "Spread10000")
GAP_MAX = 26


def check_crosshair(checks: Checks) -> None:
    """R-WPN-40 to 44: the drawn crosshair hooks up and shows in TPS, its gap
    follows the spread and shrinks back, and cinematic swaps to the pixel one."""
    for tag in ("shown", "stand", "move", "air", "back", "cine", "cineOff"):
        checks.raw(CROSS, tag, CROSS_RAW)
    # R-WPN-40: the panel, the dot and the four arms hook up; shown in TPS.
    checks.true(CROSS, "shown", "Hooked")
    checks.true(CROSS, "shown", "DotHooked")
    checks.eq(CROSS, "shown", "ArmsHooked", 4)
    checks.true(CROSS, "shown", "Shown")
    checks.false(CROSS, "shown", "CineShown")
    # R-WPN-41: the gap orders standing < moving < airborne (clamped), and
    # shrinks back to the standing gap when the spread returns to base.
    checks.between(CROSS, "stand", "Gap", 4, 7)
    checks.between(CROSS, "move", "Gap", 18, 22)
    checks.eq(CROSS, "air", "Gap", GAP_MAX)
    checks.between(CROSS, "back", "Gap", 4, 7)
    checks.gt(CROSS, "move", "Gap", checks.num(CROSS, "stand", "Gap") or 0)
    checks.gt(CROSS, "air", "Gap", checks.num(CROSS, "move", "Gap") or 0)
    checks.gt(CROSS, "shown", "GapSets", 0)
    # R-WPN-43: cinematic hides the drawn crosshair and shows the pixel one.
    checks.false(CROSS, "cine", "Shown")
    checks.true(CROSS, "cine", "CineShown")
    checks.true(CROSS, "cineOff", "Shown")
    checks.false(CROSS, "cineOff", "CineShown")
    # R-WPN-42: the dot and an arm hold the kind colour the engine was given.
    tint_raw = ("DotR", "DotG", "DotB", "ArmR", "ArmG", "WantR", "WantG", "WantB")
    for tag in ("tintEnemy", "tintFriendly"):
        checks.raw(CROSS, tag, tint_raw)
        for comp in ("R", "G", "B"):
            checks.eq(CROSS, tag, f"Dot{comp}", checks.num(CROSS, tag, f"Want{comp}"))
        checks.eq(CROSS, tag, "ArmR", checks.num(CROSS, tag, "WantR"))
        checks.eq(CROSS, tag, "ArmG", checks.num(CROSS, tag, "WantG"))
    # The two kinds read as different colours.
    checks.gt(CROSS, "tintFriendly", "DotR", checks.num(CROSS, "tintEnemy", "DotR") or 0)
