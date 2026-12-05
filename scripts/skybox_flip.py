#!/usr/bin/env python3
"""Generate sky models turned 180 degrees about the model y axis.

Operator 2026-11-16: the sky is flipped so south becomes north.
GameSetBackground takes no rotation and the skybox CModel has none, so the
map ships a turned copy of the stock model. Every root bone (no parent) is
turned about AXIS through the model origin: its rotation is premultiplied
by the half turn and its position is turned with it (about y: x and z
negated), in the base values and in every keyframe.
Child bones, meshes, and bind poses stay as they are and follow the root.
"""

from __future__ import annotations

import argparse
import shutil
import tempfile
from pathlib import Path

import workpaths
from character_anim_assets import extract_model
from vendor.m3addon import m3

MARKER = ".skybox_flip"
MARKER_VERSION = "4\n"  # 4: sky grown x8; 2: y axis (1 was z)


def extract_root() -> Path:  # operator: extract into ws-fast (SPEC-PATHS)
    return workpaths.path("SC2_TMP")


# (CASC entry, target in the map). The CModel ids live in src ModelData.xml.
FLIPS = (
    (
        r"mods\liberty.sc2mod\base.sc2assets\assets\skyboxes\aiurskybox\aiurskybox.m3",
        Path("Assets") / "Skyboxes" / "AiurSkyboxFlipped" / "AiurSkyboxFlipped.m3",
    ),
)

SD3V_KIND = 2  # vec3 keys (BLOCK_KINDS order in slow_death_assets)
SD4Q_KIND = 3  # quaternion keys


# Operator 2026-11-16: a turn about z flipped the wrong way; the turn is about y.
AXIS = (0.0, 1.0, 0.0)


def half_turn_quat(
    x: float, y: float, z: float, w: float, axis: tuple[float, float, float] = AXIS
) -> tuple[float, float, float, float]:
    """(axis, 0) * q: q followed by a 180 degree turn about the unit axis."""
    ax, ay, az = axis
    cx = ay * z - az * y
    cy = az * x - ax * z
    cz = ax * y - ay * x
    return (w * ax + cx, w * ay + cy, w * az + cz, -(ax * x + ay * y + az * z))


def half_turn_vec(x: float, y: float, z: float, axis: tuple[float, float, float] = AXIS) -> tuple[float, float, float]:
    """v turned 180 degrees about the unit axis: 2 (a.v) a - v."""
    ax, ay, az = axis
    d = 2.0 * (ax * x + ay * y + az * z)
    return (d * ax - x, d * ay - y, d * az - z)


class WrongBlockKind(ValueError):
    def __init__(self, anim_id: int, found: int, kind: int) -> None:
        super().__init__(f"track {anim_id:#x} has block kind {found}, not {kind}")


class NoRootBone(ValueError):
    def __init__(self) -> None:
        super().__init__("model has no root bone")


def turn_quat(value: m3.QUAT) -> None:
    value.x, value.y, value.z, value.w = half_turn_quat(float(value.x), float(value.y), float(value.z), float(value.w))


def turn_vec(value: m3.VEC3) -> None:
    value.x, value.y, value.z = half_turn_vec(float(value.x), float(value.y), float(value.z))


def keyed_refs(model: m3.MODL, anim_id: int, kind: int) -> list[tuple[m3.STC_, int]]:
    """(collection, block index) of every block that keys track anim_id; the blocks must be of kind."""
    refs = []
    for stc in model.sequenceTransformationCollections:
        for target_id, anim_ref in zip(stc.animIds, stc.animRefs, strict=True):
            if target_id != anim_id:
                continue
            found = (anim_ref >> 16) & 0xFFFF
            if found != kind:
                raise WrongBlockKind(anim_id, found, kind)
            refs.append((stc, anim_ref & 0xFFFF))
    return refs


def flip_model(model: m3.MODL) -> dict[str, int]:
    counts = {"roots": 0, "rotation_keys": 0, "location_keys": 0}
    for bone in model.bones:
        if bone.parent != -1:
            continue
        counts["roots"] += 1
        turn_quat(bone.rotation.initValue)
        turn_quat(bone.rotation.nullValue)
        turn_vec(bone.location.initValue)
        turn_vec(bone.location.nullValue)
        for stc, index in keyed_refs(model, bone.rotation.header.animId, SD4Q_KIND):
            for quat in stc.sd4q[index].keys:
                turn_quat(quat)
                counts["rotation_keys"] += 1
        for stc, index in keyed_refs(model, bone.location.header.animId, SD3V_KIND):
            for vec in stc.sd3v[index].keys:
                turn_vec(vec)
                counts["location_keys"] += 1
    if counts["roots"] == 0:
        raise NoRootBone
    return counts


SKY_SCALE = 8.0  # operator test 2026-11-16: sky sphere radius x8


def grow_sky(model: m3.MODL, factor: float = SKY_SCALE) -> int:
    """The sky mesh has a finite radius and is depth tested: the far
    battlecruiser (height 120, scale 16) sat beyond it, so the blended sky
    layers drew over it. CModel scale is ignored for skyboxes, so the root
    bone scale (rest value and its null value) is multiplied here."""
    roots = 0
    for bone in model.bones:
        if bone.parent == -1:
            for value in (bone.scale.initValue, bone.scale.nullValue):
                value.x *= factor
                value.y *= factor
                value.z *= factor
            loc = bone.location.initValue
            loc.x, loc.y, loc.z = loc.x * factor, loc.y * factor, loc.z * factor
            roots += 1
    return roots


def generate_model(source: Path, target: Path) -> None:
    model = m3.loadModel(str(source))
    counts = flip_model(model)
    counts["grown_roots"] = grow_sky(model)
    print(f"{target.name}: flipped {counts}")
    target.parent.mkdir(parents=True, exist_ok=True)
    m3.saveAndInvalidateModel(model, str(target))


def generate(root: Path, force: bool) -> None:
    marker = root / MARKER
    if marker.exists() and not force and marker.read_text() == MARKER_VERSION:
        return
    extract_root().mkdir(parents=True, exist_ok=True)
    temp_root = Path(tempfile.mkdtemp(prefix="skyflip-", dir=extract_root()))
    try:
        for entry, target in FLIPS:
            source = extract_model(entry, temp_root)
            generate_model(source, root / target)
        marker.write_text(MARKER_VERSION)
    finally:
        shutil.rmtree(temp_root)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--map", type=Path, required=True)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    generate(args.map.resolve(), args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
