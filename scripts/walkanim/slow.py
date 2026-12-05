"""Slow walk leg clips on Alt (REQ-SLOW-WALK R-SLOW-10..12, 15, 18).

The bake turns `Walk Slow Leg` (the stock `Walk Slow` on the lower bones,
made by character_anim_assets CLIP_JOBS) into one clip per walk direction,
the same way the aim walk clips come from `Walk Leg`. The check reads the
built model and the map script: clip set, lengths, lower bones only, the
stride speed and the foot phase the script constants assume."""

from __future__ import annotations

import itertools
import math
import re

from character_anim_m3 import (
    Bake,
    ClipJob,
    Direction,
    Fail,
    Groups,
    WalkTurns,
    append_stc,
    clone_group,
    clone_sequence,
    clone_stc,
    make_lower_group,
    reverse_lower,
    sequences_by_name,
)
from jumpanim.kin import FEET, clip_pose, foot_positions, group_clip
from vendor.m3addon import m3

SLOW_HEROES = ("tosh",)
SOURCE = "Walk Slow"
LEG = "Walk Slow Leg"
PREFIX = "Attack Walk Slow "
WALK = "Walk Leg"
ARM = "Walk Slow Arm"
ARM_BACK = "Walk Slow Arm Back"
ARM_PRIORITY = 10  # as the other upper clips (make_clip "upper")
ARM_RE = re.compile(r'gf_AnimConfigUpper\(lp_profile, c_ANIM_UPPER_WALK_SLOW(?:_BACK)?, "(Walk,Slow,Arm[A-Za-z,]*)"')
# Engine walk calibration: the stock walk at clip rate 1 covers
# WalkAnimMoveSpeed game units/s (ActorData `ToshSCOBAUnit`).
WALK_ANIM_MOVE_SPEED = 3.0
STEP_MS = 10
STRIDE_TOLERANCE = 0.02  # part of the stride speed
PHASE_TOLERANCE = 0.02  # part of the walk cycle
CONST_RE = re.compile(r"const fixed (c_ANIM_SLOW_\w+) = (-?[0-9.]+);")
CLIP_RE = re.compile(r'gf_AnimConfigAimDir\(lp_profile, lp_state, (c_ANIM_DIR_\w+), "(Attack,Walk,Slow,[A-Za-z,]+)"\)')


class LengthDiffers(ValueError):
    def __init__(self, name: str, length: int, source_length: int) -> None:
        super().__init__(f"{name} length {length} differs from {SOURCE} {source_length}")


def make_slow_groups(model: m3.MODL, groups: Groups, walk: WalkTurns) -> str:
    """Directional slow leg clips from `Walk Slow Leg` (R-SLOW-11, 12)."""
    for direction in walk.directions:
        make_lower_group(model, groups, walk.clip(PREFIX + direction[0], LEG, direction), walk.leg_turn)
    lengths = {sequence.name: sequence.animEndInMS - sequence.animStartInMS for sequence in model.sequences}
    for name in [LEG] + [PREFIX + direction for direction, _, _ in walk.directions]:
        if lengths[name] != lengths[SOURCE]:
            raise LengthDiffers(name, lengths[name], lengths[SOURCE])
    return f"slow: {len(walk.directions) + 1} clips, {lengths[SOURCE]} ms"


def make_slow_arms(bake: Bake, arm_ids: set[int]) -> str:
    """Upper-body slow walk (R-SLOW-19): `Walk Slow` on the attack bones, and
    the same played in reverse for the reversed (back) leg clips."""
    model = bake.model
    arm_index = bake.split(SOURCE, arm_ids, ClipJob(name=ARM, bone_group="upper"))
    back = clone_stc(model.sequenceTransformationCollections[arm_index])
    back.name = ARM_BACK
    reverse_lower(back)
    back_group = clone_group(bake.groups[ARM])
    back_group.name = ARM_BACK
    back_group.stcIndices = [append_stc(model, back, ARM_PRIORITY)]
    model.sequenceTransformationGroups.append(back_group)
    bake.groups[ARM_BACK] = back_group
    back_sequence = clone_sequence(sequences_by_name(model)[ARM])
    back_sequence.name = ARM_BACK
    model.sequences.append(back_sequence)
    return f"arms: {ARM}, {ARM_BACK}"


def planted_speed(model: m3.MODL, name: str) -> float:
    """Median ground speed of the lower foot, model units/s."""
    _, start, end, _ = group_clip(model, name)
    rows = [foot_positions(model, clip_pose(model, name, ms)) for ms in range(0, end - start + 1, STEP_MS)]
    speeds: list[float] = []
    for a, b in itertools.pairwise(rows):
        low = min(FEET, key=lambda foot: a[foot][2])
        speeds.append(math.hypot(b[low][0] - a[low][0], b[low][1] - a[low][1]) / (STEP_MS / 1000.0))
    speeds.sort()
    return speeds[len(speeds) // 2]


def left_lead_phase(model: m3.MODL, name: str) -> float:
    """Walk phase (0..1) where the left foot is furthest ahead (model forward is -Y)."""
    _, start, end, _ = group_clip(model, name)
    span = end - start
    best = max(range(0, span, 5), key=lambda ms: lead(model, name, ms))
    return best / span


def lead(model: m3.MODL, name: str, ms: int) -> float:
    feet = foot_positions(model, clip_pose(model, name, ms))
    return feet["BoneFootR"][1] - feet["BoneFootL"][1]


def stride_speed(model: m3.MODL) -> float:
    """Game units/s the slow clip covers at rate 1 (R-SLOW-15)."""
    return WALK_ANIM_MOVE_SPEED * planted_speed(model, LEG) / planted_speed(model, WALK)


def phase_gap(a: float, b: float) -> float:
    gap = abs(a - b) % 1.0
    return min(gap, 1.0 - gap)


class SlowClips:
    """What the slow walk check reads of a built model: its clips, their
    lengths, and which bone each animation id moves."""

    def __init__(self, model: m3.MODL, upper_bones: set[str], fail: Fail) -> None:
        self.model = model
        self.upper_bones = upper_bones
        self.fail = fail
        self.groups = {group.name: group for group in model.sequenceTransformationGroups}
        self.lengths = {sequence.name: sequence.animEndInMS - sequence.animStartInMS for sequence in model.sequences}
        self.owner: dict[int, str] = {}
        for bone in model.bones:
            for anim_id in (bone.location.header.animId, bone.rotation.header.animId, bone.scale.header.animId):
                self.owner[anim_id] = str(bone.name)

    def bones(self, name: str, what: str) -> set[str]:
        """The bones a clip moves. The clip is there, as long as the source."""
        if name not in self.groups:
            self.fail(f"{what} {name!r} is missing")
        if self.lengths.get(name) != self.lengths[SOURCE]:
            self.fail(f"{what} {name} length {self.lengths.get(name)} differs from {SOURCE} {self.lengths[SOURCE]}")
        return {self.owner.get(anim_id, "?") for anim_id in self.stc(name).animIds}

    def stc(self, name: str) -> m3.STC_:
        return self.model.sequenceTransformationCollections[self.groups[name].stcIndices[0]]

    def check_legs(self, names: list[str]) -> None:
        for name in names:
            bad = sorted(self.bones(name, "slow walk clip") & self.upper_bones)
            if bad:
                self.fail(f"slow walk clip {name} animates non-leg bones: {bad}")

    def check_arms(self) -> None:
        """R-SLOW-19: the arm clips, upper bones only, the length of the legs."""
        for name in (ARM, ARM_BACK):
            legs = sorted(self.bones(name, "slow walk arm clip") - self.upper_bones)
            if legs:
                self.fail(f"slow walk arm clip {name} animates non-upper bones: {legs}")
            priority = self.stc(name).priority
            if priority != ARM_PRIORITY:
                self.fail(f"slow walk arm clip {name} priority {priority}, want {ARM_PRIORITY}")


def check_slow(
    model: m3.MODL, galaxy: str, directions: tuple[Direction, ...], upper_bones: set[str], fail: Fail
) -> list[str]:
    """The baked slow clips and the script constants agree (R-SLOW-10..12, 15, 18)."""
    slow = SlowClips(model, upper_bones, fail)
    names = [LEG] + [PREFIX + direction for direction, _, _ in directions]
    slow.check_legs(names)
    consts = {name: float(value) for name, value in CONST_RE.findall(galaxy)}
    stride = stride_speed(model)
    script_stride = consts.get("c_ANIM_SLOW_STRIDE", -1.0)
    if abs(script_stride - stride) > STRIDE_TOLERANCE * stride:
        fail(f"c_ANIM_SLOW_STRIDE {script_stride} differs from the baked stride {stride:.4f}")
    offset = left_lead_phase(model, LEG) - left_lead_phase(model, WALK)
    script_offset = consts.get("c_ANIM_SLOW_GAIT_OFFSET", -9.0)
    if phase_gap(script_offset, offset) > PHASE_TOLERANCE:
        fail(f"c_ANIM_SLOW_GAIT_OFFSET {script_offset} differs from the foot phase offset {offset:.3f}")
    clips = sorted(clip.replace(",", " ") for _, clip in CLIP_RE.findall(galaxy))
    if clips != sorted(names[1:]):
        fail(f"script slow clips {clips} differ from the baked clips")
    slow.check_arms()
    arms = sorted(clip.replace(",", " ") for clip in ARM_RE.findall(galaxy))
    if arms != sorted((ARM, ARM_BACK)):
        fail(f"script slow arm clips {arms} differ from the baked clips")
    source_ms = slow.lengths[SOURCE]
    return [
        f"{len(names)} leg clips, {source_ms} ms, lower bones only; arms {ARM}, {ARM_BACK}, upper bones only",
        f"stride {stride:.4f} game units/s (script {script_stride}, +-{STRIDE_TOLERANCE * 100:.0f}%)",
        f"foot phase offset {offset:.3f} (script {script_offset}, +-{PHASE_TOLERANCE})",
    ]
