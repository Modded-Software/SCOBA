"""Dedicated 10-second aim pitch playtest profile."""

from __future__ import annotations

import time
from pathlib import Path

import workpaths
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .registry import PROFILE_BANKS, profile_output

ROOT = project_root()
BOTTOM_MAX = 400  # ms on the pitch clock at the bottom of the range
TOP_MIN = 9590  # ms on the pitch clock at the top of the 10 s range
PITCH_REST = -13  # c_ANIM_AIM_PITCH_REST, whole degrees


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="pitch",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("pitch"),
        bank_names=PROFILE_BANKS["pitch"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "pitch.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/pitch/common",
            "scripts/test/pitch/pitch",
        ),
        init_calls=("gt_PitchTest_Init();",),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    time.sleep(2.0)
    ctx.frames.capture("pitch_entry")
    time.sleep(2.0)
    ctx.frames.capture("pitch_down")
    time.sleep(2.0)
    ctx.frames.capture("pitch_mid")
    time.sleep(2.0)
    ctx.frames.capture("pitch_up")
    time.sleep(2.0)
    ctx.frames.capture("pitch_hold")
    time.sleep(3.0)
    ctx.frames.capture("pitch_entry70")
    time.sleep(2.0)
    ctx.frames.capture("pitch_down70")
    time.sleep(2.0)
    ctx.frames.capture("pitch_up70")
    time.sleep(2.0)


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    for tag in ("entry", "down", "mid", "up", "hold"):
        checks.raw("pitch", tag, ("Camera", "Rest", "Time"))
    checks.eq("meta", "", "done", 1)
    checks.eq("meta", "", "profile", "pitch")
    checks.between("pitch", "", "midCamera", 25, 35)
    times = checks.nums("pitch", [("", "downTime"), ("", "midTime"), ("", "upTime")])
    detail = f"down, mid, up={times}"
    checks.report("pitch", "direction", times is not None and times[0] < times[1] < times[2], detail)
    full = times is not None and times[0] <= BOTTOM_MAX and times[2] >= TOP_MIN
    checks.report("pitch", "full range", full, detail)
    # Negative case: a camera entered at 70 still rests at the fixed pitch.
    checks.eq("pitch", "", "entry70Rest", PITCH_REST)
    checks.at_most("pitch", "", "down70Time", BOTTOM_MAX)
    checks.at_least("pitch", "", "up70Time", TOP_MIN)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="pitch",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("pitch"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["pitch"],
        ready_section="pitch",
        ready_key="Ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
