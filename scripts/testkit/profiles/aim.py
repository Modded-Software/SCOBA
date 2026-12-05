"""Aim test profile."""

from __future__ import annotations

import time
from math import atan2, degrees
from pathlib import Path

from pydantic import BaseModel, ConfigDict

import workpaths
from project_root import project_root
from testkit import input_driver
from testkit.bank import BankData, LogRecord, poll_bank
from testkit.checks import Checks
from testkit.framelog import parse_section
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .bank_checks import _report
from .registry import PROFILE_BANKS, profile_output

ROOT = project_root()
AIM_LEG_CROP = (0.30, 0.45, 0.70, 0.90)
AIM_FRAME_MIN_CHANGED = 500
AIM_STOP_MIN_CHANGED = 100
AIM_IDLE_MIN_CHANGED = 100
REAL_KEYS_TIMEOUT_S = 90.0
POLL_S = 0.1
# Facing off the camera yaw and travel off the wanted heading, degrees.
DIR_FACING_TOL, DIR_TRAVEL_TOL = 20, 25
REAL_FACING_TOL, REAL_TRAVEL_TOL = 25, 30
# Squared hero travel below which the hero did not move.
MIN_STEP_SQ = 4
# Lower states: 1 idle, 2 walk, 4 and 5 turn in place.
LOWER_IDLE, LOWER_WALK, LOWER_TURNS = 1, 2, (4, 5)
WALK_FRAMES, IDLE_FRAMES = 3, 2
HERO = 1
# Scripted direction tags: AimDir index, clip token, heading off the camera yaw.
DIRECTIONS = (
    ("d0", 0, "Forward", 0.0),
    ("d1", 1, "Forward,Left", 45.0),
    ("d2", 2, "Left", 90.0),
    ("d3", 3, "Back,Left", 135.0),
    ("d4", 4, "Back", 180.0),
    ("d5", 5, "Back,Right", -135.0),
    ("d6", 6, "Right", -90.0),
    ("d7", 7, "Forward,Right", -45.0),
)
# Real key tags: keys held, heading off the camera yaw.
REAL_KEYS = (
    ("k0", ("w",), 0.0),
    ("k1", ("w", "a"), 45.0),
    ("k2", ("a",), 90.0),
    ("k3", ("s", "a"), 135.0),
    ("k4", ("s",), 180.0),
    ("k5", ("s", "d"), -135.0),
    ("k6", ("d",), -90.0),
    ("k7", ("w", "d"), -45.0),
)


class Heading(BaseModel):
    """One heading case: the hero faces the camera yaw and travels at `offset` off it."""

    model_config = ConfigDict(frozen=True)

    section: str
    tag: str
    offset: float
    facing_tol: int
    travel_tol: int


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="aim",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("aim"),
        bank_names=PROFILE_BANKS["aim"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "aim.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/aim/common",
            "scripts/test/aim/aim",
        ),
        init_calls=("gt_AimTest_Init();",),
    )


def _release_keys() -> None:
    for key in ("w", "a", "s", "d"):
        input_driver.key_up(key)


def _wait_realkeys_ready(docs: Path, timeout_s: float) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        data = poll_bank(docs, "SCOBAAIMTEST", "aim real keys")
        if data is not None and data.get("aim_realkeys", {}).get("Ready") == 1:
            return True
        time.sleep(POLL_S)
    return False


def on_ready(ctx: TestContext, data: BankData) -> None:
    input_driver.focus()
    _release_keys()
    time.sleep(0.2)
    time.sleep(0.25)
    ctx.frames.capture("aim_idle_lower")
    time.sleep(0.25)
    ctx.frames.capture("aim_idle_lower")
    time.sleep(1.5)
    ctx.frames.capture("aim_walk")
    time.sleep(0.3)
    ctx.frames.capture("aim_walk")
    time.sleep(0.3)
    ctx.frames.capture("aim_walk")
    time.sleep(4.0)
    ctx.frames.capture("aim_stop")

    docs = workpaths.path("SC2_DOCUMENTS")
    if not _wait_realkeys_ready(docs, REAL_KEYS_TIMEOUT_S):
        ctx.errors.append("real key phase did not start")
        return
    time.sleep(3.0)
    for _, keys, _ in REAL_KEYS:
        input_driver.focus()
        _release_keys()
        for key in keys:
            input_driver.key_down(key)
        time.sleep(1.0)
        _release_keys()
        time.sleep(0.2)


def _clip_has(checks: Checks, section: str, tag: str, token: str) -> None:
    clip = checks.need_text(section, tag, "AimClip")
    if clip is not None:
        _report(checks, f"{section} {tag} clip", token in clip, f"got={clip} want={token}")


def _wrap(angle: float) -> float:
    """The angle in -180..180."""
    return (angle + 180) % 360 - 180


def _heading(checks: Checks, case: Heading) -> None:
    """Facing on the camera yaw, travel at the wanted heading. A missing value fails."""
    name = f"{case.section} {case.tag}"
    got = checks.nums(
        case.section,
        [(case.tag, "CameraYaw"), (case.tag, "UnitFacing"), (case.tag, "HeroX"), (case.tag, "HeroY")],
    )
    start = checks.nums(f"{case.section}_start", [(case.tag, "HeroX"), (case.tag, "HeroY")])
    if got is None or start is None:
        _report(checks, f"{name} heading", False, f"yaw, facing or position missing: got={got} start={start}")
        return
    yaw, facing, end_x, end_y = (int(value) for value in got)
    start_x, start_y = (int(value) for value in start)
    delta = _wrap(facing - yaw)
    _report(checks, f"{name} facing", abs(delta) <= case.facing_tol, f"delta={delta}")
    dx, dy = end_x - start_x, end_y - start_y
    if dx * dx + dy * dy < MIN_STEP_SQ:
        _report(checks, f"{name} displacement", False, f"got=({dx},{dy})")
        return
    travel = degrees(atan2(dy, dx))
    expected = _wrap(yaw + case.offset)
    off = _wrap(travel - expected)
    ok = abs(off) <= case.travel_tol
    _report(checks, f"{name} travel", ok, f"got={travel:.1f} want={expected:.1f} delta={off:.1f}")


def _states(checks: Checks) -> None:
    checks.eq("aim_enter", "t0200", "AimActive", 1)
    checks.eq("aim_enter", "t0200", "CursorVisible", 1)
    checks.between("aim_enter", "t0200", "UpperState", 3, 5)
    checks.eq("aim_enter", "t0200", "LowerState", 1)
    checks.eq("aim_idle", "t0700", "AimActive", 1)
    checks.eq("aim_idle", "t0700", "LowerState", 1)
    checks.eq("aim_hold", "t1700", "AimActive", 1)
    checks.eq("aim_hold", "t1700", "UpperState", 4)
    checks.eq("aim_settle", "t1500", "LowerState", 1)
    checks.eq("aim_enemy", "t0000", "AimCursorTarget", 1)
    checks.eq("aim_enemy", "t0000", "CursorVisible", 1)
    checks.eq("aim_walk", "t0000", "AimActive", 1)
    checks.eq("aim_walk", "t2500", "AimActive", 1)
    checks.eq("aim_walk", "t1500", "LowerState", 2)
    checks.eq("aim_walk", "t1800", "LowerState", 2)
    checks.eq("aim_stop", "t2500", "LowerState", 1)
    checks.eq("aim_stop", "t2750", "LowerState", 1)
    checks.eq("aim_turn_left", "t0080", "LowerState", 4)
    checks.eq("aim_turn_right", "t0080", "LowerState", 5)
    _clip_has(checks, "aim_turn_left", "t0080", "Stand,Left")
    _clip_has(checks, "aim_turn_right", "t0080", "Stand,Right")
    checks.eq("aim_release", "t0500", "AimActive", 0)
    for key in ("Auto", "Stand"):
        checks.eq("aim_enter", "t0200", key, checks.value("aim_release", "t0500", key))
    for key in ("Root", "MoveSuppressed"):
        checks.eq("aim_enter", "t0200", key, checks.value("aim_idle", "t0700", key))


def _headings(checks: Checks) -> None:
    for tag, index, token, offset in DIRECTIONS:
        checks.eq("aim_dir", tag, "AimDir", index)
        _clip_has(checks, "aim_dir", tag, token)
        case = Heading(section="aim_dir", tag=tag, offset=offset, facing_tol=DIR_FACING_TOL, travel_tol=DIR_TRAVEL_TOL)
        _heading(checks, case)
    for tag, _, offset in REAL_KEYS:
        case = Heading(
            section="aim_realkeys", tag=tag, offset=offset, facing_tol=REAL_FACING_TOL, travel_tol=REAL_TRAVEL_TOL
        )
        _heading(checks, case)


def _field(record: LogRecord, name: str) -> int | None:
    """A number of a frame log line; None when the line lacks it or holds text."""
    got = record.get(name)
    return got if isinstance(got, int) else None


def _aiming(frames: list[LogRecord], lower: tuple[int, ...]) -> list[LogRecord]:
    """The hero's frame lines while aiming, with a lower state in `lower`."""
    return [
        record
        for record in frames
        if record["player"] == HERO and _field(record, "aim") == 1 and _field(record, "lo") in lower
    ]


def _ids(records: list[LogRecord], name: str, least: int) -> list[int]:
    """The values of `name` that are at least `least`; lines without one are left out."""
    return [got for record in records if (got := _field(record, name)) is not None and got >= least]


def _frame_log(ctx: TestContext, checks: Checks) -> None:
    """The frame and animation logs: lower clip plays while walking, upper holds, no turn upper start."""
    frames = parse_section(ctx.frame_data.get("frames", {}))
    lower_ids = _ids(_aiming(frames, (LOWER_WALK,)), "lfid", 0)
    unique = len(set(lower_ids))
    _report(checks, "aim_lower_moving", unique > 1, f"count={len(lower_ids)} unique={unique}")
    upper_ids = _ids(_aiming(frames, (LOWER_IDLE,)), "ufid", 1)
    unique = len(set(upper_ids))
    _report(
        checks, "aim_upper_held", unique == 1, f"count={len(upper_ids)} unique={unique} frames={sorted(set(upper_ids))}"
    )
    played = _ids(_aiming(frames, LOWER_TURNS), "lplayed", 0)
    unique = len(set(played))
    _report(checks, "aim_turn_lower", unique > 1, f"count={len(played)} unique={unique}")
    events = ctx.anim_data.get("events", {}).values()
    starts = sum(1 for text in events if "kind=upper_start" in str(text) and "clip=Turn" in str(text))
    _report(checks, "aim upper_start turn count", starts == 0, f"got={starts} want=0")


def _frame_diffs(ctx: TestContext, checks: Checks) -> None:
    """Screenshot differences of the legs. Pre-existing; AGENTS.md bars screenshots as proof of behavior."""
    walk = [path for path in ctx.frames.captured if path.name.startswith("aim_walk-")]
    stop = next((path for path in ctx.frames.captured if path.name.startswith("aim_stop-")), None)
    idle_lower = [path for path in ctx.frames.captured if path.name.startswith("aim_idle_lower-")]
    if len(walk) >= WALK_FRAMES:
        checks.frame_diff("aim_walk", walk[0], walk[1], AIM_LEG_CROP, AIM_FRAME_MIN_CHANGED)
        checks.frame_diff("aim_walk", walk[1], walk[2], AIM_LEG_CROP, AIM_FRAME_MIN_CHANGED)
    else:
        _report(checks, "aim_walk frames", False, f"got={len(walk)} want>={WALK_FRAMES}")
    if stop is not None and walk:
        checks.frame_diff("aim_stop", walk[-1], stop, AIM_LEG_CROP, AIM_STOP_MIN_CHANGED)
    else:
        _report(checks, "aim_stop frame", False, "missing")
    if len(idle_lower) >= IDLE_FRAMES:
        checks.frame_diff("aim_idle_lower", idle_lower[0], idle_lower[1], AIM_LEG_CROP, AIM_IDLE_MIN_CHANGED)
    else:
        _report(checks, "aim idle lower frames", False, f"got={len(idle_lower)} want>={IDLE_FRAMES}")


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:

    checks.eq("meta", "", "done", 1)
    checks.eq("meta", "", "profile", "aim")
    _states(checks)
    _headings(checks)
    _frame_log(ctx, checks)
    _frame_diffs(ctx, checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="aim",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("aim"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["aim"],
        ready_section="aim_walk",
        ready_key="AimVisualReady",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
