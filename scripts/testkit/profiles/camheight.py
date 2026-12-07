"""Camera by unit height (R-TPS-90), the combat group `camheight`.

Each section is one bound unit. The target height and the arm scale with the
unit's measured height against Tosh: offset = 0.9 * h / h_tosh + 0.05 * h
(the lift, a share of the unit's height, operator 2026-12-07),
arm = 1.5 * h / h_tosh. The heights must equal the generator's.
Values are thousandths.
"""

from __future__ import annotations

import itertools

from hitvolumes import camera_heights, galaxy
from testkit.checks import Checks

from .bank_checks import _report

BASE_OFFSET = 0.9
LIFT_FRAC = 0.05  # c_SCOBA_CAMERA_TARGET_LIFT_FRAC, of the unit's height
TOSH_HEIGHT1000 = 930.5  # CAMERA_HEIGHT pin of ToshSCOBA (camera_heights.py)
BASE_ARM = 1.5
# FixedToInt truncates the thousandths; fixed math rounds at 1/4096.
TOL = 10
# The bank height against the generator's, thousandths.
HEIGHT_TOL = 2
# The engine distance blends and the collision clamp may shorten it.
DIST_TOL = 50
# Tosh's fixed offset and arm, the old 2.5 arm, and how far a value must
# stand off them to count as another (thousandths).
TOSH_OFFSET1000 = 900 + LIFT_FRAC * TOSH_HEIGHT1000
TOSH_ARM1000 = 1500
OLD_ARM1000 = 2500
APART1000 = 100
# The landed Viking's camera stands above this (thousandths).
LANDED_MIN1000 = 2000
# The full arm: the camera clamp gives no shorter distance (thousandths).
FULL_ARM1000 = 6000


def _want(height1000: float, ref1000: float, base: float) -> float:
    return base * 1000.0 * height1000 / ref1000


def _offset(height1000: float, ref1000: float) -> float:
    """The camera target offset: the scaled base plus the height share."""
    return _want(height1000, ref1000, BASE_OFFSET) + LIFT_FRAC * height1000


VIKING_ARM = 6000  # c_HERO_VIKING_CAM_DIST: the Viking keeps its own arm


def _unit(checks: Checks, section: str, unit_type: str, table: dict[str, float], arm_fixed: int | None = None) -> None:
    checks.eq(section, "", "type", unit_type)
    h = checks.num(section, "", "height1000")
    ref = checks.num(section, "", "ref1000")
    gen = table.get(unit_type)
    ok = h is not None and gen is not None and abs(h - gen * 1000.0) <= HEIGHT_TOL
    _report(checks, f"{section} height is the generated one", ok, f"bank={h} generated={gen}")
    if not h or not ref:
        _report(checks, f"{section} heights read", False, f"height={h} ref={ref}")
        return
    parts = checks.need_num(section, "", "parts1000")
    ground = checks.need_num(section, "", "groundZ1000")
    if parts is None or ground is None:
        return
    applied = checks.num(section, "", "applied1000")
    want = _offset(h, ref) + parts
    ok = applied is not None and abs(applied - want) <= TOL
    _report(checks, f"{section} target height", ok, f"applied={applied} want={want:.0f} parts={parts}")
    desired = checks.num(section, "", "desired1000")
    arm = _want(h, ref, BASE_ARM) if arm_fixed is None else float(arm_fixed)
    ok = desired is not None and abs(desired - arm) <= TOL
    _report(checks, f"{section} arm", ok, f"desired={desired} want={arm:.0f}")
    # Engine state: the camera distance reached the arm, or the clamp.
    engine = checks.num(section, "", "engineDist1000")
    safe = checks.num(section, "", "safeDist1000")
    goal = min(arm, safe) if safe is not None else arm
    ok = engine is not None and abs(engine - goal) <= DIST_TOL
    _report(checks, f"{section} engine distance", ok, f"engine={engine} goal={goal:.0f} safe={safe}")
    # The aim pick eye uses the same offset.
    pick = checks.num(section, "", "pickOz1000")
    ok = pick is not None and abs(pick - ground - _offset(h, ref)) <= TOL
    _report(checks, f"{section} pick eye height", ok, f"pick={pick} ground={ground}")


def check_camheight(checks: Checks) -> None:
    table = camera_heights.heights(galaxy.load_json())
    # Unit: a height is known only of a unit whose type has a row; none stands in.
    checks.true("cam_known", "", "heroKnown")
    checks.true("cam_known", "", "spawnKnown")
    checks.false("cam_known", "", "nullKnown")
    checks.false("cam_known", "", "rowlessKnown")
    checks.true("cam_known", "", "restoredKnown")
    # The row read is the generator's height of the spawned type (raw value recorded).
    spawned = round(table["Zergling"] * 1000)
    checks.between("cam_known", "", "spawnHeight1000", spawned - TOL, spawned + TOL)
    # Tosh keeps the old fixed values.
    _unit(checks, "cam_tosh", "ToshSCOBA", table)
    checks.between("cam_tosh", "", "applied1000", TOSH_OFFSET1000 - TOL, TOSH_OFFSET1000 + TOL)
    checks.between("cam_tosh", "", "desired1000", TOSH_ARM1000 - TOL, TOSH_ARM1000 + TOL)
    _unit(checks, "cam_kerrigan", "KerriganSCOBA", table)
    _unit(checks, "cam_scv", "SCV", table)
    # Negative: Kerrigan is not on Tosh's fixed values, nor the old 2.5 arm.
    applied = checks.num("cam_kerrigan", "", "applied1000")
    ok = applied is not None and applied > TOSH_OFFSET1000 + APART1000
    _report(checks, "cam_kerrigan not Tosh's fixed offset", ok, f"applied={applied}")
    desired = checks.num("cam_kerrigan", "", "desired1000")
    ok = desired is not None and abs(desired - OLD_ARM1000) > APART1000 and desired > TOSH_ARM1000 + APART1000
    _report(checks, "cam_kerrigan not the fixed 1.5 or 2.5 arm", ok, f"desired={desired}")
    # Viking: both forms by their own height, arm fixed at 6.
    _unit(checks, "cam_viking_air", "SCOBAVikingHero", table, VIKING_ARM)
    checks.eq("cam_viking_land", "", "typeBefore", "SCOBAVikingHero")
    _unit(checks, "cam_viking_land", "SCOBAVikingHeroAssault", table, VIKING_ARM)
    # Landed: no flight part left, and the base is the landed form's
    # (negative: not Tosh's offset, not sunk to the ground).
    checks.eq("cam_viking_land", "", "parts1000", 0)
    applied = checks.num("cam_viking_land", "", "applied1000")
    landed = table["SCOBAVikingHeroAssault"]
    want = 1000.0 * BASE_OFFSET * landed / table["ToshSCOBA"] + LIFT_FRAC * 1000.0 * landed
    ok = applied is not None and abs(applied - want) <= TOL and applied > LANDED_MIN1000
    _report(checks, "cam_viking_land camera at the landed height", ok, f"applied={applied} want={want:.0f}")


# Camera ground clamp (operator 2026-11-23): raw traces per game loop.
CLAMP_CASES = ("clamp_tps_sweep", "clamp_pnc_sweep", "clamp_tps_walk", "clamp_tps_up", "clamp_tps_free")
CLAMP_LOOPS = 48
SETTLE_FROM = 36  # the sweep holds its pitch from loop 33; 0.2 s more for the blend
SETTLE_TOL = 60  # 0.06: the blend and the 0.03 deadband


def _series(checks: Checks, section: str, key: str) -> list[int]:
    """A banked trace of ints. A missing trace records a failed check and reads as no values."""
    text = checks.need_text(section, "", key)
    return [] if text is None else [int(v) for v in text.split()]


def reversals(values: list[int], noise: int = 10) -> int:
    """Direction changes of a series, steps under noise ignored."""
    turns, last = 0, 0
    for a, b in itertools.pairwise(values):
        step = b - a
        if abs(step) <= noise:
            continue
        sign = 1 if step > 0 else -1
        if last and sign != last:
            turns += 1
        last = sign
    return turns


def print_clamp_raw(checks: Checks, section: str) -> None:
    """The raw traces of one clamp case, so a failure shows what the engine did."""
    print(f"{section} pitch x10: {_series(checks, section, 'pitches')}")
    tick_log = checks.value(section, "", "tickLog")
    print(f"{section} tick log (tick:safe/dist/pitch10/yaw/tx,ty,tz,ground): {tick_log}")
    raw = " ".join(
        f"{key}={checks.value(section, '', key)}"
        for key in ("pitch100", "desired1000", "height1000", "targetZ1000", "groundZ1000", "tps")
    )
    print(f"{section} raw: {raw}")


def check_clamp_case(checks: Checks, section: str) -> None:
    dist, safe, clear = (_series(checks, section, key) for key in ("dist", "safe", "clear"))
    print_clamp_raw(checks, section)
    print(f"{section} dist: {dist}")
    print(f"{section} safe: {safe}")
    print(f"{section} clear: {clear}")
    below = sum(1 for c in clear if c < 0)
    print(f"{section} dist reversals={reversals(dist)} safe reversals={reversals(safe)} eye below ground={below}")
    _report(checks, f"{section} traced", len(dist) == len(safe) == len(clear) == CLAMP_LOOPS, f"n={len(dist)}")
    if len(dist) != CLAMP_LOOPS:
        return
    # Engine state: the eye never under the ground (the bounce dipped it
    # to -0.43, run combat/20261123-144957).
    low = min(clear)
    _report(checks, f"{section} eye stays above the ground", low >= 0, f"min clear1000={low}")
    # Once the pitch holds: no bounce, and the distance settles on the clamp.
    tail = dist[SETTLE_FROM:]
    turns = reversals(tail)
    _report(checks, f"{section} distance settles, no bounce", turns == 0, f"reversals={turns} tail={tail}")
    last = safe[-1]
    _report(
        checks,
        f"{section} distance at the clamp",
        abs(dist[-1] - min(last, FULL_ARM1000)) <= SETTLE_TOL,
        f"dist={dist[-1]} safe={last}",
    )


def check_camclamp(checks: Checks) -> None:
    for section in CLAMP_CASES:
        check_clamp_case(checks, section)
    # The negative case: clear of the ground, the full arm.
    checks.eq("clamp_tps_free", "", "desired1000", FULL_ARM1000)
    free = _series(checks, "clamp_tps_free", "safe")
    lowest = min(free) if free else None
    _report(checks, "clamp_tps_free no clamp", lowest == FULL_ARM1000, f"min safe={lowest}")
    # The sweeps reach the ground: the clamp must act (else the test proves nothing).
    for section in ("clamp_tps_sweep", "clamp_pnc_sweep"):
        safe = _series(checks, section, "safe")
        lowest = min(safe) if safe else None
        _report(checks, f"{section} clamp acts", lowest is not None and lowest < FULL_ARM1000, f"min safe={lowest}")
