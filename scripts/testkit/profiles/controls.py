"""Controls test profile."""

from __future__ import annotations

import time
import xml.etree.ElementTree as ET
from pathlib import Path

import workpaths
from control_mode_icons import ICONS
from project_root import project_root
from testkit import input_driver
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .bank_checks import _report
from .registry import PROFILE_BANKS, profile_output

ROOT = project_root()
ZOOM_MIN_1000 = 750  # the zoom step lengthens the arm by at least 0.75
SAME_1000 = 50  # two distances that must match
CLAMP_MIN_1000 = 100  # the collision clamp shortens the arm by at least 0.1
FACING_TOL = 6.0  # degrees between the unit facing and the camera yaw
ATTACK_FRAMES_MAX = 40  # one shot shows the attack state only briefly


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="controls",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("controls"),
        bank_names=PROFILE_BANKS["controls"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "controls.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/controls/common",
            "scripts/test/controls/controls",
        ),
        init_calls=("gt_ControlsTest_Init();",),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    input_driver.focus()
    time.sleep(1.9)


def _check_icons(checks: Checks) -> None:
    distinct = len(set(ICONS.values())) == len(ICONS)
    _report(checks, "controls_icons icons differ", distinct, f"{len(set(ICONS.values()))} of {len(ICONS)} distinct")
    button_path = profile_output("controls") / "Base.SC2Data" / "GameData" / "ButtonData.xml"
    buttons = {element.get("id"): element for element in ET.parse(button_path).getroot().iter("CButton")}
    for button_id, icon_path in ICONS.items():
        button = buttons.get(button_id)
        icon = None if button is None else button.find("Icon")
        got = None if icon is None else icon.get("value")
        _report(checks, f"controls_icons {button_id}", got == icon_path, f"got={got} want={icon_path}")


DISTANCE_TAGS = (
    ("controls_default", "t0000"),
    ("controls_zoom", "t0100"),
    ("controls_collision", "t0200"),
    ("controls_collision_clamp", "t0500"),
    ("controls_collision_restore", "t0800"),
)


def _check_distances(checks: Checks) -> None:
    """Zoom and camera collision, read in thousandths: the Tosh arm is 1.5,
    so whole units hide a clamp to about 1.15. Reported to summary.txt."""
    got = [checks.num(section, tag, "Distance1000") for section, tag in DISTANCE_TAGS]
    pitch = checks.value("controls_collision_clamp", "t0500", "Pitch")
    raw = f"base, zoom, flat, clamp, restore={got} (raw: clampPitch={pitch})"
    have = [d for d in got if d is not None]
    if len(have) != len(DISTANCE_TAGS):
        _report(checks, "controls distances recorded", ok=False, detail=raw)
        return
    base, zoom, flat, clamp, restore = have
    _report(checks, "controls_zoom animated distance", zoom - base >= ZOOM_MIN_1000, raw)
    _report(checks, "controls_collision flat distance", abs(flat - base) <= SAME_1000, raw)
    # Looking up at pitch -60 puts the unclamped eye under the ground margin.
    _report(checks, "controls_collision_clamp distance", clamp <= flat - CLAMP_MIN_1000, raw)
    _report(checks, "controls_collision_restore distance", abs(restore - flat) <= SAME_1000, raw)


def _facing(checks: Checks, section: str, tag: str) -> None:
    """The unit faces the camera yaw, within FACING_TOL degrees."""
    yaw = checks.need_num(section, tag, "CameraYaw")
    if yaw is not None:
        checks.between(section, tag, "UnitFacing", yaw - FACING_TOL, yaw + FACING_TOL)


def _turned(checks: Checks, section: str, a: str, b: str) -> float | None:
    """Degrees the unit facing changed between two tags, wrapped to 0..180."""
    fa = checks.num(section, a, "UnitFacing")
    fb = checks.num(section, b, "UnitFacing")
    if fa is None or fb is None:
        return None
    return abs((fb - fa + 180.0) % 360.0 - 180.0)


def _free_orbit(checks: Checks) -> None:
    """R-TPS-93: Point & Click holds in the TPS free cursor."""
    s = "controls_free_orbit"
    keys = (
        "MiddleHold",
        "CursorVisible",
        "ControlRelative",
        "RotateUnit",
        "RotateCamera",
        "AimActive",
        "MouseLeft",
        "MouseRight",
        "HoldStrafe",
        "CameraYaw",
        "UnitFacing",
    )
    for tag in ("t0", "tleft", "tleftturn", "tleftup", "trightpress", "tright", "trightup", "texit"):
        checks.raw(s, tag, keys)
    # Free cursor, no hold: cursor shown, no mouse look (negative).
    checks.true(s, "t0", "MiddleHold")
    checks.true(s, "t0", "CursorVisible")
    checks.eq(s, "t0", "ControlRelative", 0)
    checks.eq(s, "t0", "RotateCamera", 0)
    # Left hold: camera turns, cursor hidden; the hero does not turn.
    checks.eq(s, "tleft", "RotateCamera", 1)
    checks.eq(s, "tleft", "RotateUnit", 0)
    checks.eq(s, "tleft", "ControlRelative", 1)
    checks.false(s, "tleft", "CursorVisible")
    checks.false(s, "tleft", "HoldStrafe")
    turned = _turned(checks, s, "tleft", "tleftturn")
    _report(checks, f"{s} left hold keeps the hero facing", turned is not None and turned <= FACING_TOL, f"{turned}")
    # Release: cursor back, mouse look off.
    checks.true(s, "tleftup", "CursorVisible")
    checks.eq(s, "tleftup", "ControlRelative", 0)
    checks.eq(s, "tleftup", "RotateCamera", 0)
    # Right press: no aim, nothing turns before the drag (negative).
    checks.eq(s, "trightpress", "AimActive", 0)
    checks.eq(s, "trightpress", "RotateUnit", 0)
    checks.true(s, "trightpress", "CursorVisible")
    # Right hold: camera and hero turn, strafe on, cursor hidden, no aim.
    checks.eq(s, "tright", "RotateUnit", 1)
    checks.eq(s, "tright", "RotateCamera", 1)
    checks.eq(s, "tright", "ControlRelative", 1)
    checks.false(s, "tright", "CursorVisible")
    checks.true(s, "tright", "HoldStrafe")
    checks.eq(s, "tright", "AimActive", 0)
    _facing(checks, s, "tright")
    # Release: back to the free cursor.
    checks.true(s, "trightup", "CursorVisible")
    checks.eq(s, "trightup", "ControlRelative", 0)
    checks.false(s, "trightup", "HoldStrafe")
    checks.eq(s, "trightup", "AimActive", 0)
    # Leaving the free cursor ends a hold: TPS mouse look, cursor hidden.
    checks.false(s, "texit", "MiddleHold")
    checks.false(s, "texit", "MouseLeft")
    checks.eq(s, "texit", "ControlRelative", 1)
    checks.false(s, "texit", "CursorVisible")


def _pnc_move(checks: Checks) -> None:
    hold = (checks.num("controls_pnc_hold", "t0800", "HeroX"), checks.num("controls_pnc_hold", "t0800", "HeroY"))
    move = (checks.num("controls_pnc_move", "t1500", "HeroX"), checks.num("controls_pnc_move", "t1500", "HeroY"))
    hx, hy = hold
    mx, my = move
    d = None if hx is None or hy is None or mx is None or my is None else abs(mx - hx) + abs(my - hy)
    _report(checks, "controls_pnc_move displacement", d is not None and d >= 1, f"hold={hold} move={move} d={d}")


def _anim_counts(ctx: TestContext, checks: Checks) -> None:
    events = [str(text) for text in ctx.anim_data.get("events", {}).values()]
    turn_starts = sum("kind=upper_start" in text and "clip=Turn" in text for text in events)
    _report(checks, "controls_turn upper_start count", turn_starts == 0, f"got={turn_starts} want=0")
    # Upper state 6 is c_ANIM_UPPER_ATTACK. The one shot in controls_attack is
    # the only attack in this profile, so the state shows up, and only briefly.
    # Script state only: the look of the attack clip is an operator check.
    attack_frames = sum(" up=6 " in str(text) for text in ctx.frame_data.get("frames", {}).values())
    ok = 0 < attack_frames <= ATTACK_FRAMES_MAX
    _report(checks, "controls_attack upper attack frames", ok, f"got={attack_frames} want=1..{ATTACK_FRAMES_MAX}")


def _modes(checks: Checks) -> None:
    checks.eq("controls_tps", "t0500", "TpsMode", 1)
    checks.false("controls_cursor", "t0000", "CursorVisible")
    checks.false("controls_cursor", "t0000", "MiddleHold")
    checks.eq("controls_cursor", "t0000", "ControlRelative", 1)
    checks.true("controls_middle", "t0000", "MiddleHold")
    checks.true("controls_middle", "t0000", "CursorVisible")
    checks.eq("controls_middle", "t0000", "ControlRelative", 0)
    checks.false("controls_middle_release", "t0000", "MiddleHold")
    checks.false("controls_middle_release", "t0000", "CursorVisible")
    checks.eq("controls_aim", "t0200", "AimActive", 1)
    checks.eq("controls_aim", "t0200", "AttackOrder", checks.value("controls_tps", "t0500", "AttackOrder"))
    checks.eq("controls_aim", "t0200", "Distance", checks.value("controls_tps", "t0500", "Distance"))
    checks.eq("controls_aim", "t0200", "MoveTarget", 3000)
    checks.eq("controls_aim", "t0200", "MoveRetarget", 200)
    checks.eq("controls_aim", "t0200", "MoveTick", 15)


def _pnc(checks: Checks) -> None:
    # Synthetic pointer warps do not emit mouse-moved events; hover is checked live.
    checks.eq("controls_pnc_hold", "t0800", "AimActive", 0)
    checks.eq("controls_pnc_hold", "t0800", "Fov", checks.value("controls_default", "t0000", "Fov"))
    _pnc_move(checks)
    # SPEC-PNC 5.8: without a right hold the script sets no lower clip, so the
    # engine plays its stock walk and stand. Negative case: no script clip.
    checks.eq("controls_pnc_move", "t1500", "LowerState", 0)
    checks.eq("controls_pnc_stop", "t3000", "LowerState", 0)
    checks.eq("controls_pnc_select", "t0100", "TargetType", "hostile")
    checks.eq("controls_pnc_target_idle", "t0300", "TargetType", "hostile")
    # R-PNC-28: a right click on the ground cancels. The UI target clears.
    checks.eq("controls_pnc_cancel", "t0100", "TargetType", "none")
    checks.false("controls_pnc_cancel", "t0100", "AttackOrder")


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.eq("meta", "", "profile", "controls")
    checks.eq("controls_default", "t0000", "TpsMode", 0)
    checks.eq("controls_default", "t0000", "ControlRelative", 0)
    checks.eq("controls_default", "t0000", "RotateUnit", 0)
    checks.eq("controls_default", "t0000", "RotateCamera", 0)
    _pnc(checks)
    _modes(checks)
    _free_orbit(checks)
    # The aim camera offset is asserted in the tps profile (tps_aim
    # AnchorRight100). CameraGetTarget is not used here: it read (12, 8) in
    # every snapshot of controls/20261114-210626 while the hero stood near
    # (184, 192), so it does not follow the hero camera.
    # R-PNC-45 with R-TPS-81: during a middle hold the attack command acts as
    # in PNC. One shot lands on the in-range enemy.
    checks.true("controls_attack", "t0000", "MiddleHold")
    checks.true("controls_attack", "t0000", "InRange")
    checks.eq("controls_attack", "t0000", "EnemyHp", 500)
    checks.eq("controls_attack", "tshot", "TargetType", "hostile")
    checks.true("controls_attack", "tshot", "ShotSeen")
    checks.lt("controls_attack", "tshot", "EnemyHp", 500)
    checks.eq("controls_ground", "t0000", "TargetType", checks.value("controls_ground", "t0100", "TargetType"))
    checks.eq("controls_ground", "t0000", "AttackOrder", checks.value("controls_ground", "t0100", "AttackOrder"))
    checks.eq(
        "controls_middle_click", "t0000", "TargetType", checks.value("controls_middle_click", "t0100", "TargetType")
    )
    checks.eq(
        "controls_middle_click", "t0000", "AttackOrder", checks.value("controls_middle_click", "t0100", "AttackOrder")
    )
    checks.eq("controls_pnc", "t0500", "TpsMode", 0)
    checks.eq("controls_pnc", "t0500", "AimActive", 0)
    checks.eq("controls_pnc", "t0500", "Fov", checks.value("controls_default", "t0000", "Fov"))
    checks.eq("controls_pnc", "t0500", "UpperState", 0)
    checks.eq("controls_pnc", "t0500", "LowerState", 0)
    checks.eq("controls_tps", "t0500", "CooldownMs", checks.value("controls_default", "t0000", "CooldownMs"))
    _check_distances(checks)
    _check_icons(checks)
    _facing(checks, "controls_mouselook", "t0200")
    _facing(checks, "controls_turn", "t0100")
    checks.eq("controls_turn", "t0100", "UpperState", 0)
    _anim_counts(ctx, checks)
    checks.displacement("controls_move", "t0000", "t0600", 2)
    _facing(checks, "controls_move", "t0600")


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="controls",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("controls"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["controls"],
        ready_section="controls_default",
        ready_key="ControlsReady",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
