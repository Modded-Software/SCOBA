"""TPS motion test profile."""

from __future__ import annotations

import itertools
import time
from math import hypot
from pathlib import Path

import workpaths
from project_root import project_root
from testkit import input_driver
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.framelog import ProbeFrame, parse_section, probe_frames
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .registry import PROFILE_BANKS, profile_output

ROOT = project_root()
MOVE_MIN = 10  # x + y the hero walks per held key
LOWER_LATERAL = 2  # lower state: strafe
WALK_MS = (5000, 15000)  # W held, after the start
LATERAL_MS = (16000, 21000)  # D held
IDLE_ORDERS_MAX = 1
BROKEN_SHOWN = 5


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="motion",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("motion"),
        bank_names=PROFILE_BANKS["motion"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "motion.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/motion/common",
            "scripts/test/motion/motion",
        ),
        init_calls=("gt_MotionTest_Init();",),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    input_driver.focus()
    time.sleep(0.2)
    input_driver.key_down("w")
    try:
        time.sleep(5.0)
        ctx.frames.sample("motion_aim_gait", 8, 0.12)
        ctx.frames.capture("motion_aim_walk")
        time.sleep(5.0)
        ctx.frames.capture("motion_aim_walk")
        time.sleep(5.0)
    finally:
        input_driver.focus()
        input_driver.key_up("w")
        input_driver.key_down("d")
    try:
        time.sleep(5.0)
    finally:
        input_driver.focus()
        input_driver.key_up("d")


def _moved(checks: Checks, name: str, before: tuple[str, str], after: tuple[str, str]) -> None:
    """The hero moved at least MOVE_MIN (x + y) from one snapshot to the next. A missing position fails."""
    a = (checks.num(*before, "HeroX"), checks.num(*before, "HeroY"))
    b = (checks.num(*after, "HeroX"), checks.num(*after, "HeroY"))
    ax, ay = a
    bx, by = b
    d = None if ax is None or ay is None or bx is None or by is None else abs(bx - ax) + abs(by - ay)
    checks.report(name, "displacement", d is not None and d >= MOVE_MIN, f"from={a} to={b} d={d} want>={MOVE_MIN}")


def _frame_ids(checks: Checks, name: str, rows: list[ProbeFrame]) -> None:
    """The lower clip advanced: more than one queried frame id, each inside the clip's frame count."""
    ids = [f.lfid for f in rows if f.lfid >= 0]
    spans = [f.lframes for f in rows if f.lframes > 0]
    in_range = bool(spans) and all(frame < max(spans) for frame in ids)
    ok = bool(rows) and len(set(ids)) > 1 and in_range
    checks.report(name, "frame ids", ok, f"count={len(ids)} unique={len(set(ids))} in_range={in_range}")


def _walk(checks: Checks, walking: list[ProbeFrame]) -> None:
    dips = sum(hypot(b.xf - a.xf, b.yf - a.yf) == 0 for a, b in itertools.pairwise(walking))
    checks.report("motion_walk", "zero dips", bool(walking) and dips == 0, f"got={dips} want=0 rows={len(walking)}")
    idle_orders = sum(f.orders == 0 for f in walking)
    checks.report("motion_walk", "idle orders", idle_orders <= IDLE_ORDERS_MAX, f"got={idle_orders} want<=1")


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.eq("meta", "", "profile", "motion")
    checks.eq("motion_start", "t0000", "TpsMode", 1)
    checks.eq("motion_move", "t15000", "TpsMode", 1)
    checks.eq("motion_start", "t0000", "AimActive", 1)
    checks.eq("motion_move", "t15000", "AimActive", 1)
    _moved(checks, "motion_move", ("motion_start", "t0000"), ("motion_move", "t15000"))
    checks.eq("motion_lateral", "t20000", "AimActive", 1)
    checks.eq("motion_lateral", "t20000", "LowerState", LOWER_LATERAL)
    _moved(checks, "motion_lateral", ("motion_move", "t15000"), ("motion_lateral", "t20000"))
    section = ctx.frame_data.get("frames", {})
    others = [r for r in parse_section(section) if r["player"] != 1]
    hero, broken = probe_frames(section, 1)
    print(f"motion_frames: hero={len(hero)} other={len(others)}")
    raw_keys = ("LowerState", "KeyForward", "InputHeld", "InputHolds", "SceneOwners")
    checks.raw("motion_start", "t0000", raw_keys)
    checks.raw("motion_move", "t15000", raw_keys)
    checks.raw("motion_lateral", "t20000", raw_keys)
    checks.report("motion_frames", "rows have every probe field", not broken, f"broken={broken[:BROKEN_SHOWN]}")
    checks.report("motion_other_model_frames", "present", bool(others), f"rows={len(others)}")
    aiming = [f for f in hero if f.action == 1 and f.aim == 1]
    walking = [f for f in aiming if f.fwd == 1 and WALK_MS[0] <= f.ms <= WALK_MS[1]]
    lower_frames = [f.lframe for f in walking if f.lframe >= 0]
    print(f"motion_lower_frames: count={len(lower_frames)} unique={len(set(lower_frames))}")
    _frame_ids(checks, "motion_lower", walking)
    lateral = [f for f in aiming if f.lo == LOWER_LATERAL and LATERAL_MS[0] <= f.ms <= LATERAL_MS[1]]
    _frame_ids(checks, "motion_lateral", lateral)
    _walk(checks, walking)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="motion",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("motion"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["motion"],
        ready_section="motion_start",
        ready_key="MotionReady",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
