"""Group `button`: the Attack & Cooldown ring on the weapon clock (operator 2026-12-10).

The ring is the real cooldown: Kerrigan's Psi Blast under the ATTACKSPEED
buff (x1.5); the old fixed ring was 1 s. It starts full at attack start.
"""

from __future__ import annotations

from testkit.checks import Checks
from testkit.profiles.bank_checks import _report
from testkit.profiles.tps_shot import RING_SLACK_MS, ring_matches

OLD_RING_AT_500_MS = 500


def check_button_ring(checks: Checks) -> None:
    s = "button_ring"
    reads = ("r0000", "r0500", "r1000", "r2500")
    raw: tuple[str, ...] = (
        "RingMs",
        "LeftMs",
        "AttackCdMs",
        "SquadCdMs",
        "Weapons",
        "W1Ms",
        "P1Ms",
        "W1Name",
        "W1CatPeriod",
    )
    raw = (*raw, "W2Ms", "P2Ms", "W2Name", "W2CatPeriod", "CmdCd")
    checks.raw("weapon_button", "r0000", raw)
    for tag in ("p0", "padd", "pneg", "ploop"):
        checks.raw("button_probe", tag, raw)
    checks.raw(s, "tclock", ("ShotSeen", "EarlyBtnMs", "EarlyLeftMs", "EarlyCdMs"))
    for tag in reads:
        checks.raw(s, tag, raw)
    checks.true(s, "tclock", "ShotSeen")
    ring_matches(checks, s, "tclock", "EarlyBtnMs", "EarlyLeftMs")
    for tag in reads:
        ring_matches(checks, s, tag, "RingMs", "LeftMs")
    # gf_SquadAttackCdMs stores ms: the weapon's raw loops x 1000 / 16.
    for tag in ("r0000", "r0500"):
        w1 = checks.num(s, tag, "W1Ms")
        stored = checks.num(s, tag, "SquadCdMs")
        want = None if w1 is None else w1 / 16
        ok = stored is not None and want is not None and abs(stored - want) <= RING_SLACK_MS
        _report(checks, f"{s} {tag} squad cooldown is ms", ok, f"stored={stored} want={want}")
    checks.eq(s, "", "speedBuff", 1)
    checks.gt(s, "r0000", "RingMs", 0)
    checks.true(s, "r0000", "CmdCd")
    # Negative: not the old fixed 1 s ring, which read 500 here.
    checks.at_most(s, "r0500", "RingMs", OLD_RING_AT_500_MS - RING_SLACK_MS)
    # Negative: long after the period, no ring is left.
    checks.at_most(s, "r2500", "RingMs", 0)
