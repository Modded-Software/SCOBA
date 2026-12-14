"""The aim pose: one frame of the rig's aim source clip, upper body only, one
clip per pitch step, still or breathing (heroanim.assets, REQ-TPS R-TPS-19).

Separate from heroanim.pitch because it draws on heroanim.breath, which itself
imports heroanim.pitch; folding it into pitch would close that import cycle.
"""

from __future__ import annotations

from character_anim_m3 import Groups, PitchSteps, clone_stc
from heroanim.bones import BoneIds
from heroanim.breath import BreathSpec, make_breath_pitch_group
from heroanim.pitch import PITCH_SAMPLES, PitchSpec, make_pitch_group
from heroanim.rig import HeroRig, shared_pitch_axis
from vendor.m3addon import m3

AIM_PITCH_GROUP = "Ready Alternate"
AIM_PITCH_SOURCE_MS = 350
AIM_PITCH_MIN_DEG = -95.0
AIM_PITCH_MAX_DEG = 50.0
AIM_PITCH_FRAME_MS = 100
AIM_PITCH_STEPS = 99


def aim_pitch_source(model: m3.MODL, groups: Groups, rig: HeroRig, ids: BoneIds) -> m3.STC_:
    """The aim pose source: the rig's aim source clip, upper body only."""
    attack_source = model.sequenceTransformationCollections[groups[rig.aim_source].stcIndices[0]]
    pitch_source = clone_stc(attack_source)
    pitch_pairs = [
        (anim_id, anim_ref)
        for anim_id, anim_ref in zip(attack_source.animIds, attack_source.animRefs, strict=True)
        if anim_id in ids.upper
    ]
    pitch_source.animIds = [pair[0] for pair in pitch_pairs]
    pitch_source.animRefs = [pair[1] for pair in pitch_pairs]
    return pitch_source


def make_aim_pitch_groups(model: m3.MODL, groups: Groups, rig: HeroRig, ids: BoneIds) -> PitchSteps:
    """The aim pose: one frame of the rig's aim source clip, upper body
    only, one clip per pitch step; still or breathing. Returns the steps."""
    pitch_source = aim_pitch_source(model, groups, rig, ids)
    # The torso nods about its own left-right axis, read from the rest pose.
    nod_axis, nod_sign = shared_pitch_axis(model, rig.pitch_bones)
    breath_log = "breath: none"
    steps = PitchSteps(
        axis=nod_axis,
        sign=nod_sign,
        angles=tuple(
            AIM_PITCH_MIN_DEG + (AIM_PITCH_MAX_DEG - AIM_PITCH_MIN_DEG) * step / (AIM_PITCH_STEPS - 1)
            for step in range(AIM_PITCH_STEPS)
        ),
        frame_ms=AIM_PITCH_FRAME_MS,
    )
    for step, angle in enumerate(steps.angles):
        name = f"{AIM_PITCH_GROUP} {step + 1:02d}"
        if rig.breath_frames > 0:
            breath = BreathSpec(
                name=name,
                upper_name=rig.aim_pose_clip,
                center_ms=AIM_PITCH_SOURCE_MS,
                bones=rig.pitch_bones,
                weights=rig.pitch_weights,
                axis=nod_axis,
                sign=nod_sign,
                degrees=angle,
                frames=rig.breath_frames,
                period_ms=rig.breath_ms,
            )
            moving = make_breath_pitch_group(model, groups, pitch_source, breath)
            breath_log = f"breath: +-{rig.breath_frames} frames, {rig.breath_ms} ms, {moving} tracks move"
        else:
            spec = PitchSpec(
                name=name,
                upper_name=rig.aim_pose_clip,
                source_ms=AIM_PITCH_SOURCE_MS,
                bones=rig.pitch_bones,
                weights=rig.pitch_weights,
                axis=nod_axis,
                sign=nod_sign,
                min_degrees=angle,
                max_degrees=angle,
                duration_ms=AIM_PITCH_FRAME_MS,
                samples=PITCH_SAMPLES,
            )
            make_pitch_group(model, groups, pitch_source, spec)
    print(
        f"torso {rig.pitch_bones}: pitch {nod_axis} {nod_sign:+.0f}, legs turn {rig.turn_bone} + {rig.leg_roots}, "
        f"aim pose {rig.aim_source} at {AIM_PITCH_SOURCE_MS} ms, {breath_log}"
    )
    return steps
