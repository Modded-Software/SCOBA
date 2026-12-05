"""The hit-test shapes of an m3 model at rest, in model space, scaled.

An m3 model carries "fuzzy" hit-test shapes, the volumes the engine's cursor
pick uses, and one "tight" shape. Each shape hangs on a bone and has its own
transform. Shape kinds (SSGS, m3addon shared.py): 0 cuboid with half sizes
size0..2, 1 sphere with radius size0, 2 capsule with radius size0 and a
straight part size1 long along its local z, centred.

Source order, as the engine's own pick: the fuzzy shapes; a model without
them uses its tight shape; a model without either uses its bounding box.
Model space: x is the unit's facing, z is up (checked in game by the tps
`pick` group).
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Protocol

from vendor.m3addon import m3

from .ray import over
from .records import Box, Capsule, Shape, Sphere, Vec3

Mat4 = list[list[float]]
DECIMALS = 4
KIND_BOX, KIND_SPHERE, KIND_CAPSULE = 0, 1, 2
# A pivot this small leaves a bone matrix without an inverse.
SINGULAR = 1e-12
UNIT_AXES = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
ORIGIN = (0.0, 0.0, 0.0)


class SingularMatrix(ValueError):
    def __init__(self) -> None:
        super().__init__("singular bone matrix")


class UnknownShapeKind(ValueError):
    def __init__(self, kind: int) -> None:
        super().__init__(f"unknown hit-test shape kind {kind}")


class Column4(Protocol):
    """One column of an m3 Matrix44 (a VEC4)."""

    @property
    def x(self) -> float: ...
    @property
    def y(self) -> float: ...
    @property
    def z(self) -> float: ...
    @property
    def w(self) -> float: ...


class Matrix4(Protocol):
    """An m3 Matrix44: four column vectors."""

    @property
    def x(self) -> Column4: ...
    @property
    def y(self) -> Column4: ...
    @property
    def z(self) -> Column4: ...
    @property
    def w(self) -> Column4: ...


def columns(m: Matrix4) -> Mat4:
    """An m3 Matrix44 (four column vectors) as a row-major 4x4."""
    cols = [(v.x, v.y, v.z, v.w) for v in (m.x, m.y, m.z, m.w)]
    return [[cols[c][r] for c in range(4)] for r in range(4)]


def mul(a: Mat4, b: Mat4) -> Mat4:
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def inverse(m: Mat4) -> Mat4:
    """Gauss-Jordan inverse of a 4x4."""
    n = 4
    a = [row[:] + [1.0 if r == c else 0.0 for c in range(n)] for r, row in enumerate(m)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < SINGULAR:
            raise SingularMatrix
        a[col], a[pivot] = a[pivot], a[col]
        p = a[col][col]
        a[col] = [v / p for v in a[col]]
        for r in range(n):
            if r != col:
                f = a[r][col]
                a[r] = [v - f * w for v, w in zip(a[r], a[col], strict=True)]
    return [row[n:] for row in a]


def point(m: Mat4, p: Vec3) -> Vec3:
    x, y, z = (m[r][0] * p[0] + m[r][1] * p[1] + m[r][2] * p[2] + m[r][3] for r in range(3))
    return (x, y, z)


def axis(m: Mat4, c: int) -> Vec3:
    return (m[0][c], m[1][c], m[2][c])


def norm(v: Vec3) -> float:
    return math.pow(v[0] * v[0] + v[1] * v[1] + v[2] * v[2], 0.5)


def scaled(p: Vec3, s: Vec3) -> Vec3:
    return (p[0] * s[0], p[1] * s[1], p[2] * s[2])


def rounded(v: Vec3) -> Vec3:
    return (round(v[0], DECIMALS) + 0.0, round(v[1], DECIMALS) + 0.0, round(v[2], DECIMALS) + 0.0)


def shape_transform(model: m3.MODL, shape: m3.SSGS) -> Mat4:
    """Model-space transform of a shape: bone rest pose, then the shape's own."""
    local = columns(shape.matrix)
    bones = model.absoluteInverseBoneRestPositions
    if 0 <= shape.boneIndex < len(bones):
        return mul(inverse(columns(bones[shape.boneIndex].matrix)), local)
    return local


def box_record(m: Mat4, shape: m3.SSGS, scale: Vec3) -> Box:
    sizes = (shape.size0, shape.size1, shape.size2)
    axes: list[Vec3] = []
    halves: list[float] = []
    for c in range(3):
        v = scaled(axis(m, c), scale)
        length = norm(v)
        axes.append(rounded(over(v, length)))
        halves.append(round(sizes[c] * length, DECIMALS))
    return Box(
        c=rounded(scaled(point(m, ORIGIN), scale)),
        u=(axes[0], axes[1], axes[2]),
        h=(halves[0], halves[1], halves[2]),
    )


def shape_record(model: m3.MODL, shape: m3.SSGS, scale: Vec3) -> Shape:
    """One shape in model space with the unit's data scale applied.

    A non-uniform data scale turns a sphere into an ellipsoid; the record
    keeps a sphere with the largest scaled radius, so it covers the model.
    """
    m = shape_transform(model, shape)
    if shape.shape == KIND_SPHERE:
        radius = shape.size0 * max(norm(axis(m, c)) for c in range(3)) * max(scale)
        return Sphere(c=rounded(scaled(point(m, ORIGIN), scale)), r=round(radius, DECIMALS))
    if shape.shape == KIND_CAPSULE:
        half = shape.size1 / 2.0
        a = scaled(point(m, (0.0, 0.0, -half)), scale)
        b = scaled(point(m, (0.0, 0.0, half)), scale)
        radius = shape.size0 * max(norm(axis(m, 0)), norm(axis(m, 1))) * max(scale)
        return Capsule(a=rounded(a), b=rounded(b), r=round(radius, DECIMALS))
    if shape.shape == KIND_BOX:
        return box_record(m, shape, scale)
    raise UnknownShapeKind(shape.shape)


def bounds_record(model: m3.MODL, scale: Vec3) -> Box:
    b = model.boundings
    lo = scaled((b.minBorder.x, b.minBorder.y, b.minBorder.z), scale)
    hi = scaled((b.maxBorder.x, b.maxBorder.y, b.maxBorder.z), scale)
    centre = ((lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0, (lo[2] + hi[2]) / 2.0)
    half = (abs(hi[0] - lo[0]) / 2.0, abs(hi[1] - lo[1]) / 2.0, abs(hi[2] - lo[2]) / 2.0)
    return Box(c=rounded(centre), u=UNIT_AXES, h=rounded(half))


def has_tight(model: m3.MODL) -> bool:
    t = model.tightHitTest
    return max(t.size0, t.size1, t.size2) > 0.0


def model_shapes(path: Path, scale: Vec3) -> tuple[str, list[Shape]]:
    """(source, shapes) of one m3 file.

    checkExpectedValue off: m3addon asserts that fields it calls unknown
    hold the value its authors saw; newer stock models break that (PHSH,
    CREP, VOL_) in fields the shapes do not read. Unknown sections still
    fail."""
    model = m3.loadModel(str(path), checkExpectedValue=False)
    if model.fuzzyHitTestObjects:
        return "fuzzy", [shape_record(model, s, scale) for s in model.fuzzyHitTestObjects]
    if has_tight(model):
        return "tight", [shape_record(model, model.tightHitTest, scale)]
    return "bounds", [bounds_record(model, scale)]


def reach(shapes: list[Shape]) -> tuple[float, float, float]:
    """(horizontal reach from the unit origin, lowest z, highest z) of the volume."""
    xy = 0.0
    lo = float("inf")
    hi = float("-inf")
    for s in shapes:
        pts: list[Vec3]
        if isinstance(s, Sphere):
            pts, r = [s.c], s.r
        elif isinstance(s, Capsule):
            pts, r = [s.a, s.b], s.r
        else:
            # Any corner of a box lies within its half-diagonal of the centre.
            r = norm(s.h)
            pts = [s.c]
        for p in pts:
            xy = max(xy, (p[0] ** 2 + p[1] ** 2) ** 0.5 + r)
            lo = min(lo, p[2] - r)
            hi = max(hi, p[2] + r)
    return round(xy, DECIMALS), round(lo, DECIMALS), round(hi, DECIMALS)
