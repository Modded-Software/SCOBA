"""bullettime group `dof` (REQ-CAMERA-DOF R-DOF-10, operator 2026-12-16).
Harness: testkit/galaxy/bullet/bullettime_dof.galaxy. The values are the
ones gf_CameraDofApply sends; how the blur looks is an operator check."""

from __future__ import annotations

from testkit.checks import Checks
from testkit.profiles.bank_checks import _report

RAW = ("arm100", "bt100", "near100", "far100", "focus100", "nearEnd100", "farStart100", "btOn", "aim", "radial")
NEAR_X100 = 150  # c_BT_DOF_NEAR 1.5
NEAR_END_X100 = 180  # the aim near end 1.8
FOCUS_PAST_X100 = 200  # the focus 2 past the hero: the near blur covers him
FAR_START_X100 = 3000  # far blur only from 30 past the focus
TOL_X100 = 5


def _focus_past(checks: Checks, s: str, past: int) -> None:
    arm = checks.whole(s, "", "arm100")
    focus = checks.whole(s, "", "focus100")
    ok = arm is not None and focus is not None and abs(focus - arm - past) <= TOL_X100
    _report(checks, f"{s} focus {past / 100} past the hero", ok, f"arm={arm} focus={focus}")


def check_dof(checks: Checks) -> None:
    for s in ("bd_off", "bd_mid", "bd_late", "bd_on", "bd_out", "bd_back"):
        checks.raw(s, "", RAW)
        checks.false(s, "", "aim")
        checks.false(s, "", "radial")
    # Off: no bullet time blur; the focus is on the hero.
    checks.eq("bd_off", "", "bt100", 0)
    _focus_past(checks, "bd_off", 0)
    # Operator 2026-12-16: over 2 s, eased. Half way about half (smoothstep
    # 0.5); at the 1.5 s speed ramp end still coming in (0.84, the old
    # ramp would be at 1); going out half way about half.
    checks.between("bd_mid", "", "bt100", 35, 65)
    checks.between("bd_late", "", "bt100", 65, 97)
    checks.between("bd_out", "", "bt100", 35, 65)
    s = "bd_on"
    checks.true(s, "", "btOn")
    checks.eq(s, "", "bt100", 100)
    checks.eq(s, "", "near100", NEAR_X100)
    checks.eq(s, "", "nearEnd100", NEAR_END_X100)
    _focus_past(checks, s, FOCUS_PAST_X100)
    # Negative: the far blur leaves the scene sharp up to 30 past the focus.
    checks.between(s, "", "farStart100", FAR_START_X100 - TOL_X100, FAR_START_X100 + TOL_X100)
    # Off again: back to the plain DOF.
    s = "bd_back"
    checks.false(s, "", "btOn")
    checks.eq(s, "", "bt100", 0)
    _focus_past(checks, s, 0)
    _same_far(checks)


def _same_far(checks: Checks) -> None:
    before = checks.whole("bd_off", "", "farStart100")
    after = checks.whole("bd_back", "", "farStart100")
    ok = before is not None and after is not None and abs(before - after) <= TOL_X100
    _report(checks, "bd_back far start as before bullet time", ok, f"off={before} back={after}")
