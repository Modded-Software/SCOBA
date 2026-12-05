"""Slow walk on Shift profile (REQ-SLOW-WALK).

Every check reads the test bank: engine travel, behaviors, orders, facing,
and the animation and jump script state. How the legs look is an operator
check (AC-SLOW-1..4).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import workpaths
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .bank_checks import _report
from .registry import PROFILE_BANKS, profile_output
from .slowwalk_spec import (
    ARM,
    ARM_BACK,
    FACING_TOLERANCE,
    GROUPS,
    JUMP_NONE,
    KERRIGAN_LEVEL_AWAY,
    KERRIGAN_PROP1000,
    KERRIGAN_PROP_TOLERANCE,
    KERRIGAN_RAMP_GAP,
    KERRIGAN_RAMP_IN,
    KERRIGAN_RAMP_OUT,
    KERRIGAN_SLOW_RATIO,
    LOWER_NONE,
    LOWER_SLOW,
    LOWER_SLOW_BACK,
    LOWER_WALK,
    RAMP_GAP,
    RAMP_IN,
    RAMP_OUT,
    RAMP_SAMPLES,
    RAMP_TOLERANCE,
    RATE_TOLERANCE,
    SAME_RATIO,
    SECTIONS,
    SLOW_BLEND_MS,
    SLOW_RATIO,
    STAT_POINTS,
    STAT_RATIO,
    UPPER_AIM_MID,
    UPPER_SLOW,
    UPPER_SLOW_BACK,
    slow_const,
)

ROOT = project_root()


class UnknownGroup(SystemExit):
    """SC2_TEST_GROUP names no slowwalk group."""

    def __init__(self, group: str) -> None:
        super().__init__(f"unknown slowwalk group: {group}; choose all or one of {', '.join(GROUPS)}")


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="slowwalk",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("slowwalk"),
        bank_names=PROFILE_BANKS["slowwalk"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "slowwalk.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/slowwalk/common",
            "scripts/test/slowwalk/slowwalk",
        ),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_SlowWalkTest_Init();"),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def _ratio(checks: Checks, section: str, tag: str, window: tuple[float, float], label: str) -> None:
    ref, got = checks.num(section, "ref", "Speed1000"), checks.num(section, tag, "Speed1000")
    print(
        f"{section} raw steps: ref={checks.value(section, 'ref', 'Steps')} {tag}={checks.value(section, tag, 'Steps')}"
    )
    ratio = None if not ref or got is None else got / ref
    ok = ratio is not None and window[0] <= ratio <= window[1]
    _report(checks, f"{section} {label}", ok, f"ref={ref} {tag}={got} ratio={ratio}")


def _facing_kept(checks: Checks, section: str) -> None:
    facing = checks.nums(section, [("ref", "Facing"), ("slow", "Facing")])
    gap = None if facing is None else abs((facing[0] - facing[1] + 180) % 360 - 180)
    _report(
        checks, f"{section} facing kept", gap is not None and gap <= FACING_TOLERANCE, f"ref,slow={facing} gap={gap}"
    )


def _rate(checks: Checks, section: str) -> None:
    """R-SLOW-15: the slow clip rate = c_ANIM_SLOW_RATE x engine travel /
    stride (operator 2026-11-27: 1.66, was 1.33). Raw: the speed property and the scale."""
    stride = slow_const("c_ANIM_SLOW_STRIDE")
    rate = slow_const("c_ANIM_SLOW_RATE")  # operator 2026-11-27: 1.66
    # Speed1000 is the engine travel; UnitSpeed1000 the speed property.
    checks.raw(section, "slow", ("Speed1000", "WalkScale1000", "UnitSpeed1000"))
    print(f"{section} rate raw: stride={stride} rate={rate}")
    got = checks.nums(section, [("slow", "Speed1000"), ("slow", "WalkScale1000")])
    want = None if got is None else rate * got[0] / stride
    ok = got is not None and want is not None and want > 0 and abs(got[1] - want) <= RATE_TOLERANCE * want
    _report(checks, f"{section} slow clip rate matches the ground", ok, f"travel,scale1000={got} want1000={want}")


def _walk(checks: Checks, section: str, slow_state: int, clip: str | None, arm: str | None = ARM) -> None:
    """Normal, slow, released windows of one walk (R-SLOW-1..4, 13..17)."""
    checks.eq(section, "", "resetBuff", 0)
    # Normal walk: no buff, no slow clip (negative, R-SLOW-14).
    checks.eq(section, "ref", "Buff", 0)
    checks.false(section, "ref", "SlowOn")
    ref_clip = checks.text(section, "ref", "Clip")
    _report(
        checks,
        f"{section} no slow clip without Shift",
        ref_clip is not None and "Slow" not in ref_clip,
        f"clip={ref_clip!r}",
    )
    # Slow walk.
    checks.eq(section, "slow", "Buff", 1)
    # Negative: Tosh never gets Kerrigan's buff (R-SLOW-22).
    checks.eq(section, "slow", "BuffKerrigan", 0)
    checks.true(section, "slow", "SlowOn")
    checks.eq(section, "slow", "FullState", slow_state)
    if clip is not None:
        checks.eq(section, "slow", "Clip", clip)
    _arms(checks, section, arm)
    _ratio(checks, section, "slow", SLOW_RATIO, "slow walk is 30 % speed")
    _rate(checks, section)
    checks.eq(section, "", "presses", 1)
    checks.eq(section, "", "starts", 1)
    # Released: the final buff off and no slow clip 0.25 s after (R-SLOW-16).
    checks.eq(section, "out1", "Buff", 0)
    release = checks.num(section, "out1", "FullState")
    _report(
        checks,
        f"{section} normal legs within 0.25 s",
        release not in (LOWER_SLOW, LOWER_SLOW_BACK),
        f"fullState={release}",
    )
    _ramp(checks, section)
    checks.false(section, "after", "SlowOn")
    _ratio(checks, section, "after", SAME_RATIO, "normal speed after the release")
    _blends(checks, section, arm is not None)


type Ramp = tuple[float, float, float, float]


def _ramp(checks: Checks, section: str, ramp: tuple[Ramp, Ramp] = (RAMP_IN, RAMP_OUT), gap: float = RAMP_GAP) -> None:
    """R-SLOW-21: the speed property ramps linearly over 1 s, in and out.
    Expected ratio to the normal speed at each 0.25 s sample, within
    RAMP_TOLERANCE (tick and level steps). Negative: not at the end value
    after the first 0.25 s (no jump): first sample more than gap off it."""
    ref = checks.num(section, "ref", "SpeedProp1000")
    samples = range(1, RAMP_SAMPLES + 1)
    for tag, want in zip(("in", "out"), ramp, strict=True):
        got = checks.nums(section, [(f"{tag}{i}", "Prop1000") for i in samples])
        levels = [checks.num(section, f"{tag}{i}", "Level") for i in samples]
        ratios = None if not ref or got is None else [g / ref for g in got]
        ok = ratios is not None and all(abs(r - w) <= RAMP_TOLERANCE for r, w in zip(ratios, want, strict=True))
        _report(
            checks,
            f"{section} speed ramps {tag} over 1 s",
            ok,
            f"ref={ref} props={got} ratios={ratios} want={want} levels={levels}",
        )
        first = None if ratios is None else ratios[0]
        end = want[-1]
        _report(
            checks,
            f"{section} {tag} not at once",
            first is not None and abs(first - end) > gap,
            f"first={first} end={end} gap={gap}",
        )


def _blends(checks: Checks, section: str, arms: bool) -> None:
    """R-SLOW-20: into and out of the slow walk with SLOW_BLEND_MS, legs and
    (not aiming) arms; the normal walk start does not use it (negative)."""
    keys = ("LowerBlendMs", "UpperBlendMs")
    print(
        f"{section} blends raw: "
        + " ".join(f"{tag}:{key}={checks.value(section, tag, key)}" for tag in ("ref", "slow", "after") for key in keys)
    )
    for key in keys[: 2 if arms else 1]:
        checks.eq(section, "slow", key, SLOW_BLEND_MS)
        checks.eq(section, "after", key, SLOW_BLEND_MS)
        got = checks.num(section, "ref", key)
        _report(
            checks, f"{section} ref {key} not the slow blend", got is not None and got != SLOW_BLEND_MS, f"got={got}"
        )


def _arms(checks: Checks, section: str, arm: str | None) -> None:
    """R-SLOW-19: not aiming, the upper body plays the slow arm clip; none
    without Shift and after the release (negative). Raw: plays, start time."""
    checks.raw(section, "slow", ("ArmPlays", "ArmTimeMs"))
    for tag in ("ref", "after"):
        upper = checks.num(section, tag, "Upper")
        _report(checks, f"{section} {tag} no slow arms", upper not in (UPPER_SLOW, UPPER_SLOW_BACK), f"upper={upper}")
    if arm is None:
        upper = checks.num(section, "slow", "Upper")
        _report(checks, f"{section} slow no slow arms", upper not in (UPPER_SLOW, UPPER_SLOW_BACK), f"upper={upper}")
        return
    checks.eq(section, "slow", "Upper", UPPER_SLOW_BACK if arm == ARM_BACK else UPPER_SLOW)
    checks.eq(section, "slow", "UpperClip", arm)
    checks.gt(section, "slow", "ArmPlays", 0)


def check_free(checks: Checks) -> None:
    s = "slow_free"
    _walk(checks, s, LOWER_SLOW, "Attack,Walk,Slow,Forward")
    _facing_kept(checks, s)


def check_pnc(checks: Checks) -> None:
    s = "slow_pnc"
    _walk(checks, s, LOWER_SLOW, "Attack,Walk,Slow,Forward")
    # R-SLOW-4: the move order stays.
    checks.gt(s, "slow", "Orders", 0)
    checks.true(s, "slow", "MoveOrder")
    _facing_kept(checks, s)


def check_strafe(checks: Checks) -> None:
    s = "slow_strafe"
    _walk(checks, s, LOWER_SLOW, "Attack,Walk,Slow,Left")
    checks.true(s, "slow", "HoldStrafe")
    _facing_kept(checks, s)


def check_back(checks: Checks) -> None:
    s = "slow_back"
    _walk(checks, s, LOWER_SLOW_BACK, "Attack,Walk,Slow,Back", ARM_BACK)
    checks.true(s, "slow", "HoldStrafe")
    _facing_kept(checks, s)


def check_aim(checks: Checks) -> None:
    s = "slow_aim"
    _walk(checks, s, LOWER_SLOW, "Attack,Walk,Slow,Forward", None)
    # R-SLOW-17: the upper body stays on the aim.
    checks.true(s, "slow", "Aim")
    checks.eq(s, "slow", "UpperState", UPPER_AIM_MID)
    _facing_kept(checks, s)


# Kerrigan's slow script walk clip: engine clip time over game time per
# unit of script scale (about 0.72, SPEC-TPS T43); over the 0.5 s window
# the slow clip does not wrap. The normal clip may wrap: its rate is the
# script scale x the same factor, raw only. Slow 0.5 x normal, under 0.6.
KERRIGAN_ENGINE_PER_SCALE = (0.6, 0.85)
KERRIGAN_ENGINE_SLOW_MAX = 0.6


def _kerrigan(checks: Checks, s: str, lower: int) -> None:
    """Kerrigan slow walk (operator 2026-11-23): 2.6 to 1.3 on her own
    buff and ramp, her own walk clips slowed with her speed. Negatives:
    no slow clip, no slow arms, no buff without Shift and after it, never
    Tosh's buff."""
    checks.true(s, "", "heroIsKerrigan")
    checks.eq(s, "", "resetBuff", 0)
    checks.eq(s, "", "starts", 1)
    for tag, buff in (("ref", 0), ("slow", 1), ("after", 0)):
        checks.eq(s, tag, "Buff", buff)
        checks.eq(s, tag, "BuffTosh", 0)
        checks.eq(s, tag, "SlowOn", buff == 1)
        checks.eq(s, tag, "FullState", lower)
        clip = checks.text(s, tag, "Clip")
        _report(checks, f"{s} {tag} no slow clip", clip is not None and "Slow" not in clip, f"clip={clip!r}")
        upper = checks.num(s, tag, "Upper")
        _report(checks, f"{s} {tag} no slow arms", upper not in (UPPER_SLOW, UPPER_SLOW_BACK), f"upper={upper}")
    for tag, want in zip(("ref", "slow"), KERRIGAN_PROP1000, strict=True):
        got = checks.num(s, tag, "SpeedProp1000")
        _report(
            checks,
            f"{s} {tag} speed property",
            got is not None and abs(got - want) <= KERRIGAN_PROP_TOLERANCE,
            f"prop1000={got} want={want}",
        )
    _ratio(checks, s, "slow", KERRIGAN_SLOW_RATIO, "Kerrigan slow walk is 50 % speed")
    _ramp(checks, s, (KERRIGAN_RAMP_IN, KERRIGAN_RAMP_OUT), KERRIGAN_RAMP_GAP)
    _ratio(checks, s, "after", SAME_RATIO, "Kerrigan normal speed after the release")


def check_kerrigan(checks: Checks) -> None:
    _kerrigan(checks, "slow_kerrigan", LOWER_NONE)


def check_kerrigan_aim(checks: Checks) -> None:
    """Aiming she walks on the script walk clip: its rate follows her speed."""
    s = "slow_kerrigan_aim"
    _kerrigan(checks, s, LOWER_WALK)
    scale = checks.nums(s, [("ref", "WalkScale1000"), ("slow", "WalkScale1000")])
    ratio = None if scale is None or not scale[0] else scale[1] / scale[0]
    _report(
        checks,
        f"{s} walk clip rate is 50 %",
        ratio is not None and KERRIGAN_SLOW_RATIO[0] <= ratio <= KERRIGAN_SLOW_RATIO[1],
        f"scale1000={scale} ratio={ratio}",
    )
    clip_keys = ("ClipLenMs", "ClipAdvMs", "ClipGameMs")
    for tag in ("ref", "slow"):
        checks.raw(s, tag, clip_keys)  # engine clip
    clip = checks.nums(s, [("slow", key) for key in clip_keys])
    if scale is None or clip is None or not scale[0] or not scale[1] or not clip[0] or not clip[2]:
        _report(checks, f"{s} engine plays her walk at the slow script rate", False, f"scale={scale} clip={clip}")
        return
    length, adv, game = clip
    rate = (adv % length) / game
    per = rate * 1000 / scale[1]
    ok = KERRIGAN_ENGINE_PER_SCALE[0] <= per <= KERRIGAN_ENGINE_PER_SCALE[1]
    _report(
        checks,
        f"{s} engine plays her walk at the slow script rate",
        ok,
        f"rate={rate} scale1000={scale[1]} per={per} want {KERRIGAN_ENGINE_PER_SCALE}",
    )
    normal = per * scale[0] / 1000
    _report(
        checks,
        f"{s} engine walk is slowed",
        rate < KERRIGAN_ENGINE_SLOW_MAX * normal,
        f"slow={rate} normal={normal} want < {KERRIGAN_ENGINE_SLOW_MAX} x",
    )


def _travel_ratio(checks: Checks, section: str, tags: tuple[str, str], window: tuple[float, float], label: str) -> None:
    """Engine travel of one window (tags[0]) over another's (tags[1])."""
    tag, base = tags
    den, num = checks.num(section, base, "Speed1000"), checks.num(section, tag, "Speed1000")
    ratio = None if not den or num is None else num / den
    ok = ratio is not None and window[0] <= ratio <= window[1]
    _report(checks, f"{section} {label}", ok, f"{base}={den} {tag}={num} ratio={ratio} want={window}")


def check_stat(checks: Checks) -> None:
    """R-SLOW-23, R-PROG-17: movement speed points join the slow walk.
    Travel is the proof; the speed property, the data value and the stacks
    are raw (the engine facts are not confirmed, O-PROG-27)."""
    s = "slow_stat"
    tags = ("base", "ref", "slow", "after", "none")
    stat_keys = ("Speed1000", "SpeedProp1000", "Data1000", "Want1000", "Stacks", "Points", "Buff", "Level", "Steps")
    for tag in tags:
        checks.raw(s, tag, stat_keys)
    checks.eq(s, "", "resetBuff", 0)
    for tag, points in zip(tags, (0, STAT_POINTS, STAT_POINTS, STAT_POINTS, 0), strict=True):
        checks.eq(s, tag, "Points", points)
        checks.eq(s, tag, "Stacks", points)
    # The points speed the walk up: +1 % each.
    _travel_ratio(checks, s, ("ref", "base"), STAT_RATIO, f"{STAT_POINTS} points walk {STAT_POINTS} % faster")
    # The slow walk slows the speed with the points: the regression was a
    # slow walk at full speed.
    checks.eq(s, "slow", "Buff", 1)
    checks.true(s, "slow", "SlowOn")
    checks.eq(s, "slow", "FullState", LOWER_SLOW)
    _ratio(checks, s, "slow", SLOW_RATIO, "slow walk with points is 30 % of the walk with points")
    _ramp(checks, s)
    # Released: the walk with points again.
    checks.eq(s, "after", "Buff", 0)
    _ratio(checks, s, "after", SAME_RATIO, "walk with points after the release")
    # Negative: the points taken back, the data speed again; no stack left.
    _travel_ratio(checks, s, ("none", "base"), SAME_RATIO, "no points, the first speed again")
    checks.eq(s, "", "presses", 1)
    checks.eq(s, "", "starts", 1)


def check_switch(checks: Checks) -> None:
    s = "slow_switch"
    checks.eq(s, "", "toshBuffBefore", 1)
    checks.eq(s, "", "toshBuffAway", 0)
    # Kerrigan slow walks too (operator 2026-11-23): Shift held, she gets it.
    checks.eq(s, "", "kerriganBuff", 1)
    checks.eq(s, "", "kerriganToshBuff", 0)
    checks.eq(s, "", "levelAway", KERRIGAN_LEVEL_AWAY)
    checks.true(s, "", "slowOnAway")
    checks.eq(s, "", "toshBuffBack", 1)
    checks.true(s, "", "slowOnBack")
    checks.eq(s, "", "toshBuffEnd", 0)


def check_intro(checks: Checks) -> None:
    s = "slow_intro"
    checks.eq(s, "", "introBuff", 0)
    checks.false(s, "", "introSlowOn")
    checks.eq(s, "", "afterBuff", 1)
    checks.true(s, "", "afterSlowOn")


def _jump(checks: Checks, section: str, press_state: int) -> None:
    """R-SLOW-18: the jump takes off from the regular walk."""
    checks.eq(section, "", "preBuff", 1)
    checks.eq(section, "", "preFullState", LOWER_SLOW)
    checks.true(section, "", "pressOk")
    checks.eq(section, "", "slowJumps", 1)
    checks.eq(section, "", "pressBuff", 0)
    checks.eq(section, "", "pressLevel", 0)
    checks.eq(section, "", "pressFullState", press_state)
    checks.eq(section, "", "pressBase", LOWER_WALK)
    checks.eq(section, "", "pressBursts", 1)
    checks.eq(section, "", "airBuff", 0)
    checks.false(section, "", "airSlowOn")
    log = checks.need_text(section, "", "clipLog")
    clips = [] if log is None else [clip for clip in log.split(";") if clip]
    print(f"{section} clips: {clips}")
    checks.raw(section, "", ("slowJumpGaitMs", "pressStride"))
    ok = (
        bool(clips)
        and re.fullmatch(r"Jump,Start,\w+(,\w+)?,0[12],Leg", clips[0]) is not None
        and "Slow" not in "".join(clips)
    )
    _report(checks, f"{section} takes off from the regular walk", ok, f"first={clips[:1]}")
    # Back on the ground with Shift held: the slow walk returns.
    checks.eq(section, "", "endPhase", JUMP_NONE)
    checks.eq(section, "", "endBuff", 1)
    checks.eq(section, "", "endFullState", LOWER_SLOW)


def check_jump_aim(checks: Checks) -> None:
    _jump(checks, "slow_jump_aim", LOWER_WALK)


def check_jump_pnc(checks: Checks) -> None:
    _jump(checks, "slow_jump_pnc", LOWER_NONE)


CHECKS = {
    "slow_free": check_free,
    "slow_pnc": check_pnc,
    "slow_strafe": check_strafe,
    "slow_back": check_back,
    "slow_aim": check_aim,
    "slow_kerrigan": check_kerrigan,
    "slow_kerrigan_aim": check_kerrigan_aim,
    "slow_switch": check_switch,
    "slow_intro": check_intro,
    "slow_stat": check_stat,
    "slow_jump_aim": check_jump_aim,
    "slow_jump_pnc": check_jump_pnc,
}


def _common(checks: Checks, section: str) -> None:
    """Real mouse input makes a run invalid."""
    clicks = [checks.num(section, tag, "RealClicks") for tag in ("ref", "slow", "after", "end")]
    seen = [value for value in clicks if value is not None]
    _report(checks, f"{section} no real clicks", bool(seen) and all(value == 0 for value in seen), f"clicks={seen}")


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    group = selected_group()
    for name in GROUPS:
        if group not in ("all", name):
            continue
        for section in SECTIONS[name]:
            _common(checks, section)
            CHECKS[section](checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="slowwalk",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("slowwalk"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["slowwalk"],
        ready_section="slow_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
