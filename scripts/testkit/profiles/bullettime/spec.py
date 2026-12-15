"""Bullet time profile (REQ-BULLET-TIME): real ` presses from the host.

One press: the game speed ramps to Slower over 1.5 real seconds and the
vinyl swoosh plays. The next press ramps back to Normal with the reversed
vinyl swoosh. Harness: testkit/galaxy/bullet/bullettime.galaxy. The sound
itself is an operator check.
"""

from __future__ import annotations

import time
from pathlib import Path

import workpaths
from project_root import project_root
from testkit import input_driver
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.profiles.bank_checks import _report
from testkit.profiles.registry import PROFILE_BANKS, profile_output
from testkit.runner import TestContext, TestRunSpec

ROOT = project_root()
TAP_S = 0.12
RAMP_S = 3.0
RAMP_MS = (1200, 2000)
SLOWER = 0
FASTER = 2
ON_LOG = "2 1 1 0 "
OFF_LOG = "0 1 1 2 "


def _tap(key: str) -> None:
    input_driver.key_edge(key, True)
    try:
        time.sleep(TAP_S)
    finally:
        input_driver.key_edge(key, False)


def on_ready(ctx: TestContext, data: BankData) -> None:
    if data.get("bt_start", {}).get("waiting") != 1:
        return
    input_driver.focus()
    time.sleep(0.3)
    _tap("grave")
    # The harness measures the slowdown for 1 s after the bt_on snap.
    time.sleep(4.5)
    _tap("grave")
    # After the harness snaps bt_first: the second round.
    time.sleep(3.5)
    _tap("grave")
    time.sleep(RAMP_S)
    _tap("grave")
    time.sleep(RAMP_S)


def _ramp_ms(checks: Checks, s: str) -> None:
    got = checks.num(s, "t", "RampMs")
    _report(checks, f"{s} ramp takes 1.5 s", got is not None and RAMP_MS[0] <= got <= RAMP_MS[1], f"ms={got}")


def check_on(checks: Checks) -> None:
    s = "bt_on"
    checks.raw(s, "t", ("Speed", "SpeedLog", "On", "Presses", "TogglesOn", "VinylOn", "RampMs"))
    checks.true(s, "t", "On")
    checks.eq(s, "t", "Speed", SLOWER)
    checks.eq(s, "t", "Presses", 1)
    checks.eq(s, "t", "TogglesOn", 1)
    checks.eq(s, "t", "VinylOn", 1)
    checks.eq(s, "t", "SpeedLog", ON_LOG)
    checks.true(s, "t", "Locked")
    _ramp_ms(checks, s)
    # The engine really slows: 0.6 s of game time in 1 s of real time.
    checks.raw(s, "t", ("GameMs", "RealMs", "Locked"))
    checks.between(s, "t", "GameMs", 450, 750)
    checks.between(s, "t", "RealMs", 850, 1250)


def check_first(checks: Checks) -> None:
    s = "bt_first"
    checks.raw(s, "t", ("Speed", "SpeedLog", "On", "Presses", "TogglesOff", "VinylOff", "RampMs"))
    checks.false(s, "t", "On")
    checks.eq(s, "t", "Speed", FASTER)
    checks.eq(s, "t", "Presses", 2)
    checks.eq(s, "t", "TogglesOff", 1)
    checks.eq(s, "t", "VinylOff", 1)
    checks.eq(s, "t", "SpeedLog", OFF_LOG)
    _ramp_ms(checks, s)


def check_again(checks: Checks) -> None:
    s = "bt_again"
    checks.raw(s, "t", ("Speed", "On", "Presses", "TogglesOn", "TogglesOff", "VinylOn", "VinylOff"))
    checks.eq(s, "t", "TogglesOn", 2)
    checks.eq(s, "t", "TogglesOff", 2)
    checks.eq(s, "t", "VinylOn", 2)
    checks.eq(s, "t", "VinylOff", 2)
    checks.eq(s, "t", "Presses", 4)
    checks.false(s, "t", "On")
    checks.eq(s, "t", "Speed", FASTER)
    # Back at Normal: 1.0 s of game time in 1 s of real time.
    checks.raw(s, "t", ("GameMs", "RealMs", "Locked"))
    checks.between(s, "t", "GameMs", 800, 1150)
    checks.between(s, "t", "RealMs", 850, 1250)
    checks.true(s, "t", "Locked")


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="bullettime",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("bullettime"),
        bank_names=PROFILE_BANKS["bullettime"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "bullet" / "bullettime.galaxy",
        ),
        galaxy_includes=("scripts/test/bullettime/common", "scripts/test/bullettime/bullettime"),
        init_calls=("gt_BtTest_Init();",),
    )


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    check_on(checks)
    check_first(checks)
    check_again(checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="bullettime",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("bullettime"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["bullettime"],
        ready_section="bt_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
