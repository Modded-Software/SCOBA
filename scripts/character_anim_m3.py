"""M3 clone and splitbody helpers for generated hero models."""

from __future__ import annotations

import copy
import math
from collections.abc import Callable
from typing import TYPE_CHECKING, Literal, Protocol, TypeVar

from pydantic import BaseModel, ConfigDict

from animation_tokens import validate_animation_name
from vendor.m3addon import m3

Vec3 = tuple[float, float, float]
Quat = tuple[float, float, float, float]
Axis = Literal["X", "Y", "Z"]
AXES: tuple[Axis, Axis, Axis] = ("X", "Y", "Z")


def axis_vector(axis: Axis, size: float) -> Vec3:
    """The vector of this length along one axis."""
    return (size if axis == "X" else 0.0, size if axis == "Y" else 0.0, size if axis == "Z" else 0.0)


TRACK_LOC = 2  # animation reference kind of a location or scale (SD3V) track
TRACK_ROT = 3  # animation reference kind of a rotation (SD4Q) track
MIN_KEYS = 2  # a block runs in reverse, and a pitch range has both ends, from two keys

# The m3 structure classes exist in the type declarations only (vendor/m3addon/m3.pyi):
# names built from them are made for the type checker, or lazily (`type`).
if TYPE_CHECKING:
    # One key block of a clip: key times (ms) and keys of one kind.
    Block = TypeVar(
        "Block",
        m3.SDEV,
        m3.SD2V,
        m3.SD3V,
        m3.SD4Q,
        m3.SDCC,
        m3.SDR3,
        m3.SDS6,
        m3.SDU6,
        m3.SDU3,
        m3.SDFG,
        m3.SDMB,
    )
Key = TypeVar("Key")

# Groups of a model by name; the build adds to it.
type Groups = dict[str, m3.STG_]
# Which bones a split clip keeps, and its priority (heroanim.assets.make_clip).
BoneGroup = Literal["upper", "upper_aim", "lower"]
# leg_turn(stc, yaw): turns the leg bones that do not hang on the turn bone.
type LegTurn = Callable[[m3.STC_, float], None]
# A build check's failure report (mapbuild/validate.py collects them).
Fail = Callable[[str], None]
# A walk direction clip: name, pelvis yaw (degrees), played in reverse.
Direction = tuple[str, float, bool]
SEQUENCE_ONCE = 1  # sequence flag: the clip plays once, it does not loop


class WalkTurns:
    """How the walk direction clips turn the legs: the directions, the pelvis
    rotation track, and the hook that turns the leg bones off the pelvis."""

    def __init__(self, directions: tuple[Direction, ...], turn_anim_id: int, leg_turn: LegTurn | None) -> None:
        self.directions = directions
        self.turn_anim_id = turn_anim_id
        self.leg_turn = leg_turn

    def clip(self, name: str, source: str, direction: Direction) -> LowerClip:
        _, yaw, reverse = direction
        return LowerClip(name=name, source=source, yaw=yaw, reverse=reverse, turn_anim_id=self.turn_anim_id)


class UnknownAxis(ValueError):
    def __init__(self, axis: str) -> None:
        super().__init__(f"unsupported pitch axis {axis!r}")


class EmptyKickTrack(ValueError):
    def __init__(self, anim_id: int) -> None:
        super().__init__(f"empty kick track for {anim_id}")


class BlockOp(Protocol):
    """An operation on one key block of any kind."""

    def __call__(self, block: Block, /) -> None: ...


class KickSpec(BaseModel):
    """The recoil of the aim attack clips: bones, the axis they turn about, how far."""

    model_config = ConfigDict(frozen=True)

    bones: tuple[str, ...]
    axis: Axis
    sign: float
    degrees: float
    start_ms: int
    duration_ms: int


class ClipJob(BaseModel):
    """One split clip: the new clip's name and the bones it keeps."""

    model_config = ConfigDict(frozen=True)

    name: str
    bone_group: BoneGroup


# make_clip(model, group, source clip index, kept animation ids, job) -> the new clip's index.
type MakeClip = Callable[[m3.MODL, m3.STG_, int, set[int], ClipJob], int]


class Bake:
    """A model being baked: its groups and source clips by name, and the
    split-clip maker (heroanim.assets.make_clip)."""

    def __init__(self, model: m3.MODL, groups: Groups, clips: dict[str, int], make_clip: MakeClip) -> None:
        self.model = model
        self.groups = groups
        self.clips = clips
        self.make_clip = make_clip

    def split(self, source: str, ids: set[int], job: ClipJob) -> int:
        """A new group `job.name` from the source group, with a clip of the
        source clip on the kept ids. Returns the new clip's index."""
        group = clone_group(self.groups[source])
        group.name = job.name
        self.model.sequenceTransformationGroups.append(group)
        self.groups[job.name] = group
        return self.make_clip(self.model, group, self.clips[source], ids, job)


class PitchSteps(BaseModel):
    """The aim pose's pitch steps: the nod axis of the torso and its sign,
    one angle per step, and the clip length of a step."""

    model_config = ConfigDict(frozen=True)

    axis: Axis
    sign: float
    angles: tuple[float, ...]
    frame_ms: int


class LowerClip(BaseModel):
    """One lower body clip made from another: its name, source, pelvis yaw, and playback."""

    model_config = ConfigDict(frozen=True)

    name: str
    source: str
    yaw: float
    reverse: bool
    turn_anim_id: int


def clone_key(value: Key) -> Key:
    return copy.copy(value)


def clone_block(value: Block) -> Block:
    result = copy.copy(value)
    result.frames = list(value.frames)
    result.keys = [clone_key(key) for key in value.keys]
    return result


def clone_stc(value: m3.STC_) -> m3.STC_:
    result = copy.copy(value)
    result.animIds = list(value.animIds)
    result.animRefs = list(value.animRefs)
    result.sdev = [clone_block(block) for block in value.sdev]
    result.sd2v = [clone_block(block) for block in value.sd2v]
    result.sd3v = [clone_block(block) for block in value.sd3v]
    result.sd4q = [clone_block(block) for block in value.sd4q]
    result.sdcc = [clone_block(block) for block in value.sdcc]
    result.sdr3 = [clone_block(block) for block in value.sdr3]
    result.unknownRef8 = list(value.unknownRef8)
    result.sds6 = [clone_block(block) for block in value.sds6]
    result.sdu6 = [clone_block(block) for block in value.sdu6]
    result.unknownRef11 = list(value.unknownRef11)
    result.sdu3 = [clone_block(block) for block in value.sdu3]
    result.sdfg = [clone_block(block) for block in value.sdfg]
    result.sdmb = [clone_block(block) for block in value.sdmb]
    return result


def clone_sequence(value: m3.SEQS) -> m3.SEQS:
    result = copy.copy(value)
    result.boundingSphere = copy.copy(value.boundingSphere)
    result.unknownRefSEQSBeta01 = list(value.unknownRefSEQSBeta01)
    return result


def clone_sts(value: m3.STS_) -> m3.STS_:
    result = copy.copy(value)
    result.animIds = list(value.animIds)
    return result


def clone_group(value: m3.STG_) -> m3.STG_:
    result = copy.copy(value)
    result.stcIndices = list(value.stcIndices)
    return result


def quat_of(key: m3.QUAT) -> Quat:
    return (float(key.x), float(key.y), float(key.z), float(key.w))


def set_quat(key: m3.QUAT, q: Quat) -> None:
    key.x, key.y, key.z, key.w = q


def close_loop(stc: m3.STC_, end_ms: int) -> int:
    """Every location and rotation track ends on its first key at end_ms,
    so the clip loops without a jump. Returns the tracks closed."""
    closed = 0
    for block in stc.sd3v:
        if block.keys and (block.keys[-1].x, block.keys[-1].y, block.keys[-1].z) != (
            block.keys[0].x,
            block.keys[0].y,
            block.keys[0].z,
        ):
            _close_block(block, end_ms)
            closed += 1
    for qblock in stc.sd4q:
        if qblock.keys and quat_of(qblock.keys[-1]) != quat_of(qblock.keys[0]):
            _close_block(qblock, end_ms)
            closed += 1
    return closed


def _close_block(block: Block, end_ms: int) -> None:
    if block.frames and block.frames[-1] >= end_ms:
        block.frames[-1] = end_ms
        block.keys[-1] = clone_key(block.keys[0])
    else:
        block.frames.append(end_ms)
        block.keys.append(clone_key(block.keys[0]))
    block.fend = end_ms


def freeze_block(block: Block, hold_ms: int = 0) -> None:
    keys = list(block.keys)
    if not keys:
        return
    if hold_ms > 0:
        block.frames = [0, hold_ms]
        block.keys = [clone_key(keys[0]), clone_key(keys[0])]
        block.fend = hold_ms
    else:
        block.frames = [0]
        block.keys = [clone_key(keys[0])]
        block.fend = 0
    block.flags = 0


def quat_multiply(a: Quat, b: Quat) -> Quat:
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    )


def rotate_block_yaw(block: m3.SD4Q, degrees: float) -> None:
    radians = math.radians(degrees)
    yaw = (0.0, 0.0, math.sin(radians / 2.0), math.cos(radians / 2.0))
    for key in block.keys:
        set_quat(key, quat_multiply(yaw, quat_of(key)))


def track_ref(stc: m3.STC_, anim_id: int, kind: int) -> int | None:
    """The clip's animation reference of the track, if it is of this kind. Of
    location and rotation entries for one id, the last one counts."""
    refs = {
        target: ref
        for target, ref in zip(stc.animIds, stc.animRefs, strict=True)
        if (ref >> 16) & 0xFFFF in (TRACK_LOC, TRACK_ROT)
    }
    ref = refs.get(anim_id)
    return ref if ref is not None and (ref >> 16) & 0xFFFF == kind else None


def location_track(stc: m3.STC_, anim_id: int) -> m3.SD3V | None:
    ref = track_ref(stc, anim_id, TRACK_LOC)
    return None if ref is None else stc.sd3v[ref & 0xFFFF]


def rotation_track(stc: m3.STC_, anim_id: int) -> m3.SD4Q | None:
    ref = track_ref(stc, anim_id, TRACK_ROT)
    return None if ref is None else stc.sd4q[ref & 0xFFFF]


def rotation_blocks(stc: m3.STC_, anim_ids: set[int]) -> list[tuple[int, m3.SD4Q]]:
    """(anim id, rotation key block) of the named animation ids, in track order."""
    return [
        (anim_id, stc.sd4q[anim_ref & 0xFFFF])
        for anim_id, anim_ref in zip(stc.animIds, stc.animRefs, strict=True)
        if anim_id in anim_ids and (anim_ref >> 16) & 0xFFFF == TRACK_ROT
    ]


def rotate_lower_root(stc: m3.STC_, anim_id: int, degrees: float) -> None:
    if degrees == 0.0:
        return
    for _, block in rotation_blocks(stc, {anim_id}):
        rotate_block_yaw(block, degrees)


def reverse_block(block: Block) -> None:
    keys = list(block.keys)
    frames = list(block.frames)
    if len(keys) < MIN_KEYS or len(frames) < MIN_KEYS:
        return
    last = frames[-1]
    block.frames = [last - frame for frame in reversed(frames)]
    block.keys = list(reversed(keys))


def reverse_lower(stc: m3.STC_) -> None:
    for sd3v in stc.sd3v:
        reverse_block(sd3v)
    for sd4q in stc.sd4q:
        reverse_block(sd4q)
    for sdcc in stc.sdcc:
        reverse_block(sdcc)
    for sdr3 in stc.sdr3:
        reverse_block(sdr3)
    for sds6 in stc.sds6:
        reverse_block(sds6)
    for sdu6 in stc.sdu6:
        reverse_block(sdu6)
    for sdu3 in stc.sdu3:
        reverse_block(sdu3)
    for sdfg in stc.sdfg:
        reverse_block(sdfg)


def sample_block(block: Block, sample_ms: float) -> None:
    if not block.keys:
        return
    index = 0
    for i, frame in enumerate(block.frames):
        if frame <= sample_ms:
            index = i
        else:
            break
    key = clone_key(block.keys[index])
    block.frames = [0]
    block.keys = [key]
    block.fend = 0
    block.flags = 0


def each_upper_block(stc: m3.STC_, op: BlockOp) -> None:
    """op on every key block an upper clip keeps, events aside, in kind order."""
    for sd3v in stc.sd3v:
        op(sd3v)
    for sd4q in stc.sd4q:
        op(sd4q)
    for sdcc in stc.sdcc:
        op(sdcc)
    for sdr3 in stc.sdr3:
        op(sdr3)
    for sds6 in stc.sds6:
        op(sds6)
    for sdu6 in stc.sdu6:
        op(sdu6)
    for sdu3 in stc.sdu3:
        op(sdu3)
    for sdfg in stc.sdfg:
        op(sdfg)
    for sdmb in stc.sdmb:
        op(sdmb)


def sample_upper(stc: m3.STC_, sample_ms: int) -> None:
    if sample_ms <= 0:
        return

    def sample(block: Block) -> None:
        sample_block(block, sample_ms)

    each_upper_block(stc, sample)
    stc.sdev = []


def freeze_upper(stc: m3.STC_, hold_ms: int = 0) -> None:
    def freeze(block: Block) -> None:
        freeze_block(block, hold_ms)

    each_upper_block(stc, freeze)
    stc.sdev = []


def append_stc(model: m3.MODL, stc: m3.STC_, priority: int) -> int:
    sts = clone_sts(model.sts[stc.stsIndex])
    sts.animIds = list(stc.animIds)
    model.sts.append(sts)
    sts_index = len(model.sts) - 1
    stc.stsIndex = sts_index
    stc.stsIndexCopy = sts_index
    stc.runsConcurrent = 1
    stc.priority = priority
    model.sequenceTransformationCollections.append(stc)
    return len(model.sequenceTransformationCollections) - 1


def sequences_by_name(model: m3.MODL) -> dict[str | None, m3.SEQS]:
    return {sequence.name: sequence for sequence in model.sequences}


def model_clip(model: m3.MODL, name: str) -> tuple[m3.STC_, int, int, bool]:
    """(stc, start ms, end ms, looping) of a model group (jumpanim.kin.group_clip on the m3 types)."""
    groups = {group.name: group for group in model.sequenceTransformationGroups}
    stc = model.sequenceTransformationCollections[groups[name].stcIndices[0]]
    sequence = sequences_by_name(model)[name]
    return stc, sequence.animStartInMS, sequence.animEndInMS, not (sequence.flags & SEQUENCE_ONCE)


def make_lower_group(model: m3.MODL, groups: Groups, clip: LowerClip, leg_turn: LegTurn | None = None) -> None:
    """leg_turn reads the clip before the pelvis turn (walkanim.strafe.leg_turner)."""
    validate_animation_name(clip.name)
    lower_group = groups[clip.source]
    lower_source = model.sequenceTransformationCollections[lower_group.stcIndices[0]]

    lower_stc = clone_stc(lower_source)
    lower_stc.name = clip.name + " Lower"
    if clip.reverse:
        reverse_lower(lower_stc)
    if leg_turn is not None:
        leg_turn(lower_stc, clip.yaw)
    rotate_lower_root(lower_stc, clip.turn_anim_id, clip.yaw)
    lower_index = append_stc(model, lower_stc, 0)

    group = clone_group(lower_group)
    group.name = clip.name
    group.stcIndices = [lower_index]
    model.sequenceTransformationGroups.append(group)
    groups[clip.name] = group

    target_sequence = clone_sequence(sequences_by_name(model)[clip.source])
    target_sequence.name = clip.name
    model.sequences.append(target_sequence)


def axis_quaternion(axis: str, degrees: float) -> Quat:
    half = math.radians(degrees) / 2.0
    sin = math.sin(half)
    cos = math.cos(half)
    if axis == "X":
        return (sin, 0.0, 0.0, cos)
    if axis == "Y":
        return (0.0, sin, 0.0, cos)
    if axis == "Z":
        return (0.0, 0.0, sin, cos)
    raise UnknownAxis(axis)


def rotation_ids(model: m3.MODL, names: tuple[str, ...]) -> set[int]:
    """The rotation animation ids of the named bones; a missing bone is a KeyError."""
    bones = {bone.name: bone for bone in model.bones}
    return {bones[name].rotation.header.animId for name in names}


def add_kickback(model: m3.MODL, stc: m3.STC_, kick: KickSpec) -> None:
    offsets = [0.0, 40.0, 120.0, 300.0, float(kick.duration_ms)]
    angles = [0.0, kick.degrees, kick.degrees * 0.65, kick.degrees * 0.15, 0.0]
    for anim_id, block in rotation_blocks(stc, rotation_ids(model, kick.bones)):
        if not block.keys:
            raise EmptyKickTrack(anim_id)
        base = clone_key(block.keys[0])
        base_q = quat_of(base)
        keys = [clone_key(base)]
        frames = [0]
        for offset, angle in zip(offsets[1:], angles[1:], strict=True):
            key = clone_key(base)
            set_quat(key, quat_multiply(base_q, axis_quaternion(kick.axis, kick.sign * angle)))
            frames.append(kick.start_ms + int(offset))
            keys.append(key)
        block.frames = frames
        block.keys = keys
        block.fend = kick.start_ms + kick.duration_ms
        block.flags = 0
