"""The animation ids of a hero's bone sets (heroanim.assets).

Classifies a model's bones into the upper, lower, attack and aim-pitch sets the
split-body bake keys, from the rig's roots. The reload, aim and throw bakes and
the build checks all read these ids.
"""

from __future__ import annotations

from heroanim.rig import HeroRig
from jumpanim.kin import L, R, RigBone
from vendor.m3addon import m3


def bone_anim_ids(bone: RigBone[L, R]) -> list[int]:
    return [
        bone.location.header.animId,
        bone.rotation.header.animId,
        bone.scale.header.animId,
    ]


def classify_bones(
    model: m3.MODL, upper_roots: tuple[str, ...], lower_roots: tuple[str, ...]
) -> tuple[set[int], set[int]]:
    names = [bone.name for bone in model.bones]
    upper_names = set(upper_roots)
    lower_names = set(lower_roots)
    groups: dict[int, str] = {}
    for index, name in enumerate(names):
        if name in upper_names:
            groups[index] = "upper"
        elif name in lower_names:
            groups[index] = "lower"
    for index in range(len(names)):
        if index in groups:
            continue
        parent = model.bones[index].parent
        seen: set[int] = set()
        while parent >= 0 and parent not in seen:
            seen.add(parent)
            if parent in groups:
                groups[index] = groups[parent]
                break
            parent = model.bones[parent].parent
        if index not in groups:
            groups[index] = "lower"
    upper_ids: set[int] = set()
    lower_ids: set[int] = set()
    for index, bone in enumerate(model.bones):
        target = upper_ids if groups.get(index) == "upper" else lower_ids
        target.update(bone_anim_ids(bone))
    return upper_ids, lower_ids


class BoneIds:
    """The animation ids of a hero's bone sets."""

    def __init__(self, model: m3.MODL, rig: HeroRig) -> None:
        self.upper, self.lower = classify_bones(model, rig.upper_roots, rig.lower_roots)
        self.attack, _ = classify_bones(model, rig.attack_roots, rig.lower_roots)
        pitch: set[int] = set()
        for bone in model.bones:
            if bone.name in rig.pitch_bones:
                pitch.update(bone_anim_ids(bone))
        # The aim attack keys the arms; the aim pose keys the torso pitch.
        self.aim_attack = self.attack - pitch
