"""Touchdown start state (operator 2026-11-20): TPS, camera arm 1.0, pitch 0.

Split from herodrop.py (file length). Used by herodrop and intro. Reads
engine camera pitch and distance; the desired arm is the script value the
collision tick drives the engine distance to.
"""

from __future__ import annotations

from testkit.checks import Change, Checks
from testkit.profiles.bank_checks import _report

LAND_ARM_100 = 100
# The collision clamp may shorten the arm where terrain rises behind the
# eye; at pitch 0 the eye is at the target height, so a short arm is raw.
LAND_DIST_100 = (90, 105)
LAND_PITCH_TOL = 2.0
START_PITCH = 30.0  # the scenario reset pitch (herodrop_land.galaxy)


def signed_pitch(raw100: float | None) -> float | None:
    """A banked x100 pitch in degrees, -180..180; None stays None."""
    return None if raw100 is None else (raw100 / 100.0 + 180.0) % 360.0 - 180.0


def _same_plus(checks: Checks, s: str, keys: tuple[str, str], by: int) -> None:
    """Key `keys[1]` is key `keys[0]` plus `by`, both untagged. A missing value fails."""
    base, got = checks.whole(s, "", keys[0]), checks.whole(s, "", keys[1])
    _report(
        checks,
        f"{s} {keys[1]} = {keys[0]} + {by}",
        base is not None and got is not None and got == base + by,
        f"{keys[0]}={base} {keys[1]}={got}",
    )


def check_start_state(
    checks: Checks, s: str, t: str, dist_key: str = "CamDist100", pitch_key: str = "CamPitch100"
) -> None:
    """TPS on, desired arm 1.0, engine distance near 1.0, engine pitch near 0."""
    checks.raw(s, t, (pitch_key, dist_key, "CamDesired100"))
    checks.true(s, t, "TpsMode")
    checks.eq(s, t, "CamDesired100", LAND_ARM_100)
    checks.between(s, t, dist_key, *LAND_DIST_100)
    pitch = signed_pitch(checks.num(s, t, pitch_key))
    _report(checks, f"{s} {t} camera pitch level", pitch is not None and abs(pitch) <= LAND_PITCH_TOL, f"pitch={pitch}")


def check_land(checks: Checks) -> None:
    s = "drop_land"
    checks.true(s, "", "podSeen")
    checks.true(s, "", "landed")
    checks.raw(s, "", ("preTps", "tpsOffOrderOk", "tpsOffDisabled", "tpsOffHidden", "tpsOrders"))
    checks.raw(s, "t0", ("Returns",))
    # Precondition, negative: Point & Click before, pitch 30, arm by height.
    checks.false(s, "t0", "TpsMode")
    checks.false(s, "tdead", "SavedTps")
    checks.gt(s, "t0", "CamDesired100", LAND_ARM_100)
    before = signed_pitch(checks.num(s, "t0", "CamPitch100"))
    _report(
        checks,
        f"{s} t0 camera pitch at the reset pitch",
        before is not None and abs(before - START_PITCH) <= LAND_PITCH_TOL,
        f"pitch={before}",
    )
    checks.moved(s, Change(key="Landings", before="t0", after="tafter"), 1)
    checks.true(s, "tafter", "Alive")
    check_start_state(checks, s, "tafter")
    # TPS came on through its toggle command, so the toggle works after
    # the landing (operator 2026-11-20). Negative: the off order leaves TPS.
    print(f"{s} raw tpsOnOrders={checks.value(s, '', 'tpsOnOrders')}")
    checks.gt(s, "", "tpsOnOrders", 0)
    checks.false(s, "", "afterOffHidden")
    checks.false(s, "", "afterOffTps")
    checks.true(s, "", "afterOnTps")
    # The pod fall sound (operator 2026-11-20): one per drop, id valid.
    # Audibility is an operator check.
    checks.true(s, "tafter", "PodSoundValid")
    checks.moved(s, Change(key="PodSounds", before="t0", after="tafter"), 1)
    # The heavy touchdown impact (operator 2026-11-28): one per landing,
    # none at the death (negative). Audibility is an operator check.
    checks.true(s, "tafter", "LandSoundValid")
    checks.eq(s, "tdead", "LandSounds", checks.value(s, "t0", "LandSounds"))
    checks.moved(s, Change(key="LandSounds", before="t0", after="tafter"), 1)


SPOT_PICKS = 6 * 4 * 3 + 1 + 24  # lanes x rounds x pods, the depot spot, the depot picks (read before the hall case)
SPOT_SPACING_100 = 900  # c_POD_SPOT_SPACING
SPOT_HALL_100 = 1330  # c_POD_HALL_RADIUS 9.6 + c_POD_RADIUS 3.7
SPOT_DEPOT_CHEB = 3.0  # 4x4 pod square vs 2x2 depot: overlap below 3


def check_spot(checks: Checks) -> None:
    """Pod spots: 4x4 pathable, no ground units, spaced; a depot is avoided."""
    s = "drop_spot"
    checks.raw(s, "", ("raw", "ring", "none", "minGap100", "minDepot100"))
    _same_plus(checks, s, ("picks0", "picks"), SPOT_PICKS)
    _same_plus(checks, s, ("none0", "none"), 0)
    checks.true(s, "", "treeSet")
    # The second tree: its own actor.
    checks.true(s, "", "tree2Set")
    checks.eq(s, "", "blockedCells", 0)
    checks.eq(s, "", "units", 0)
    checks.at_least(s, "", "minGap100", SPOT_SPACING_100)
    # Negative: the depot blocks its cells; no pick overlaps it.
    checks.true(s, "", "depotValid")
    checks.gt(s, "", "depotCellsBlocked", 0)
    checks.false(s, "", "depotSpotFree")
    checks.eq(s, "", "onDepot", 0)
    checks.at_least(s, "", "minDepot100", int(SPOT_DEPOT_CHEB * 100))
    # Negative: a Command Center. Its legs alone block; no pick lands within
    # its drawn radius plus the pod radius (operator 2026-11-30).
    print(f"{s} raw minHall100={checks.value(s, '', 'minHall100')} noneHall={checks.value(s, '', 'noneHall')}")
    checks.true(s, "", "hallValid")
    checks.false(s, "", "hallSpotFree")
    checks.at_least(s, "", "minHall100", SPOT_HALL_100)
    _same_plus(checks, s, ("none0", "noneHall"), 0)
