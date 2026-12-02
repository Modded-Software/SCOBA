"""The grenade throw clips of a hero model (REQ-UPGRADES R-UPG-32).

Made from the rig's `throw_source` clip as the weapon aim clips are made
from `aim_source` (character_anim_assets): baked ahead of the game, upper
body only.

- The pose: one frame of the source, held, one clip per aim pitch step
  (`Ready Throw 01` to `99`). The torso nods by the step as it does in the
  weapon aim pose.
- The throw: the source's arms and head (`Spell Throw`). It does not key
  the torso, so the pose's pitch stays under it. The script plays it from
  the pose's frame.

Both lie above the weapon's upper-body clips, so the script can lay them
over whatever the weapon code plays and take them off again.
"""

from __future__ import annotations

import math

from character_anim_m3 import clone, make_pitch_group, quat_multiply
from heroanim.rig import HeroRig
from jumpanim.kin import bone_world, clip_pose, conj, rotate

POSE_GROUP = "Ready Throw"
# A turn about it by a positive angle lifts the model's front (-Y) up.
MODEL_NOD_AXIS = (-1.0, 0.0, 0.0)
# The legs under an aim pose while the hero stands (animation_config:
# c_ANIM_LOWER_IDLE "Attack,Stand").
AIM_LEGS = "Attack Stand"
THROW_CLIP = "Spell Throw"
# The frame of the source that is the pose: the arm drawn back. Which frame
# looks right is an operator check.
POSE_MS = 300
# Above the weapon aim pose (11) and the aim shot (12).
POSE_PRIORITY = 13
# Above the pose and the head look (14): the throw moves the head too.
THROW_PRIORITY = 15


def pose_clip(step: int) -> str:
    return f"{POSE_GROUP} {step:02d}"


def source_length_ms(model, source: str) -> int:
    for sequence in model.sequences:
        if sequence.name == source:
            return sequence.animEndInMS - sequence.animStartInMS
    raise KeyError(source)


def make_throw_groups(model, groups, clips, make_clip, rig: HeroRig, upper_ids: set[int], arm_ids: set[int], nod_axis: str, nod_sign: float, pitch_angles: list[float], frame_ms: int) -> str:
    """Adds the throw clip and one pose clip per angle of `pitch_angles`.
    `arm_ids`: the arms and the head without the pitch bones. Returns a
    line for the build log."""
    source = rig.throw_source
    if not source:
        return "throw: none"
    if source not in groups or source not in clips:
        raise KeyError(f"{rig.model_id} has no clip {source!r} to bake the grenade throw from")
    length = source_length_ms(model, source)
    if not 0 < POSE_MS < length:
        raise ValueError(f"{source} is {length} ms long; the throw pose frame {POSE_MS} ms is not inside it")
    group = clone(groups[source])
    group.name = THROW_CLIP
    model.sequenceTransformationGroups.append(group)
    groups[THROW_CLIP] = group
    index = make_clip(model, group, clips[source], arm_ids, THROW_CLIP, "upper_aim", rig.unit_speed)
    model.sequenceTransformationCollections[index].priority = THROW_PRIORITY
    # The pose: the whole upper body at one frame of the source.
    full = model.sequenceTransformationCollections[groups[source].stcIndices[0]]
    pose_source = clone(full)
    pairs = [(anim_id, anim_ref) for anim_id, anim_ref in zip(full.animIds, full.animRefs) if anim_id in upper_ids]
    pose_source.animIds = [pair[0] for pair in pairs]
    pose_source.animRefs = [pair[1] for pair in pairs]
    # The pose bends the spine, so the bone's own pitch axis is tilted in
    # it (28 degrees up for Tosh): a turn about it swung the torso to the
    # side (operator 2026-12-02). The pose turns about the model's side
    # axis, through the parent as the legs under the pose hold it.
    turn = model_nod(parent_rotations(model, rig.pitch_bones, AIM_LEGS))
    for step, angle in enumerate(pitch_angles, start=1):
        make_pitch_group(model, groups, pose_clip(step), THROW_CLIP, pose_source, POSE_MS, rig.pitch_bones, rig.pitch_weights, nod_axis, nod_sign, angle, angle, frame_ms, 2, POSE_PRIORITY, turn)
    return f"throw: {source} ({length} ms), pose at {POSE_MS} ms, {len(pitch_angles)} pitch steps, turned about the model's side axis"


def parent_rotations(model, bones, legs: str) -> dict[str, tuple]:
    """bone name -> the model-space rotation of its parent under the leg
    clip `legs` (the parents of the pitch bones are lower body)."""
    parent_of = {bone.name: model.bones[bone.parent].name for bone in model.bones if bone.parent >= 0}
    names = tuple(parent_of[bone] for bone in bones)
    world = bone_world(model, clip_pose(model, legs, 0), names)
    return {bone: world[parent_of[bone]][1] for bone in bones}


def vector_quaternion(axis, degrees: float) -> tuple:
    """A turn by `degrees` about a unit vector."""
    half = math.radians(degrees) / 2.0
    sin = math.sin(half)
    return (axis[0] * sin, axis[1] * sin, axis[2] * sin, math.cos(half))


def model_nod(parents: dict[str, tuple]):
    """A turn for make_pitch_group: each bone turns about the model's side
    axis (+ lifts the front, model -Y, up), carried into its parent's frame,
    before its own key. So the axis is the body's side axis whatever the key
    does to the bone's own axes."""
    def turn(bone: str, key: tuple, degrees: float) -> tuple:
        side = rotate(conj(parents[bone]), MODEL_NOD_AXIS)
        return quat_multiply(vector_quaternion(side, degrees), key)
    return turn
