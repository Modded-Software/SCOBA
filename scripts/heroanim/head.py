"""Head look (R-TPS-13, 16): static head-only clips on a pitch x yaw grid.

Group number = (yaw step - 1) * HEAD_TILT_STEPS + pitch step. They sit above
every upper-body clip, so the head owns its bone while aiming and attacking.
"""

from __future__ import annotations

from character_anim_m3 import (
    TRACK_ROT,
    Groups,
    axis_quaternion,
    clone_stc,
    quat_multiply,
    quat_of,
    set_quat,
)
from heroanim.pitch import PITCH_SAMPLES, PitchSpec, make_pitch_group
from heroanim.rig import pitch_axis, yaw_axis
from vendor.m3addon import m3

HEAD_TILT_GROUP = "Ready Cover"
HEAD_TILT_SOURCE = "Stand"
HEAD_TILT_MAX_DEG = 30.0  # operator 2026-11-21 (was 15)
HEAD_TILT_STEPS = 9
HEAD_YAW_MAX_DEG = 25.0
HEAD_YAW_STEPS = 11
HEAD_TILT_FRAME_MS = 100
HEAD_TILT_PRIORITY = 14
CHAIN_LOG_DEPTH = 8  # bones of a chain the build log names


class NoHeadBone(KeyError):
    def __init__(self, head: str) -> None:
        super().__init__(f"head bone {head} not in the model")


class HeadAxesEqual(ValueError):
    def __init__(self, head: str, axis: str) -> None:
        super().__init__(f"head {head}: yaw axis {axis} equals the pitch axis")


class HeadNotAnimated(ValueError):
    def __init__(self, head: str) -> None:
        super().__init__(f"{HEAD_TILT_SOURCE} does not animate the head bone {head}")


def bone_chain(model: m3.MODL, name: str) -> str:
    """The bone and its parents, for the build log."""
    names = {bone.name: index for index, bone in enumerate(model.bones)}
    index = names[name]
    chain: list[str] = []
    while index >= 0 and len(chain) < CHAIN_LOG_DEPTH:
        chain.append(str(model.bones[index].name))
        index = model.bones[index].parent
    return ">".join(chain)


def head_source_clip(model: m3.MODL, groups: Groups, head: str, head_id: int) -> m3.STC_:
    """The stand clip on the head's rotation only."""
    stand_source = model.sequenceTransformationCollections[groups[HEAD_TILT_SOURCE].stcIndices[0]]
    pairs = [pair for pair in zip(stand_source.animIds, stand_source.animRefs, strict=True) if pair[0] == head_id]
    if not pairs:
        raise HeadNotAnimated(head)
    head_source = clone_stc(stand_source)
    head_source.animIds = [pair[0] for pair in pairs]
    head_source.animRefs = [pair[1] for pair in pairs]
    return head_source


def make_head_groups(model: m3.MODL, groups: Groups, head: str) -> str:
    """One head-only clip per pitch x yaw step, from the stand pose."""
    if not any(bone.name == head for bone in model.bones):
        raise NoHeadBone(head)
    # Both axes come from the rest pose (heroanim.rig): the head's own.
    turn_axis, yaw_sign = yaw_axis(model, head)
    nod_axis, pitch_sign = pitch_axis(model, head)
    if turn_axis == nod_axis:
        raise HeadAxesEqual(head, turn_axis)
    print(f"head {head}: pitch {nod_axis} {pitch_sign:+.0f}, yaw {turn_axis} {yaw_sign:+.0f}")
    head_id = next(bone.rotation.header.animId for bone in model.bones if bone.name == head)
    head_source = head_source_clip(model, groups, head, head_id)
    for yaw_step in range(HEAD_YAW_STEPS):
        yaw = HEAD_YAW_MAX_DEG * ((2.0 * yaw_step / (HEAD_YAW_STEPS - 1)) - 1.0)
        for step in range(HEAD_TILT_STEPS):
            angle = HEAD_TILT_MAX_DEG * ((2.0 * step / (HEAD_TILT_STEPS - 1)) - 1.0)
            name = f"{HEAD_TILT_GROUP} {yaw_step * HEAD_TILT_STEPS + step + 1:02d}"
            # Built level, then each key gets the yaw and the pitch, in that order.
            spec = PitchSpec(
                name=name,
                upper_name=HEAD_TILT_SOURCE,
                source_ms=0,
                bones=(head,),
                weights=(1.0,),
                axis=nod_axis,
                sign=pitch_sign,
                min_degrees=0.0,
                max_degrees=0.0,
                duration_ms=HEAD_TILT_FRAME_MS,
                samples=PITCH_SAMPLES,
                priority=HEAD_TILT_PRIORITY,
            )
            make_pitch_group(model, groups, head_source, spec)
            stc = model.sequenceTransformationCollections[groups[name].stcIndices[0]]
            look = quat_multiply(
                axis_quaternion(turn_axis, yaw_sign * yaw), axis_quaternion(nod_axis, pitch_sign * angle)
            )
            for anim_id, anim_ref in zip(stc.animIds, stc.animRefs, strict=True):
                if anim_id != head_id or (anim_ref >> 16) & 0xFFFF != TRACK_ROT:
                    continue
                for key in stc.sd4q[anim_ref & 0xFFFF].keys:
                    set_quat(key, quat_multiply(quat_of(key), look))
    return head
