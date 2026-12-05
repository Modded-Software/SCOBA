"""Hero model lights the bake switches off (operator 2026-12-05).

The stock Tosh model carries an always-on warm point light on the bone
`Star2Omni01` (intensity 2, about 1.1 far, no clip keys it): the hero glow.
The bake sets its intensity to 0. A light a clip keys (the muzzle flash on
`Star2Omni05`, keyed by Attack and Stand Work End) is not touched: the
bake refuses to darken one. `check_dark` proves it on the built model.
"""

from __future__ import annotations

from character_anim_m3 import Fail
from vendor.m3addon import m3


class LightMissing(ValueError):
    def __init__(self, bone: str) -> None:
        super().__init__(f"no light on bone {bone}")


class LightKeyed(ValueError):
    def __init__(self, bone: str, clips: list[str]) -> None:
        super().__init__(f"the light on {bone} is keyed by {clips}: not an always-on glow")


def _light(model: m3.MODL, bone: str) -> m3.LITE | None:
    for light in model.lights:
        index = int(light.boneIndex)
        if 0 <= index < len(model.bones) and model.bones[index].name == bone:
            return light
    return None


def _keyed_by(model: m3.MODL, light: m3.LITE) -> list[str]:
    anim_id = light.lightIntensity.header.animId
    return [str(stc.name) for stc in model.sequenceTransformationCollections if anim_id in list(stc.animIds)]


def darken(model: m3.MODL, bones: tuple[str, ...]) -> str:
    """Intensity 0 for the always-on light on each of `bones`."""
    for bone in bones:
        light = _light(model, bone)
        if light is None:
            raise LightMissing(bone)
        keyed = _keyed_by(model, light)
        if keyed:
            raise LightKeyed(bone, keyed)
        light.lightIntensity.initValue = 0.0
        light.lightIntensity.nullValue = 0.0
    return f"lights off: {list(bones) or 'none'}"


def check_dark(model: m3.MODL, label: str, bones: tuple[str, ...], fail: Fail) -> str:
    """Each light on `bones` is there, keyed by no clip, and at intensity 0."""
    for bone in bones:
        light = _light(model, bone)
        if light is None:
            fail(f"{label}: no light on {bone}")
            continue
        if _keyed_by(model, light):
            fail(f"{label}: the light on {bone} is keyed by a clip")
        if float(light.lightIntensity.initValue) != 0.0:
            fail(f"{label}: the light on {bone} is on ({float(light.lightIntensity.initValue):.2f})")
    return f"{label} lights off: {list(bones) or 'none'}"
