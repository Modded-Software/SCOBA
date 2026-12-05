#!/usr/bin/env python3
"""Print the model-space bounds and clip lengths of M3 models.

One line per sequence: name, length, bounding box size, sphere radius.
Used to size one unit against another (scale = target extent / own extent).
"""

from __future__ import annotations

import argparse
import struct
from pathlib import Path

from vendor.m3addon import m3

from .records import Vec3

# A vertex position: three little-endian floats (m3 VEC3).
POSITION = struct.Struct("<3f")


class NoVertexFormat(ValueError):
    def __init__(self, flags: int) -> None:
        super().__init__(f"no m3 vertex format for flags {flags:#x}")


class NoPosition(ValueError):
    def __init__(self, name: str) -> None:
        super().__init__(f"m3 vertex format {name} has no position field")


def vec(value: m3.VEC3) -> Vec3:
    return (float(value.x), float(value.y), float(value.z))


def positions(model: m3.MODL) -> list[Vec3]:
    """The rest-pose vertex positions, read from the vertex buffer at the
    offset of the format's position field."""
    description = m3.structures["VertexFormat" + hex(model.vFlags)].getVersion(0)
    if description is None:
        raise NoVertexFormat(model.vFlags)
    offset = 0
    for field in description.fields:
        if field.name == "position":
            break
        offset += field.size
    else:
        raise NoPosition(description.structureName)
    buffer = bytes(model.vertices)
    out: list[Vec3] = []
    for index in range(len(buffer) // description.size):
        x, y, z = POSITION.unpack_from(buffer, index * description.size + offset)
        out.append((float(x), float(y), float(z)))
    return out


def mesh_extent(model: m3.MODL) -> tuple[Vec3, Vec3]:
    """Min and max of the rest-pose vertex positions (model space)."""
    points = positions(model)
    low = (min(p[0] for p in points), min(p[1] for p in points), min(p[2] for p in points))
    high = (max(p[0] for p in points), max(p[1] for p in points), max(p[2] for p in points))
    return low, high


def bone_rest(model: m3.MODL, index: int) -> Vec3:
    """Model-space rest position of one bone, from its inverse rest matrix."""
    m = model.absoluteInverseBoneRestPositions[index].matrix
    cols = [m.x, m.y, m.z, m.w]
    r = [[float(cols[c].x), float(cols[c].y), float(cols[c].z)] for c in range(3)]
    t = (float(cols[3].x), float(cols[3].y), float(cols[3].z))

    # p = -R^T t for a rigid inverse; columns hold R's columns.
    def row(i: int) -> float:
        return -(r[i][0] * t[0] + r[i][1] * t[1] + r[i][2] * t[2])

    return (row(0), row(1), row(2))


def triple(v: Vec3) -> str:
    return f"{v[0]:.3f},{v[1]:.3f},{v[2]:.3f}"


def size(low: Vec3, high: Vec3) -> Vec3:
    return (high[0] - low[0], high[1] - low[1], high[2] - low[2])


def rows(path: Path, *, bones: bool = False) -> list[str]:
    model = m3.loadModel(str(path))
    low, high = mesh_extent(model)
    parts = (
        ("particles", len(model.particles)),
        ("ribbons", len(model.ribbons)),
        ("forces", len(model.forces)),
        ("rigidBodies", len(model.rigidBodies)),
        ("physicsJoints", len(model.physicsJoints)),
        ("inverseKinematicChains", len(model.inverseKinematicChains)),
    )
    out = ["  parts: " + " ".join(f"{name}={count}" for name, count in parts)]
    if bones:
        out += [
            f"  bone {index} {bone.name}: rest={triple(bone_rest(model, index))}"
            for index, bone in enumerate(model.bones)
        ]
    out.append(f"  mesh: size={triple(size(low, high))} min={triple(low)} max={triple(high)}")
    for sequence in model.sequences:
        bounds = sequence.boundingSphere
        lo = vec(bounds.minBorder)
        hi = vec(bounds.maxBorder)
        out.append(
            f"  {sequence.name}: {int(sequence.animEndInMS) - int(sequence.animStartInMS)} ms"
            f" size={triple(size(lo, hi))} min={triple(lo)} max={triple(hi)}"
            f" radius={float(bounds.radius):.3f} flags={int(sequence.flags)}"
        )
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("models", type=Path, nargs="+")
    parser.add_argument("--bones", action="store_true", help="print every bone's rest position")
    args = parser.parse_args()
    for path in args.models:
        print(f"model: {path}")
        for line in rows(path, bones=args.bones):
            print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
