"""Aim pose breathing (R-TPS-19, operator 2026-11-22).

The aim pose is one frame of a source clip, with the torso pitched to the
camera. A still pose looks frozen. A rig with `breath_frames` gets a looping
pose instead: the source frame swings `breath_frames` frames to each side of
the pose frame on a sine, once per `breath_ms`. Every pitch step is one such
clip; all have the same length, so the script can keep the phase when the
pitch step changes (gf_AnimAimBreathSync).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict

from animation_tokens import validate_animation_name
from character_anim_m3 import (
    TRACK_LOC,
    TRACK_ROT,
    Axis,
    Groups,
    append_stc,
    axis_quaternion,
    clone_group,
    clone_key,
    clone_sequence,
    clone_stc,
    freeze_block,
    quat_multiply,
    quat_of,
    sample_block,
    set_quat,
)
from heroanim.pitch import pitch_block
from heroanim.rig import FRAME_MS
from jumpanim.kin import quat_tuple, sample_location, sample_rotation, vec_tuple
from vendor.m3addon import m3

if TYPE_CHECKING:
    from character_anim_m3 import Block

BREATH_SAMPLES = 16  # keys per breath; the engine blends between them
SAME = 1e-6


class BreathSpec(BaseModel):
    """One pitch step as a breathing loop: the pose frame of the source, the
    torso pitch, and the swing of the source time about the pose frame."""

    model_config = ConfigDict(frozen=True)

    name: str
    upper_name: str  # the group whose sequence and settings the new group copies
    center_ms: int  # the pose frame in the source clip
    bones: tuple[str, ...]
    weights: tuple[float, ...]
    axis: Axis
    sign: float
    degrees: float
    frames: int  # source frames the swing reaches to each side
    period_ms: int  # one breath
    priority: int = 11


class BreathWeightCount(ValueError):
    def __init__(self, spec: BreathSpec) -> None:
        super().__init__(f"{spec.name}: {len(spec.bones)} pitch bones, {len(spec.weights)} weights")


class NoBreath(ValueError):
    def __init__(self, spec: BreathSpec) -> None:
        super().__init__(f"breath needs frames and a period, got {spec.frames} and {spec.period_ms}")


class SwingOutsideClip(ValueError):
    def __init__(self, spec: BreathSpec, swing: float) -> None:
        low, high = spec.center_ms - swing, spec.center_ms + swing
        super().__init__(f"breath swing {low:.0f}..{high:.0f} ms leaves the clip {spec.upper_name}")


def loop_times(period_ms: int) -> list[int]:
    """Key times of one breath; the last key repeats the first (a loop)."""
    return [round(step * period_ms / BREATH_SAMPLES) for step in range(BREATH_SAMPLES + 1)]


def source_ms(center_ms: float, frames: int, step: int) -> float:
    """The source clip time shown at a loop key: a sine about the pose frame."""
    return center_ms + frames * FRAME_MS * math.sin(2.0 * math.pi * (step % BREATH_SAMPLES) / BREATH_SAMPLES)


def swing_times(spec: BreathSpec) -> list[float]:
    """The source clip times of the loop keys, the closing key aside."""
    return [source_ms(spec.center_ms, spec.frames, step) for step in range(BREATH_SAMPLES)]


def loop_moves(values: list[tuple[float, ...]]) -> bool:
    start = values[0]
    return any(max(abs(a - b) for a, b in zip(value, start, strict=True)) > SAME for value in values)


def loop_frames(block: Block, moves: bool, period_ms: int) -> None:
    """Key times of a breathed track; a still one keeps two equal keys."""
    block.frames = loop_times(period_ms) if moves else [0, period_ms]
    block.fend = period_ms
    block.flags = 0


def breathe_locations(block: m3.SD3V, spec: BreathSpec) -> bool:
    """One location track as one breath. Returns whether the track moves."""
    if not block.keys:
        return False
    loop = [sample_location(block, ms) for ms in swing_times(spec)]
    loop.append(clone_key(loop[0]))
    moves = loop_moves([vec_tuple(key) for key in loop])
    block.keys = loop if moves else [loop[0], loop[-1]]
    loop_frames(block, moves, spec.period_ms)
    return moves


def breathe_rotations(block: m3.SD4Q, spec: BreathSpec) -> bool:
    """One rotation track as one breath. Returns whether the track moves."""
    if not block.keys:
        return False
    loop = [sample_rotation(block, ms) for ms in swing_times(spec)]
    loop.append(clone_key(loop[0]))
    moves = loop_moves([quat_tuple(key) for key in loop])
    block.keys = loop if moves else [loop[0], loop[-1]]
    loop_frames(block, moves, spec.period_ms)
    return moves


def hold(block: Block, spec: BreathSpec) -> None:
    """A track the clip does not breathe holds the pose for the whole loop."""
    sample_block(block, spec.center_ms)
    freeze_block(block, spec.period_ms)


def breathe(stc: m3.STC_, spec: BreathSpec) -> int:
    """Breathes the tracks the clip plays; the blocks it does not reference
    stay still, as in the still pose. Returns the number that move."""
    used: dict[int, set[int]] = {(ref >> 16) & 0xFFFF: set() for ref in stc.animRefs}
    for ref in stc.animRefs:
        used[(ref >> 16) & 0xFFFF].add(ref & 0xFFFF)
    moving = 0
    for index, location in enumerate(stc.sd3v):
        if index in used.get(TRACK_LOC, set()):
            moving += breathe_locations(location, spec)
        else:
            hold(location, spec)
    for index, rotation in enumerate(stc.sd4q):
        if index in used.get(TRACK_ROT, set()):
            moving += breathe_rotations(rotation, spec)
        else:
            hold(rotation, spec)
    hold_others(stc, spec)
    return moving


def hold_others(stc: m3.STC_, spec: BreathSpec) -> None:
    """The other track kinds (colors, floats, flags, bounds) hold the pose."""
    for sdcc in stc.sdcc:
        hold(sdcc, spec)
    for sdr3 in stc.sdr3:
        hold(sdr3, spec)
    for sds6 in stc.sds6:
        hold(sds6, spec)
    for sdu6 in stc.sdu6:
        hold(sdu6, spec)
    for sdu3 in stc.sdu3:
        hold(sdu3, spec)
    for sdfg in stc.sdfg:
        hold(sdfg, spec)
    for sdmb in stc.sdmb:
        hold(sdmb, spec)
    stc.sdev = []


def make_breath_pitch_group(model: m3.MODL, groups: Groups, upper_source: m3.STC_, spec: BreathSpec) -> int:
    """One pitch step as a breathing loop (character_anim_m3.make_pitch_group
    makes the still one). Returns the number of tracks that move."""
    validate_animation_name(spec.name)
    if len(spec.bones) != len(spec.weights):
        raise BreathWeightCount(spec)
    if spec.frames <= 0 or spec.period_ms <= 0:
        raise NoBreath(spec)
    source = next(item for item in model.sequences if item.name == spec.upper_name)
    swing = spec.frames * FRAME_MS
    if spec.center_ms - swing < 0.0 or spec.center_ms + swing > source.animEndInMS - source.animStartInMS:
        raise SwingOutsideClip(spec, swing)
    stc = clone_stc(upper_source)
    stc.name = spec.name + " Upper"
    moving = breathe(stc, spec)
    for bone_name, weight in zip(spec.bones, spec.weights, strict=True):
        pitch = axis_quaternion(spec.axis, spec.sign * spec.degrees * weight)
        for key in pitch_block(stc, model, bone_name, spec.upper_name).keys:
            set_quat(key, quat_multiply(quat_of(key), pitch))
    group = clone_group(groups[spec.upper_name])
    group.name = spec.name
    group.stcIndices = [append_stc(model, stc, spec.priority)]
    model.sequenceTransformationGroups.append(group)
    groups[spec.name] = group
    sequence = clone_sequence(source)
    sequence.name = spec.name
    sequence.animStartInMS = 0
    sequence.animEndInMS = spec.period_ms
    sequence.movementSpeed = 0.0
    sequence.frequency = 100
    sequence.flags = 0
    model.sequences.append(sequence)
    return moving
