"""10-second aim freeze playtest profile."""

from __future__ import annotations

import itertools
import time
from pathlib import Path

import workpaths
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.framelog import ProbeFrame, probe_frames
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .registry import PROFILE_BANKS, profile_output

ROOT = project_root()
PITCH_TIME_MS = 10000.0
PITCH_STEPS = 99
STATIC_FRAME_MS = 100
PITCH_MIN = -95.0
PITCH_MAX = 50.0
PITCH_REST = -13.0
STEP_TOL = 1  # clip steps off by one pass
LEN_TOL_MS = 2
SHOW = 5  # mismatches printed per check
CLIP_PARTS = 2  # "Ready,<step>"


def expected_step(camera_deg: float) -> int:
    aim = PITCH_REST - camera_deg
    ratio = max(0.0, min(1.0, (aim - PITCH_MIN) / (PITCH_MAX - PITCH_MIN)))
    return max(1, min(PITCH_STEPS, round(ratio * (PITCH_STEPS - 1)) + 1))


def clip_step(text: str) -> int | None:
    parts = text.split(",")
    if len(parts) != CLIP_PARTS or parts[0] != "Ready":
        return None
    if not parts[1].isdigit():
        return None
    return int(parts[1])


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="aimfreeze",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("aimfreeze"),
        bank_names=PROFILE_BANKS["aimfreeze"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "aimfreeze.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/aimfreeze/common",
            "scripts/test/aimfreeze/aimfreeze",
        ),
        init_calls=("gt_AimFreezeTest_Init();",),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    time.sleep(1.5)
    ctx.frames.capture("aimfreeze_hold1")
    time.sleep(1.0)
    ctx.frames.capture("aimfreeze_hold2")
    time.sleep(0.5)
    ctx.frames.capture("aimfreeze_move1")


def _frames(ctx: TestContext, checks: Checks) -> list[ProbeFrame]:
    """Player-1 frame rows; a row without a needed field is a FAIL, not a zero."""
    frames, broken = probe_frames(ctx.frame_data.get("frames", {}), 1)
    checks.report("frames", "rows have every probe field", not broken, f"broken={broken[:SHOW]}")
    return frames


def _steps(frames: list[ProbeFrame]) -> list[int]:
    return sorted({step for step in (clip_step(f.uclip) for f in frames) if step is not None})


def _animation(checks: Checks, rows: list[ProbeFrame]) -> None:
    bad_clip = [(f.ms, clip_step(f.uclip), expected_step(f.pitch)) for f in rows]
    bad_clip = [bad for bad in bad_clip if bad[1] is None or abs(bad[1] - bad[2]) > STEP_TOL]
    bad_len = [(f.ms, f.ulen) for f in rows if abs(f.ulen - STATIC_FRAME_MS) > LEN_TOL_MS]
    detail = f"bad_clip={len(bad_clip)} {bad_clip[:SHOW]} bad_len={len(bad_len)} {bad_len[:SHOW]}"
    checks.report("freeze", "correct animation", bool(rows) and not bad_clip and not bad_len, detail)


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.eq("meta", "", "profile", "aimfreeze")
    window = checks.nums("freeze", [("", "hold1At"), ("", "hold2At"), ("", "move1At"), ("", "move2At")])
    frames = _frames(ctx, checks)
    if window is None:
        checks.report("freeze", "window times banked", ok=False, detail="hold1At, hold2At, move1At, move2At")
        return
    hold1_at, hold2_at, move1_at, move2_at = window
    rows = [f for f in frames if hold1_at <= f.ms <= move2_at]
    hold_steps = _steps([f for f in rows if f.ms <= hold2_at])
    move_steps = _steps([f for f in rows if f.ms >= move1_at])
    print(f"freeze animation: hold={hold_steps} move={move_steps} rows={len(rows)}")
    _animation(checks, rows)
    # Same pitch on two neighbouring frames must keep the same clip.
    stable = all(a.uclip == b.uclip for a, b in itertools.pairwise(rows) if a.pitch == b.pitch)
    changed = bool(move_steps) and bool(hold_steps) and move_steps != hold_steps
    checks.report("freeze", "camera frame held and changed", stable and changed, f"stable={stable} changed={changed}")


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="aimfreeze",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("aimfreeze"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["aimfreeze"],
        ready_section="freeze",
        ready_key="Ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
