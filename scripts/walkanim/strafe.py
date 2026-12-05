"""Walk direction clips: the legs turn as one body (R-TPS-18).

A walk direction clip is the walk clip with the legs turned about the pelvis
(character_anim_m3.make_lower_group turns the pelvis bone). On a rig whose
feet are keyed on bones outside the pelvis, those bones must make the same
turn, or the thighs turn and the feet keep walking forward (operator
2026-11-22, Kerrigan). `turn_leg_roots` gives them the pelvis turn; `check`
proves on a built model that every direction clip moves the legs rigidly.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Sequence
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from character_anim_m3 import (
    Direction,
    Fail,
    LegTurn,
    Quat,
    Vec3,
    axis_quaternion,
    location_track,
    quat_multiply,
    rotation_track,
)
from jumpanim.kin import (
    BaseTracks,
    BoneFrame,
    Pose,
    add,
    bone_world,
    clip_pose,
    conj,
    group_clip,
    mul,
    quat_tuple,
    rotate,
    sub,
    vec_tuple,
)
from vendor.m3addon import m3

RIGID_TOLERANCE = 0.01  # model units: joint distance change inside the legs
MIN_TURN_TRAVEL = 0.02  # model units: a turned foot must leave its forward path
CHECK_STEP_MS = 50


class NoParent(ValueError):
    def __init__(self, what: str, bone: str) -> None:
        super().__init__(f"{what} {bone} has no parent")


class RootOnTurnedBone(ValueError):
    def __init__(self, root: str) -> None:
        super().__init__(f"leg root {root} already hangs on a turned bone")


class MissingRootTrack(ValueError):
    def __init__(self, clip: str | None, root: str, kind: str) -> None:
        super().__init__(f"{clip}: leg root {root} has no {kind} track")


class StrafeRig(BaseModel):
    """What the rigid-legs check reads of a rig: the pelvis, the leg roots off
    it, the forward walk clip and the direction clips made from it."""

    model_config = ConfigDict(frozen=True)

    label: str
    turn_bone: str
    leg_roots: tuple[str, ...]
    source: str
    clips: tuple[Direction, ...]


class TreeBone(Protocol):
    @property
    def name(self) -> str | None: ...
    @property
    def parent(self) -> int: ...


class BoneTree(Protocol):
    """A model's bones, each naming its parent by index (-1: none)."""

    @property
    def bones(self) -> Sequence[TreeBone]: ...


class LegTurnFrame:
    """The pelvis turn at one key time, seen from a leg root's parent."""

    def __init__(self, turn: Quat, pivot: Vec3, parent: BoneFrame) -> None:
        self.turn = turn
        self.pivot = pivot
        self.parent_pos, self.parent_rot, self.parent_scale = parent

    def location(self, key: m3.VEC3) -> m3.VEC3:
        at = add(self.parent_pos, mul(rotate(self.parent_rot, vec_tuple(key)), self.parent_scale))
        moved = add(self.pivot, rotate(self.turn, sub(at, self.pivot)))
        out = copy.copy(key)
        out.x, out.y, out.z = mul(rotate(conj(self.parent_rot), sub(moved, self.parent_pos)), 1.0 / self.parent_scale)
        return out

    def rotation(self, key: m3.QUAT) -> m3.QUAT:
        out = copy.copy(key)
        out.x, out.y, out.z, out.w = quat_multiply(
            conj(self.parent_rot), quat_multiply(self.turn, quat_multiply(self.parent_rot, quat_tuple(key)))
        )
        return out


def ancestors(model: BoneTree, index: int) -> list[int]:
    out = []
    parent = model.bones[index].parent
    while parent >= 0:
        out.append(parent)
        parent = model.bones[parent].parent
    return out


def subtree(model: BoneTree, roots: tuple[str, ...]) -> list[str]:
    """The named bones and every bone below them."""
    names = {bone.name: index for index, bone in enumerate(model.bones)}
    keep = {names[root] for root in roots}
    return [
        str(bone.name) for index, bone in enumerate(model.bones) if index in keep or keep & set(ancestors(model, index))
    ]


def parent_name(model: m3.MODL, index: int, what: str) -> str:
    bone = model.bones[index]
    if bone.parent < 0:
        raise NoParent(what, str(bone.name))
    return str(model.bones[bone.parent].name)


def turn_leg_roots(model: m3.MODL, stc: m3.STC_, turn_bone: str, leg_roots: tuple[str, ...], degrees: float) -> None:
    """Give each leg root the turn the pelvis gets: `degrees` about the up
    axis of the pelvis' parent, through the pelvis. Call it before the pelvis
    bone itself is turned; both read the same untouched clip."""
    if degrees == 0.0 or not leg_roots:
        return
    names = {bone.name: index for index, bone in enumerate(model.bones)}
    turn_parent = parent_name(model, names[turn_bone], "turn bone")
    turning = {names[turn_bone]} | {names[root] for root in leg_roots}
    tracks = BaseTracks(stc)
    yaw = axis_quaternion("Z", degrees)
    poses: dict[int, Pose[m3.VEC3, m3.QUAT]] = {}

    def frame_at(ms: int, parent: str) -> LegTurnFrame:
        if ms not in poses:
            poses[ms] = tracks.pose(ms)
        world = bone_world(model, poses[ms], (turn_bone, turn_parent, parent))
        frame = world[turn_parent][1]
        return LegTurnFrame(quat_multiply(quat_multiply(frame, yaw), conj(frame)), world[turn_bone][0], world[parent])

    locations: list[tuple[m3.SD3V, list[m3.VEC3]]] = []
    rotations: list[tuple[m3.SD4Q, list[m3.QUAT]]] = []
    for root in leg_roots:
        bone = model.bones[names[root]]
        parent = parent_name(model, names[root], "leg root")
        if turning & set(ancestors(model, names[root])):
            raise RootOnTurnedBone(root)
        location = location_track(stc, bone.location.header.animId)
        if location is None:
            raise MissingRootTrack(stc.name, root, "location")
        rotation = rotation_track(stc, bone.rotation.header.animId)
        if rotation is None:
            raise MissingRootTrack(stc.name, root, "rotation")
        locations.append(
            (
                location,
                [
                    frame_at(int(ms), parent).location(key)
                    for ms, key in zip(location.frames, location.keys, strict=False)
                ],
            )
        )
        rotations.append(
            (
                rotation,
                [
                    frame_at(int(ms), parent).rotation(key)
                    for ms, key in zip(rotation.frames, rotation.keys, strict=False)
                ],
            )
        )
    for location_block, location_keys in locations:
        location_block.keys = location_keys
    for rotation_block, rotation_keys in rotations:
        rotation_block.keys = rotation_keys


def leg_turner(model: m3.MODL, turn_bone: str, leg_roots: tuple[str, ...]) -> LegTurn:
    """The `leg_turn` hook of make_lower_group for a rig."""

    def turn(stc: m3.STC_, degrees: float) -> None:
        turn_leg_roots(model, stc, turn_bone, leg_roots, degrees)

    return turn


def joint_distances(model: m3.MODL, clip: str, ms: float, bones: list[str]) -> list[float]:
    world = bone_world(model, clip_pose(model, clip, ms), bones)
    return [math.dist(world[a][0], world[b][0]) for i, a in enumerate(bones) for b in bones[i + 1 :]]


def root_travel(model: m3.MODL, rig: StrafeRig, clip: str, times: tuple[float, int]) -> float:
    """How far the leg roots of a direction clip are from the forward walk's."""
    source_ms, ms = times
    before = bone_world(model, clip_pose(model, rig.source, source_ms), rig.leg_roots)
    after = bone_world(model, clip_pose(model, clip, ms), rig.leg_roots)
    return max(math.dist(before[root][0], after[root][0]) for root in rig.leg_roots)


def check(model: m3.MODL, rig: StrafeRig, fail: Fail) -> str:
    """Every direction clip keeps the legs rigid: the distance between any
    two leg bones is the walk clip's at the same stride time. A clip with a
    turn also moves the leg roots off their forward path (negative case: the
    feet do not stay where the forward walk has them)."""
    if not rig.leg_roots:
        return f"{rig.label}: the feet hang on the pelvis, no leg roots to turn"
    bones = subtree(model, (rig.turn_bone, *rig.leg_roots))
    _, start, end, _ = group_clip(model, rig.source)
    span = end - start
    worst = 0.0
    least: float | None = None
    for name, yaw, reverse in rig.clips:
        travel = 0.0
        for ms in range(0, span, CHECK_STEP_MS):
            source_ms = (span - ms) if reverse else ms
            want = joint_distances(model, rig.source, source_ms, bones)
            got = joint_distances(model, name, ms, bones)
            gap = max(abs(a - b) for a, b in zip(want, got, strict=True))
            worst = max(worst, gap)
            if gap > RIGID_TOLERANCE:
                fail(
                    f"{rig.label} {name} at {ms} ms: the legs bend by {gap:.4f} (limit {RIGID_TOLERANCE}); "
                    "a leg root does not turn with the pelvis"
                )
            travel = max(travel, root_travel(model, rig, name, (source_ms, ms)))
        if yaw != 0.0:
            least = travel if least is None else min(least, travel)
            if travel < MIN_TURN_TRAVEL:
                fail(f"{rig.label} {name}: the leg roots stay on the forward walk path (moved {travel:.4f})")
    moved = "no turned clip" if least is None else f"turned feet move at least {least:.3f}"
    return (
        f"{rig.label}: {len(rig.clips)} walk direction clips, legs rigid within {worst:.5f}/{RIGID_TOLERANCE}, {moved}"
    )
