"""Aux button checks (REQ-TPS R-TPS-94).

Group `aux` (harness: galaxy/weapons/weapons_aux.galaxy). The six aux buttons
(three by the action panel, three by the map) hide in TPS unless the middle-click
free cursor is shown; Point & Click shows them (operator 2026-12-12). Engine
dialog visibility, not a script flag.
"""

from __future__ import annotations

from testkit.checks import Checks

AUX = "wp_aux"
AUX_BUTTONS = ("Stats", "Skills", "Upgrades", "Map0", "Map1", "Map2")
AUX_RAW = ("TpsMode", "FreeCursor", *AUX_BUTTONS)


def _aux_all(checks: Checks, tag: str, shown: bool) -> None:
    for button in AUX_BUTTONS:
        if shown:
            checks.true(AUX, tag, button)
        else:
            checks.false(AUX, tag, button)


def check_aux(checks: Checks) -> None:
    """The six aux buttons (three by the action panel, three by the map) hide in
    TPS unless the middle-click free cursor is shown; Point & Click shows them
    (operator 2026-12-12). Engine dialog visibility, not a script flag."""
    for tag in ("pnc", "tps", "tpsPoints", "free", "tps2", "pnc2"):
        checks.raw(AUX, tag, AUX_RAW)
    # Point & Click: the six show.
    checks.false(AUX, "pnc", "TpsMode")
    _aux_all(checks, "pnc", True)
    # TPS with the cursor hidden: the six hide (the requirement).
    checks.true(AUX, "tps", "TpsMode")
    checks.false(AUX, "tps", "FreeCursor")
    _aux_all(checks, "tps", False)
    # A stat / ability point award in TPS must not force them back (negative).
    checks.true(AUX, "tpsPoints", "TpsMode")
    checks.false(AUX, "tpsPoints", "FreeCursor")
    _aux_all(checks, "tpsPoints", False)
    # The middle-click free cursor: the six show again.
    checks.true(AUX, "free", "TpsMode")
    checks.true(AUX, "free", "FreeCursor")
    _aux_all(checks, "free", True)
    # A second middle click hides the cursor: the six hide (negative).
    checks.false(AUX, "tps2", "FreeCursor")
    _aux_all(checks, "tps2", False)
    # Back to Point & Click: the six show.
    checks.false(AUX, "pnc2", "TpsMode")
    _aux_all(checks, "pnc2", True)
