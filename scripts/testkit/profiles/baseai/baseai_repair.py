"""baseai group `repair`: the lane turret repair (R-BASE-38,
systems/base/turret_repair). Harness: testkit/galaxy/baseai/baseai_repair.galaxy.

Engine state: the turret's life, the SCVs' orders and their target, the AI
script-control flag, the SCVs' next orders. Script state: the repair slots
and counters."""

from __future__ import annotations

from testkit.checks import Checks

S = "ba_repair"
OWNER = 11
PER_TURRET = 2


def _raw(checks: Checks) -> None:
    v = checks.value
    print(
        f"{S} raw: owner={v(S, '', 'owner')} aiStarted={v(S, '', 'aiStarted')} enemy7={v(S, '', 'enemy7')} "
        f"turret={v(S, '', 'turretType')} fullWait={v(S, '', 'fullWait')} crew={v(S, '', 'crew')} "
        f"crewScript={v(S, '', 'crewScript')} crewAi={v(S, '', 'crewAi')} crewBusy={v(S, '', 'crewBusy')} "
        f"busyWait={v(S, '', 'busyWait')} orders={v(S, '', 'crewOrders')!r} kCrew={v(S, '', 'kCrew')} "
        f"kCrewScript={v(S, '', 'kCrewScript')} kStuck={v(S, '', 'kStuck')}"
    )
    for k in ("full", "sent", "mid", "done", "back", "sensor", "far", "kSent", "kBack"):
        print(
            f"{S} raw {k}: "
            + " ".join(
                f"{key}={v(S, k, key)}"
                for key in ("Assigned", "Ordered", "Owner11", "Script", "Life100", "Orders", "Returns", "Refused")
            )
        )


def check_repair(checks: Checks) -> None:
    _raw(checks)
    checks.eq(S, "", "owner", OWNER)
    checks.eq(S, "", "aiStarted", 1)
    checks.eq(S, "", "enemy7", 0)
    checks.eq(S, "", "turretType", "AutoTurret")
    # Negative: a turret at full life gets nobody.
    checks.eq(S, "full", "Assigned", 0)
    checks.eq(S, "full", "Orders", 0)
    # Damaged: two of the owner's SCVs, each with a repair order on it.
    checks.eq(S, "sent", "Assigned", PER_TURRET)
    checks.eq(S, "sent", "Ordered", PER_TURRET)
    checks.eq(S, "sent", "Owner11", PER_TURRET)
    checks.eq(S, "sent", "Refused", 0)
    # Operator 2026-12-16: taken from the AI while they repair, and kept:
    # still the same two, still ordered, no order sent again (the AI took
    # them back to mining and every tick sent them again).
    checks.eq(S, "sent", "Script", PER_TURRET)
    checks.eq(S, "mid", "Script", PER_TURRET)
    checks.eq(S, "mid", "Assigned", PER_TURRET)
    checks.eq(S, "mid", "Ordered", PER_TURRET)
    checks.eq(S, "mid", "Orders", PER_TURRET)
    checks.eq(S, "mid", "Returns", 0)
    # The engine repaired it: life rose, then full within the wait.
    checks.gt(S, "mid", "Life100", 3000)
    checks.eq(S, "done", "Life100", 10000)
    checks.lt(S, "", "fullWait", 60)
    # Back to the AI: no slot, not script controlled, AI units, at work.
    checks.eq(S, "back", "Assigned", 0)
    checks.eq(S, "", "crew", PER_TURRET)
    checks.eq(S, "", "crewScript", 0)
    checks.eq(S, "", "crewAi", PER_TURRET)
    checks.eq(S, "", "crewBusy", PER_TURRET)
    # Negative: a damaged player 7 structure that is no turret.
    checks.eq(S, "sensor", "Assigned", 0)
    # Negative: a damaged turret far from every base gets nobody (agent: 30).
    checks.eq(S, "far", "Assigned", 0)
    # Killed during repair: its SCVs go back to the AI; nobody is stuck.
    checks.eq(S, "kSent", "Assigned", PER_TURRET)
    checks.eq(S, "kBack", "Assigned", 0)
    checks.eq(S, "", "kCrewScript", 0)
    checks.eq(S, "", "kStuck", 0)
