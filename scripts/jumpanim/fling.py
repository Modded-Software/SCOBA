"""Dash leg clips: the legs trail the body (REQ-UPGRADES R-UPG-51).

The dash throws the body; the legs hang from the hips and trail behind it.
One clip per way of the dash relative to the body (`Fling <Dir> Leg`, eight
ways, the aim directions of core/animation). The script picks the nearest
(systems/upgrades/dash) and releases the legs the moment the dash ends: no
swing past the body, no settle (operator 2026-12-05).

- Base: the held stand jump Air pose (jumpanim.bake AIR on STAND_BASE).
- Swing: both thighs turn at the hip joint about the model axis up x the
  dash way. A positive turn moves the feet against the dash way.
- Motion: from the base pose to the trail angle in `RISE_MS` (smoothstep),
  then held to the clip's end. The clip is the dash's length.
- Limits: the trail is `PEAK_FORWARD_DEG` along the body and
  `PEAK_SIDE_DEG` sideways (the hip opens less to the side), under
  `LIMIT_DEG`.

The model faces -Y with Z up; its left is +X. A way `delta` degrees left of
the facing is (sin delta, -cos delta, 0) in model space.
How the swing looks is an operator check.
"""

from __future__ import annotations

import math

from animation_tokens import validate_animation_name
from character_anim_m3 import Groups, Vec3, append_stc, clone_group, clone_sequence, sequences_by_name
from jumpanim.bake import AIR, STAND_BASE, JumpClip, JumpKeys, baked_name, jump_tracks
from jumpanim.ik import axis_turn, turn_bone
from jumpanim.kin import LEGS, BaseTracks, cross, sample_times, smoothstep, unit
from vendor.m3addon import m3

# The clip runs the dash (systems/upgrades/dash c_DASH_TIME;
# jumpanim/fling_check.py checks they agree).
DASH_MS = 250
CLIP_MS = DASH_MS
RISE_MS = 80  # base pose to the full trail
PEAK_FORWARD_DEG = 45.0
PEAK_SIDE_DEG = 35.0
LIMIT_DEG = 50.0
UP: Vec3 = (0.0, 0.0, 1.0)
# (name tokens, degrees left of the facing), in the order of c_ANIM_DIR_*.
FLING_DIRECTIONS: tuple[tuple[str, float], ...] = (
    ("Forward", 0.0),
    ("Forward Left", 45.0),
    ("Left", 90.0),
    ("Back Left", 135.0),
    ("Back", 180.0),
    ("Back Right", -135.0),
    ("Right", -90.0),
    ("Forward Right", -45.0),
)
BASE_CLIP = baked_name(AIR, STAND_BASE)
FLING = JumpClip(name="Fling", length_ms=CLIP_MS, looping=False)


class NoFlingBase(KeyError):
    def __init__(self) -> None:
        super().__init__(f"no {BASE_CLIP!r} to bake the dash legs from: bake the jump clips first")


def fling_name(direction: str) -> str:
    return f"Fling {direction} Leg"


FLING_GROUPS = tuple(fling_name(direction) for direction, _ in FLING_DIRECTIONS)


def peak_deg(delta: float) -> float:
    """The trail angle for a way `delta` degrees off the facing."""
    along = math.cos(math.radians(delta)) ** 2
    return PEAK_SIDE_DEG + (PEAK_FORWARD_DEG - PEAK_SIDE_DEG) * along


def swing_deg(delta: float, ms: float) -> float:
    """The thighs' turn at ms, degrees; positive: the feet trail the dash."""
    return peak_deg(delta) * smoothstep(0.0, RISE_MS, ms)


def dash_way(delta: float) -> Vec3:
    """The dash way in model space, `delta` degrees left of the facing."""
    rad = math.radians(delta)
    return (math.sin(rad), -math.cos(rad), 0.0)


def swing_axis(delta: float) -> Vec3:
    """A positive turn about it moves a foot under the hip against the dash."""
    return unit(cross(UP, dash_way(delta)))


def make_fling_clip(model: m3.MODL, groups: Groups, direction: str, delta: float) -> int:
    """One way's clip. Returns the track count."""
    name = fling_name(direction)
    validate_animation_name(name)
    group_source = groups[BASE_CLIP]
    source = model.sequenceTransformationCollections[group_source.stcIndices[0]]
    bases = BaseTracks(source)
    keys = JumpKeys(bases)
    axis = swing_axis(delta)
    for ms in sample_times(CLIP_MS):
        pose = bases.pose(0)
        turn = axis_turn(axis, math.radians(swing_deg(delta, ms)))
        for thigh, _, _ in LEGS:
            turn_bone(model, pose, thigh, turn)
        keys.add(pose)
    stc = jump_tracks(source, name, FLING, keys)
    stc_index = append_stc(model, stc, 0)
    group = clone_group(group_source)
    group.name = name
    group.stcIndices = [stc_index]
    model.sequenceTransformationGroups.append(group)
    groups[name] = group
    sequence = clone_sequence(sequences_by_name(model)[BASE_CLIP])
    sequence.name = name
    sequence.animStartInMS = 0
    sequence.animEndInMS = CLIP_MS
    sequence.movementSpeed = 0.0
    sequence.frequency = 100
    sequence.flags = 1  # plays once
    model.sequences.append(sequence)
    return len(stc.animIds)


def make_fling_groups(model: m3.MODL, groups: Groups) -> str:
    """Adds the eight dash leg clips. Returns a build log line."""
    if BASE_CLIP not in groups:
        raise NoFlingBase
    counts = sorted({make_fling_clip(model, groups, direction, delta) for direction, delta in FLING_DIRECTIONS})
    return (
        f"fling: {len(FLING_GROUPS)} clips of {CLIP_MS} ms on {BASE_CLIP!r}, tracks {counts}, "
        f"trail {PEAK_FORWARD_DEG:.0f}/{PEAK_SIDE_DEG:.0f} deg in {RISE_MS} ms"
    )
