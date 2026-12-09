"""Damage indicators profile (REQ-DAMAGE-FX): hit shake, low-health blur,
screen overlays, hit arc. The look of each on the screen is an operator check.

The camera height offset, the roll and the DOF values have no engine
getter: the checks read the values the map wrote. Whether a splat or the
arc is shown is the engine's own answer.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import workpaths
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Change, Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .registry import PROFILE_BANKS, profile_output

ROOT = project_root()
GROUPS = ("shake", "blur", "splats", "arc", "scene")

# The map's constants (systems/hurt, ui/hurt_overlay, core/constants).
# tests/hurt/test_hurt_profile pins each one to the Galaxy source.
LIFE_START = 60.0
LIFE_FULL = 15.0
HIT_MIN = 0.01
HIT_FULL = 0.25
SHAKE_LO = 0.02
SHAKE_HI = 0.12
TIME_LO = 0.25
TIME_HI = 0.6
TICK = 0.0625
STAGES = 3
STAGE_ALPHA = 230
ROLL_PER_HEIGHT = 8.0
SET_BLOOD = 1
SET_CRACK = 2
ARC_TURN = -1.0
DOF_HURT_NEAR = 1.5  # operator 2026-12-09: more near blur (was c_CAM_DOF_K_MAX 1.4)
DOF_HURT_FAR = 2.5  # operator 2026-12-09: less far blur (was 4.0)
# The harness's (galaxy/hurt.galaxy), pinned by the same test.
LIFE_MAX = 5000
PART_LIFE = 40.0
MECH_HERO = "VikingFighter"  # c_TEST_VIKING_TYPE, the Alt+4 test unit
BIO_HERO = "ToshSCOBA"

SHAKE = "ht_shake"
BLUR = "ht_blur"
SPLAT = "ht_splats"
ARC = "ht_arc"
SCENE = "ht_scene"
DIRECTIONS = (("east", 0.0), ("north", 90.0), ("west", 180.0), ("south", 270.0))
BEARING_SLACK = 5.0  # degrees: the source stands 3 away, placed by the engine
TURN_SLACK = 2.0
DOF_SLACK = 4  # x100
SNAP_RAW = ("Life10", "LifeMax", "LifePct100", "Alive", "HeroType", "Arm100", "Alphas", "CamYaw100", "Bearing100")
SCREEN_RAW = (*SNAP_RAW, "Set", "Stages", "StagesVisible", "Alpha0", "Alpha1", "Alpha2", "Mech", "Bio", "Cine")
DIR_RAW = (
    *SNAP_RAW,
    "LastShare10000",
    "PeakH10000",
    "PeakR100",
    "ShakeTicks",
    "DirH10000",
    "DirR100",
)


class UnknownGroup(SystemExit):
    """A group name the profile has no scenarios for."""

    def __init__(self, group: str) -> None:
        super().__init__(f"unknown hurt group: {group}; choose all or one of {', '.join(GROUPS)}")


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def share_of(life_percent: float) -> float:
    """The health share h of a life percentage: 0 healthy, 1 near death."""
    return max(0.0, min(1.0, (LIFE_START - life_percent) / (LIFE_START - LIFE_FULL)))


def level_of(hit_share: float) -> float:
    """The strength of a hit of `hit_share` of max life: 0 to 1."""
    return max(0.0, min(1.0, (hit_share - HIT_MIN) / (HIT_FULL - HIT_MIN)))


def jolt_of(hit_share: float) -> float:
    return SHAKE_LO + level_of(hit_share) * (SHAKE_HI - SHAKE_LO)


def time_of(hit_share: float) -> float:
    return TIME_LO + level_of(hit_share) * (TIME_HI - TIME_LO)


def stage_in(h: float, i: int) -> float:
    """How far stage `i` is in at health share `h`: its own third."""
    return max(0.0, min(1.0, h * STAGES - i))


def stage_alpha(h: float, i: int, hero_set: int) -> int:
    """Alpha of stage `i`: blood hands over to the next, cracks stay on."""
    out = 1.0
    if hero_set == SET_BLOOD and i < STAGES - 1:
        out = 1.0 - stage_in(h, i + 1)
    return int(stage_in(h, i) * out * STAGE_ALPHA)


def turn_gap(a: float, b: float) -> float:
    """Degrees between two angles, the short way round."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


def arc_turn(bearing: float, camera_yaw: float) -> float:
    """The arc's screen turn for a hit from `bearing` seen at `camera_yaw`."""
    return ARC_TURN * ((bearing - camera_yaw + 180.0) % 360.0 - 180.0)


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="hurt",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("hurt"),
        bank_names=PROFILE_BANKS["hurt"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "hurt.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/hurt/common",
            "scripts/test/hurt/hurt",
        ),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_HurtTest_Init();"),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def _step(key: str, before: str, after: str) -> Change:
    return Change(key=key, before=before, after=after)


def _shake_fits(checks: Checks, tag: str) -> None:
    """The shake of the hit at `tag`, sized from the share the map banked."""
    banked = checks.need_num(SHAKE, tag, "LastShare10000")
    if banked is None:
        return
    jolt = jolt_of(banked / 10000.0)
    life = time_of(banked / 10000.0)
    # The first read is at most two loops into the fall.
    low = jolt * (1.0 - 2.0 * TICK / life)
    checks.between(SHAKE, tag, "PeakH10000", round(low * 10000.0) - 5, round(jolt * 10000.0) + 5)
    checks.between(SHAKE, tag, "ShakeTicks", round(life / TICK) - 3, round(life / TICK) + 3)
    checks.between(SHAKE, tag, "ShakeMs", round(life * 1000.0) - 70, round(life * 1000.0) + 70)
    checks.at_least(SHAKE, tag, "Flips", 1)
    # Over when read, a second after the hit.
    checks.eq(SHAKE, tag, "Left10000", 0)


def _no_shake(checks: Checks, tag: str) -> None:
    checks.eq(SHAKE, tag, "PeakH10000", 0)
    checks.eq(SHAKE, tag, "PeakR100", 0)
    checks.eq(SHAKE, tag, "ShakeTicks", 0)


def _dir_shake(checks: Checks, tag: str, vertical: bool) -> None:
    """A 10 % hit from a cardinal direction, camera facing east: the jolt
    lands on the channel of that direction, the other stays near zero."""
    jolt = jolt_of(0.10)
    life = time_of(0.10)
    checks.between(SHAKE, tag, "CamYaw100", -500, 500)
    checks.gt(SHAKE, tag, "ShakeTicks", 0)
    if vertical:
        low = jolt * (1.0 - 2.0 * TICK / life)
        checks.between(SHAKE, tag, "PeakH10000", round(low * 10000.0) - 5, round(jolt * 10000.0) + 5)
        checks.at_most(SHAKE, tag, "PeakR100", 10)
    else:
        checks.at_most(SHAKE, tag, "PeakH10000", 80)
        roll = round(jolt * ROLL_PER_HEIGHT * 100.0)
        checks.between(SHAKE, tag, "PeakR100", roll - 8, roll + 2)


def _opposite(checks: Checks, key: str, a: str, b: str) -> None:
    read = checks.nums(SHAKE, [(a, key), (b, key)])
    ok = read is not None and read[0] != 0 and read[1] != 0 and (read[0] > 0) != (read[1] > 0)
    checks.report(SHAKE, f"{a}/{b} {key} opposite", ok, f"got={read}")


def check_shake(checks: Checks) -> None:
    """R-HURT-1 to 3: a hit shakes by its share of max life, then ends."""
    for tag in ("idle", "small", "mid", "big", "other"):
        checks.raw(SHAKE, tag, (*SNAP_RAW, "LastShare10000", "Amp10000", "PeakH10000", "PeakR100", "ShakeTicks"))
    checks.eq(SHAKE, "idle", "LifeMax", LIFE_MAX)
    # Negative: no hit, no shake.
    _no_shake(checks, "idle")
    # Negative: a hit under the least share lands and shakes nothing.
    checks.decrease(SHAKE, "idle", "small", "Life10")
    checks.moved(SHAKE, _step("Skips", "idle", "small"), 1)
    checks.moved(SHAKE, _step("Hits", "idle", "small"), 0)
    checks.between(SHAKE, "small", "LastShare10000", 1, HIT_MIN * 10000.0 - 1)
    _no_shake(checks, "small")
    # 10 % of max life.
    checks.decrease(SHAKE, "small", "mid", "Life10")
    checks.moved(SHAKE, _step("Hits", "small", "mid"), 1)
    checks.between(SHAKE, "mid", "LastShare10000", 900, 1100)
    _shake_fits(checks, "mid")
    # 30 %: at or over the full share, the strongest shake.
    checks.decrease(SHAKE, "mid", "big", "Life10")
    checks.moved(SHAKE, _step("Hits", "mid", "big"), 1)
    checks.between(SHAKE, "big", "LastShare10000", 2800, 3100)
    _shake_fits(checks, "big")
    checks.rose(SHAKE, Change(key="PeakH10000", before="mid", after="big"), 0)
    checks.at_most(SHAKE, "big", "PeakH10000", round(SHAKE_HI * 10000.0) + 5)
    # Negative: damage to another unit is no hit on the hero.
    life = checks.nums(SHAKE, [("other", "Life10A"), ("other", "Life10B")])
    checks.report(SHAKE, "the other unit lost life", life is not None and life[1] < life[0], f"life10={life}")
    checks.moved(SHAKE, _step("Hits", "big", "other"), 0)
    checks.moved(SHAKE, _step("Skips", "big", "other"), 0)
    _no_shake(checks, "other")
    # R-HURT-2: the shake follows the direction of the hit, not a fixed axis.
    for tag in ("dirE", "dirN", "dirW", "dirS", "dirNone"):
        checks.raw(SHAKE, tag, DIR_RAW)
    _dir_shake(checks, "dirE", True)
    _dir_shake(checks, "dirW", True)
    _dir_shake(checks, "dirN", False)
    _dir_shake(checks, "dirS", False)
    _opposite(checks, "DirH10000", "dirE", "dirW")
    _opposite(checks, "DirR100", "dirN", "dirS")
    # Negative: a hit with no source shakes both channels, as before.
    checks.gt(SHAKE, "dirNone", "PeakH10000", 0)
    checks.gt(SHAKE, "dirNone", "PeakR100", 0)


def _dof_at(checks: Checks, tag: str, h: float) -> None:
    """Near and far DOF at `tag`: the full-life values moved by `h` toward the low-health ones."""
    base = checks.nums(BLUR, [("full", "DofNear100"), ("full", "DofFar100"), (tag, "DofNear100"), (tag, "DofFar100")])
    if base is None:
        checks.report(BLUR, f"{tag} DOF recorded", False, "a value is missing")
        return
    near = base[0] + (DOF_HURT_NEAR * 100.0 - base[0]) * h
    far = base[1] + max(DOF_HURT_FAR * 100.0 - base[1], 0.0) * h
    checks.report(BLUR, f"{tag} near DOF", abs(base[2] - near) <= DOF_SLACK, f"got={base[2]} want={near:.1f}")
    checks.report(BLUR, f"{tag} far DOF", abs(base[3] - far) <= DOF_SLACK, f"got={base[3]} want={far:.1f}")


def check_blur(checks: Checks) -> None:
    """R-DOF-8: the blur rises as life falls from 60 % to 15 %, also while aiming."""
    for tag in ("full", "part", "low", "floor", "aimLow", "aimFull", "back"):
        checks.raw(BLUR, tag, (*SNAP_RAW, "DofShare1000", "DofNear100", "DofFar100", "Aim"))
    # Negative: at full life nothing is added.
    checks.eq(BLUR, "full", "DofShare1000", 0)
    checks.lt(BLUR, "full", "DofNear100", DOF_HURT_NEAR * 100.0 - DOF_SLACK)
    checks.lt(BLUR, "full", "DofFar100", DOF_HURT_FAR * 100.0 - DOF_SLACK)
    part = share_of(PART_LIFE)
    checks.between(BLUR, "part", "DofShare1000", round(part * 1000.0) - 15, round(part * 1000.0) + 15)
    _dof_at(checks, "part", part)
    for tag in ("low", "floor"):
        checks.between(BLUR, tag, "DofShare1000", 990, 1000)
        _dof_at(checks, tag, 1.0)
    # Aiming: the aim's own near blur, the far blur of low health.
    checks.true(BLUR, "aimLow", "Aim")
    checks.eq(BLUR, "aimLow", "DofNear100", 100)
    checks.between(BLUR, "aimLow", "DofFar100", DOF_HURT_FAR * 100.0 - 1, DOF_HURT_FAR * 100.0 + 1)
    # Negative: aiming at full life has no far blur (R-DOF-4).
    checks.true(BLUR, "aimFull", "Aim")
    checks.eq(BLUR, "aimFull", "DofShare1000", 0)
    checks.eq(BLUR, "aimFull", "DofNear100", 100)
    checks.eq(BLUR, "aimFull", "DofFar100", 0)
    # Healed and out of the aim: the values of the start.
    checks.false(BLUR, "back", "Aim")
    checks.eq(BLUR, "back", "DofShare1000", 0)
    _dof_at(checks, "back", 0.0)


def _splats(checks: Checks, section: str, tag: str, shown: int) -> None:
    """`shown` overlays, by the map's count and by the engine's."""
    checks.eq(section, tag, "Stages", shown)
    checks.eq(section, tag, "StagesVisible", shown)


def _splats_near(checks: Checks, section: str, tag: str, lo: int, hi: int) -> None:
    """A count in a window: life creeps with regen between set and read, so
    near 15 % the handing-over stage can still be fading out."""
    checks.between(section, tag, "Stages", lo, hi)
    checks.between(section, tag, "StagesVisible", lo, hi)


def check_splats(checks: Checks) -> None:
    """R-HURT-5 to 7: overlays come as life falls; blood or cracks by the hero."""
    for tag in ("full", "part", "low", "cine", "cineOff", "healed", "mechPart", "mech", "bio"):
        checks.raw(SPLAT, tag, SCREEN_RAW)
    checks.true(SPLAT, "full", "Hooked")
    # Negative: none at full life.
    _splats(checks, SPLAT, "full", 0)
    # Part way: blood hands the first stage to the second; the third is hidden.
    part = share_of(PART_LIFE)
    _splats(checks, SPLAT, "part", 2)
    checks.between(SPLAT, "part", "Alpha0", stage_alpha(part, 0, SET_BLOOD) - 12, stage_alpha(part, 0, SET_BLOOD) + 12)
    checks.between(SPLAT, "part", "Alpha1", stage_alpha(part, 1, SET_BLOOD) - 12, stage_alpha(part, 1, SET_BLOOD) + 12)
    checks.eq(SPLAT, "part", "Alpha2", 0)
    checks.true(SPLAT, "part", "Bio")
    checks.eq(SPLAT, "part", "Set", SET_BLOOD)
    # Full share: only the last blood stage is left, or the one before it
    # still fading out while regen creeps over 15 %.
    _splats_near(checks, SPLAT, "low", 1, 2)
    checks.between(SPLAT, "low", "Alpha2", STAGE_ALPHA - 20, STAGE_ALPHA)
    checks.eq(SPLAT, "low", "Alpha0", 0)
    # Negative: cinematic mode shows none; the blur stays.
    checks.true(SPLAT, "cine", "Cine")
    _splats(checks, SPLAT, "cine", 0)
    checks.between(SPLAT, "cine", "DofShare1000", 990, 1000)
    checks.between(SPLAT, "cine", "DofFar100", DOF_HURT_FAR * 100.0 - 1, DOF_HURT_FAR * 100.0 + 1)
    checks.false(SPLAT, "cineOff", "Cine")
    _splats_near(checks, SPLAT, "cineOff", 1, 2)
    # Negative: healed, every overlay goes.
    _splats(checks, SPLAT, "healed", 0)
    # A mechanical hero: the crack set stays on and adds up.
    checks.eq(SPLAT, "mechPart", "HeroType", MECH_HERO)
    checks.true(SPLAT, "mechPart", "Mech")
    checks.false(SPLAT, "mechPart", "Bio")
    checks.eq(SPLAT, "mechPart", "Set", SET_CRACK)
    _splats(checks, SPLAT, "mechPart", 2)
    checks.eq(SPLAT, "mechPart", "Alpha0", STAGE_ALPHA)
    checks.eq(SPLAT, "mechPart", "Alpha2", 0)
    _splats(checks, SPLAT, "mech", STAGES)
    checks.eq(SPLAT, "mech", "Set", SET_CRACK)
    checks.true(SPLAT, "mech", "Mech")
    checks.between(SPLAT, "mech", "Alpha0", STAGE_ALPHA - 20, STAGE_ALPHA)
    checks.between(SPLAT, "mech", "Alpha2", STAGE_ALPHA - 20, STAGE_ALPHA)
    # Negative: the crack set does not stay on a biological hero.
    checks.eq(SPLAT, "bio", "HeroType", BIO_HERO)
    checks.eq(SPLAT, "bio", "Set", SET_BLOOD)
    _splats_near(checks, SPLAT, "bio", 1, 2)


def _no_arc(checks: Checks, tag: str) -> None:
    checks.false(ARC, tag, "ArcVisible")
    checks.eq(ARC, tag, "ArcAlpha", 0)


def _arc_from(checks: Checks, tag: str, angle: float) -> None:
    """A hit from `angle`: no arc before, the arc turned to it, no arc after."""
    _no_arc(checks, f"{tag}Pre")
    checks.moved(ARC, _step("Hits", f"{tag}Pre", tag), 1)
    checks.moved(ARC, _step("ArcShows", f"{tag}Pre", tag), 1)
    checks.true(ARC, tag, "ArcVisible")
    checks.gt(ARC, tag, "ArcAlpha", 0)
    read = checks.nums(ARC, [(tag, "Bearing100"), (tag, "CamYaw100"), (tag, "ArcAngle")])
    if read is None:
        checks.report(ARC, f"{tag} arc recorded", False, "a value is missing")
    else:
        bearing, yaw, turn = read[0] / 100.0, read[1] / 100.0, read[2]
        checks.report(ARC, f"{tag} bearing", turn_gap(bearing, angle) <= BEARING_SLACK, f"got={bearing} want={angle}")
        want = arc_turn(bearing, yaw)
        checks.report(ARC, f"{tag} arc turn", turn_gap(turn, want) <= TURN_SLACK, f"got={turn} want={want:.1f}")
    _no_arc(checks, f"{tag}End")
    checks.eq(ARC, f"{tag}End", "Left10000", 0)


def check_arc(checks: Checks) -> None:
    """R-HURT-8: the arc turns to the attacker and goes with the shake."""
    for tag, _ in DIRECTIONS:
        checks.raw(ARC, tag, (*SNAP_RAW, "ArcAngle", "ArcAlpha", "ArcShows", "ArcOn"))
    for tag, angle in DIRECTIONS:
        _arc_from(checks, tag, angle)
    # A quarter turn of the attacker is a quarter turn of the arc.
    turns = checks.nums(ARC, [(tag, "ArcAngle") for tag, _ in DIRECTIONS])
    for i in range(1, len(DIRECTIONS)):
        gap = None if turns is None else turn_gap(turns[i] - turns[i - 1], ARC_TURN * 90.0)
        ok = gap is not None and gap <= 2.0 * TURN_SLACK
        checks.report(ARC, f"{DIRECTIONS[i - 1][0]}->{DIRECTIONS[i][0]} quarter turn", ok, f"off={gap}")
    # Negative: a hit with no source, and one by the hero itself: a shake, no arc.
    for before, tag in (("southEnd", "none"), ("none", "self")):
        checks.moved(ARC, _step("Hits", before, tag), 1)
        checks.moved(ARC, _step("ArcShows", before, tag), 0)
        checks.gt(ARC, tag, "Left10000", 0)
        checks.false(ARC, tag, "ArcOn")
        _no_arc(checks, tag)
    # A hit with no source during a shake leaves that shake's arc.
    checks.moved(ARC, _step("Hits", "self", "keep"), 2)
    checks.true(ARC, "keep", "ArcVisible")
    kept = checks.num(ARC, "keep", "Bearing100")
    ok = kept is not None and turn_gap(kept / 100.0, 90.0) <= BEARING_SLACK
    checks.report(ARC, "keep bearing", ok, f"got100={kept} want=90.0")
    # Negative: cinematic mode shows no arc; the hit still shakes.
    checks.true(ARC, "cine", "Cine")
    checks.moved(ARC, _step("Hits", "cinePre", "cine"), 1)
    checks.moved(ARC, _step("ArcShows", "cinePre", "cine"), 0)
    checks.gt(ARC, "cine", "Left10000", 0)
    _no_arc(checks, "cine")


def check_scene(checks: Checks) -> None:
    """R-HURT-4, 7: in a scene a hit counts nothing and the screen is clear."""
    for tag in ("pre", "in", "out"):
        checks.raw(SCENE, tag, (*SNAP_RAW, "Scene", "Hits", "Skips", "Stages", "StagesVisible"))
    checks.false(SCENE, "pre", "Scene")
    _splats_near(checks, SCENE, "pre", 1, 2)
    # Negative: the hit lands (life falls) and is counted nowhere.
    checks.true(SCENE, "in", "Scene")
    checks.decrease(SCENE, "pre", "in", "Life10")
    checks.moved(SCENE, _step("Hits", "pre", "in"), 0)
    checks.moved(SCENE, _step("Skips", "pre", "in"), 0)
    _splats(checks, SCENE, "in", 0)
    checks.false(SCENE, "in", "ArcVisible")
    checks.false(SCENE, "out", "Scene")
    _splats_near(checks, SCENE, "out", 1, 2)


CHECKS: dict[str, Callable[[Checks], None]] = {
    "shake": check_shake,
    "blur": check_blur,
    "splats": check_splats,
    "arc": check_arc,
    "scene": check_scene,
}


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    # Real mouse input: raw data, never a check.
    checks.raw("meta", "", ("group", "RealClicks"))
    group = selected_group()
    for name in GROUPS:
        if group in ("all", name):
            CHECKS[name](checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="hurt",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("hurt"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["hurt"],
        ready_section="meta",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
