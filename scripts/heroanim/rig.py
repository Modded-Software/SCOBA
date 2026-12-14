"""Hero rigs for the split-body bake (heroanim.assets).

One record per hero model names its bones and its options. Turn axes are not
configured: they are read from the model's rest pose, so a new hero needs no
axis tuning (operator 2026-11-21: a copied torso axis tilted a body sideways).
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict

from character_anim_m3 import AXES, Axis, KickSpec
from hitvolumes.shapes import Matrix4, axis, columns, inverse, norm

MODEL_SIDE = 0  # model X: left-right
MODEL_UP = 2  # model Z
FRAME_MS = 1000.0 / 30.0  # the stock clips are keyed at 30 frames per second
MIN_AXIS_LENGTH = 1e-9  # a rest axis shorter than this has no direction


class NamedBone(Protocol):
    @property
    def name(self) -> str | None: ...


class RestPosition(Protocol):
    """An m3 IREF: the inverse of a bone's rest transform, model space."""

    @property
    def matrix(self) -> Matrix4: ...


class RestModel(Protocol):
    """What the rest-pose axis reads of an m3 model."""

    @property
    def bones(self) -> Sequence[NamedBone]: ...
    @property
    def absoluteInverseBoneRestPositions(self) -> Sequence[RestPosition]: ...


class HeroRig(BaseModel):
    """What the bake needs to know about one hero model."""

    # A rig is a fixed record: no field changes after it is made, and no unknown field is taken.
    model_config = ConfigDict(frozen=True, extra="forbid")

    entry: str  # stock model in the game archives
    target: Path  # generated model in the map
    model_id: str
    model_value: str
    upper_roots: tuple[str, ...]
    attack_roots: tuple[str, ...]
    lower_roots: tuple[str, ...]
    turn_bone: str  # the pelvis: walk direction clips turn the legs about it
    pitch_bones: tuple[str, ...]  # the torso bones the aim pitch turns
    pitch_weights: tuple[float, ...]
    kick_bones: tuple[str, ...]
    kick_axis: Axis
    kick_sign: float
    kick_degrees: float
    head_bone: str
    # Bones outside the pelvis that belong to the legs (feet keyed on their
    # own bones). They turn with the pelvis in the walk direction clips.
    leg_roots: tuple[str, ...] = ()
    # The stock clip the aim pose is one frame of.
    aim_source: str = "Attack"
    # Aim pose breathing: the pose swings this many source frames to each
    # side of its frame, once per breath_ms. 0 frames: a still pose.
    breath_frames: int = 0
    breath_ms: int = 0
    # The stock clip of the melee swing (F); "" for none. Baked upper body
    # only, from the spine up, as MELEE_CLIP (heroanim.assets).
    melee_source: str = ""
    # Lower roots whose bones the swing moves too (her back talons).
    melee_roots: tuple[str, ...] = ()
    # The stock clip the grenade pose and throw are baked from; "" for none
    # (heroanim.throw, REQ-UPGRADES R-UPG-32).
    throw_source: str = ""
    # The stock clip the reload idle is baked from, upper body only; "" for
    # none (heroanim.assets make_reload_clip, REQ-WEAPONS R-WPN-10).
    reload_source: str = ""
    # The reload raises this shoulder and its arm and weapon to the aim pose;
    # every other bone keeps the reload source pose. "" keeps the whole stand.
    reload_arm_root: str = ""
    # The shoulder turn that raises the weapon: axis, sign and degrees.
    reload_arm_axis: Axis = "Z"
    reload_arm_sign: float = 1.0
    reload_arm_degrees: float = 0.0
    # The elbow contraction that points the weapon up: bone, axis, sign, degrees.
    reload_elbow_root: str = ""
    reload_elbow_axis: Axis = "X"
    reload_elbow_sign: float = 1.0
    reload_elbow_degrees: float = 0.0
    # The off hand stays on the weapon: the hand bone, the weapon bone it grips,
    # and the arm joints CCD IK turns (end to root) to keep it attached. The grip
    # point blends from the reference hand's grip (reload_grip_ref, blend 0) toward
    # the stand off-hand position (blend 1), so the off hand grips near the handle
    # rather than far along the barrel. The joints exclude the clavicle so the
    # shoulder joint, not the collar bone, drives the reach.
    reload_grip_hand: str = ""
    reload_weapon_bone: str = ""
    reload_grip_joints: tuple[str, ...] = ()
    reload_grip_ref: str = ""
    reload_grip_blend: float = 1.0
    # Bones of always-on model lights the bake switches off (heroanim.lights).
    dark_lights: tuple[str, ...] = ()

    @property
    def aim_pose_clip(self) -> str:
        """The upper-body copy of `aim_source` (heroanim.assets CLIP_JOBS)."""
        return self.aim_source + " Arm Alternate"

    def kick(self, start_ms: int, duration_ms: int) -> KickSpec:
        """The recoil of the aim attack clips, from start_ms for duration_ms."""
        return KickSpec(
            bones=self.kick_bones,
            axis=self.kick_axis,
            sign=self.kick_sign,
            degrees=self.kick_degrees,
            start_ms=start_ms,
            duration_ms=duration_ms,
        )


class NodAxesDiffer(ValueError):
    def __init__(self, bones: tuple[str, ...], found: set[tuple[Axis, float]]) -> None:
        super().__init__(f"pitch bones {bones} have different nod axes: {sorted(found)}")


HEROES: dict[str, HeroRig] = {
    "tosh": HeroRig(
        entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\terran\tosh\tosh.m3",
        target=Path("Assets") / "Units" / "Terran" / "Tosh" / "ToshSCOBA.m3",
        model_id="ToshSCOBA",
        model_value="Assets\\Units\\Terran\\Tosh\\ToshSCOBA.m3",
        upper_roots=("BoneSpine01",),
        attack_roots=("BoneShoulderL", "BoneShoulderR", "BoneHead"),
        lower_roots=("BoneWaist", "Root", "Main"),
        turn_bone="BoneWaist",
        pitch_bones=("BoneSpine01",),
        pitch_weights=(1.0,),
        kick_bones=("BoneShoulderR",),
        kick_axis="Y",
        kick_sign=-1.0,
        kick_degrees=12.0,
        # The parent of the Ref_Head attachment on this model.
        head_bone="BoneHead",
        # Operator 2026-12-02: the grenade aim pose comes from Spell A.
        throw_source="Spell A",
        # REQ-WEAPONS R-WPN-10: the reload holds the stand idle, upper body.
        reload_source="Stand",
        # Operator: the right arm and weapon rise while reloading, the rest of the
        # body keeps the stand idle. The shoulder joint is BoneArmR (BoneShoulderR
        # is the clavicle, off by one). Shoulder 20 deg about X plus a 60 deg elbow
        # contraction points the gun up (measured barrel Z 0.61, up-forward).
        reload_arm_root="BoneArmR",
        reload_arm_axis="X",
        reload_arm_sign=1.0,
        reload_arm_degrees=20.0,
        reload_elbow_root="BoneForeArmR",
        reload_elbow_axis="X",
        reload_elbow_sign=1.0,
        reload_elbow_degrees=60.0,
        # Operator: the left hand stays on the weapon, gripping near the right
        # hand's handle (blend 0.25 toward the stand off-hand point), not far along
        # the barrel. CCD IK turns the elbow and shoulder joint only; the clavicle
        # BoneShoulderL stays put so the collar does not shrug (operator 2026-12-12).
        reload_grip_hand="BoneHandL",
        reload_weapon_bone="Unit_Terran_Tosh_Gun",
        reload_grip_joints=("BoneForeArmL", "BoneArmL", "BoneShoulderL"),
        reload_grip_ref="BoneHandR",
        reload_grip_blend=0.3,
        # Operator 2026-12-05: no hero glow. Star2Omni05 (the muzzle flash) stays.
        dark_lights=("Star2Omni01",),
    ),
    "kerrigan": HeroRig(
        entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\zerg\kerrigan\kerrigan.m3",
        target=Path("Assets") / "Units" / "Zerg" / "Kerrigan" / "KerriganSCOBA.m3",
        model_id="KerriganSCOBA",
        model_value="Assets\\Units\\Zerg\\Kerrigan\\KerriganSCOBA.m3",
        upper_roots=("Bone07",),
        attack_roots=("Box04", "Box05", "Bone29"),
        lower_roots=("Box01", "Bone34", "Bone34(mirrored)", "Root", "Bone_Link_Object"),
        turn_bone="Box01",
        pitch_bones=("Bone07",),
        pitch_weights=(1.0,),
        kick_bones=("Box04",),
        kick_axis="Y",
        kick_sign=-1.0,
        kick_degrees=12.0,
        # This model has no Ref_Head attachment; Bone29 is taken from the
        # attack roots above. Unproven: operator check.
        head_bone="Bone29",
        # Her feet (Bone04, Bone05 and their mirrors) hang on these two bones
        # under the model root, not under the pelvis.
        leg_roots=("Dummy01", "Dummy02"),
        # Operator 2026-11-22: the aim pose breathes. Asked as +-8 frames; on
        # her Attack (talons) clip that moves a hand 78 % of her height, so
        # the operator chose the Psi Blast cast pose, +-4 frames, 4 s a breath
        # (hands 5 % of her height, chest 3 %).
        aim_source="Spell",
        breath_frames=4,
        breath_ms=4000,
        # Operator 2026-11-23: the talons swing is Attack 01, not Attack.
        melee_source="Attack 01",
        # Operator 2026-11-23: the back talons are upper body. Their chains
        # (Bone34 to Bone51, both sides) hang on Root, a lower root.
        melee_roots=("Bone34", "Bone34(mirrored)"),
    ),
}


def rest_axis(model: RestModel, bone: str, row: int) -> tuple[Axis, float]:
    """The bone's local axis closest to model axis `row`, and the sign of
    that alignment, in the rest pose."""
    index = next(i for i, item in enumerate(model.bones) if item.name == bone)
    rest = inverse(columns(model.absoluteInverseBoneRestPositions[index].matrix))
    dots = [rest[row][c] / max(MIN_AXIS_LENGTH, norm(axis(rest, c))) for c in range(3)]
    best = max(range(3), key=lambda c: abs(dots[c]))
    return AXES[best], (1.0 if dots[best] > 0.0 else -1.0)


def yaw_axis(model: RestModel, bone: str) -> tuple[Axis, float]:
    """Local axis and sign of a turn about model up: a positive angle turns
    counter-clockwise seen from above, as a rising camera yaw does."""
    return rest_axis(model, bone, MODEL_UP)


def pitch_axis(model: RestModel, bone: str) -> tuple[Axis, float]:
    """Local axis and sign of a nod: a positive angle turns the front up.
    The model faces -Y, so that is a turn about model -X."""
    name, side = rest_axis(model, bone, MODEL_SIDE)
    return name, -side


def shared_pitch_axis(model: RestModel, bones: tuple[str, ...]) -> tuple[Axis, float]:
    """The nod axis of a chain of bones that pitch together."""
    found = {pitch_axis(model, bone) for bone in bones}
    if len(found) != 1:
        raise NodAxesDiffer(bones, found)
    return found.pop()
