"""Pitch groups of generated hero models: a frozen upper pose turned from a
minimum to a maximum angle over one clip (the aim pose, the head, the throw)."""

from __future__ import annotations

from collections.abc import Callable

from pydantic import BaseModel, ConfigDict

from animation_tokens import validate_animation_name
from character_anim_m3 import (
    MIN_KEYS,
    TRACK_ROT,
    Axis,
    Groups,
    Quat,
    append_stc,
    axis_quaternion,
    clone_group,
    clone_key,
    clone_sequence,
    clone_stc,
    freeze_upper,
    quat_multiply,
    quat_of,
    sample_upper,
    sequences_by_name,
    set_quat,
)
from vendor.m3addon import m3

# turn(bone name, key rotation, degrees) -> the turned rotation.
PitchTurn = Callable[[str, Quat, float], Quat]
PITCH_SAMPLES = 2  # a held pose: two equal keys


class PitchSpec(BaseModel):
    """One pitch group: a frozen upper pose turned from min to max degrees over the clip."""

    model_config = ConfigDict(frozen=True)

    name: str
    upper_name: str  # the group whose sequence and settings the new group copies
    source_ms: int  # the pose is sampled here in the source clip
    bones: tuple[str, ...]
    weights: tuple[float, ...]
    axis: Axis
    sign: float
    min_degrees: float
    max_degrees: float
    duration_ms: int
    samples: int
    priority: int = 11


class PitchBoneError(ValueError):
    def __init__(self, bone: str, clip: str, problem: str) -> None:
        super().__init__(f"pitch bone {bone} {problem} in {clip}")


class PitchWeightCount(ValueError):
    def __init__(self, spec: PitchSpec) -> None:
        super().__init__(f"{spec.name}: {len(spec.bones)} pitch bones, {len(spec.weights)} weights")


class PitchSampleCount(ValueError):
    def __init__(self, spec: PitchSpec) -> None:
        super().__init__(f"{spec.name}: {spec.samples} pitch samples, at least {MIN_KEYS} needed")


def pitch_block(stc: m3.STC_, model: m3.MODL, bone_name: str, clip: str) -> m3.SD4Q:
    """The rotation key block of one pitch bone in the clip."""
    bone = {item.name: item for item in model.bones}.get(bone_name)
    if bone is None:
        raise KeyError(bone_name)
    anim_id = bone.rotation.header.animId
    if anim_id not in stc.animIds:
        raise PitchBoneError(bone_name, clip, "is missing")
    anim_ref = stc.animRefs[stc.animIds.index(anim_id)]
    if (anim_ref >> 16) & 0xFFFF != TRACK_ROT:
        raise PitchBoneError(bone_name, clip, "has no rotation track")
    block = stc.sd4q[anim_ref & 0xFFFF]
    if not block.keys:
        raise PitchBoneError(bone_name, clip, "has an empty rotation track")
    return block


def make_pitch_group(
    model: m3.MODL, groups: Groups, upper_source: m3.STC_, spec: PitchSpec, turn: PitchTurn | None = None
) -> None:
    """turn: None turns each bone about its own local `spec.axis`. heroanim.throw
    gives one that turns about the model's side axis (operator 2026-12-02)."""
    validate_animation_name(spec.name)
    if len(spec.bones) != len(spec.weights):
        raise PitchWeightCount(spec)
    if spec.samples < MIN_KEYS:
        raise PitchSampleCount(spec)
    upper_group = groups[spec.upper_name]

    upper_stc = clone_stc(upper_source)
    upper_stc.name = spec.name + " Upper"
    sample_upper(upper_stc, spec.source_ms)
    freeze_upper(upper_stc, spec.duration_ms)

    for bone_name, weight in zip(spec.bones, spec.weights, strict=True):
        block = pitch_block(upper_stc, model, bone_name, spec.upper_name)
        flags = block.flags
        base = clone_key(block.keys[0])
        base_q = quat_of(base)
        frames: list[int] = []
        keys: list[m3.QUAT] = []
        for sample in range(spec.samples):
            t = sample / (spec.samples - 1)
            degrees = (spec.min_degrees + ((spec.max_degrees - spec.min_degrees) * t)) * weight
            if turn is None:
                turned = quat_multiply(base_q, axis_quaternion(spec.axis, spec.sign * degrees))
            else:
                turned = turn(bone_name, base_q, degrees)
            key = clone_key(base)
            set_quat(key, turned)
            frames.append(round(t * spec.duration_ms))
            keys.append(key)
        block.frames = frames
        block.keys = keys
        block.fend = spec.duration_ms
        block.flags = flags

    upper_index = append_stc(model, upper_stc, spec.priority)
    group = clone_group(upper_group)
    group.name = spec.name
    group.stcIndices = [upper_index]
    model.sequenceTransformationGroups.append(group)
    groups[spec.name] = group

    target_sequence = clone_sequence(sequences_by_name(model)[spec.upper_name])
    target_sequence.name = spec.name
    target_sequence.animStartInMS = 0
    target_sequence.animEndInMS = spec.duration_ms
    target_sequence.movementSpeed = 0.0
    target_sequence.frequency = 100
    target_sequence.flags = 0
    model.sequences.append(target_sequence)
