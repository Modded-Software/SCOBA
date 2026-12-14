"""Hero drop profile (REQ-HERO-DROP).

Every check reads the test bank: alive state, life, level and XP, position,
unit height, camera target and the applied camera height offset. How the
pod looks and sounds is an operator check.
"""

from __future__ import annotations

import itertools
import math
import os
from pathlib import Path

import workpaths
from hitvolumes import pod_birth
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Change, Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .bank_checks import _report
from .herodrop_parts.herodrop_cycles import (
    ESCORT_PODS_MAX,
    check_alive,
    check_far,
    check_loop,
    check_seat2,
    follow_drop,
    follow_raw,
    scene_on,
)
from .herodrop_parts.herodrop_idle import check_idle
from .herodrop_parts.herodrop_land import check_land, check_spot, check_start_state
from .herodrop_parts.herodrop_medic import check_medic
from .herodrop_parts.herodrop_scenery import check_escort, check_scenery
from .herodrop_parts.herodrop_zoom import (
    ARM_MAX_MS,
    ARM_TOL_100,
    CAM_DISTANCE,
    CAM_ON_TARGET_100,
    CAM_PITCH,
    CAM_SIDE,
    CAM_YAW,
    FALL_MS,
    LAND_MS,
    LOOP_MS,
    PHASE_ARM,
    PHASES,
    ROOT_TOL_100,
    UNIT_GROUND_H100,
    YAW_TOL,
    ZOOM_LENGTH,
    _yaw_off,
    zoom_armed,
    zoom_follow,
)
from .registry import PROFILE_BANKS, profile_output

ROOT = project_root()
# One group per scenario (herodrop.galaxy). Only "wave" fires the real wave.
GROUPS = ("main", "land", "alive", "loop", "seat2", "leave", "wave", "spot", "scenery", "escort", "medic", "idle")
YAW_OFF_BEFORE = 10.0  # degrees: the yaw before the drop stands this far off the drop yaw
FACING_TOL = 1.0  # degrees
FALL_ROWS = 20  # fall loops traced, at least
CAM_STEP_100 = 20  # x100: a camera arm or height step up by more = grows
ZOOM_STILL_YAW = 135.0  # the yaw the drop_main scenario sets before the drop


class UnknownGroup(SystemExit):
    """SC2_TEST_GROUP names no herodrop group."""

    def __init__(self, group: str) -> None:
        super().__init__(f"unknown herodrop group: {group}; choose all or one of {', '.join(GROUPS)}")


def _deg(raw100: float | None) -> float | None:
    """A banked x100 angle in degrees; None stays None."""
    return None if raw100 is None else raw100 / 100.0


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def aim(ms: float, px: float, py: float, facing: float, side: float = CAM_SIDE) -> tuple[float, float, float]:
    """Drop camera target x, y and arm (x100) at ms (SPEC-HERO-DROP 3):
    the look ray through the root meets the ground, then the side arm to
    the right of the travel."""
    wx, wy, wz = pod_birth.world(ms, facing)
    z = max(wz, 0.0)
    p = math.radians(CAM_PITCH)
    t = math.radians(facing + pod_birth.travel()[0])
    r = math.radians(facing + pod_birth.travel()[0] - 90.0)
    ray = z * math.cos(p) / math.sin(p)
    x = px / 100.0 + wx + ray * math.cos(t) + side * math.cos(r)
    y = py / 100.0 + wy + ray * math.sin(t) + side * math.sin(r)
    return x * 100.0, y * 100.0, (CAM_DISTANCE + z / math.sin(p)) * 100.0


def birth_follow(checks: Checks, s: str, ground: float | None) -> list[tuple[int, ...]]:
    """A stock pod drop; the camera rides the Birth root on the side arm
    (herodrop and intro).

    Rows: ms from the create loop, unit height, applied camera height,
    camera target x, y (x100), a flag column for the caller, engine camera
    yaw and distance (x100). A missing input fails and yields no rows.
    """
    text = checks.text(s, "", "fall")
    pod_at = checks.text(s, "", "podAt100")
    facing100 = checks.num(s, "", "podFacing100")
    base = checks.num(s, "", "camBase100")
    _report(
        checks,
        f"{s} fall inputs recorded",
        None not in (text, pod_at, facing100, base, ground),
        f"fall={text is not None} podAt100={pod_at} podFacing100={facing100} camBase100={base} ground={ground}",
    )
    if text is None or pod_at is None or facing100 is None or base is None or ground is None:
        return []
    rows: list[tuple[int, ...]] = []
    for item in text.split():
        ms, rest = item.split(":", 1)
        unit_h, cam_h, cam_xy, flag, yaw, dist = rest.split("/")
        cx, cy = (int(v) for v in cam_xy.split(","))
        rows.append((int(ms), int(unit_h), int(cam_h), cx, cy, int(flag), int(yaw), int(dist)))
    print(f"{s} raw fall rows={len(rows)} first={rows[:3]} last={rows[-3:]}")
    px, py = (int(v) for v in pod_at.split(","))
    facing = facing100 / 100.0
    print(f"{s} raw podAt100={pod_at} facing={facing}")
    checks.raw(s, "", ("seenMs", "deathXY"))
    _report(checks, f"{s} fall sampled", len(rows) >= FALL_ROWS, f"rows={len(rows)}")
    if not rows:
        return rows
    # Stock drop: the unit is never lifted; the model falls (negative of
    # the old design, a landed pod carried down in the air).
    lifted = [(ms, h - ground) for ms, h, *_ in rows if abs(h - ground) > UNIT_GROUND_H100]
    _report(checks, f"{s} pod unit stays on the ground", not lifted, f"lifted={lifted[:3]}")
    # The engine camera target is right only in the pan's loop (F6): the
    # first row. It is on the side-arm aim, recomputed here from the engine
    # pod position and facing.
    ms0, _, _, cx0, cy0 = rows[0][:5]
    win0 = [aim(m, px, py, facing) for m in range(max(ms0 - LOOP_MS, 0), ms0 + LOOP_MS + 1, 5)]
    d0 = min(((ax - cx0) ** 2 + (ay - cy0) ** 2) ** 0.5 for ax, ay, _ in win0)
    print(f"{s} raw first row ms={ms0} cam={cx0},{cy0} aim={[(int(a), int(b)) for a, b, _ in win0[:2]]}")
    # The fall camera starts after the zoom, the pod already birthing
    # (operator 2026-11-20): at most the arm wait, the zoom and two loops.
    first_max = ARM_MAX_MS + ZOOM_LENGTH * 1000 + 2 * LOOP_MS
    _report(
        checks,
        f"{s} first fall loop camera target on the side arm",
        ms0 <= first_max and d0 <= ROOT_TOL_100,
        f"ms={ms0} max={int(first_max)} off100={int(d0)}",
    )
    # Negative: not right behind the pod. The target is the side arm away
    # from the aim with no side arm.
    nx, ny, _ = aim(ms0, px, py, facing, 0.0)
    dn = ((nx - cx0) ** 2 + (ny - cy0) ** 2) ** 0.5
    _report(
        checks,
        f"{s} camera not right behind the pod",
        dn >= CAM_SIDE * 100 - ROOT_TOL_100,
        f"toBehind100={int(dn)} side100={int(CAM_SIDE * 100)}",
    )
    # Every loop: the engine yaw is the travel, the engine arm the ray arm.
    travel = (facing + pod_birth.travel()[0]) % 360.0
    # From row 1: the getters show a set one loop late (herodrop/20261118-190606:
    # yaw 90.00 in the create loop, 225 after).
    off_yaw = [(r[0], r[6]) for r in rows[1:] if _yaw_off(r[6] / 100.0, travel) > YAW_TOL]
    _report(checks, f"{s} camera yaw is the travel", not off_yaw, f"travel={travel:.2f} off={off_yaw[:4]}")
    # The arm: set with no blend in the first loop, so exact there. The
    # engine blend between legs is not linear (herodrop/20261118-175411:
    # 112.6 at loop 8 against 94.4 linear), so after that: in range and
    # never growing.
    # The distance getter shows a set one loop late (herodrop/20261118-181519:
    # 1.5 in the create loop, 125.4 the next): the exact check is row 1.
    r1 = rows[1] if len(rows) > 1 else rows[0]
    arm1 = [aim(m, px, py, facing)[2] for m in range(max(r1[0] - 2 * LOOP_MS, 0), r1[0] + 1, 5)]
    _report(
        checks,
        f"{s} early camera arm on the root ray",
        min(arm1) - ARM_TOL_100 <= r1[7] <= max(arm1) + ARM_TOL_100,
        f"ms={r1[0]} arm100={r1[7]} want={int(min(arm1))}..{int(max(arm1))}",
    )
    lo, hi = aim(FALL_MS, px, py, facing)[2], aim(0, px, py, facing)[2]
    off_arm = [(r[0], r[7]) for r in rows[1:] if not lo - ARM_TOL_100 <= r[7] <= hi + ARM_TOL_100]
    grows = [(a[0], b[0]) for a, b in itertools.pairwise(rows[1:]) if b[7] > a[7] + CAM_STEP_100]
    # Raw only: the engine target reads right only in a loop that issues a
    # pan, (12, 8) between (T26; herodrop/20261118-181813, with mouse-relative
    # off). That the view rides the pod is an operator check.
    print(f"{s} raw camera target per loop={[(r[0], r[3], r[4]) for r in rows]}")
    print(f"{s} raw arm per loop={[(r[0], r[7]) for r in rows]}")
    _report(checks, f"{s} camera arm in range", not off_arm, f"want={int(lo)}..{int(hi)} off={off_arm[:4]}")
    _report(checks, f"{s} camera arm never grows", not grows, f"grows={grows[:3]}")
    # Negative of the old design: no pod height in the camera height offset.
    lifted_cam = [(r[0], r[2] - base) for r in rows if abs(r[2] - base) >= ROOT_TOL_100]
    _report(checks, f"{s} no pod height in the camera", not lifted_cam, f"off={lifted_cam[:4]}")
    rises = [(a[0], b[0]) for a, b in itertools.pairwise(rows) if b[2] > a[2] + CAM_STEP_100]
    _report(checks, f"{s} camera height never rises", not rises, f"rises={rises[:3]}")
    return rows


def _fall(checks: Checks, s: str) -> None:
    """R-DROP-3, R-DROP-4."""
    rows = birth_follow(checks, s, checks.num(s, "tland", "HeroH100"))
    print(f"{s} raw midCamDist100={checks.value(s, '', 'midCamDist100')}")
    # Negative: the hero stays dead while the pod falls.
    alive = [r[0] for r in rows if r[5]]
    _report(checks, f"{s} hero dead during the fall", not alive, f"aliveAt={alive[:4]}")


def check_drop(checks: Checks) -> None:
    """One revive drop, start to the next reinforcement (R-DROP-1..10)."""
    s = "drop_main"
    _drop_start(checks, s)
    _drop_wait(checks, s)
    _drop_fall(checks, s)
    _drop_land(checks, s)
    _drop_after(checks, s)


def _drop_start(checks: Checks, s: str) -> None:
    """The scene, the input hold and the fixed drop yaw."""
    follow_raw(checks, s, ("t0", "tdead", "twait", "tzoom", "tfall", "tland", "tafter"))
    follow_drop(checks, s, ("tdead", "twait", "tzoom", "tfall"), ("tafter",))
    checks.raw(s, "t0", ("Tag", "Level", "Single"))
    checks.raw(s, "tdead", ("SavedTps",))
    checks.true(s, "t0", "TpsMode")
    # One drop sequence (R-DROP-10): the scene on in the zoom and the fall,
    # off after; the death alone does not enter it (negative).
    for t, held in (("t0", False), ("twait", False), ("tzoom", True), ("tfall", True), ("tafter", False)):
        scene_on(checks, s, t, held)
        # Per-player hold: no trigger is disabled; another player is not held.
        checks.true(s, t, "CursorTrigOn")
        checks.true(s, t, "TurnTickOn")
        checks.false(s, t, "InputHeld2")
    # Fixed drop yaw: the camera stood off it before the drop (negative),
    # the pod faces drop yaw - travel, the engine yaw is the drop yaw.
    angle = pod_birth.travel()[0]
    facing = _deg(checks.num(s, "", "podFacing100"))
    before = _deg(checks.num(s, "twait", "CamYaw100"))
    fall_yaw = _deg(checks.num(s, "tfall", "CamYaw100"))
    _report(
        checks,
        f"{s} camera yaw before the drop off the drop yaw",
        before is not None and _yaw_off(before, CAM_YAW) > YAW_OFF_BEFORE,
        f"before={before} drop={CAM_YAW}",
    )
    _report(
        checks,
        f"{s} pod facing = drop yaw - travel",
        facing is not None and _yaw_off(facing, CAM_YAW - angle) <= FACING_TOL,
        f"facing={facing} want={(CAM_YAW - angle) % 360.0:.2f}",
    )
    _report(
        checks,
        f"{s} tfall camera yaw = drop yaw",
        fall_yaw is not None and _yaw_off(fall_yaw, CAM_YAW) <= YAW_TOL,
        f"yaw={checks.value(s, 'tfall', 'CamYaw100')}",
    )
    checks.eq(s, "t0", "Single", 1)


def _drop_wait(checks: Checks, s: str) -> None:
    """Death to the zoom: the hero waits, the camera holds, ARM then the zoom."""
    # R-DROP-1: death is seen, the hero waits.
    checks.false(s, "tdead", "Alive")
    checks.true(s, "tdead", "Pending")
    checks.moved(s, Change(key="Deaths", before="t0", after="tdead"), 1)
    # R-DROP-2: the camera stays where the hero died.
    # Read in the pan's own window only (T26); later reads are raw.
    checks.lt(s, "tdead", "CamToDeath100", CAM_ON_TARGET_100)
    print(f"{s} raw twait CamToDeath100={checks.value(s, 'twait', 'CamToDeath100')}")
    # Negative: no pod before the reinforcement; no switch while dead (R-DROP-7).
    checks.moved(s, Change(key="Pods", before="t0", after="twait"), 0)
    checks.false(s, "twait", "Alive")
    checks.true(s, "twait", "HeroActive")
    checks.rose(s, Change(key="Blocked", before="tdead", after="twait"), 0)
    # R-DROP-10: the reinforcement creates the pod; the zoom starts once it
    # births (operator 2026-11-20). Negative: no zoom in ARM; the camera
    # stays on the yaw set before the drop (135) until Birth is reported.
    checks.eq(s, "twait", "Phase", 1)
    checks.moved(s, Change(key="Zooms", before="t0", after="twait"), 0)
    checks.eq(s, "tzoom", "Phase", PHASE_ARM)
    checks.moved(s, Change(key="Zooms", before="t0", after="tzoom"), 0)
    checks.true(s, "tzoom", "PodValid")
    checks.moved(s, Change(key="Zooms", before="t0", after="tfall"), 1)
    zoom_armed(checks, s, "zoom", ZOOM_STILL_YAW)


def _drop_fall(checks: Checks, s: str) -> None:
    """The zoom and the fall of one hero pod (R-DROP-3, R-DROP-14)."""
    # One hero pod in the fall. No lane pod before the drop; after it only
    # the escort's (R-DROP-14, operator 2026-11-20; was: no lane pod ever).
    checks.eq(s, "tfall", "HeroPods", 1)
    checks.eq(s, "t0", "LanePods", 0)
    for t in ("tzoom", "tfall", "tland", "tafter", "tnext"):
        checks.between(s, t, "LanePods", 0, ESCORT_PODS_MAX)
    zoom_follow(checks, s)
    checks.eq(s, "", "phases", PHASES)
    # R-DROP-3: one pod of the hero pod type.
    checks.true(s, "", "podSeen")
    checks.eq(s, "", "podType", "SCOBAHeroPod")
    _fall(checks, s)
    checks.between(s, "", "landMs", *LAND_MS)


def _drop_land(checks: Checks, s: str) -> None:
    """R-DROP-5, 6: the same hero, alive, full life, at the pod, bound."""
    level = checks.value(s, "t0", "Level")
    for t in ("tland", "tafter"):
        checks.true(s, t, "Alive")
        checks.false(s, t, "Pending")
        checks.true(s, t, "HeroActive")
        checks.true(s, t, "HeroTps")
        checks.true(s, t, "TpsMode")
        checks.moved(s, Change(key="Pods", before="t0", after=t), 1)
        checks.moved(s, Change(key="Landings", before="t0", after=t), 1)
        checks.lt(s, t, "HeroToPod100", 150)
        # A fresh unit of the same type (no revive, R-DROP-6); the hero
        # level is kept.
        checks.eq(s, t, "Type", checks.value(s, "t0", "Type"))
        checks.moved(s, Change(key="Returns", before="t0", after=t), 1)
        checks.eq(s, t, "Level", level)
        checks.eq(s, t, "Direct", 1)
    # The toggles are set again over the loops after the revive.
    print(f"{s} raw Single tland={checks.value(s, 'tland', 'Single')}")
    checks.eq(s, "tafter", "Single", checks.value(s, "t0", "Single"))
    checks.eq(s, "tland", "Life", checks.value(s, "tland", "LifeMax"))
    # Touchdown start state (operator 2026-11-20): TPS, arm 1.0, pitch 0.
    check_start_state(checks, s, "tafter")


def _drop_after(checks: Checks, s: str) -> None:
    """The camera after touchdown; the next reinforcement drops nothing."""
    # The revived hero animates at full rate (operator 2026-11-18: frozen
    # after the revive). The death sets AnimSetTimeScaleGlobal 0.125 on the
    # actor (ActorData ToshSCOBAUnit); the baseline must read normal.

    # R-DROP-4: the pod part of the camera height is gone. The camera
    # follow on the hero is the hero switch follow; CameraGetTarget is stale
    # under a follow (T26), so it is raw only (operator check).
    checks.raw(s, "tland", ("CamToHero100",))
    checks.raw(s, "tafter", ("CamToHero100",))
    # The pod quake still shakes at tafter, so the applied height is base
    # plus the quake part (herodrop/20261117-020416: 92 against base 89).
    base = checks.num(s, "", "camBase100")
    for t in ("tland", "tafter"):
        checks.eq(s, t, "DropCam100", 0)
        checks.eq(s, t, "JumpCam100", 0)
    quake = checks.num(s, "tafter", "Quake100")
    if base is None or quake is None:
        _report(checks, f"{s} camera base and quake recorded", False, f"camBase100={base} Quake100={quake}")
    else:
        checks.between(s, "tafter", "CamApplied100", base + quake - 2, base + quake + 2)
    # Negative: the drop spot is not the death spot; the next reinforcement drops nothing.
    checks.gt(s, "tafter", "HeroToDeath100", 200)
    checks.moved(s, Change(key="Pods", before="t0", after="tnext"), 1)
    checks.moved(s, Change(key="Landings", before="t0", after="tnext"), 1)
    checks.true(s, "tnext", "Alive")
    # One scene per revive drop; none from the alive reinforcement.
    checks.moved(s, Change(key="SceneEnters", before="t0", after="tafter"), 1)
    checks.eq(s, "tnext", "SceneEnters", checks.value(s, "tafter", "SceneEnters"))
    checks.eq(s, "tnext", "Zooms", checks.value(s, "tafter", "Zooms"))
    checks.false(s, "tnext", "Cinematic")
    checks.eq(s, "tnext", "Phase", 0)


def check_leave(checks: Checks) -> None:
    """Seat 2 leaves mid-fall: drop, hold and seat end (R-ROSTER-8)."""
    s = "drop_leave"
    print(
        f"{s} raw "
        + " ".join(
            f"{k}={checks.value(s, '', k)}"
            for k in (
                "podSeen",
                "heldBefore",
                "podAfter",
                "heldAfter",
                "pendingAfter",
                "playedAfter",
                "landingsDelta",
                "leaves",
            )
        )
    )
    checks.true(s, "", "podSeen")
    checks.true(s, "", "heldBefore")
    checks.true(s, "", "sceneBefore")
    checks.false(s, "", "sceneAfter")
    checks.false(s, "", "podAfter")
    checks.false(s, "", "heldAfter")
    checks.false(s, "", "pendingAfter")
    checks.false(s, "", "playedAfter")
    checks.eq(s, "", "landingsDelta", 0)
    checks.gt(s, "", "leaves", 0)


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="herodrop",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("herodrop"),
        bank_names=PROFILE_BANKS["herodrop"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "herodrop.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "herodrop" / "herodrop_medic.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "herodrop" / "herodrop_medic_ai.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "herodrop" / "herodrop_idle.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "herodrop" / "herodrop_scenery.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "herodrop_land.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/herodrop/common",
            "scripts/test/herodrop/herodrop",
            "scripts/test/herodrop/herodrop_medic",
            "scripts/test/herodrop/herodrop_medic_ai",
            "scripts/test/herodrop/herodrop_idle",
            "scripts/test/herodrop/herodrop_scenery",
            "scripts/test/herodrop/herodrop_land",
        ),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_HeroDropTest_Init();"),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    group = selected_group()
    for name, fn in (
        ("main", check_drop),
        ("land", check_land),
        ("alive", check_alive),
        ("loop", check_loop),
        ("seat2", check_seat2),
        ("leave", check_leave),
        ("wave", check_far),
        ("spot", check_spot),
        ("scenery", check_scenery),
        ("escort", check_escort),
        ("medic", check_medic),
        ("idle", check_idle),
    ):
        if group in ("all", name):
            fn(checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="herodrop",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("herodrop"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["herodrop"],
        ready_section="drop_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
