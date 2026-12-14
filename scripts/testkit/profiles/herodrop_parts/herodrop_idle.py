"""Idle-unit supervisor checks (systems/idle/idle_orders, operator 2026-12-11).

Group `idle` of the herodrop profile (harness: galaxy/herodrop/herodrop_idle.galaxy).
Every game second an idle lane unit is attack-moved down its lane. Engine
reads: the current order of each unit, its position. Script reads:
gv_idleOrders / gv_idleScanned. How the advance looks is an operator check.
"""

from __future__ import annotations

from testkit.checks import Checks

ADVANCE = "idle_advance"
SKIP = "idle_skip"
ADVANCE_ORDER = "attack"  # gf_GateSend issues AbilityCommand("attack", 0)
IDLE = "none"  # gf_HdmOrder: no order
MOVE = "move"


def check_advance(checks: Checks) -> None:
    """An idle Marine gets the advance, from a direct step and the real tick."""
    s = ADVANCE
    checks.raw(s, "", ("scanned", "m2moved100", "idleOrders"))
    checks.eq(s, "", "t0Order", IDLE)
    checks.eq(s, "", "stepOrder", ADVANCE_ORDER)
    checks.eq(s, "", "stepDelta", 1)
    checks.gt(s, "", "scanned", 0)
    # The real periodic tick orders a second idle Marine on its own.
    checks.eq(s, "", "m2t0Order", IDLE)
    checks.eq(s, "", "m2tickOrder", ADVANCE_ORDER)
    # Negative: the already-ordered unit keeps its order, not a new one.
    checks.eq(s, "", "tickOrder", ADVANCE_ORDER)


def check_skip(checks: Checks) -> None:
    """Busy, wave-Medic, squad and hero units take no idle advance order."""
    s = SKIP
    checks.true(s, "", "medicListed")
    checks.true(s, "", "squadListed")
    # A busy unit keeps its move order.
    checks.eq(s, "", "busy0", MOVE)
    checks.eq(s, "", "busy1", MOVE)
    # The idle wave Medic and benched squad Marine stay idle.
    checks.eq(s, "", "medic0", IDLE)
    checks.eq(s, "", "medic1", IDLE)
    checks.eq(s, "", "squad0", IDLE)
    checks.eq(s, "", "squad1", IDLE)
    # The hidden hero is unchanged; no advance order was given at all.
    checks.eq(s, "", "hero1", checks.value(s, "", "hero0"))
    checks.eq(s, "", "delta", 0)


def check_idle(checks: Checks) -> None:
    check_advance(checks)
    check_skip(checks)
