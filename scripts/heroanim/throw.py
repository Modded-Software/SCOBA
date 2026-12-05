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

from character_anim_m3 import (
    Bake,
    ClipJob,
    PitchSteps,
    Quat,
    Vec3,
    clone_stc,
    quat_multiply,
)
from heroanim.pitch import PitchSpec, PitchTurn, make_pitch_group
from heroanim.rig import HeroRig
from jumpanim.kin import L, R, RigModel, bone_world, clip_pose, conj, rotate
from vendor.m3addon import m3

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
POSE_SAMPLES = 2  # a held pose: two equal keys


class NoThrowSource(KeyError):
    def __init__(self, rig: HeroRig) -> None:
        super().__init__(f"{rig.model_id} has no clip {rig.throw_source!r} to bake the grenade throw from")


class PoseOutsideSource(ValueError):
    def __init__(self, source: str, length: int) -> None:
        super().__init__(f"{source} is {length} ms long; the throw pose frame {POSE_MS} ms is not inside it")


class NoSequence(KeyError):
    def __init__(self, source: str) -> None:
        super().__init__(source)


def pose_clip(step: int) -> str:
    return f"{POSE_GROUP} {step:02d}"


def source_length_ms(model: RigModel[L, R], source: str) -> int:
    for sequence in model.sequences:
        if sequence.name == source:
            return sequence.animEndInMS - sequence.animStartInMS
    raise NoSequence(source)


def upper_pose_source(full: m3.STC_, upper_ids: set[int]) -> m3.STC_:
    """The source clip on the upper body only: the pose clips start from it."""
    pose_source = clone_stc(full)
    pairs = [
        (anim_id, anim_ref)
        for anim_id, anim_ref in zip(full.animIds, full.animRefs, strict=True)
        if anim_id in upper_ids
    ]
    pose_source.animIds = [pair[0] for pair in pairs]
    pose_source.animRefs = [pair[1] for pair in pairs]
    return pose_source


def make_throw_groups(bake: Bake, rig: HeroRig, upper_ids: set[int], arm_ids: set[int], steps: PitchSteps) -> str:
    """Adds the throw clip and one pose clip per angle of `steps`.
    `arm_ids`: the arms and the head without the pitch bones. Returns a
    line for the build log."""
    source = rig.throw_source
    if not source:
        return "throw: none"
    model = bake.model
    if source not in bake.groups or source not in bake.clips:
        raise NoThrowSource(rig)
    length = source_length_ms(model, source)
    if not 0 < POSE_MS < length:
        raise PoseOutsideSource(source, length)
    index = bake.split(source, arm_ids, ClipJob(name=THROW_CLIP, bone_group="upper_aim"))
    model.sequenceTransformationCollections[index].priority = THROW_PRIORITY
    # The pose: the whole upper body at one frame of the source.
    full = model.sequenceTransformationCollections[bake.groups[source].stcIndices[0]]
    pose_source = upper_pose_source(full, upper_ids)
    # The pose bends the spine, so the bone's own pitch axis is tilted in
    # it (28 degrees up for Tosh): a turn about it swung the torso to the
    # side (operator 2026-12-02). The pose turns about the model's side
    # axis, through the parent as the legs under the pose hold it.
    turn = model_nod(parent_rotations(model, rig.pitch_bones, AIM_LEGS))
    for step, angle in enumerate(steps.angles, start=1):
        spec = PitchSpec(
            name=pose_clip(step),
            upper_name=THROW_CLIP,
            source_ms=POSE_MS,
            bones=rig.pitch_bones,
            weights=rig.pitch_weights,
            axis=steps.axis,
            sign=steps.sign,
            min_degrees=angle,
            max_degrees=angle,
            duration_ms=steps.frame_ms,
            samples=POSE_SAMPLES,
            priority=POSE_PRIORITY,
        )
        make_pitch_group(model, bake.groups, pose_source, spec, turn)
    return (
        f"throw: {source} ({length} ms), pose at {POSE_MS} ms, {len(steps.angles)} pitch steps, "
        "turned about the model's side axis"
    )


def parent_rotations(model: m3.MODL, bones: tuple[str, ...], legs: str) -> dict[str, Quat]:
    """bone name -> the model-space rotation of its parent under the leg
    clip `legs` (the parents of the pitch bones are lower body)."""
    parent_of = {bone.name: str(model.bones[bone.parent].name) for bone in model.bones if bone.parent >= 0}
    names = tuple(parent_of[bone] for bone in bones)
    world = bone_world(model, clip_pose(model, legs, 0), names)
    return {bone: world[parent_of[bone]][1] for bone in bones}


def vector_quaternion(axis: Vec3, degrees: float) -> Quat:
    """A turn by `degrees` about a unit vector."""
    half = math.radians(degrees) / 2.0
    sin = math.sin(half)
    return (axis[0] * sin, axis[1] * sin, axis[2] * sin, math.cos(half))


def model_nod(parents: dict[str, Quat]) -> PitchTurn:
    """A turn for make_pitch_group: each bone turns about the model's side
    axis (+ lifts the front, model -Y, up), carried into its parent's frame,
    before its own key. So the axis is the body's side axis whatever the key
    does to the bone's own axes."""

    def turn(bone: str, key: Quat, degrees: float) -> Quat:
        side = rotate(conj(parents[bone]), MODEL_NOD_AXIS)
        return quat_multiply(vector_quaternion(side, degrees), key)

    return turn
