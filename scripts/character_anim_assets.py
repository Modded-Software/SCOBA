#!/usr/bin/env python3
"""Generate split-body hero model assets."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from animation_tokens import validate_animation_name
from character_anim_m3 import (
    Bake,
    ClipJob,
    Direction,
    Groups,
    PitchSteps,
    WalkTurns,
    add_kickback,
    clone_group,
    clone_sequence,
    clone_stc,
    clone_sts,
    make_lower_group,
    sequences_by_name,
)
from heroanim.breath import BreathSpec, make_breath_pitch_group
from heroanim.head import bone_chain, make_head_groups
from heroanim.lights import darken
from heroanim.pitch import PITCH_SAMPLES, PitchSpec, make_pitch_group
from heroanim.rig import HEROES, HeroRig, shared_pitch_axis
from heroanim.throw import make_throw_groups
from jumpanim.bake import JUMP_HEROES, make_jump_groups
from jumpanim.donor import DONOR_HEROES, DonorJump, make_donor_groups
from jumpanim.fling import make_fling_groups
from jumpanim.kin import L, R, RigBone
from project_root import project_root
from vendor.m3addon import m3
from walkanim.slow import LEG as SLOW_LEG
from walkanim.slow import SLOW_HEROES, make_slow_arms, make_slow_groups
from walkanim.slow import SOURCE as SLOW_SOURCE
from walkanim.strafe import leg_turner

ROOT = project_root()

MARKER = ".character_anim_assets"
# Bumped on every change to the generated models: 56: Tosh glow light off
# (heroanim.lights); 55: dash legs trail and hold;
# 54: Tosh dash leg clips, a pendulum at the hips (jumpanim.fling);
# 53: Tosh grenade pose and throw clips from Spell A (heroanim.throw);
# 52: her End eases out in 125 ms; 51: Kerrigan jump legs from Burrow 01
# (jumpanim.donor); 50: the swing clip moves her back talons; 49: Kerrigan
# talons swing clip from Attack 01; 48: rigs in heroanim.rig, torso pitch axis
# from the rest pose, feet turn with the pelvis, aim pose breathing; 47: head
# pitch about the head's own left-right axis; 46: head pitch +-30 (R-TPS-16);
# 45: slow walk arm clips (R-SLOW-19); 44: slow walk leg clips from Walk Slow
# (R-SLOW-10, 11); 43: stand jump legs together at the apogee, walk plays on
# slowly in the air; 42: jump knee and ankle angles from motion capture; 41:
# jump poses from the hero's own stand and walk, two strides (R-JUMP-16, 18).
MARKER_VERSION = "56\n"
MODEL_DATA = Path("Base.SC2Data") / "GameData" / "ModelData.xml"
CLIP_JOBS: tuple[tuple[str, ClipJob], ...] = (
    ("Attack", ClipJob(name="Attack Arm Alternate", bone_group="upper")),
    ("Spell", ClipJob(name="Spell Arm Alternate", bone_group="upper")),
    ("Stand", ClipJob(name="Stand Leg", bone_group="lower")),
    ("Walk", ClipJob(name="Walk Leg", bone_group="lower")),
    ("Stand Left", ClipJob(name="Stand Left Leg", bone_group="lower")),
    ("Stand Right", ClipJob(name="Stand Right Leg", bone_group="lower")),
)
UPPER_PRIORITY = 10  # the upper-body clips, above the legs
AIM_PRIORITY = 12  # the aim attack clips, above the aim pose (11)
LOWER_PRIORITY = 0
KICK_START_MS = 350  # the aim attack's recoil
KICK_MS = 500

# The melee swing (rig.melee_source): spine up, legs left to the leg clips.
MELEE_CLIP = "Attack Arm Alternate Close"

AIM_ATTACK_JOBS = (
    ("Attack", "Attack Arm Alternate 01"),
    ("Spell", "Spell Arm Alternate 01"),
)

AIM_PITCH_GROUP = "Ready Alternate"
AIM_PITCH_SOURCE_MS = 350
AIM_PITCH_MIN_DEG = -95.0
AIM_PITCH_MAX_DEG = 50.0
AIM_PITCH_FRAME_MS = 100
AIM_PITCH_STEPS = 99

AIM_DIRECTIONS: tuple[Direction, ...] = (
    ("Forward", 0.0, False),
    ("Forward Left", 45.0, False),
    ("Left", 65.0, False),
    ("Back Left", -45.0, True),
    ("Back", 0.0, True),
    ("Back Right", 45.0, True),
    ("Right", -65.0, False),
    ("Forward Right", -45.0, False),
)
ATTACK_STANDS = (
    ("Attack Stand", "Stand Leg"),
    ("Attack Stand Left", "Stand Left Leg"),
    ("Attack Stand Right", "Stand Right Leg"),
)
ATTACK_WALK = "Attack Walk "
WALK_LEG = "Walk Leg"


class HeroExtras(BaseModel):
    """The optional clip sets of a hero: jump legs baked from its own poses
    (jumpanim.bake) or from a donor clip (jumpanim.donor), and slow walk."""

    model_config = ConfigDict(frozen=True)

    jump: bool = False
    slow: bool = False
    donor: DonorJump | None = None


class NoClipIds(ValueError):
    def __init__(self, source: str | None, name: str) -> None:
        super().__init__(f"clip {source} has no ids for {name}")


class WalkLengthDiffers(ValueError):
    def __init__(self, direction: str) -> None:
        super().__init__(f"Attack Walk {direction} length differs from Walk")


class ExtractMissing(FileNotFoundError):
    def __init__(self, entry: str) -> None:
        super().__init__(entry)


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


def clip_priority(job: ClipJob) -> int:
    if job.bone_group == "upper_aim":
        return AIM_PRIORITY
    return UPPER_PRIORITY if job.bone_group == "upper" else LOWER_PRIORITY


def copy_sequence(model: m3.MODL, source: m3.STC_, name: str) -> None:
    """The new clip's sequence plays as the source clip's does."""
    sequences = sequences_by_name(model)
    source_sequence = sequences.get((source.name or "").replace("_full", ""))
    target_sequence = sequences.get(name)
    if target_sequence is None and source_sequence is not None:
        target_sequence = clone_sequence(source_sequence)
        target_sequence.name = name
        model.sequences.append(target_sequence)
    if source_sequence is not None and target_sequence is not None:
        target_sequence.animStartInMS = source_sequence.animStartInMS
        target_sequence.animEndInMS = source_sequence.animEndInMS
        target_sequence.movementSpeed = source_sequence.movementSpeed
        target_sequence.frequency = source_sequence.frequency
        target_sequence.flags = source_sequence.flags


def make_clip(model: m3.MODL, group: m3.STG_, source_index: int, group_ids: set[int], job: ClipJob) -> int:
    validate_animation_name(job.name)
    source = model.sequenceTransformationCollections[source_index]
    copy_sequence(model, source, job.name)
    stc = clone_stc(source)
    debug_filter = os.environ.get("SCOBA_ANIM_UNFILTERED", "")
    pairs = [
        (anim_id, anim_ref)
        for anim_id, anim_ref in zip(source.animIds, source.animRefs, strict=True)
        if debug_filter in {"all", job.bone_group} or anim_id in group_ids
    ]
    if not pairs:
        raise NoClipIds(source.name, job.name)
    anim_ids = [pair[0] for pair in pairs]
    anim_refs = [pair[1] for pair in pairs]
    sts = clone_sts(model.sts[source.stsIndex])
    sts.animIds = list(anim_ids)
    model.sts.append(sts)
    sts_index = len(model.sts) - 1
    stc.name = job.name
    stc.animIds = anim_ids
    stc.animRefs = anim_refs
    stc.stsIndex = sts_index
    stc.stsIndexCopy = sts_index
    stc.priority = clip_priority(job)
    stc.runsConcurrent = 1
    model.sequenceTransformationCollections.append(stc)
    stc_index = len(model.sequenceTransformationCollections) - 1
    group.stcIndices = [stc_index]
    return stc_index


def validate_model_names(model: m3.MODL) -> None:
    for group in model.sequenceTransformationGroups:
        validate_animation_name(group.name or "")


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


def make_split_clips(bake: Bake, rig: HeroRig, ids: BoneIds) -> None:
    """The upper and lower body clips (CLIP_JOBS) and the melee swing."""
    model, groups, clips = bake.model, bake.groups, bake.clips
    for source_name, job in CLIP_JOBS:
        group = groups.get(job.name)
        source_clip = clips.get(source_name)
        if group is None:
            source_group = groups.get(source_name)
            if source_group is None or source_clip is None:
                raise KeyError(job.name)
            group = clone_group(source_group)
            group.name = job.name
            model.sequenceTransformationGroups.append(group)
            groups[job.name] = group
        if source_clip is None:
            raise KeyError(job.name)
        group_ids = ids.attack if job.bone_group == "upper" else ids.lower
        make_clip(model, group, source_clip, group_ids, job)
    if rig.melee_source:
        if rig.melee_source not in groups or rig.melee_source not in clips:
            raise KeyError(rig.melee_source)
        melee_lower = tuple(root for root in rig.lower_roots if root not in rig.melee_roots)
        melee_ids, _ = classify_bones(model, rig.upper_roots + rig.melee_roots, melee_lower)
        bake.split(rig.melee_source, melee_ids, ClipJob(name=MELEE_CLIP, bone_group="upper"))


def make_aim_attack_clips(bake: Bake, rig: HeroRig, ids: BoneIds) -> None:
    """The aim attack clips: the arms without the torso, with the recoil."""
    for source_name, new_name in AIM_ATTACK_JOBS:
        if source_name not in bake.groups or source_name not in bake.clips:
            raise KeyError(new_name)
        stc_index = bake.split(source_name, ids.aim_attack, ClipJob(name=new_name, bone_group="upper_aim"))
        add_kickback(
            bake.model, bake.model.sequenceTransformationCollections[stc_index], rig.kick(KICK_START_MS, KICK_MS)
        )


def make_walk_clips(model: m3.MODL, groups: Groups, rig: HeroRig) -> WalkTurns:
    """The aim stand and walk direction leg clips. Returns how they turn."""
    turn_anim_id = next(bone.rotation.header.animId for bone in model.bones if bone.name == rig.turn_bone)
    # Feet keyed outside the pelvis turn with it (walkanim.strafe).
    walk = WalkTurns(AIM_DIRECTIONS, turn_anim_id, leg_turner(model, rig.turn_bone, rig.leg_roots))
    for name, source in ATTACK_STANDS:
        make_lower_group(model, groups, walk.clip(name, source, (name, 0.0, False)))
    for direction in AIM_DIRECTIONS:
        make_lower_group(model, groups, walk.clip(ATTACK_WALK + direction[0], WALK_LEG, direction), walk.leg_turn)
    # A walk clip shorter than the stock walk cuts the stride and hitches on every loop.
    lengths = {sequence.name: sequence.animEndInMS - sequence.animStartInMS for sequence in model.sequences}
    for direction_name, _, _ in AIM_DIRECTIONS:
        if lengths[ATTACK_WALK + direction_name] != lengths["Walk"]:
            raise WalkLengthDiffers(direction_name)
    return walk


def make_slow_clips(bake: Bake, walk: WalkTurns, ids: BoneIds) -> str:
    """The slow walk legs and arms (walkanim.slow)."""
    bake.split(SLOW_SOURCE, ids.lower, ClipJob(name=SLOW_LEG, bone_group="lower"))
    slow_log = make_slow_groups(bake.model, bake.groups, walk)
    return slow_log + ", " + make_slow_arms(bake, ids.upper)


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


def make_jump_clips(bake: Bake, extras: HeroExtras, ids: BoneIds, walk: WalkTurns) -> str:
    if extras.jump:
        # The dash legs swing from the stand jump's Air pose (jumpanim.fling).
        return f"{make_jump_groups(bake.model, bake.groups)} {make_fling_groups(bake.model, bake.groups)}"
    if extras.donor is not None:
        return make_donor_groups(bake.model, bake.groups, extras.donor, ids.lower, walk)
    return "jump: none"


def generate_model(source: Path, target: Path, rig: HeroRig, extras: HeroExtras) -> None:
    """extras.jump: add the jump leg clips (jumpanim.bake); extras.donor: add
    them from a source clip instead (jumpanim.donor); extras.slow: the slow
    walk legs (walkanim.slow)."""
    model = m3.loadModel(str(source))
    ids = BoneIds(model, rig)
    groups: Groups = {str(group.name): group for group in model.sequenceTransformationGroups}
    validate_model_names(model)
    clips = {
        (stc.name or "").replace("_full", ""): index
        for index, stc in enumerate(model.sequenceTransformationCollections)
    }
    bake = Bake(model, groups, clips, make_clip)
    make_split_clips(bake, rig, ids)
    make_aim_attack_clips(bake, rig, ids)
    walk = make_walk_clips(model, groups, rig)
    slow_log = make_slow_clips(bake, walk, ids) if extras.slow else "slow: none"
    steps = make_aim_pitch_groups(model, groups, rig, ids)
    # The grenade pose and throw, with the pitch steps of the aim pose.
    throw_log = make_throw_groups(bake, rig, ids.upper, ids.aim_attack, steps)
    head = make_head_groups(model, groups, rig.head_bone)
    jump_log = make_jump_clips(bake, extras, ids, walk)
    print(
        f"{target.name}: upper={len(ids.upper)} lower={len(ids.lower)} head={bone_chain(model, head)} "
        f"{jump_log} {slow_log} {throw_log} {darken(model, rig.dark_lights)}"
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    m3.saveAndInvalidateModel(model, str(target))


def extract_model(entry: str, temp_root: Path) -> Path:
    command = [
        sys.executable,
        str(ROOT / "scripts" / "sc2res.py"),
        "extract",
        entry,
        "--out",
        str(temp_root / "extract"),
        "--exact",
    ]
    subprocess.run(command, check=True, cwd=ROOT)
    expected = temp_root / "extract" / Path(entry.replace("\\", "/"))
    if expected.is_file():
        return expected
    matches = list((temp_root / "extract").rglob(Path(entry.replace("\\", "/")).name))
    if len(matches) != 1:
        raise ExtractMissing(entry)
    return matches[0]


def model_data_text(root: Path, entries: list[tuple[str, str]]) -> str:
    path = root / MODEL_DATA
    text = path.read_text()
    for model_id, value in entries:
        if f'<CModel id="{model_id}">' in text:
            continue
        block = f'    <CModel id="{model_id}">\n        <Model value="{value}"/>\n    </CModel>\n'
        text = text.replace("</Catalog>", block + "</Catalog>")
    return text


def revert(root: Path) -> None:
    for rig in HEROES.values():
        (root / rig.target).unlink(missing_ok=True)
    marker = root / MARKER
    marker.unlink(missing_ok=True)
    path = root / MODEL_DATA
    text = path.read_text()
    for model_id in (rig.model_id for rig in HEROES.values()):
        start = text.find(f'    <CModel id="{model_id}">')
        if start < 0:
            continue
        end = text.find("    </CModel>", start)
        if end < 0:
            continue
        end += len("    </CModel>\n")
        text = text[:start] + text[end:]
    path.write_text(text)


def generate(root: Path, force: bool) -> None:
    marker = root / MARKER
    if marker.exists() and not force and marker.read_text() == MARKER_VERSION:
        return
    temp_root = Path(tempfile.mkdtemp(prefix="sco anim ", dir=root.parent))
    try:
        entries: list[tuple[str, str]] = []
        for key, rig in HEROES.items():
            extras = HeroExtras(jump=key in JUMP_HEROES, slow=key in SLOW_HEROES, donor=DONOR_HEROES.get(key))
            generate_model(extract_model(rig.entry, temp_root), root / rig.target, rig, extras)
            entries.append((rig.model_id, rig.model_value))
        (root / MODEL_DATA).write_text(model_data_text(root, entries))
        marker.write_text(MARKER_VERSION)
    finally:
        if temp_root.exists():
            shutil.rmtree(temp_root)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--map", type=Path, required=True)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()
    root: Path = args.map.resolve()
    if args.revert:
        revert(root)
        return 0
    generate(root, args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
