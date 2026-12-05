#!/usr/bin/env python3
"""Footfall times of a walk clip, measured from the foot bones.

The Goliath Walk clip carries no footstep events (only Evt_SeqEnd), so the
contacts are measured: each foot bone's world height is sampled through the
clip (bone keys interpolated linearly, chained to the root), and a footfall
is the time a foot reaches its lowest point after descending.

Usage: uv run -m footfall.m3_footfalls MODEL.m3 --clip Walk --bone "Bone Foot L" --bone "Bone Foot R"
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from records import Frozen
from vendor.m3addon import m3

SD3V_KIND = 2
SD4Q_KIND = 3
VEC3_SIZE = 3
QUAT_SIZE = 4
CONTACT_BAND = 0.2  # a footfall is in the lowest 20 % of the swing

type Key = tuple[float, ...]


class Track(Frozen):
    frames: tuple[int, ...]
    keys: tuple[Key, ...]


class NoClip(ValueError):
    def __init__(self, clip: str) -> None:
        super().__init__(f"model has no clip {clip}")


def qmul(a: Key, b: Key) -> Key:
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    )


def qrot(q: Key, v: Key) -> Key:
    x, y, z, w = q
    tx = 2 * (y * v[2] - z * v[1])
    ty = 2 * (z * v[0] - x * v[2])
    tz = 2 * (x * v[1] - y * v[0])
    return (
        v[0] + w * tx + (y * tz - z * ty),
        v[1] + w * ty + (z * tx - x * tz),
        v[2] + w * tz + (x * ty - y * tx),
    )


def lerp_keys(frames: Sequence[int], keys: Sequence[Key], t: float, size: int) -> Key:
    if t <= frames[0]:
        return keys[0]
    for i in range(1, len(frames)):
        if t <= frames[i]:
            a = (t - frames[i - 1]) / max(1, frames[i] - frames[i - 1])
            return tuple(keys[i - 1][k] + (keys[i][k] - keys[i - 1][k]) * a for k in range(size))
    return keys[-1]


def clip_index(model: m3.MODL, clip: str) -> int:
    names = [s.name for s in model.sequences]
    if clip not in names:
        raise NoClip(clip)
    return names.index(clip)


def tracks(model: m3.MODL, clip: str) -> dict[int, Track]:
    index = clip_index(model, clip)
    out: dict[int, Track] = {}
    for stc_index in model.sequenceTransformationGroups[index].stcIndices:
        stc = model.sequenceTransformationCollections[stc_index]
        for anim_id, ref in zip(stc.animIds, stc.animRefs, strict=True):
            kind = (ref >> 16) & 0xFFFF
            keys: list[Key]
            if kind == SD3V_KIND:
                vectors = stc.sd3v[ref & 0xFFFF]
                frames = vectors.frames
                keys = [(float(k.x), float(k.y), float(k.z)) for k in vectors.keys]
            elif kind == SD4Q_KIND:
                quats = stc.sd4q[ref & 0xFFFF]
                frames = quats.frames
                keys = [(float(k.x), float(k.y), float(k.z), float(k.w)) for k in quats.keys]
            else:
                continue
            out[anim_id] = Track(frames=tuple(int(f) for f in frames), keys=tuple(keys))
    return out


def location_at(ref: m3.Vector3AnimationReference, keyed: dict[int, Track], t: float) -> Key:
    track = keyed.get(ref.header.animId)
    if track is None:  # not animated in the clip: the bone's rest value
        v = ref.initValue
        return (float(v.x), float(v.y), float(v.z))
    return lerp_keys(track.frames, track.keys, t, VEC3_SIZE)


def rotation_at(ref: m3.QuaternionAnimationReference, keyed: dict[int, Track], t: float) -> Key:
    track = keyed.get(ref.header.animId)
    if track is None:  # not animated in the clip: the bone's rest value
        v = ref.initValue
        return (float(v.x), float(v.y), float(v.z), float(v.w))
    return lerp_keys(track.frames, track.keys, t, QUAT_SIZE)


def world_height(model: m3.MODL, keyed: dict[int, Track], bone_index: int, t: float) -> float:
    chain = []
    i = bone_index
    while i != -1:
        chain.append(i)
        i = model.bones[i].parent
    pos: Key = (0.0, 0.0, 0.0)
    rot: Key = (0.0, 0.0, 0.0, 1.0)
    for i in reversed(chain):
        bone = model.bones[i]
        loc = location_at(bone.location, keyed, t)
        pos = tuple(p + d for p, d in zip(pos, qrot(rot, loc), strict=True))
        rot = qmul(rot, rotation_at(bone.rotation, keyed, t))
    return pos[2]


def footfalls(path: Path, clip: str, bones: Sequence[str], step_ms: int = 10) -> dict[str, list[int]]:
    model = m3.loadModel(str(path))
    keyed = tracks(model, clip)
    sequence = model.sequences[clip_index(model, clip)]
    start, end = int(sequence.animStartInMS), int(sequence.animEndInMS)
    names = [b.name for b in model.bones]
    result: dict[str, list[int]] = {}
    for bone in bones:
        index = names.index(bone)
        heights = [(t, world_height(model, keyed, index, t)) for t in range(start, end, step_ms)]
        low = min(h for _, h in heights)
        span = max(h for _, h in heights) - low
        # Loop the clip: a footfall is the first sample in the lowest band of
        # the swing after a sample above it (the foot coming down).
        band = low + CONTACT_BAND * span
        result[bone] = [
            heights[k][0] - start for k in range(len(heights)) if heights[k][1] <= band and heights[k - 1][1] > band
        ]
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path)
    parser.add_argument("--clip", default="Walk")
    parser.add_argument("--bone", action="append", required=True)
    args = parser.parse_args()
    for bone, times in footfalls(args.model, args.clip, args.bone).items():
        print(f"{bone}: {times}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
