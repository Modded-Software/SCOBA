"""WASD / TPS profile.

Every check reads the test bank. Nothing here needs visual inspection.
"""

from __future__ import annotations

import math
import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict

import workpaths
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Change, Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .bank_checks import _delta, _report
from .combat_parts.combat_hold import _walk_scale, _yaw_off
from .pose import check_tps_pose
from .registry import PROFILE_BANKS, profile_output
from .tps_fire import HALF_TURN, check_shot
from .tps_pick import check_pick
from .tps_sends import check_sends

GALAXY = project_root() / "scripts" / "testkit" / "galaxy"
# The harness files of the profile, in include order.
HARNESS = ("common", "tps", "tpspick", "tpshead", "tpshold", "tpsclock", "tpssends", "tpspose")

# Facing off the camera yaw, degrees: turned away at the start, on the yaw in TPS.
TURNED_AWAY_DEG, ON_YAW_DEG = 90, 15
# Travel on the wanted input axis, and the most off it.
AXIS_MIN, OFF_AXIS_MAX = 1.5, 1.0
# The camera turn of the scenario is 90 degrees; at least this much counts.
CAMERA_TURN_MIN = 80
# Eased head angle (times 10) within this of the wanted angle.
HEAD_TOL10 = 10
HELD_MS = 2000
# Held fire: shots fewer and more than the expected count still accepted.
HELD_FEWER, HELD_MORE = 2, 1


class UnknownGroup(SystemExit):
    def __init__(self, group: str) -> None:
        super().__init__(f"unknown tps group: {group}; choose all or one of {', '.join(GROUPS)}")


class Move(BaseModel):
    """One TPS move scenario: wanted axis signs, lower state and aim direction."""

    model_config = ConfigDict(frozen=True)

    section: str
    forward: int
    left: int
    lower: int
    direction: int


def selected_group() -> str:
    """One scenario group for a fast run, or `all` for the full suite."""
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="tps",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("tps"),
        bank_names=PROFILE_BANKS["tps"],
        galaxy_files=tuple(GALAXY / f"{name}.galaxy" for name in HARNESS),
        galaxy_includes=tuple(f"scripts/test/tps/{name}" for name in HARNESS),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_TpsTest_Init();"),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def _move_axis(checks: Checks, move: Move) -> None:
    """The hero moved on the input axis, read in camera space. A missing value fails."""
    section = move.section
    got = checks.nums(
        section,
        [("tmove", "CamYaw"), ("ttps", "HeroX10"), ("tmove", "HeroX10"), ("ttps", "HeroY10"), ("tmove", "HeroY10")],
    )
    if got is None:
        _report(checks, f"{section} moves on the input axis", False, "camera yaw or hero position missing")
        return
    yaw_deg, x0, x1, y0, y1 = got
    yaw = math.radians(yaw_deg)
    dx, dy = (x1 - x0) / 10, (y1 - y0) / 10
    forward = dx * math.cos(yaw) + dy * math.sin(yaw)
    left = -dx * math.sin(yaw) + dy * math.cos(yaw)
    # On the wanted axis at least AXIS_MIN in the wanted direction. Off it under OFF_AXIS_MAX.
    ok = True
    for travel, want in ((forward, move.forward), (left, move.left)):
        ok = ok and (travel * want >= AXIS_MIN if want else abs(travel) < OFF_AXIS_MAX)
    _report(checks, f"{section} moves on the input axis", ok, f"forward={forward:.1f} left={left:.1f}")


def _tps_move(checks: Checks, move: Move) -> None:
    """R-TPS-10, R-TPS-11: facing stays on the camera yaw; the hero moves on the input axis."""
    section = move.section
    start = _yaw_off(checks, section, "t0000")
    _report(checks, f"{section} starts turned away", start is not None and start >= TURNED_AWAY_DEG, f"off={start}")
    checks.false(section, "t0000", "TpsMode")
    checks.eq(section, "t0000", "NoTurn", 0)
    for tag in ("ttps", "tmove", "tstop", "tturn"):
        checks.true(section, tag, "TpsMode")
        checks.true(section, tag, "HoldStrafe")
        checks.eq(section, tag, "NoTurn", 1)
        off = _yaw_off(checks, section, tag)
        _report(checks, f"{section} {tag} facing on camera yaw", off is not None and off <= ON_YAW_DEG, f"off={off}")
    _move_axis(checks, move)
    checks.true(section, "tmove", "MoveOrder")
    checks.eq(section, "tmove", "LowerState", move.lower)
    checks.eq(section, "tmove", "AimDir", move.direction)
    _walk_scale(checks, section, "tmove")
    checks.false(section, "tstop", "MoveOrder")
    # The camera turned 90 degrees while the hero stood.
    turned = _delta(checks, section, "tstop", "tturn", "CamYaw")
    turned = None if turned is None else abs((turned + HALF_TURN) % 360 - HALF_TURN)
    ok = turned is not None and turned >= CAMERA_TURN_MIN
    _report(checks, f"{section} camera turned", ok, f"turned={turned}")
    # Negative case: leaving TPS ends the strafe state.
    checks.false(section, "tend", "TpsMode")
    checks.false(section, "tend", "HoldStrafe")
    checks.eq(section, "tend", "NoTurn", 0)
    checks.false(section, "tend", "MoveOrder")


def _check_move(checks: Checks) -> None:
    # Lower state 3 is walk back, 2 is walk. Direction 4 is back, 2 is left.
    _tps_move(checks, Move(section="tps_back", forward=-1, left=0, lower=3, direction=4))
    _tps_move(checks, Move(section="tps_left", forward=0, left=1, lower=2, direction=2))


def _tps_free(checks: Checks, section: str, tag: str, free: bool) -> None:
    """Cursor freed (PNC or the free-cursor state) against TPS mouse look."""
    flag = checks.true if free else checks.false
    anti = checks.false if free else checks.true
    flag(section, tag, "CursorVisible")
    anti(section, tag, "ControlRelative")
    anti(section, tag, "Crosshair")
    anti(section, tag, "HoldStrafe")
    checks.eq(section, tag, "NoTurn", 0 if free else 1)


def _check_cursor(checks: Checks) -> None:
    """R-TPS-30 to 35."""
    section = "tps_cursor"
    _tps_free(checks, section, "t0000", True)
    checks.false(section, "t0000", "MiddleHold")
    # Negative case: the middle press alone (tdown) changes nothing.
    for tag in ("ttps", "tdown", "trel", "taim"):
        _tps_free(checks, section, tag, False)
        checks.false(section, tag, "MiddleHold")
    # A middle click frees the cursor; the state holds with the button
    # released (tmid, taimmid). A second click ends it (trel).
    for tag in ("tmid", "tmidaim", "taimmid"):
        _tps_free(checks, section, tag, True)
        checks.true(section, tag, "MiddleHold")
        checks.true(section, tag, "TpsMode")
        # Negative case: no aim with the cursor free, and it ends a running aim.
        checks.false(section, tag, "AimActive")
    checks.false(section, "ttps", "AimActive")
    checks.true(section, "taim", "AimActive")
    # The switch to PNC ends the free-cursor state.
    _tps_free(checks, section, "tend", True)
    checks.false(section, "tend", "MiddleHold")
    checks.false(section, "tend", "AimActive")
    check_sends(checks)


def _check_target(checks: Checks) -> None:
    """R-TPS-80, R-TPS-51, and the aim click that leaves the UI target alone."""
    section = "tps_target"
    life = checks.num(section, "tlook", "EnemyHp")
    checks.true(section, "tlook", "CrossEnemy")
    checks.true(section, "tlook", "TargetNone")
    checks.true(section, "tclick", "TargetEnemy")
    # Negative case: the click never attacks.
    checks.false(section, "tclick", "AttackOrder")
    checks.eq(section, "tclick", "EnemyHp", life)
    checks.eq(section, "tclick", "Shots", checks.value(section, "tlook", "Shots"))
    checks.false(section, "taway", "CrossEnemy")
    checks.true(section, "taway", "TargetEnemy")
    checks.true(section, "tground", "TargetNone")
    checks.true(section, "taim", "AimActive")
    checks.true(section, "taim", "CrossEnemy")
    checks.true(section, "taim", "TargetNone")
    checks.true(section, "taimclick", "TargetNone")
    checks.false(section, "taimclick", "TargetEnemy")


def _check_aim(checks: Checks) -> None:
    """R-TPS-40 to 44. The field of view has no getter here: operator check."""
    section = "tps_aim"
    rest = checks.need_num(section, "ttps", "CamDist100")
    checks.false(section, "ttps", "AimActive")
    checks.false(section, "ttps", "AnchorValid")
    checks.true(section, "taim", "AimActive")
    checks.true(section, "taim", "AnchorValid")
    # R-TPS-41, 42: the camera anchor sits on the right of the hero.
    checks.between(section, "taim", "AnchorRight100", 30, 70)
    # R-TPS-44, negative case: release removes the anchor.
    checks.false(section, "trel", "AimActive")
    checks.false(section, "trel", "AnchorValid")
    checks.false(section, "tend", "AimActive")
    if rest is None:
        return
    # The camera arm is shorter while aiming; release restores the distance.
    checks.lt(section, "taim", "CamDist100", rest * 0.9)
    checks.between(section, "trel", "CamDist100", rest * 0.95, rest * 1.05)


HEAD_STEPS, HEAD_YAW_STEPS, HEAD_MAX, HEAD_YAW_MAX = 9, 11, 30.0, 25.0
HEAD_HOLD = 0.75  # c_ANIM_HEAD_HOLD


def _head_holds(checks: Checks, section: str, tag: str) -> None:
    """Both eased angles reached the wanted angles (eye to the look point,
    clamped), and each part of the head step shows its eased angle."""
    step = checks.num(section, tag, "HeadStep")
    for axis, want_key, got_key, top, steps in (
        ("yaw", "HeadWant10", "HeadYaw10", HEAD_YAW_MAX, HEAD_YAW_STEPS),
        ("pitch", "HeadPitchWant10", "HeadPitch10", HEAD_MAX, HEAD_STEPS),
    ):
        want, got = checks.num(section, tag, want_key), checks.num(section, tag, got_key)
        ok = False
        if step is not None and want is not None and got is not None and step > 0:
            width = 2 * top / (steps - 1)
            index = (step - 1) // HEAD_STEPS if axis == "yaw" else (step - 1) % HEAD_STEPS
            ok = abs(got - want) <= HEAD_TOL10 and abs(got / 10.0 + top - index * width) < HEAD_HOLD * width + 0.01
        _report(
            checks, f"{section} {tag} head {axis} holds on the look point", ok, f"step={step} want10={want} got10={got}"
        )


def _check_head(checks: Checks) -> None:
    """R-TPS-12 to 14, 16. Script state: the look of the head is an operator check."""
    section = "tps_head"
    # Negative cases: no head clip in PNC, while aiming, or with the cursor free.
    for tag in ("t0000", "taim", "tmid", "tend"):
        checks.eq(section, tag, "HeadStep", 0)
    # Settled on the look point (operator 2026-11-21): camera pitch 0 level,
    # 60 down and -45 up are past the 30 degree head range.
    for tag, pitch in (("tlevel", (HEAD_STEPS + 1) // 2), ("tdown", 1), ("tup", HEAD_STEPS), ("trel", HEAD_STEPS)):
        step = checks.num(section, tag, "HeadStep")
        got = None if not step else (step - 1) % HEAD_STEPS + 1
        _report(checks, f"{section} {tag} head pitch step", got == pitch, f"step={step} pitch={got} want={pitch}")
        _head_holds(checks, section, tag)
    checks.rose(section, Change(key="HeadSends", before="tlevel", after="tup"), 0)
    # R-TPS-12: outside aiming the torso pitch clips do not play.
    for tag in ("tlevel", "tdown", "tup", "trel"):
        checks.eq(section, tag, "PitchStep", 0)
    # R-TPS-14: aiming pitches the torso.
    checks.true(section, "taim", "AimActive")
    checks.gt(section, "taim", "PitchStep", 0)

    # R-TPS-16 (operator 2026-11-21): the head holds on the camera target.
    section = "tps_head_lead"
    keys = (
        "CamYaw10",
        "HeroFacing10",
        "HeadWant10",
        "HeadYaw10",
        "CamPitch10",
        "HeadPitchWant10",
        "HeadPitch10",
        "HeadStep",
        "HeadSends",
    )
    for tag in ("tsettle", "tleft", "tleftrest", "tright", "trightrest"):
        _head_holds(checks, section, tag)
        print(f"{section} {tag} raw: " + " ".join(f"{key}={checks.value(section, tag, key)}" for key in keys))
    # The camera turned 60 degrees left, then right, of the hero: the head
    # turns that way, to the end of its range.
    checks.gt(section, "tleft", "HeadWant10", 100)
    checks.gt(section, "tleft", "HeadStep", 8 * HEAD_STEPS)
    checks.lt(section, "tright", "HeadWant10", -100)
    checks.lt(section, "tright", "HeadStep", 3 * HEAD_STEPS + 1)
    # Negative (the twitch): no new head clip while the camera is still.
    for still, rest in (("tleft", "tleftrest"), ("tright", "trightrest")):
        checks.eq(section, rest, "HeadSends", checks.value(section, still, "HeadSends"))
        checks.eq(section, rest, "HeadStep", checks.value(section, still, "HeadStep"))
    # Negative case: aiming, a fast look down leaves the head off; the torso pitches.
    checks.true(section, "taimdown", "AimActive")
    for tag in ("taimdown", "taimrest"):
        checks.eq(section, tag, "HeadStep", 0)
        checks.gt(section, tag, "PitchStep", 0)
    # Negative case: leaving TPS clears the head.
    checks.eq(section, "tend", "HeadStep", 0)


def _check_hold(checks: Checks) -> None:
    """Held left button while aiming chains shots; release stops them."""
    section = "tps_hold"
    checks.raw(section, "", ("Period1000", "HeldShots", "HeldChain"))
    got = checks.nums(section, [("", "Period1000"), ("", "HeldShots")])
    if got is None or got[0] <= 0:
        _report(checks, f"{section} held fire chains shots", False, f"period and held count={got}")
    else:
        period, shots = got
        # HELD_MS held: about HELD_MS/period shots; window wider than one period each way.
        want = HELD_MS // period
        ok = want - HELD_FEWER <= shots <= want + HELD_MORE
        _report(checks, f"{section} held fire chains about {want} shots", ok, f"held={shots}")
    checks.gt(section, "", "HeldChain", 0)
    # Negative case: no shot after release.
    checks.eq(section, "", "ReleasedShots", 0)
    checks.eq(section, "", "ReleasedChain", 0)


GROUPS = ("move", "cursor", "aim", "head", "target", "pick", "shot", "hold", "pose")

GROUP_CHECKS = {
    "pick": check_pick,
    "head": _check_head,
    "aim": _check_aim,
    "move": _check_move,
    "cursor": _check_cursor,
    "target": _check_target,
    "shot": check_shot,
    "hold": _check_hold,
    "pose": check_tps_pose,
}


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:

    checks.eq("meta", "", "done", 1)
    # Real mouse input makes the run invalid.
    checks.eq("done", "tend", "RealClicks", 0)
    checks.false("done", "tend", "TpsMode")

    group = selected_group()
    print(f"group: {group}")
    for name in GROUPS:
        if group in ("all", name):
            GROUP_CHECKS[name](checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="tps",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("tps"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["tps"],
        ready_section="meta",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
