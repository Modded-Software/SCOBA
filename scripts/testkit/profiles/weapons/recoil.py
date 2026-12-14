"""Recoil and dispersion checks (REQ-WEAPONS R-WPN-30 to 34).

Group `recoil` (harness: galaxy/weapons/weapons_recoil.galaxy). The stance
ordering, the burst growth and recovery, the unchanged camera, and Kerrigan's
unperturbed shot. The cones are the CS 1.6 ones (systems/weapons/recoil).
"""

from __future__ import annotations

from testkit.checks import Checks

from .common import _step

RECOIL = "wp_recoil"
# The CS 1.6 cones (systems/weapons/recoil), x10000.
SPREAD_STAND = 55
SPREAD_MOVE = 540
SPREAD_AIR = 1200
RECOIL_RAW = (
    "Index",
    "ShotCount",
    "Steps",
    "Spread10000",
    "CalcSpread10000",
    "Stance",
    "CamPitch1000",
    "CamYaw1000",
    "Deviated",
    "FireShots",
)


def check_recoil(checks: Checks) -> None:
    """R-WPN-30 to 34: the spread orders by stance, a burst grows it and a pause
    recovers it, the camera does not move from shooting (no kick, operator
    2026-12-12), and another hero's shot is unperturbed."""
    for tag in ("stand", "slow", "move", "air", "pre", "burst", "settle", "rest", "kerr"):
        checks.raw(RECOIL, tag, RECOIL_RAW)
    # R-WPN-31: standing <= slow walk (crouch) < moving < airborne. The cones
    # are fixed-point (20.12), so a few-unit tolerance covers the rounding.
    checks.between(RECOIL, "stand", "Spread10000", SPREAD_STAND - 5, SPREAD_STAND + 5)
    checks.at_most(RECOIL, "slow", "Spread10000", SPREAD_STAND + 5)
    checks.between(RECOIL, "move", "Spread10000", SPREAD_MOVE - 5, SPREAD_MOVE + 5)
    checks.between(RECOIL, "air", "Spread10000", SPREAD_AIR - 5, SPREAD_AIR + 5)
    checks.gt(RECOIL, "move", "Spread10000", SPREAD_STAND + 5)
    checks.gt(RECOIL, "air", "Spread10000", SPREAD_MOVE + 5)
    # R-WPN-30: the first shot after a pause is the base cone; a burst of eight
    # grows it to the accuracy cap (n^3/200+0.35 capped 1.25, stand *0.0275).
    checks.eq(RECOIL, "pre", "Index", 0)
    checks.between(RECOIL, "pre", "Spread10000", SPREAD_STAND - 5, SPREAD_STAND + 5)
    checks.eq(RECOIL, "burst", "Index", 8)
    checks.eq(RECOIL, "burst", "ShotCount", 8)
    checks.between(RECOIL, "burst", "Spread10000", 338, 346)
    checks.false(RECOIL, "burst", "Deviated")
    # R-WPN-32 negative: shooting must not shake the camera. The aim is locked on
    # a stationary enemy (gf_WpLook sets pitch/yaw instantly), so the burst leaves
    # the engine camera pitch and yaw exactly where the pre snap read them.
    checks.moved(RECOIL, _step("CamPitch1000", "pre", "burst"), 0)
    checks.moved(RECOIL, _step("CamYaw1000", "pre", "burst"), 0)
    # After a longer pause the index steps back to zero and the spread is base.
    checks.eq(RECOIL, "rest", "Index", 0)
    checks.between(RECOIL, "rest", "Spread10000", SPREAD_STAND - 5, SPREAD_STAND + 5)
    checks.gt(RECOIL, "rest", "Steps", 0)
    # R-WPN-34: Kerrigan's aim shot fires but raises no recoil and no deviation.
    checks.gt(RECOIL, "kerr", "FireShots", 0)
    checks.eq(RECOIL, "kerr", "ShotCount", 0)
    checks.eq(RECOIL, "kerr", "Index", 0)
    checks.false(RECOIL, "kerr", "Deviated")
