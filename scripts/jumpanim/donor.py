"""Jump leg clips from a hero's own source clip (REQ-JUMP R-JUMP-15, 23).

Kerrigan's model has no leg bones for the IK bake (jumpanim.bake). Her
jump takes the legs of her own `Burrow 01` (operator 2026-11-23): she leaps,
lands, then dives into the ground. Only the leap is used: the clip is cut at
the first moment after the apex where her lowest foot is back at its height
in the first frame (`cut_ms`). The clip's own rise of the body is removed:
the jump script alone sets the height ("just the legs").

The clip names are the ones jumpanim.bake makes for Tosh, so the script picks
them the same way (core/jump.galaxy, systems/jump.galaxy):

- the source time follows the jump: frame 0 through the takeoff crouch, the
  leap from liftoff to touchdown (`source_ms`), the cut frame after it;
- stand jump: the source pose as it is; End eases it back to the stand;
- walk jump: per bone, the walk (stride and phase as in jumpanim.bake) mixed
  with the source pose turned to the walk direction, at `WALK_WEIGHT`. The
  mix eases in over the crouch, from the walk, and out over End, to the walk.
"""

from __future__ import annotations

import copy

from pydantic import BaseModel, ConfigDict

from animation_tokens import validate_animation_name
from character_anim_m3 import (
    TRACK_LOC,
    TRACK_ROT,
    Groups,
    LegTurn,
    WalkTurns,
    append_stc,
    clone_block,
    clone_group,
    clone_sequence,
    clone_stc,
    location_track,
    model_clip,
    rotate_lower_root,
    rotation_track,
    sequences_by_name,
)
from jumpanim.bake import (
    AIR,
    CROUCH_MS,
    END,
    JUMP_BASES,
    START,
    TOUCHDOWN_MS,
    JumpClip,
    PlannedClip,
    baked_name,
    base_time,
    clip_plan,
)
from jumpanim.kin import (
    BaseTracks,
    L,
    Pose,
    R,
    RigModel,
    base_ms,
    bone_world,
    clip_pose,
    group_clip,
    lerp_location,
    lerp_rotation,
    sample_times,
    smoothstep,
)
from vendor.m3addon import m3


class DonorJump(BaseModel):
    model_config = ConfigDict(frozen=True)

    source: str  # model clip the legs come from
    lift_bone: str  # the body bone whose rise is removed
    feet: tuple[str, ...]  # bones that touch the ground


class FeetNeverLand(ValueError):
    def __init__(self, source: str, apex: int) -> None:
        super().__init__(f"{source}: the feet never come back to the ground after the apex at {apex} ms")


class NoLowerTracks(ValueError):
    def __init__(self, source: str) -> None:
        super().__init__(f"{source} has no lower-body tracks")


class NoKeyBlock(ValueError):
    def __init__(self, kind: int, anim_id: int) -> None:
        super().__init__(f"no {kind} key block for anim id {anim_id}")


class DirectionsDiffer(ValueError):
    def __init__(self) -> None:
        super().__init__("walk directions differ from the jump walk bases")


# Heroes whose jump comes from a source clip (keys of heroanim.rig.HEROES).
DONOR_HEROES = {
    "kerrigan": DonorJump(
        source="Burrow 01", lift_bone="Root", feet=("Bone04", "Bone05", "Bone04(mirrored)", "Bone05(mirrored)")
    ),
}
# Walk jump: share of the source pose in the per-bone mix (operator
# 2026-11-23: a weighted blend; 0.5 was the proposed default).
WALK_WEIGHT = 0.5
# End: the legs ease back to the base over this part of the clip (operator
# 2026-11-23: back to stand or walk faster; was the whole 250 ms).
END_EASE_MS = 125
CUT_STEP_MS = 1
APEX_STEP_MS = 10


def lowest_foot(model: RigModel[L, R], clip: str, ms: float, feet: tuple[str, ...]) -> float:
    world = bone_world(model, clip_pose(model, clip, ms), feet)
    return min(world[name][0][2] for name in feet)


def cut_ms(model: RigModel[L, R], donor: DonorJump) -> int:
    """First ms after the apex (highest lift bone) at which the lowest foot is
    back at its first frame height."""
    _, start, end, _ = group_clip(model, donor.source)
    span = end - start
    ground = lowest_foot(model, donor.source, 0, donor.feet)
    apex = max(
        range(0, span + 1, APEX_STEP_MS),
        key=lambda ms: bone_world(model, clip_pose(model, donor.source, ms), (donor.lift_bone,))[donor.lift_bone][0][2],
    )
    for ms in range(apex, span + 1, CUT_STEP_MS):
        if lowest_foot(model, donor.source, ms, donor.feet) <= ground:
            return ms
    raise FeetNeverLand(donor.source, apex)


def jump_ms(phase: JumpClip, ms: float) -> float:
    """ms since the press under a Start or Air clip at ms (End: after touchdown)."""
    return ms + (START.length_ms if phase is AIR else 0)


def source_ms(phase: JumpClip, ms: float, cut: int) -> float:
    """Time in the source clip under a jump clip at ms."""
    if phase is END:
        return float(cut)
    flight = (jump_ms(phase, ms) - CROUCH_MS) / (TOUCHDOWN_MS - CROUCH_MS)
    return cut * min(1.0, max(0.0, flight))


def source_weight(phase: JumpClip, ms: float, base_weight: float) -> float:
    """Share of the source pose: eased in over the crouch, out over End."""
    if phase is START:
        return base_weight * smoothstep(0.0, CROUCH_MS, ms)
    if phase is END:
        return base_weight * (1.0 - smoothstep(0.0, END_EASE_MS, ms))
    return base_weight


def mix_pose(base: Pose[L, R], source: Pose[L, R], ids: set[int], weight: float) -> Pose[L, R]:
    """Per-track blend of the named tracks: location linear, rotation on the short arc."""
    return Pose(
        {
            anim_id: lerp_location(key, source.locations[anim_id], weight)
            for anim_id, key in base.locations.items()
            if anim_id in ids
        },
        {
            anim_id: lerp_rotation(key, source.rotations[anim_id], weight)
            for anim_id, key in base.rotations.items()
            if anim_id in ids
        },
    )


def top_location(model: RigModel[L, R], donor: DonorJump) -> int:
    """Location track of the lift bone's top ancestor (model space). The
    legs of this rig hang beside the body under that bone, so moving it
    moves the body and the legs together."""
    index = next(i for i, bone in enumerate(model.bones) if bone.name == donor.lift_bone)
    while model.bones[index].parent >= 0:
        index = model.bones[index].parent
    return model.bones[index].location.header.animId


def body_height(model: RigModel[L, R], donor: DonorJump, pose: Pose[L, R]) -> float:
    return bone_world(model, pose, (donor.lift_bone,))[donor.lift_bone][0][2]


def remove_lift(pose: Pose[L, R], top_id: int, rise: float) -> None:
    """Moves the whole rig down by rise (model up)."""
    key = copy.copy(pose.locations[top_id])
    key.z = float(key.z) - rise
    pose.locations[top_id] = key


class RestKeys:
    """The rest key of every bone location, scale (a VEC3, as locations) and rotation."""

    def __init__(self, model: m3.MODL) -> None:
        self.locations: dict[int, m3.VEC3] = {}
        self.rotations: dict[int, m3.QUAT] = {}
        for bone in model.bones:
            for track in (bone.location, bone.scale):
                self.rotations.pop(track.header.animId, None)
                self.locations[track.header.animId] = track.initValue
            self.locations.pop(bone.rotation.header.animId, None)
            self.rotations[bone.rotation.header.animId] = bone.rotation.initValue

    def kind(self, anim_id: int) -> int:
        return TRACK_ROT if anim_id in self.rotations else TRACK_LOC

    def __contains__(self, anim_id: int) -> bool:
        return anim_id in self.locations or anim_id in self.rotations


def sample_stc(
    tracks: BaseTracks[m3.VEC3, m3.QUAT], at: float, rest: RestKeys, ids: set[int]
) -> Pose[m3.VEC3, m3.QUAT]:
    """The keys of the named tracks at `at`; a track the clip does not set holds its rest key."""
    sampled = tracks.pose(at)
    pose: Pose[m3.VEC3, m3.QUAT] = Pose()
    for anim_id in ids:
        if anim_id in sampled.locations:
            pose.locations[anim_id] = sampled.locations[anim_id]
        elif anim_id in sampled.rotations:
            pose.rotations[anim_id] = sampled.rotations[anim_id]
        elif anim_id in rest.locations:
            pose.locations[anim_id] = copy.copy(rest.locations[anim_id])
        else:
            pose.rotations[anim_id] = copy.copy(rest.rotations[anim_id])
    return pose


def source_lower(model: m3.MODL, groups: Groups, donor: DonorJump, lower_ids: set[int]) -> m3.STC_:
    """The source clip on the lower bones only."""
    stc = clone_stc(model.sequenceTransformationCollections[groups[donor.source].stcIndices[0]])
    pairs = [
        (anim_id, ref)
        for anim_id, ref in zip(stc.animIds, stc.animRefs, strict=True)
        if anim_id in lower_ids and (ref >> 16) & 0xFFFF in (TRACK_LOC, TRACK_ROT)
    ]
    if not pairs:
        raise NoLowerTracks(donor.source)
    stc.animIds = [pair[0] for pair in pairs]
    stc.animRefs = [pair[1] for pair in pairs]
    return stc


def turned_source(stc: m3.STC_, yaw: float, turn_anim_id: int, leg_turn: LegTurn | None) -> m3.STC_:
    """The source turned to a walk direction, as make_lower_group turns a walk."""
    out = clone_stc(stc)
    if yaw != 0.0:
        if leg_turn is not None:
            leg_turn(out, yaw)
        rotate_lower_root(out, turn_anim_id, yaw)
    return out


def location_block(stcs: tuple[m3.STC_, ...], anim_id: int) -> m3.SD3V:
    """The location key block of the track in the first clip that has one."""
    for stc in stcs:
        block = location_track(stc, anim_id)
        if block is not None:
            return block
    raise NoKeyBlock(TRACK_LOC, anim_id)


def rotation_block(stcs: tuple[m3.STC_, ...], anim_id: int) -> m3.SD4Q:
    """The rotation key block of the track in the first clip that has one."""
    for stc in stcs:
        block = rotation_track(stc, anim_id)
        if block is not None:
            return block
    raise NoKeyBlock(TRACK_ROT, anim_id)


class DonorTracks:
    """The keys of one donor jump clip, per track, with the block each track copies."""

    def __init__(self, ids: set[int], rest: RestKeys, stcs: tuple[m3.STC_, ...]) -> None:
        self.locations: dict[int, tuple[m3.SD3V, list[m3.VEC3]]] = {}
        self.rotations: dict[int, tuple[m3.SD4Q, list[m3.QUAT]]] = {}
        for anim_id in ids:
            if rest.kind(anim_id) == TRACK_LOC:
                self.locations[anim_id] = (location_block(stcs, anim_id), [])
            else:
                self.rotations[anim_id] = (rotation_block(stcs, anim_id), [])

    def add(self, pose: Pose[m3.VEC3, m3.QUAT]) -> None:
        for anim_id, (_, locations) in self.locations.items():
            locations.append(pose.locations[anim_id])
        for anim_id, (_, rotations) in self.rotations.items():
            rotations.append(pose.rotations[anim_id])


def write_clip(model: m3.MODL, groups: Groups, planned: PlannedClip, template: m3.STC_, tracks: DonorTracks) -> int:
    phase, base, stride = planned
    name = baked_name(phase, base, stride)
    validate_animation_name(name)
    times = sample_times(phase.length_ms)
    stc = clone_stc(template)
    # Empty every key block list of the copy; the clip fills sd3v and sd4q.
    stc.sdev = []
    stc.sd2v = []
    stc.sd3v = []
    stc.sd4q = []
    stc.sdcc = []
    stc.sdr3 = []
    stc.sds6 = []
    stc.sdu6 = []
    stc.sdu3 = []
    stc.sdfg = []
    stc.sdmb = []
    stc.name = name
    stc.animIds = []
    stc.animRefs = []
    for anim_id in sorted(tracks.locations.keys() | tracks.rotations.keys()):
        if anim_id in tracks.locations:
            template_block, location_keys = tracks.locations[anim_id]
            location = clone_block(template_block)
            location.frames, location.keys, location.fend = list(times), location_keys, phase.length_ms
            stc.sd3v.append(location)
            kind, index = TRACK_LOC, len(stc.sd3v) - 1
        else:
            rotation_block, rotation_keys = tracks.rotations[anim_id]
            rotation = clone_block(rotation_block)
            rotation.frames, rotation.keys, rotation.fend = list(times), rotation_keys, phase.length_ms
            stc.sd4q.append(rotation)
            kind, index = TRACK_ROT, len(stc.sd4q) - 1
        stc.animIds.append(anim_id)
        stc.animRefs.append((kind << 16) | index)
    stc_index = append_stc(model, stc, 0)
    group = clone_group(groups[base.group])
    group.name = name
    group.stcIndices = [stc_index]
    model.sequenceTransformationGroups.append(group)
    groups[name] = group
    sequence = clone_sequence(sequences_by_name(model)[base.group])
    sequence.name = name
    sequence.animStartInMS = 0
    sequence.animEndInMS = phase.length_ms
    sequence.movementSpeed = 0.0
    sequence.frequency = 100
    sequence.flags = 0 if phase.looping else 1
    model.sequences.append(sequence)
    return len(stc.animIds)


def make_donor_groups(model: m3.MODL, groups: Groups, donor: DonorJump, lower_ids: set[int], walk: WalkTurns) -> str:
    """Adds every jump clip of jumpanim.bake.clip_plan. Returns a build log line."""
    cut = cut_ms(model, donor)
    _, src_start, src_end, _ = model_clip(model, donor.source)
    lower = source_lower(model, groups, donor, lower_ids)
    yaws = {"Walk " + name: yaw for name, yaw, _ in walk.directions}
    if sorted(yaws) != sorted(base.token for base in JUMP_BASES if base.walk):
        raise DirectionsDiffer
    rest = RestKeys(model)
    top_id = top_location(model, donor)
    lower_tracks = BaseTracks(lower)
    all_ids = lower_tracks.ids() | {top_id}
    rise0 = body_height(model, donor, sample_stc(lower_tracks, base_ms(src_start, src_end, 0, False), rest, all_ids))
    turned = {token: turned_source(lower, yaw, walk.turn_anim_id, walk.leg_turn) for token, yaw in yaws.items()}
    counts: set[int] = set()
    for planned in clip_plan():
        phase, base, stride = planned
        base_stc, start, end, looping = model_clip(model, base.group)
        source = turned[base.token] if base.walk else lower
        source_tracks, base_tracks = BaseTracks(source), BaseTracks(base_stc)
        ids = {anim_id for anim_id in base_tracks.ids() | source_tracks.ids() | {top_id} if anim_id in rest}
        tracks = DonorTracks(ids, rest, (source, base_stc))
        weight = WALK_WEIGHT if base.walk else 1.0
        for ms in sample_times(phase.length_ms):
            at_source = base_ms(src_start, src_end, source_ms(phase, ms, cut), False)
            pose_src = sample_stc(source_tracks, at_source, rest, ids)
            remove_lift(pose_src, top_id, body_height(model, donor, pose_src) - rise0)
            at_base = base_ms(start, end, base_time(phase, base, stride, ms, end - start), looping)
            pose_base = sample_stc(base_tracks, at_base, rest, ids)
            tracks.add(mix_pose(pose_base, pose_src, ids, source_weight(phase, ms, weight)))
        counts.add(write_clip(model, groups, planned, base_stc, tracks))
    return (
        f"jump: {len(clip_plan())} clips from {donor.source} 0-{cut} ms, body rise removed,"
        f" walk weight {WALK_WEIGHT}, tracks {sorted(counts)}"
    )


__all__ = [
    "CUT_STEP_MS",
    "DONOR_HEROES",
    "END_EASE_MS",
    "WALK_WEIGHT",
    "DonorJump",
    "cut_ms",
    "jump_ms",
    "lowest_foot",
    "make_donor_groups",
    "mix_pose",
    "remove_lift",
    "source_ms",
    "source_weight",
]
