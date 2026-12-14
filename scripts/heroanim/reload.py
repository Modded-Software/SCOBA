"""The reload idle clip (REQ-WEAPONS R-WPN-10, heroanim.assets).

The rig's reload source, upper body only, looping. The right shoulder and elbow
turn so the arm and weapon point up; the off hand stays on the weapon through
CCD IK. A rig without a reload source has no clip.
"""

from __future__ import annotations

import math
from typing import cast

from character_anim_m3 import (
    TRACK_ROT,
    Bake,
    ClipJob,
    Quat,
    axis_quaternion,
    clone_block,
    clone_key,
    close_loop,
    quat_multiply,
    quat_of,
    rotation_track,
    sequences_by_name,
    set_quat,
)
from heroanim.bones import BoneIds
from heroanim.rig import HeroRig
from jumpanim.kin import BaseTracks, add, bone_world, cross, dot, length, mul, rotate, sub
from vendor.m3addon import m3

EPS = 1e-6  # CCD IK: a zero-length direction or rotation axis

# The reload idle (rig.reload_source): the whole upper body of the stand clip,
# above every weapon and grenade clip so the cast owns the torso and arms; the
# legs keep their own clips.
RELOAD_CLIP = "Stand Arm"
RELOAD_PRIORITY = 16


class ReloadArmMissing(ValueError):
    def __init__(self, root: str) -> None:
        super().__init__(f"reload arm root {root} has no rotation tracks in the reload clip")


def _hold_rotation(model: m3.MODL, stc: m3.STC_, anim_id: int, q: Quat, hold_ms: int) -> None:
    """Set a bone's rotation track to one held pose, adding the track when the
    source clip leaves the bone at rest (the stand idle does not key the elbow)."""
    block = rotation_track(stc, anim_id)
    if block is None:
        block = clone_block(stc.sd4q[0])
        index = len(stc.sd4q)
        stc.sd4q.append(block)
        stc.animIds.append(anim_id)
        stc.animRefs.append((TRACK_ROT << 16) | index)
        model.sts[stc.stsIndex].animIds.append(anim_id)
    key = clone_key(block.keys[0])
    set_quat(key, q)
    block.frames = [0, hold_ms]
    block.keys = [clone_key(key), clone_key(key)]
    block.fend = hold_ms
    block.flags = 0


def raise_reload_arm(bake: Bake, rig: HeroRig, stc: m3.STC_, hold_ms: int) -> str:
    """The reload turns the right shoulder and contracts the elbow so the arm and
    weapon point up; every other bone keeps the reload source pose (operator). The
    hand and weapon follow through the bone hierarchy."""
    turns = []
    if rig.reload_arm_root and rig.reload_arm_degrees:
        turns.append((rig.reload_arm_root, rig.reload_arm_axis, rig.reload_arm_sign, rig.reload_arm_degrees))
    if rig.reload_elbow_root and rig.reload_elbow_degrees:
        turns.append((rig.reload_elbow_root, rig.reload_elbow_axis, rig.reload_elbow_sign, rig.reload_elbow_degrees))
    if not turns:
        return "arm: stand"
    bones = {bone.name: bone for bone in bake.model.bones}
    raised = 0
    for root, axis, sign, degrees in turns:
        bone = bones[root]
        anim_id = bone.rotation.header.animId
        block = rotation_track(stc, anim_id)
        base = quat_of(block.keys[0]) if block is not None and block.keys else quat_of(bone.rotation.initValue)
        turn = axis_quaternion(axis, sign * degrees)
        _hold_rotation(bake.model, stc, anim_id, quat_multiply(base, turn), hold_ms)
        raised += 1
    if raised == 0:
        raise ReloadArmMissing(rig.reload_arm_root)
    return f"arm: shoulder {rig.reload_arm_degrees} deg, elbow {rig.reload_elbow_degrees} deg, weapon up"


def _conj(q: Quat) -> Quat:
    return (-q[0], -q[1], -q[2], q[3])


def attach_reload_grip(bake: Bake, rig: HeroRig, stc: m3.STC_, hold_ms: int) -> str:
    """The off hand stays on the weapon (operator). The grip point blends from the
    reference hand's handle grip toward the stand off-hand position, so the hand
    grips near the handle rather than far along the barrel. CCD IK turns the off
    arm joints (shoulder joint and elbow, not the clavicle) so the hand reaches the
    grip after the weapon rises. Best effort: an out-of-reach grip straightens the arm."""
    if not rig.reload_grip_hand or not rig.reload_grip_joints or not rig.reload_weapon_bone:
        return "grip: free"
    model = bake.model
    bones = {bone.name: bone for bone in model.bones}
    gun, hand = rig.reload_weapon_bone, rig.reload_grip_hand
    src_stc = model.sequenceTransformationCollections[bake.groups[rig.reload_source].stcIndices[0]]
    stand = BaseTracks(src_stc).pose(0)
    names = [gun, hand]
    if rig.reload_grip_ref:
        names.append(rig.reload_grip_ref)
    frames = bone_world(model, stand, names)
    g_pos, g_rot, _ = frames[gun]
    inv = _conj(g_rot)
    h_local = rotate(inv, sub(frames[hand][0], g_pos))
    if rig.reload_grip_ref:
        r_local = rotate(inv, sub(frames[rig.reload_grip_ref][0], g_pos))
        offset = add(r_local, mul(sub(h_local, r_local), rig.reload_grip_blend))
    else:
        offset = h_local
    raised = BaseTracks(stc).pose(0)
    gn_pos, gn_rot, _ = bone_world(model, raised, [gun])[gun]
    target = add(gn_pos, rotate(gn_rot, offset))
    pose = raised.copy()
    for _ in range(80):
        for jname in rig.reload_grip_joints:
            joint = bones[jname]
            frames = bone_world(model, pose, [jname, hand])
            joint_pos, end_pos = frames[jname][0], frames[hand][0]
            v1, v2 = sub(end_pos, joint_pos), sub(target, joint_pos)
            l1, l2 = length(v1), length(v2)
            if l1 < EPS or l2 < EPS:
                continue
            n1, n2 = mul(v1, 1.0 / l1), mul(v2, 1.0 / l2)
            axis = cross(n1, n2)
            sin_a, cos_a = length(axis), dot(n1, n2)
            if sin_a < EPS:
                continue
            axis = mul(axis, 1.0 / sin_a)
            half = math.atan2(sin_a, cos_a) / 2.0
            q_delta = (axis[0] * math.sin(half), axis[1] * math.sin(half), axis[2] * math.sin(half), math.cos(half))
            parent_name = cast(str, model.bones[joint.parent].name)
            p_rot = bone_world(model, pose, [parent_name])[parent_name][1]
            local = quat_of(pose.rotation(joint))
            turned = quat_multiply(quat_multiply(quat_multiply(_conj(p_rot), q_delta), p_rot), local)
            key = clone_key(pose.rotation(joint))
            set_quat(key, turned)
            pose.rotations[joint.rotation.header.animId] = key
    for jname in rig.reload_grip_joints:
        joint = bones[jname]
        _hold_rotation(model, stc, joint.rotation.header.animId, quat_of(pose.rotation(joint)), hold_ms)
    reach = length(sub(bone_world(model, pose, [hand])[hand][0], target))
    return f"grip: {hand} on {gun}, reach error {reach:.3f}"


def make_reload_clip(bake: Bake, rig: HeroRig, ids: BoneIds) -> str:
    """The reload idle: the rig's reload source, upper body only, looping
    (REQ-WEAPONS R-WPN-10). A rig without a source has none."""
    source = rig.reload_source
    if not source:
        return "reload: none"
    if source not in bake.groups or source not in bake.clips:
        raise KeyError(source)
    stc_index = bake.split(source, ids.upper, ClipJob(name=RELOAD_CLIP, bone_group="upper"))
    stc = bake.model.sequenceTransformationCollections[stc_index]
    stc.priority = RELOAD_PRIORITY
    # The stock stand may drift open at its end; the cast loops the clip.
    sequence = sequences_by_name(bake.model)[RELOAD_CLIP]
    hold_ms = sequence.animEndInMS - sequence.animStartInMS
    closed = close_loop(stc, hold_ms)
    raised = raise_reload_arm(bake, rig, stc, hold_ms)
    grip = attach_reload_grip(bake, rig, stc, hold_ms)
    return f"reload: {source} upper body, priority {RELOAD_PRIORITY}, {closed} tracks closed, {raised}, {grip}"
