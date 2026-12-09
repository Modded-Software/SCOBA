"""The sole of a foot: the skinned mesh of a foot bone through the walk clip.

A foot bone's origin is a joint. The Queen's and the Ravager's sit 0.5 to
0.7 above the ground at their lowest (make measure-foot-bones --trace,
2026-12-09), so the origin's height does not say when the foot touches the
ground. The sole does: the lowest point, at each moment, of the mesh
skinned to the bone and the bones under it.

A walk clip plays in place: a foot on the ground slides back under the
body at the walk's pace, without rising. So the sole is planted while its
lowest point moves back at that pace (the stance speed) and at no other
speed across or up. A landing is the first planted moment after a swing.

usage: make measure-foot-bones ARGS="--unit Queen --soles"
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from footfall import m3_footfalls
from footfall.m3_footfalls import Key, Track
from mapgen.footprints.measure import dominant_bone, skinned_vertices
from records import Arrays, Frozen, replaced
from vendor.m3addon import m3

STEP_MS = 10
SLIP = 0.35  # planted: within this share of the stance speed of it, in every direction
PACE_UNITS = 100.0  # a clip's movementSpeed is its walk pace x this
HELD = 3  # planted for this many samples in a row: one still sample at the top of a swing is no landing

type Matrix = np.ndarray


class Sole(Frozen):
    """One foot through the clip, by its sole."""

    bone: str
    vertices: int
    pace: float  # the stance speed of the clip it was measured against, model units per second
    low: float  # lowest height of the sole in the clip, model units
    swing: float  # highest minus lowest
    stance: float  # the foot's own speed back on the ground, model units per second
    lands: tuple[int, ...]  # ms into the clip: planted after a swing
    lifts: tuple[int, ...]  # ms into the clip: no longer planted, per landing
    heights: tuple[float, ...]  # per landing: the sole's height then, as a share of the swing
    places: tuple[tuple[float, float], ...]  # per landing: x, y of the lowest point then
    parts: tuple[str, ...] = ()  # the bones whose skin is the sole, "<bone>:<vertices>"
    # Per landing: x, y of the bone's origin then. The foot's attach point
    # sits there (fx.add_points: a zero-offset child bone), so the engine
    # plays the dust here, not at the lowest point (crushtest/20261209-120044:
    # the Thor's dust 2.53 left, its lowest point 3.74).
    anchors: tuple[tuple[float, float], ...] = ()


def rest_inverse(model: m3.MODL, index: int) -> Matrix:
    """The bone's inverse rest matrix: model space to bone space."""
    m = model.absoluteInverseBoneRestPositions[index].matrix
    cols = [[float(c.x), float(c.y), float(c.z), float(c.w)] for c in (m.x, m.y, m.z, m.w)]
    return np.array(cols).T


def local(loc: Key, rot: Key, scale: Key) -> Matrix:
    """Translation x rotation x scale of one bone."""
    x, y, z, w = rot
    out = np.eye(4)
    turn = [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]
    out[:3, :3] = np.array(turn) * np.array(scale)
    out[:3, 3] = loc
    return out


def world(model: m3.MODL, keyed: dict[int, Track], t: float) -> list[Matrix]:
    """Every bone's bone-to-model matrix at `t` (a parent comes before its children)."""
    out: list[Matrix] = []
    for bone in model.bones:
        here = local(
            m3_footfalls.location_at(bone.location, keyed, t),
            m3_footfalls.rotation_at(bone.rotation, keyed, t),
            m3_footfalls.location_at(bone.scale, keyed, t),
        )
        out.append(here if bone.parent == -1 else out[bone.parent] @ here)
    return out


def under(model: m3.MODL, index: int) -> set[int]:
    """The bone and every bone below it."""
    found = {index}
    for i, bone in enumerate(model.bones):  # parents come first
        if bone.parent in found:
            found.add(i)
    return found


def skin(model: m3.MODL) -> dict[int, list[tuple[float, float, float]]]:
    """Per bone index: the rest positions of the vertices it owns (largest weight)."""
    vertices = skinned_vertices(model)
    names = [b.name for b in model.bones]
    out: dict[int, list[tuple[float, float, float]]] = {}
    for division in model.divisions:
        for region in division.regions:
            for k in range(region.firstVertexIndex, region.firstVertexIndex + region.numberOfVertices):
                vertex = vertices[k]
                owner = names.index(dominant_bone(model, region, vertex))
                out.setdefault(owner, []).append((vertex.position.x, vertex.position.y, vertex.position.z))
    return out


def posed(poses: Sequence[list[Matrix]], inverse: dict[int, Matrix], owned: dict[int, np.ndarray]) -> np.ndarray:
    """The foot's vertices through the clip: [sample, vertex, xyz]."""
    return np.array(
        [np.vstack([(pose[i] @ inverse[i] @ points.T).T[:, :3] for i, points in owned.items()]) for pose in poses]
    )


def sole_speed(mesh: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per sample: the sole's lowest point, and that vertex's own speed (per sample).

    The lowest point hops from heel to toe; the speed is of one vertex.
    """
    n = len(mesh)
    lowest = mesh[:, :, 2].argmin(axis=1)
    speed = (np.roll(mesh, -1, axis=0) - np.roll(mesh, 1, axis=0))[np.arange(n), lowest] / 2
    return mesh[np.arange(n), lowest], speed


def own_pace(mesh: np.ndarray, step_ms: int = STEP_MS) -> float:
    """The foot's own guess of the stance speed (units per second): its middle speed while it moves back."""
    back = sole_speed(mesh)[1][:, 1]
    return float(np.median(back[back > 0])) * 1000.0 / step_ms if (back > 0).any() else 0.0


def measure(bone: str, mesh: np.ndarray, pace: float, step_ms: int = STEP_MS) -> Sole:
    """The landings of one sole from its vertices through the looping clip ([sample, vertex, xyz]).

    `pace`: the stance speed, model units per second along y. Speeds decide,
    not heights: in its swing the Ultralisk's rear foot turns a spur 0.25
    under the level it stands on (--soles --trace, 2026-12-09).
    """
    n = len(mesh)
    spots, speed = sole_speed(mesh)
    z = spots[:, 2]
    low = float(z.min())
    swing = float(z.max()) - low
    stance = pace * step_ms / 1000.0
    slack = SLIP * abs(stance)
    still = (np.abs(speed[:, 0]) <= slack) & (np.abs(speed[:, 2]) <= slack) & (np.abs(speed[:, 1] - stance) <= slack)
    planted = [bool(s) for s in still]
    forward = speed[:, 1] * stance < 0  # a swing: the foot moves against the stance
    lands, lifts, heights, places = [], [], [], []
    up = False
    for k in range(2 * n):  # the first round only settles whether the foot is up
        if forward[k % n]:
            up = True
        elif up and all(planted[(k + j) % n] for j in range(HELD)):
            up = False
            if k < n:
                continue
            last = k
            while last < k + n and planted[(last + 1) % n]:
                last += 1
            lands.append((k % n) * step_ms)
            lifts.append(((last + 1) % n) * step_ms)
            heights.append(float((z[k % n] - low) / swing))
            places.append((float(spots[k % n][0]), float(spots[k % n][1])))
    return Sole(
        bone=bone,
        vertices=mesh.shape[1],
        pace=pace,
        low=low,
        swing=swing,
        stance=own_pace(mesh, step_ms),
        lands=tuple(lands),
        lifts=tuple(lifts),
        heights=tuple(heights),
        places=tuple(places),
    )


def clip_pace(model: m3.MODL, clip: str) -> float:
    """The clip's own walk pace in model units per second; 0: the clip names none.

    The clip stores it x100 (movementSpeed). The soles slide back at it: Goliath
    3.61 stored, 3.67 measured; Queen 1.70, 1.61 to 1.86; Thor 1.87, 1.79 and
    1.93; Lurker 3.00, 3.12 to 3.54 (2026-12-09). The Viking Assault stores 0.
    """
    return float(model.sequences[m3_footfalls.clip_index(model, clip)].movementSpeed) / PACE_UNITS


class Feet(Arrays):
    """The feet of one model through one clip."""

    pace: float  # the stance speed, model units per second
    meshes: tuple[np.ndarray, ...]  # per foot: [sample, vertex, xyz]
    parts: tuple[tuple[str, ...], ...]  # per foot: Sole.parts
    origins: tuple[np.ndarray, ...] = ()  # per foot: the bone's origin, [sample, xyz]


def anchored(sole: Sole, origin: np.ndarray, step_ms: int = STEP_MS) -> Sole:
    """The sole with the bone's origin at each landing (Sole.anchors)."""
    anchors = tuple((float(origin[ms // step_ms][0]), float(origin[ms // step_ms][1])) for ms in sole.lands)
    return replaced(sole, anchors=anchors)


def feet_of(path: Path, clip: str, feet: Sequence[str], anims: Path | None = None) -> Feet:
    """Every foot bone's skin, posed through `clip`. `anims`: the file that
    holds the clips when the model has none (a RequiredAnims .m3a, Brakk);
    its tracks key on the model's bone animation ids."""
    model = m3.loadModel(str(path))
    moves = model if anims is None else m3.loadModel(str(anims))
    keyed = m3_footfalls.tracks(moves, clip)
    start, end = m3_footfalls.clip_span(moves, clip)
    poses = [world(model, keyed, t) for t in range(start, end, STEP_MS)]
    owned_by = skin(model)
    names = [str(b.name) for b in model.bones]
    meshes = []
    parts = []
    origins = []
    for foot in feet:
        index = names.index(foot)
        origins.append(np.array([pose[index][:3, 3] for pose in poses]))
        owners = {i: owned_by[i] for i in sorted(under(model, index)) if i in owned_by}
        if owners:
            points = {i: np.array([(*p, 1.0) for p in found]) for i, found in owners.items()}
            inverse = {i: rest_inverse(model, i) for i in owners}
            parts.append(tuple(f"{names[i]}:{len(found)}" for i, found in owners.items()))
        else:
            # No skin of its own (the Swarm Host's Bone009(mirrored), whose
            # origin is at the ground): the bone's origin is the sole.
            points = {index: np.array([(0.0, 0.0, 0.0, 1.0)])}
            inverse = {index: np.eye(4)}
            parts.append((f"{foot}:origin",))
        meshes.append(posed(poses, inverse, points))
    pace = clip_pace(moves, clip) or float(np.median([own_pace(mesh) for mesh in meshes]))
    return Feet(pace=pace, meshes=tuple(meshes), parts=tuple(parts), origins=tuple(origins))


def soles(path: Path, clip: str, feet: Sequence[str], anims: Path | None = None) -> list[Sole]:
    """Every foot bone's sole through `clip` (of `anims` when given, feet_of)."""
    found = feet_of(path, clip, feet, anims)
    measured = [measure(foot, mesh, found.pace) for foot, mesh in zip(feet, found.meshes, strict=True)]
    parted = [replaced(sole, parts=part) for sole, part in zip(measured, found.parts, strict=True)]
    return [anchored(sole, origin) for sole, origin in zip(parted, found.origins, strict=True)]


def sole_trace(path: Path, clip: str, feet: Sequence[str]) -> list[str]:
    """Per foot and sample: the sole's height and its lowest vertex's speed, units per second."""
    found = feet_of(path, clip, feet)
    out = [f"pace {found.pace:+.3f}/s"]
    for foot, mesh in zip(feet, found.meshes, strict=True):
        spots, speed = sole_speed(mesh)
        out.append(f"{foot}:")
        for k, (spot, v) in enumerate(zip(spots, speed * 1000.0 / STEP_MS, strict=True)):
            out.append(f"  {k * STEP_MS:5}ms z={spot[2]:+.3f} speed across={v[0]:+.2f} back={v[1]:+.2f} up={v[2]:+.2f}")
    return out


def sole_line(s: Sole) -> str:
    steps = " ".join(
        f"{land}..{lift}ms h={height:.0%} at({x:+.2f},{y:+.2f})"
        for land, lift, height, (x, y) in zip(s.lands, s.lifts, s.heights, s.places, strict=True)
    )
    place = f"n={s.vertices:<4} low={s.low:+.3f} swing={s.swing:.3f} stance={s.stance:+.2f}/s"
    return f"  {s.bone:<28} {place}  {steps or '-'}  skin: {' '.join(s.parts)}"
