"""Hero rig checks for scripts/validate-map.py (R-TPS-18, 19; SPEC-TPS 5.2).

Run on the built hero models: the torso pitch nods (it does not roll), the
walk direction clips turn the legs as one body, and the aim pose breathes
where the rig says so, in step with the script's breath period.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import m3
from character_anim_assets import AIM_DIRECTIONS, AIM_PITCH_GROUP, AIM_PITCH_STEPS, MELEE_CLIP
from character_anim_assets import bone_anim_ids as bone_ids
from heroanim.rig import HEROES, HeroRig, pitch_axis, rest_axis
from heroanim.throw import AIM_LEGS, POSE_MS, POSE_PRIORITY, THROW_CLIP, THROW_PRIORITY, pose_clip
from jumpanim.kin import bone_world, clip_pose, group_clip, rotate
from walkanim.strafe import check as check_strafe

BREATH_CONST_RE = re.compile(r"const fixed c_ANIM_BREATH_(\w+) = ([0-9.]+);")
BREATH_CONFIG_RE = re.compile(r"gv_animBreathPeriod\[c_ANIM_HERO_(\w+)\] = c_ANIM_BREATH_(\w+);")
MELEE_LENGTH_RE = re.compile(r"const fixed c_ANIM_MELEE_CLIP_LENGTH = ([0-9.]+);")
MELEE_CONFIG = 'gf_AnimConfigUpper(lv_profile, c_ANIM_UPPER_ATTACK_MELEE, "Attack,Arm,Alternate,Close", 0.0);'
THROW_FROM_RE = re.compile(r"const fixed c_GRENADE_THROW_FROM = ([0-9.]+);")
# A nod moves the head up-down and front-back; a roll moves it sideways.
# The torso nods about its own left-right axis as the aim pose holds it,
# and the pose itself turns the torso (Tosh stands side-on: measured share
# 0.43; Kerrigan 0.08). A roll has a share near 1.
MAX_SIDE_SHARE = 0.5
MIN_NOD_TRAVEL = 0.05  # model units, lowest to highest pitch step
MODEL_FORWARD = 1  # model Y row; the model faces -Y
# Every this many steps the swing check reads the head (and the last step).
SWING_EVERY = 7
SAME = 1e-6


def pitch_clip(step: int) -> str:
    return f"{AIM_PITCH_GROUP} {step:02d}"


def check_nod(model, label: str, rig: HeroRig, fail, clip=pitch_clip, what: str = "aim pitch", max_side_share: float = MAX_SIDE_SHARE) -> str:
    """From the lowest to the highest pitch step of a set of pose clips
    (`clip(step)` names one) the head moves back and not sideways: the
    torso turns about the model's left-right axis."""
    low, high = (bone_world(model, game_pose(model, clip(step)), (rig.head_bone,))[rig.head_bone][0] for step in (1, AIM_PITCH_STEPS))
    side, back = high[0] - low[0], high[1] - low[1]
    travel = math.dist(low, high)
    if travel < MIN_NOD_TRAVEL:
        fail(f"{label}: the head moves {travel:.4f} between the lowest and highest {what} (want {MIN_NOD_TRAVEL}): the torso does not pitch")
    if abs(side) > max_side_share * travel:
        fail(f"{label}: the {what} moves the head {side:+.4f} sideways of {travel:.4f}: the torso rolls, it does not nod")
    # The model faces -Y: looking up carries the head back, to +Y.
    if back <= 0.0:
        fail(f"{label}: the highest {what} moves the head {back:+.4f} along the back axis: the pitch is upside down")
    side_x, forward_y, up_z = nod_axis_in_model(model, rig, clip)
    chest = facing_in_model(model, rig.pitch_bones[0], clip)
    face = facing_in_model(model, rig.head_bone, clip)
    lean_side, lean_front = torso_lean(model, rig, clip)
    swing = side_swing(model, rig, clip)
    if swing > max_side_share * travel:
        fail(f"{label}: over the {what} range the head swings {swing:.4f} to the side, of {travel:.4f}: the torso turns about a tilted axis, it does not nod")
    return (f"{label}: {what} moves the head {travel:.3f}, sideways {abs(side):.4f} (limit {max_side_share * travel:.4f}), back {back:+.3f}, "
            f"sideways swing over all steps {swing:.4f}, "
            f"the pitch bone's own axis in the model ({side_x:+.2f}, {forward_y:+.2f}, {up_z:+.2f}), chest faces {chest:+.0f}, head faces {face:+.0f} degrees from the unit's front, "
            f"level step leans {lean_side:+.0f} to the side, {lean_front:+.0f} to the front")


def side_swing(model, rig: HeroRig, clip) -> float:
    """How far the head swings to the side over the pitch range: the spread
    of its model X over the steps. The two end steps alone can hide it: a
    turn about a tilted axis swings out and back (operator 2026-12-02)."""
    steps = sorted(set(range(1, AIM_PITCH_STEPS + 1, SWING_EVERY)) | {AIM_PITCH_STEPS})
    xs = [bone_world(model, game_pose(model, clip(step)), (rig.head_bone,))[rig.head_bone][0][0] for step in steps]
    return max(xs) - min(xs)


def torso_lean(model, rig: HeroRig, clip) -> tuple[float, float]:
    """The lean of the torso in the level step (the step the pose holds in
    Point & Click): the line from the pitch bone to the head, in degrees off
    vertical, to the model's +X side and to its front (-Y)."""
    bone = rig.pitch_bones[0]
    world = bone_world(model, game_pose(model, clip((AIM_PITCH_STEPS + 1) // 2)), (bone, rig.head_bone))
    line = tuple(b - a for a, b in zip(world[bone][0], world[rig.head_bone][0]))
    return math.degrees(math.atan2(line[0], line[2])), math.degrees(math.atan2(-line[1], line[2]))


def facing_in_model(model, bone: str, clip) -> float:
    """Where a bone's front points in the middle step, seen from above: 0 is
    the unit's front (model -Y), + to the model's +X. The bone's front is
    its local axis closest to model -Y in the rest pose."""
    name, sign = rest_axis(model, bone, MODEL_FORWARD)
    local = tuple(-sign if name == letter else 0.0 for letter in "XYZ")
    _, rotation, _ = bone_world(model, game_pose(model, clip((AIM_PITCH_STEPS + 1) // 2)), (bone,))[bone]
    front = rotate(rotation, local)
    return math.degrees(math.atan2(front[0], -front[1]))


def nod_axis_in_model(model, rig: HeroRig, clip) -> tuple[float, float, float]:
    """The axis the pitch turns about, in model space, in the middle step:
    the pitch bone's local nod axis turned by the bone as the clip poses
    it. A nod is about model X (side); about Y (forward) it is a roll."""
    bone = rig.pitch_bones[0]
    name, _ = pitch_axis(model, bone)
    local = tuple(1.0 if name == letter else 0.0 for letter in "XYZ")
    _, rotation, _ = bone_world(model, game_pose(model, clip((AIM_PITCH_STEPS + 1) // 2)), (bone,))[bone]
    return rotate(rotation, local)


def game_pose(model, upper: str):
    """An upper-body clip over the legs the game plays under it while the
    hero aims standing (AIM_LEGS). The clip keys only the upper body; the
    waist and the legs come from the leg clip, as in the game."""
    pose = clip_pose(model, AIM_LEGS, 0)
    pose.update(clip_pose(model, upper, 0))
    return pose


def moving_tracks(stc, label: str, fail) -> int:
    """Tracks whose keys differ. Every track must end on its first key."""
    moving = 0
    for blocks, size in ((stc.sd3v, 3), (stc.sd4q, 4)):
        for block in blocks:
            keys = [(float(key.x), float(key.y), float(key.z)) + ((float(key.w),) if size == 4 else ()) for key in block.keys]
            if not keys:
                continue
            if max(abs(a - b) for a, b in zip(keys[0], keys[-1])) > SAME:
                fail(f"{label}: a track does not end on its first key: the loop would jump")
            moving += any(max(abs(a - b) for a, b in zip(key, keys[0])) > SAME for key in keys)
    return moving


def check_breath(model, label: str, rig: HeroRig, fail) -> str:
    """A breathing rig: every pitch step is one closed loop of one breath
    with moving tracks. A still rig: no pitch step moves."""
    least = None
    for step in range(1, AIM_PITCH_STEPS + 1):
        name = pitch_clip(step)
        stc, start, end, _ = group_clip(model, name)
        moving = moving_tracks(stc, f"{label} {name}", fail)
        if rig.breath_frames == 0:
            if moving:
                fail(f"{label} {name}: {moving} tracks move, but the rig has a still aim pose")
            continue
        if end - start != rig.breath_ms:
            fail(f"{label} {name}: {end - start} ms long, one breath is {rig.breath_ms} ms; the script could not keep the phase")
        if moving == 0:
            fail(f"{label} {name}: no track moves; the aim pose does not breathe")
        least = moving if least is None else min(least, moving)
    if rig.breath_frames == 0:
        return f"{label}: still aim pose, {AIM_PITCH_STEPS} pitch steps"
    return f"{label}: aim pose breathes, {AIM_PITCH_STEPS} pitch steps of {rig.breath_ms} ms, at least {least} tracks move"


def check_breath_script(galaxy: str, fail) -> str:
    """The script's breath periods are the rigs' (gf_AnimAimBreathSync)."""
    want = {key.upper(): rig.breath_ms / 1000.0 for key, rig in HEROES.items() if rig.breath_frames}
    found = {name: float(value) for name, value in BREATH_CONST_RE.findall(galaxy)}
    if found != want:
        fail(f"script breath periods {found} differ from the rigs' {want}")
    config = sorted(BREATH_CONFIG_RE.findall(galaxy))
    if config != sorted((name, name) for name in want):
        fail(f"gv_animBreathPeriod is set for {config}, the rigs breathe for {sorted(want)}")
    if "gf_AnimAimBreathSync(lp_player, lv_hero);" not in galaxy:
        fail("no pitch clip play calls gf_AnimAimBreathSync")
    return f"script breath periods match the rigs: {want}"


def bone_chain_names(model, name: str) -> list[str]:
    """The bone and its parents, by name."""
    index = next(i for i, bone in enumerate(model.bones) if bone.name == name)
    chain = []
    while index >= 0:
        chain.append(model.bones[index].name)
        index = model.bones[index].parent
    return chain


def check_melee(model, label: str, rig: HeroRig, galaxy: str, fail) -> str:
    """The talons swing clip (operator 2026-11-23): baked from the rig's
    melee source, as long as it, and the script plays it for that length."""
    lengths = {sequence.name: sequence.animEndInMS - sequence.animStartInMS for sequence in model.sequences}
    if not rig.melee_source:
        if MELEE_CLIP in lengths:
            fail(f"{label}: has {MELEE_CLIP}, but the rig has no melee swing")
        return f"{label}: no melee swing"
    if MELEE_CLIP not in lengths:
        fail(f"{label}: {MELEE_CLIP} missing; the swing would play the default clip")
    if lengths[MELEE_CLIP] != lengths[rig.melee_source]:
        fail(f"{label}: {MELEE_CLIP} is {lengths[MELEE_CLIP]} ms, {rig.melee_source} is {lengths[rig.melee_source]} ms")
    # Every talon bone the source moves moves in the swing (operator
    # 2026-11-23: the bake had left her back talons out).
    names = {bone.name: bone for bone in model.bones}
    collections = {stc.name.replace("_full", ""): stc for stc in model.sequenceTransformationCollections}
    source_ids = set(collections[rig.melee_source].animIds)
    clip_ids = set(collections[MELEE_CLIP].animIds)
    talons = [name for name in names if any(chain in bone_chain_names(model, name) for chain in rig.melee_roots)]
    missing = [name for name in talons if (set(bone_ids(names[name])) & source_ids) - clip_ids]
    if not talons or missing:
        fail(f"{label}: {MELEE_CLIP} leaves out talon bones {missing or rig.melee_roots}")
    found = MELEE_LENGTH_RE.findall(galaxy)
    if found != [f"{lengths[rig.melee_source] / 1000.0:.1f}"]:
        fail(f"c_ANIM_MELEE_CLIP_LENGTH {found} differs from {rig.melee_source} ({lengths[rig.melee_source]} ms)")
    if MELEE_CONFIG not in galaxy:
        fail(f"the script does not configure {MELEE_CLIP} for the swing")
    return f"{label}: talons swing {MELEE_CLIP} from {rig.melee_source}, {lengths[MELEE_CLIP]} ms, {len(talons)} talon bones"


def script_clip(name: str) -> str:
    """A clip name as the script asks for it: its words with commas."""
    return ",".join(name.split())


def check_throw_script(galaxy: str, fail) -> None:
    """The script asks for the baked names and starts the throw at the
    pose's frame (systems/upgrades/grenade)."""
    found = THROW_FROM_RE.findall(galaxy)
    if [float(value) for value in found] != [POSE_MS / 1000.0]:
        fail(f"c_GRENADE_THROW_FROM {found} differs from the baked pose frame ({POSE_MS} ms)")
    for const, value in (("c_GRENADE_POSE_CLIP", script_clip(pose_clip(1))[:-2]), ("c_GRENADE_THROW_CLIP", script_clip(THROW_CLIP))):
        if f'const string {const} = "{value}";' not in galaxy:
            fail(f'the script does not ask for the baked grenade clip: {const} is not "{value}"')


def check_throw(model, label: str, rig: HeroRig, fail) -> str:
    """The grenade clips (REQ-UPGRADES R-UPG-32): a rig with a throw source
    has the throw and one still pose per pitch step, above the weapon's
    clips. The throw leaves the torso to the pose. Another rig has none."""
    names = {group.name for group in model.sequenceTransformationGroups}
    if not rig.throw_source:
        if THROW_CLIP in names or pose_clip(1) in names:
            fail(f"{label}: has grenade clips, but the rig has no throw source")
        return f"{label}: no grenade throw"
    if THROW_CLIP not in names:
        fail(f"{label}: {THROW_CLIP} missing; the throw would play the default clip")
    throw, _, _, _ = group_clip(model, THROW_CLIP)
    if throw.priority != THROW_PRIORITY:
        fail(f"{label}: {THROW_CLIP} has priority {throw.priority}, want {THROW_PRIORITY}")
    pitch_ids = {anim_id for bone in model.bones if bone.name in rig.pitch_bones for anim_id in bone_ids(bone)}
    if pitch_ids & set(throw.animIds):
        fail(f"{label}: {THROW_CLIP} keys the pitch bones {rig.pitch_bones}; the pose's pitch would be lost in a throw")
    for step in range(1, AIM_PITCH_STEPS + 1):
        name = pose_clip(step)
        if name not in names:
            fail(f"{label}: {name} missing; the grenade pose has no clip for that pitch")
        stc, _, _, _ = group_clip(model, name)
        if stc.priority != POSE_PRIORITY:
            fail(f"{label}: {name} has priority {stc.priority}, want {POSE_PRIORITY}")
        if moving_tracks(stc, f"{label} {name}", fail):
            fail(f"{label}: {name} moves; the grenade pose is one held frame")
    if pose_clip(AIM_PITCH_STEPS + 1) in names:
        fail(f"{label}: more grenade pose clips than aim pitch steps")
    return f"{label}: grenade throw {THROW_CLIP} from {rig.throw_source}, {AIM_PITCH_STEPS} pose steps"


def check_heroes(map_dir: Path, galaxy: str, fail) -> None:
    check_throw_script(galaxy, fail)
    for key, rig in HEROES.items():
        model = m3.loadModel(str(map_dir / rig.target))
        print(f"hero: {check_throw(model, key, rig, fail)}")
        print(f"hero: {check_nod(model, key, rig, fail)}")
        if rig.throw_source:
            # Operator 2026-12-02: the grenade pose leaned left to right.
            print(f"hero: {check_nod(model, key, rig, fail, pose_clip, 'grenade pose pitch')}")
        clips = [("Attack Walk " + name, yaw, reverse) for name, yaw, reverse in AIM_DIRECTIONS]
        print(f"hero: {check_strafe(model, key, rig.turn_bone, rig.leg_roots, 'Walk Leg', clips, fail)}")
        print(f"hero: {check_breath(model, key, rig, fail)}")
        print(f"hero: {check_melee(model, key, rig, galaxy, fail)}")
    print(f"hero: {check_breath_script(galaxy, fail)}")
