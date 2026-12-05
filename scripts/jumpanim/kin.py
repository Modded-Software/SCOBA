"""Jump clip kinematics: vectors and quaternions, clip sampling, forward
kinematics of the leg chain (jumpanim.bake).

The model types here are read-only protocols over what the kinematics read.
A loaded m3 model is a `RigModel[m3.VEC3, m3.QUAT]`; the host tests build
small rigs of their own. `L` and `R` are the location and rotation key types:
a pose holds copies of the model's own keys, so the bake can write them back.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Iterable, Sequence
from typing import Generic, Protocol, TypeVar

from character_anim_m3 import SEQUENCE_ONCE, TRACK_LOC, TRACK_ROT, Quat, Vec3, quat_multiply

SAMPLE_MS = 33  # bake key spacing (about one 30 fps frame)
FEET = ("BoneFootL", "BoneFootR")
PELVIS = "Root"
# (thigh, calf, foot) per leg.
Leg = tuple[str, str, str]
LEGS: tuple[Leg, Leg] = (("BoneLegL", "BoneCalfL", "BoneFootL"), ("BoneLegR", "BoneCalfR", "BoneFootR"))
MIN_LENGTH = 1e-9  # a vector shorter than this has no direction
MIN_TURN_W = 1e-8  # 1 + cos of the angle: below it the vectors are opposite

# Model-space (position, rotation, scale) of a bone.
BoneFrame = tuple[Vec3, Quat, float]


class Vec3Key(Protocol):
    """An m3 VEC3 key: a location."""

    x: float
    y: float
    z: float


class QuatKey(Protocol):
    """An m3 QUAT key: a rotation."""

    x: float
    y: float
    z: float
    w: float


L = TypeVar("L", bound=Vec3Key)
R = TypeVar("R", bound=QuatKey)
K = TypeVar("K", bound=Vec3Key | QuatKey)
L_co = TypeVar("L_co", bound=Vec3Key, covariant=True)
R_co = TypeVar("R_co", bound=QuatKey, covariant=True)
K_co = TypeVar("K_co", covariant=True)


class AnimHeader(Protocol):
    @property
    def animId(self) -> int: ...


class Track(Protocol[K_co]):
    """An animated bone property: its animation id and its rest value."""

    @property
    def header(self) -> AnimHeader: ...
    @property
    def initValue(self) -> K_co: ...


class RigBone(Protocol[L_co, R_co]):
    @property
    def name(self) -> str | None: ...
    @property
    def parent(self) -> int: ...
    @property
    def location(self) -> Track[L_co]: ...
    @property
    def rotation(self) -> Track[R_co]: ...
    @property
    def scale(self) -> Track[L_co]: ...


class TrackBlock(Protocol[K_co]):
    """An m3 key block of one track: key times (ms) and keys."""

    @property
    def frames(self) -> Sequence[int]: ...
    @property
    def keys(self) -> Sequence[K_co]: ...


class ClipTracks(Protocol[L_co, R_co]):
    """An m3 STC_: the animation ids of a clip and its key blocks."""

    @property
    def name(self) -> str | None: ...
    @property
    def priority(self) -> int: ...
    @property
    def animIds(self) -> Sequence[int]: ...
    @property
    def animRefs(self) -> Sequence[int]: ...
    @property
    def sd3v(self) -> Sequence[TrackBlock[L_co]]: ...
    @property
    def sd4q(self) -> Sequence[TrackBlock[R_co]]: ...


class ClipGroup(Protocol):
    @property
    def name(self) -> str | None: ...
    @property
    def stcIndices(self) -> Sequence[int]: ...


class ClipSequence(Protocol):
    @property
    def name(self) -> str | None: ...
    @property
    def animStartInMS(self) -> int: ...
    @property
    def animEndInMS(self) -> int: ...
    @property
    def flags(self) -> int: ...


class RigModel(Protocol[L_co, R_co]):
    """What the kinematics read of an m3 model."""

    @property
    def bones(self) -> Sequence[RigBone[L_co, R_co]]: ...
    @property
    def sequences(self) -> Sequence[ClipSequence]: ...
    @property
    def sequenceTransformationGroups(self) -> Sequence[ClipGroup]: ...
    @property
    def sequenceTransformationCollections(self) -> Sequence[ClipTracks[L_co, R_co]]: ...


class Pose(Generic[L, R]):
    """The keys a clip sets at one time, by animation id: locations and rotations."""

    def __init__(self, locations: dict[int, L] | None = None, rotations: dict[int, R] | None = None) -> None:
        self.locations: dict[int, L] = {} if locations is None else locations
        self.rotations: dict[int, R] = {} if rotations is None else rotations

    def copy(self) -> Pose[L, R]:
        """A new pose with the same keys; setting a key on it leaves this one alone."""
        return Pose(dict(self.locations), dict(self.rotations))

    def update(self, other: Pose[L, R]) -> None:
        """Takes every key the other pose sets."""
        self.locations.update(other.locations)
        self.rotations.update(other.rotations)

    def location(self, bone: RigBone[L, R]) -> L:
        return self.locations.get(bone.location.header.animId, bone.location.initValue)

    def rotation(self, bone: RigBone[L, R]) -> R:
        return self.rotations.get(bone.rotation.header.animId, bone.rotation.initValue)


class ZeroVector(ValueError):
    def __init__(self) -> None:
        super().__init__("zero vector")


class OppositeVectors(ValueError):
    def __init__(self) -> None:
        super().__init__("opposite vectors: the turn is not defined")


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 <= edge0:
        return 1.0 if x >= edge1 else 0.0
    t = min(1.0, max(0.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


# --- Vectors and quaternions (x, y, z, w) ---


def quat_tuple(key: QuatKey) -> Quat:
    return (float(key.x), float(key.y), float(key.z), float(key.w))


def vec_tuple(key: Vec3Key) -> Vec3:
    return (float(key.x), float(key.y), float(key.z))


def conj(q: Quat) -> Quat:
    return (-q[0], -q[1], -q[2], q[3])


def rotate(q: Quat, v: Vec3) -> Vec3:
    out = quat_multiply(quat_multiply(q, (v[0], v[1], v[2], 0.0)), conj(q))
    return (out[0], out[1], out[2])


def dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def mul(a: Vec3, s: float) -> Vec3:
    return (a[0] * s, a[1] * s, a[2] * s)


def length(a: Vec3) -> float:
    return math.sqrt(dot(a, a))


def unit(a: Vec3) -> Vec3:
    size = length(a)
    if size < MIN_LENGTH:
        raise ZeroVector
    return mul(a, 1.0 / size)


def shortest_arc(a: Vec3, b: Vec3) -> Quat:
    """The smallest rotation that turns unit vector a onto unit vector b."""
    w = 1.0 + dot(a, b)
    if w < MIN_TURN_W:
        raise OppositeVectors
    c = cross(a, b)
    size = math.sqrt(dot(c, c) + w * w)
    return (c[0] / size, c[1] / size, c[2] / size, w / size)


def lerp_location(a: L, b: L, t: float) -> L:
    """Linear blend of two location keys."""
    key = copy.copy(a)
    key.x = a.x + (b.x - a.x) * t
    key.y = a.y + (b.y - a.y) * t
    key.z = a.z + (b.z - a.z) * t
    return key


def lerp_rotation(a: R, b: R, t: float) -> R:
    """Linear blend of two rotation keys on the short path, normalized."""
    key = copy.copy(a)
    sign = 1.0 if (a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w) >= 0.0 else -1.0
    x = a.x + (sign * b.x - a.x) * t
    y = a.y + (sign * b.y - a.y) * t
    z = a.z + (sign * b.z - a.z) * t
    w = a.w + (sign * b.w - a.w) * t
    size = math.sqrt(x * x + y * y + z * z + w * w) or 1.0
    key.x, key.y, key.z, key.w = x / size, y / size, z / size, w / size
    return key


# --- Clip sampling ---


def sample_times(length_ms: int) -> list[int]:
    times = list(range(0, length_ms, SAMPLE_MS))
    if not times or times[-1] != length_ms:
        times.append(length_ms)
    return times


def base_ms(start: int, end: int, ms: float, looping: bool) -> float:
    span = end - start
    if span <= 0:
        return float(start)
    if looping:
        return start + (ms % span)
    return start + min(ms, span)


def _segment(frames: Sequence[int], ms: float) -> tuple[int, float] | None:
    """(index, blend) of the key pair around ms; None before the first or after the last key."""
    if ms <= frames[0]:
        return None
    for index in range(len(frames) - 1):
        a, b = frames[index], frames[index + 1]
        if a <= ms <= b:
            return index, 0.0 if b == a else (ms - a) / (b - a)
    return None


def sample_location(block: TrackBlock[L], ms: float) -> L:
    keys = block.keys
    at = _segment(block.frames, ms)
    if at is None:
        return copy.copy(keys[0] if ms <= block.frames[0] else keys[-1])
    return lerp_location(keys[at[0]], keys[at[0] + 1], at[1])


def sample_rotation(block: TrackBlock[R], ms: float) -> R:
    keys = block.keys
    at = _segment(block.frames, ms)
    if at is None:
        return copy.copy(keys[0] if ms <= block.frames[0] else keys[-1])
    return lerp_rotation(keys[at[0]], keys[at[0] + 1], at[1])


class BaseTracks(Generic[L, R]):
    """A clip's location and rotation key blocks by animation id, in track order."""

    def __init__(self, stc: ClipTracks[L, R]) -> None:
        self.locations: dict[int, TrackBlock[L]] = {}
        self.rotations: dict[int, TrackBlock[R]] = {}
        self.order: list[int] = []
        for anim_id, ref in zip(stc.animIds, stc.animRefs, strict=True):
            kind = (ref >> 16) & 0xFFFF
            if kind == TRACK_LOC:
                self.locations[anim_id] = stc.sd3v[ref & 0xFFFF]
            elif kind == TRACK_ROT:
                self.rotations[anim_id] = stc.sd4q[ref & 0xFFFF]
            else:
                continue
            self.order.append(anim_id)

    def ids(self) -> set[int]:
        return set(self.order)

    def pose(self, ms: float) -> Pose[L, R]:
        """The keys of every track at ms."""
        return Pose(
            {anim_id: sample_location(block, ms) for anim_id, block in self.locations.items()},
            {anim_id: sample_rotation(block, ms) for anim_id, block in self.rotations.items()},
        )


def group_clip(model: RigModel[L, R], name: str) -> tuple[ClipTracks[L, R], int, int, bool]:
    """(stc, start ms, end ms, looping) of a model group."""
    groups = {group.name: group for group in model.sequenceTransformationGroups}
    sequences = {sequence.name: sequence for sequence in model.sequences}
    stc = model.sequenceTransformationCollections[groups[name].stcIndices[0]]
    sequence = sequences[name]
    return stc, sequence.animStartInMS, sequence.animEndInMS, not (sequence.flags & SEQUENCE_ONCE)


def clip_pose(model: RigModel[L, R], name: str, ms: float) -> Pose[L, R]:
    """The keys of a clip at ms (wrapped when looping, clamped otherwise)."""
    stc, start, end, looping = group_clip(model, name)
    return BaseTracks(stc).pose(base_ms(start, end, ms, looping))


# --- Forward kinematics ---


def bone_world(model: RigModel[L, R], pose: Pose[L, R], names: Iterable[str]) -> dict[str, BoneFrame]:
    """Model-space (position, rotation, scale) of the named bones under pose.

    Bone scales are the rest values and are taken as uniform (the leg chain
    has 0.84 on the waist and 1.18 on the thighs)."""
    world: dict[int, BoneFrame] = {}

    def solve(index: int) -> BoneFrame:
        if index in world:
            return world[index]
        bone = model.bones[index]
        lv = vec_tuple(pose.location(bone))
        lq = quat_tuple(pose.rotation(bone))
        scale = float(bone.scale.initValue.x)
        if bone.parent < 0:
            result = (lv, lq, scale)
        else:
            ppos, prot, pscale = solve(bone.parent)
            result = (add(ppos, mul(rotate(prot, lv), pscale)), quat_multiply(prot, lq), pscale * scale)
        world[index] = result
        return result

    index_of = {bone.name: index for index, bone in enumerate(model.bones)}
    return {name: solve(index_of[name]) for name in names}


def foot_positions(model: RigModel[L, R], pose: Pose[L, R], names: Iterable[str] = FEET) -> dict[str, Vec3]:
    """Model-space positions of the named bones under pose (rest where unposed)."""
    return {name: value[0] for name, value in bone_world(model, pose, names).items()}


def feet_distance(model: RigModel[L, R], a: Pose[L, R], b: Pose[L, R]) -> float:
    """Largest foot position difference between two poses."""
    fa, fb = foot_positions(model, a), foot_positions(model, b)
    return max(math.dist(fa[name], fb[name]) for name in FEET)


def leg_length(model: RigModel[L, R], pose: Pose[L, R]) -> float:
    """Mean hip joint to foot distance under pose."""
    total = 0.0
    for thigh, _, foot in LEGS:
        world = bone_world(model, pose, (thigh, foot))
        total += length(sub(world[foot][0], world[thigh][0]))
    return total / len(LEGS)


def gait_flights(model: RigModel[L, R], group: str) -> list[float]:
    """Walk phases (0..1) of the two flight frames: the pelvis height maxima."""
    _, start, end, _ = group_clip(model, group)
    cycle = end - start
    times = list(range(0, cycle, 5))
    heights = [bone_world(model, clip_pose(model, group, ms), (PELVIS,))[PELVIS][0][2] for ms in times]
    first = max(range(len(times)), key=lambda i: heights[i])
    # The other one: the highest sample in the opposite half of the cycle.
    quarter = len(times) // 4
    other = [(first + quarter + i) % len(times) for i in range(len(times) - 2 * quarter)]
    second = max(other, key=lambda i: heights[i])
    return sorted(times[i] / cycle for i in (first, second))
