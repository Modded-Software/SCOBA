"""Small typed stand-ins for the m3 parts the kinematics read (jumpanim.kin
protocols): bones with rest keys, clips with key blocks, groups, sequences.

They hold only what the code under test reads. A real m3 model satisfies
the same protocols."""

from __future__ import annotations

from typing import Generic, TypeVar

K = TypeVar("K")


class Loc:
    """A location or scale key (m3 VEC3)."""

    def __init__(self, x: float, y: float, z: float) -> None:
        self.x = x
        self.y = y
        self.z = z


class Rot:
    """A rotation key (m3 QUAT)."""

    def __init__(self, x: float, y: float, z: float, w: float) -> None:
        self.x = x
        self.y = y
        self.z = z
        self.w = w


IDENTITY = (0.0, 0.0, 0.0, 1.0)


def rot(q: tuple[float, float, float, float] = IDENTITY) -> Rot:
    return Rot(q[0], q[1], q[2], q[3])


class Header:
    def __init__(self, anim_id: int) -> None:
        self.animId = anim_id


class FakeTrack(Generic[K]):
    """An animated bone property: its animation id and rest key."""

    def __init__(self, anim_id: int, rest: K) -> None:
        self.header = Header(anim_id)
        self.initValue = rest


class FakeBone:
    """A bone with three tracks; their animation ids are `first_id` - 1,
    `first_id` and `first_id` + 1 (location, rotation, scale)."""

    def __init__(self, name: str, parent: int, first_id: int, rest: tuple[Loc, Rot, float]) -> None:
        location, rotation, scale = rest
        self.name = name
        self.parent = parent
        self.location = FakeTrack(first_id - 1, location)
        self.rotation = FakeTrack(first_id, rotation)
        self.scale = FakeTrack(first_id + 1, Loc(scale, scale, scale))


def still_bone(name: str, first_id: int, parent: int = -1) -> FakeBone:
    """A bone at the origin with no turn and unit scale."""
    return FakeBone(name, parent, first_id, (Loc(0.0, 0.0, 0.0), rot(), 1.0))


class FakeBlock(Generic[K]):
    """The key block of one track: key times (ms) and keys."""

    def __init__(self, frames: list[int], keys: list[K]) -> None:
        self.frames = frames
        self.keys = keys


class FakeClip:
    """A clip (m3 STC_): its tracks by animation id, and their key blocks."""

    def __init__(self, name: str, priority: int, anim_ids: list[int]) -> None:
        self.name = name
        self.priority = priority
        self.animIds = anim_ids
        self.animRefs: list[int] = []
        self.sd3v: list[FakeBlock[Loc]] = []
        self.sd4q: list[FakeBlock[Rot]] = []


class FakeGroup:
    def __init__(self, name: str, stc_index: int) -> None:
        self.name = name
        self.stcIndices = [stc_index]


class FakeSequence:
    def __init__(self, name: str, length_ms: int, flags: int = 0) -> None:
        self.name = name
        self.animStartInMS = 0
        self.animEndInMS = length_ms
        self.flags = flags


class FakeModel:
    """A model: bones, and its clips as groups, sequences and key blocks."""

    def __init__(self, bones: list[FakeBone]) -> None:
        self.bones = bones
        self.sequences: list[FakeSequence] = []
        self.sequenceTransformationGroups: list[FakeGroup] = []
        self.sequenceTransformationCollections: list[FakeClip] = []

    def add_clip(self, clip: FakeClip, length_ms: int) -> None:
        """Adds the clip as a group and a sequence of its name."""
        self.sequenceTransformationGroups.append(FakeGroup(clip.name, len(self.sequenceTransformationCollections)))
        self.sequenceTransformationCollections.append(clip)
        self.sequences.append(FakeSequence(clip.name, length_ms))


class Column:
    """One column of a 4x4 matrix (m3 VEC4)."""

    def __init__(self, x: float, y: float, z: float, w: float) -> None:
        self.x = x
        self.y = y
        self.z = z
        self.w = w


class Matrix:
    """A 4x4 matrix as four columns (m3 Matrix44)."""

    def __init__(self, x: Column, y: Column, z: Column, w: Column) -> None:
        self.x = x
        self.y = y
        self.z = z
        self.w = w


class RestPose:
    """The inverse rest transform of one bone (m3 IREF)."""

    def __init__(self, matrix: Matrix) -> None:
        self.matrix = matrix


class NameOnly:
    def __init__(self, name: str) -> None:
        self.name = name


Rows = tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]


class RestModel:
    """Bones with rest poses only: what the rest-pose axis reads."""

    def __init__(self) -> None:
        self.bones: list[NameOnly] = []
        self.absoluteInverseBoneRestPositions: list[RestPose] = []

    def add(self, name: str, rows: Rows) -> RestModel:
        """A bone whose rest local axes (model space) are the columns of the
        matrix with these rows; the file stores its inverse, the transpose."""
        inv = [[rows[c][r] for c in range(3)] for r in range(3)]
        cols = [Column(inv[0][c], inv[1][c], inv[2][c], 0.0) for c in range(3)]
        self.bones.append(NameOnly(name))
        self.absoluteInverseBoneRestPositions.append(
            RestPose(Matrix(cols[0], cols[1], cols[2], Column(0.0, 0.0, 0.0, 1.0)))
        )
        return self
