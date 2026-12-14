"""Hero rig checks for scripts/mapbuild/validate.py (R-TPS-18, 19; SPEC-TPS 5.2).

Run on the built hero models: the torso pitch nods (it does not roll), the
walk direction clips turn the legs as one body, and the aim pose breathes
where the rig says so, in step with the script's breath period.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from pathlib import Path
from typing import cast

from pydantic import BaseModel, ConfigDict

from character_anim_m3 import (
    Fail,
    Vec3,
    axis_quaternion,
    axis_vector,
    quat_multiply,
    quat_of,
    rotation_track,
)
from heroanim.aim import AIM_PITCH_GROUP, AIM_PITCH_STEPS
from heroanim.assets import AIM_DIRECTIONS, MELEE_CLIP
from heroanim.bones import bone_anim_ids as bone_ids
from heroanim.bones import classify_bones
from heroanim.lights import check_dark
from heroanim.reload import RELOAD_CLIP, RELOAD_PRIORITY
from heroanim.rig import HEROES, HeroRig, pitch_axis, rest_axis
from heroanim.throw import AIM_LEGS, POSE_GROUP, POSE_MS, POSE_PRIORITY, THROW_CLIP, THROW_PRIORITY, pose_clip
from jumpanim.kin import (
    BaseTracks,
    ClipTracks,
    L,
    Pose,
    R,
    RigModel,
    add,
    bone_world,
    clip_pose,
    group_clip,
    length,
    mul,
    quat_tuple,
    rotate,
    sub,
    vec_tuple,
)
from vendor.m3addon import m3
from walkanim.strafe import StrafeRig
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
LEVEL_STEP = (AIM_PITCH_STEPS + 1) // 2  # the step the pose holds in Point & Click
WALK_LEG = "Walk Leg"  # the forward walk the direction clips are made from


class NodSet(BaseModel):
    """A set of pose clips, one per pitch step, that must nod the torso:
    the clips' group name, what the report calls them, and the share of the
    head's travel it may move sideways."""

    model_config = ConfigDict(frozen=True)

    group: str
    what: str
    max_side_share: float = MAX_SIDE_SHARE

    def clip(self, step: int) -> str:
        return f"{self.group} {step:02d}"


AIM_NOD = NodSet(group=AIM_PITCH_GROUP, what="aim pitch")
# Operator 2026-12-02: the grenade pose leaned left to right.
POSE_NOD = NodSet(group=POSE_GROUP, what="grenade pose pitch")


def pitch_clip(step: int) -> str:
    return AIM_NOD.clip(step)


def head_at(model: m3.MODL, rig: HeroRig, clip: str) -> Vec3:
    return bone_world(model, game_pose(model, clip), (rig.head_bone,))[rig.head_bone][0]


def check_nod(model: m3.MODL, label: str, rig: HeroRig, fail: Fail, nods: NodSet = AIM_NOD) -> str:
    """From the lowest to the highest pitch step of a set of pose clips
    the head moves back and not sideways: the torso turns about the model's
    left-right axis."""
    what, share = nods.what, nods.max_side_share
    low, high = (head_at(model, rig, nods.clip(step)) for step in (1, AIM_PITCH_STEPS))
    side, back = high[0] - low[0], high[1] - low[1]
    travel = math.dist(low, high)
    if travel < MIN_NOD_TRAVEL:
        fail(
            f"{label}: the head moves {travel:.4f} between the lowest and highest {what} "
            f"(want {MIN_NOD_TRAVEL}): the torso does not pitch"
        )
    if abs(side) > share * travel:
        fail(
            f"{label}: the {what} moves the head {side:+.4f} sideways of {travel:.4f}: the torso rolls, it does not nod"
        )
    # The model faces -Y: looking up carries the head back, to +Y.
    if back <= 0.0:
        fail(f"{label}: the highest {what} moves the head {back:+.4f} along the back axis: the pitch is upside down")
    side_x, forward_y, up_z = nod_axis_in_model(model, rig, nods)
    chest = facing_in_model(model, rig.pitch_bones[0], nods)
    face = facing_in_model(model, rig.head_bone, nods)
    lean_side, lean_front = torso_lean(model, rig, nods)
    swing = side_swing(model, rig, nods)
    if swing > share * travel:
        fail(
            f"{label}: over the {what} range the head swings {swing:.4f} to the side, of {travel:.4f}: "
            "the torso turns about a tilted axis, it does not nod"
        )
    return (
        f"{label}: {what} moves the head {travel:.3f}, sideways {abs(side):.4f} (limit {share * travel:.4f}), "
        f"back {back:+.3f}, sideways swing over all steps {swing:.4f}, "
        f"the pitch bone's own axis in the model ({side_x:+.2f}, {forward_y:+.2f}, {up_z:+.2f}), "
        f"chest faces {chest:+.0f}, head faces {face:+.0f} degrees from the unit's front, "
        f"level step leans {lean_side:+.0f} to the side, {lean_front:+.0f} to the front"
    )


def side_swing(model: m3.MODL, rig: HeroRig, nods: NodSet) -> float:
    """How far the head swings to the side over the pitch range: the spread
    of its model X over the steps. The two end steps alone can hide it: a
    turn about a tilted axis swings out and back (operator 2026-12-02)."""
    steps = sorted(set(range(1, AIM_PITCH_STEPS + 1, SWING_EVERY)) | {AIM_PITCH_STEPS})
    xs = [head_at(model, rig, nods.clip(step))[0] for step in steps]
    return max(xs) - min(xs)


def torso_lean(model: m3.MODL, rig: HeroRig, nods: NodSet) -> tuple[float, float]:
    """The lean of the torso in the level step (the step the pose holds in
    Point & Click): the line from the pitch bone to the head, in degrees off
    vertical, to the model's +X side and to its front (-Y)."""
    bone = rig.pitch_bones[0]
    world = bone_world(model, game_pose(model, nods.clip(LEVEL_STEP)), (bone, rig.head_bone))
    (ax, ay, az), (bx, by, bz) = world[bone][0], world[rig.head_bone][0]
    line = (bx - ax, by - ay, bz - az)
    return math.degrees(math.atan2(line[0], line[2])), math.degrees(math.atan2(-line[1], line[2]))


def facing_in_model(model: m3.MODL, bone: str, nods: NodSet) -> float:
    """Where a bone's front points in the middle step, seen from above: 0 is
    the unit's front (model -Y), + to the model's +X. The bone's front is
    its local axis closest to model -Y in the rest pose."""
    name, sign = rest_axis(model, bone, MODEL_FORWARD)
    _, rotation, _ = bone_world(model, game_pose(model, nods.clip(LEVEL_STEP)), (bone,))[bone]
    front = rotate(rotation, axis_vector(name, -sign))
    return math.degrees(math.atan2(front[0], -front[1]))


def nod_axis_in_model(model: m3.MODL, rig: HeroRig, nods: NodSet) -> Vec3:
    """The axis the pitch turns about, in model space, in the middle step:
    the pitch bone's local nod axis turned by the bone as the clip poses
    it. A nod is about model X (side); about Y (forward) it is a roll."""
    bone = rig.pitch_bones[0]
    name, _ = pitch_axis(model, bone)
    _, rotation, _ = bone_world(model, game_pose(model, nods.clip(LEVEL_STEP)), (bone,))[bone]
    return rotate(rotation, axis_vector(name, 1.0))


def game_pose(model: m3.MODL, upper: str) -> Pose[m3.VEC3, m3.QUAT]:
    """An upper-body clip over the legs the game plays under it while the
    hero aims standing (AIM_LEGS). The clip keys only the upper body; the
    waist and the legs come from the leg clip, as in the game."""
    pose = clip_pose(model, AIM_LEGS, 0)
    pose.update(clip_pose(model, upper, 0))
    return pose


def track_moves(keys: list[tuple[float, ...]], label: str, fail: Fail) -> bool:
    """Whether a track's keys differ. The track must end on its first key."""
    if not keys:
        return False
    if max(abs(a - b) for a, b in zip(keys[0], keys[-1], strict=True)) > SAME:
        fail(f"{label}: a track does not end on its first key: the loop would jump")
    return any(max(abs(a - b) for a, b in zip(key, keys[0], strict=True)) > SAME for key in keys)


def moving_tracks(stc: ClipTracks[L, R], label: str, fail: Fail) -> int:
    """Tracks whose keys differ. Every track must end on its first key."""
    locations: list[list[tuple[float, ...]]] = [[vec_tuple(key) for key in block.keys] for block in stc.sd3v]
    rotations: list[list[tuple[float, ...]]] = [[quat_tuple(key) for key in block.keys] for block in stc.sd4q]
    return sum(track_moves(keys, label, fail) for keys in [*locations, *rotations])


def check_breath(model: RigModel[L, R], label: str, rig: HeroRig, fail: Fail) -> str:
    """A breathing rig: every pitch step is one closed loop of one breath
    with moving tracks. A still rig: no pitch step moves."""
    least: int | None = None
    for step in range(1, AIM_PITCH_STEPS + 1):
        name = pitch_clip(step)
        stc, start, end, _ = group_clip(model, name)
        moving = moving_tracks(stc, f"{label} {name}", fail)
        if rig.breath_frames == 0:
            if moving:
                fail(f"{label} {name}: {moving} tracks move, but the rig has a still aim pose")
            continue
        if end - start != rig.breath_ms:
            fail(
                f"{label} {name}: {end - start} ms long, one breath is {rig.breath_ms} ms; "
                "the script could not keep the phase"
            )
        if moving == 0:
            fail(f"{label} {name}: no track moves; the aim pose does not breathe")
        least = moving if least is None else min(least, moving)
    if rig.breath_frames == 0:
        return f"{label}: still aim pose, {AIM_PITCH_STEPS} pitch steps"
    return (
        f"{label}: aim pose breathes, {AIM_PITCH_STEPS} pitch steps of {rig.breath_ms} ms, at least {least} tracks move"
    )


def check_breath_script(galaxy: str, fail: Fail) -> str:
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


def bone_chain_names(model: RigModel[L, R], name: str) -> list[str | None]:
    """The bone and its parents, by name."""
    index = next(i for i, bone in enumerate(model.bones) if bone.name == name)
    chain: list[str | None] = []
    while index >= 0:
        chain.append(model.bones[index].name)
        index = model.bones[index].parent
    return chain


def check_melee(model: RigModel[L, R], label: str, rig: HeroRig, galaxy: str, fail: Fail) -> str:
    """The talons swing clip (operator 2026-11-23): baked from the rig's
    melee source, as long as it, and the script plays it for that length."""
    lengths = {sequence.name: sequence.animEndInMS - sequence.animStartInMS for sequence in model.sequences}
    source = rig.melee_source
    if not source:
        if MELEE_CLIP in lengths:
            fail(f"{label}: has {MELEE_CLIP}, but the rig has no melee swing")
        return f"{label}: no melee swing"
    if MELEE_CLIP not in lengths:
        fail(f"{label}: {MELEE_CLIP} missing; the swing would play the default clip")
    if lengths[MELEE_CLIP] != lengths[source]:
        fail(f"{label}: {MELEE_CLIP} is {lengths[MELEE_CLIP]} ms, {source} is {lengths[source]} ms")
    # Every talon bone the source moves moves in the swing (operator
    # 2026-11-23: the bake had left her back talons out).
    names = {bone.name: bone for bone in model.bones}
    collections = {(stc.name or "").replace("_full", ""): stc for stc in model.sequenceTransformationCollections}
    source_ids = set(collections[source].animIds)
    clip_ids = set(collections[MELEE_CLIP].animIds)
    talons = [
        name
        for name in names
        if name is not None and any(chain in bone_chain_names(model, name) for chain in rig.melee_roots)
    ]
    missing = [name for name in talons if (set(bone_ids(names[name])) & source_ids) - clip_ids]
    if not talons or missing:
        fail(f"{label}: {MELEE_CLIP} leaves out talon bones {missing or rig.melee_roots}")
    found = MELEE_LENGTH_RE.findall(galaxy)
    if found != [f"{lengths[source] / 1000.0:.1f}"]:
        fail(f"c_ANIM_MELEE_CLIP_LENGTH {found} differs from {source} ({lengths[source]} ms)")
    if MELEE_CONFIG not in galaxy:
        fail(f"the script does not configure {MELEE_CLIP} for the swing")
    return f"{label}: talons swing {MELEE_CLIP} from {source}, {lengths[MELEE_CLIP]} ms, {len(talons)} talon bones"


def script_clip(name: str) -> str:
    """A clip name as the script asks for it: its words with commas."""
    return ",".join(name.split())


def check_throw_script(galaxy: str, fail: Fail) -> None:
    """The script asks for the baked names and starts the throw at the
    pose's frame (systems/upgrades/grenade)."""
    found = THROW_FROM_RE.findall(galaxy)
    if [float(value) for value in found] != [POSE_MS / 1000.0]:
        fail(f"c_GRENADE_THROW_FROM {found} differs from the baked pose frame ({POSE_MS} ms)")
    for const, value in (
        ("c_GRENADE_POSE_CLIP", script_clip(pose_clip(1))[:-2]),
        ("c_GRENADE_THROW_CLIP", script_clip(THROW_CLIP)),
    ):
        if f'const string {const} = "{value}";' not in galaxy:
            fail(f'the script does not ask for the baked grenade clip: {const} is not "{value}"')


def check_reload_arm(model: m3.MODL, label: str, rig: HeroRig, stc: m3.STC_, fail: Fail) -> str:
    """The reload turns the right shoulder and contracts the elbow so the arm and
    weapon point up; every other bone keeps the reload source pose (operator). Each
    turned track must hold the source bone turned by the rig's raise angle."""
    turns = []
    if rig.reload_arm_root and rig.reload_arm_degrees:
        turns.append((rig.reload_arm_root, rig.reload_arm_axis, rig.reload_arm_sign, rig.reload_arm_degrees))
    if rig.reload_elbow_root and rig.reload_elbow_degrees:
        turns.append((rig.reload_elbow_root, rig.reload_elbow_axis, rig.reload_elbow_sign, rig.reload_elbow_degrees))
    if not turns:
        return "reload arm stays stand"
    groups = {group.name: group for group in model.sequenceTransformationGroups}
    src_stc = model.sequenceTransformationCollections[groups[rig.reload_source].stcIndices[0]]
    bones = {bone.name: bone for bone in model.bones}
    checked = 0
    for root, axis, sign, degrees in turns:
        bone = bones[root]
        anim_id = bone.rotation.header.animId
        turn = axis_quaternion(axis, sign * degrees)
        src = rotation_track(src_stc, anim_id)
        base = quat_of(src.keys[0]) if src is not None and src.keys else quat_of(bone.rotation.initValue)
        block = rotation_track(stc, anim_id)
        if block is None or not block.keys:
            fail(f"{label}: reload has no {root} track; the weapon would not rise")
            continue
        got = quat_of(block.keys[0])
        want = quat_multiply(base, turn)
        if any(abs(a - b) > SAME for a, b in zip(got, want, strict=True)):
            fail(f"{label}: reload {root} is not turned {degrees} deg; the weapon would not rise")
        checked += 1
    if checked == 0:
        fail(f"{label}: reload turns no arm track ({rig.reload_arm_root})")
    return f"shoulder {rig.reload_arm_degrees} deg, elbow {rig.reload_elbow_degrees} deg, weapon up"


GRIP_TOL = 0.05  # model units: the off hand this close to the weapon grip reads attached


def check_reload_grip(model: m3.MODL, label: str, rig: HeroRig, stc: m3.STC_, fail: Fail) -> str:
    """The off hand stays on the weapon (operator). The grip point blends from the
    reference hand's handle grip toward the stand off-hand position; in the reload
    clip the hand must reach that grip."""
    if not rig.reload_grip_hand or not rig.reload_grip_joints or not rig.reload_weapon_bone:
        return "grip: free"
    groups = {group.name: group for group in model.sequenceTransformationGroups}
    src_stc = model.sequenceTransformationCollections[groups[rig.reload_source].stcIndices[0]]
    gun, hand = rig.reload_weapon_bone, rig.reload_grip_hand
    stand = BaseTracks(src_stc).pose(0)
    names = [gun, hand]
    if rig.reload_grip_ref:
        names.append(rig.reload_grip_ref)
    frames = bone_world(model, stand, names)
    g_pos, g_rot, _ = frames[gun]
    inv = (-g_rot[0], -g_rot[1], -g_rot[2], g_rot[3])
    h_local = rotate(inv, sub(frames[hand][0], g_pos))
    if rig.reload_grip_ref:
        r_local = rotate(inv, sub(frames[rig.reload_grip_ref][0], g_pos))
        grip_offset = add(r_local, mul(sub(h_local, r_local), rig.reload_grip_blend))
    else:
        grip_offset = h_local
    pose = BaseTracks(stc).pose(0)
    gn_pos, gn_rot, _ = bone_world(model, pose, [gun])[gun]
    target = add(gn_pos, rotate(gn_rot, grip_offset))
    hand_pos = bone_world(model, pose, [hand])[hand][0]
    err = length(sub(hand_pos, target))
    if err > GRIP_TOL:
        fail(f"{label}: reload grip hand is {err:.3f} from the weapon, want under {GRIP_TOL}")
    return f"grip hand {err:.3f} from the weapon"


def check_reload(model: m3.MODL, label: str, rig: HeroRig, galaxy: str, fail: Fail) -> str:
    """The reload idle (REQ-WEAPONS R-WPN-10): the rig's reload source baked
    upper body only, above the weapon and grenade clips, looping, and the
    script asks for it. Another rig has none."""
    names = {group.name for group in model.sequenceTransformationGroups}
    if not rig.reload_source:
        if RELOAD_CLIP in names:
            fail(f"{label}: has {RELOAD_CLIP}, but the rig has no reload source")
        return f"{label}: no reload idle"
    if RELOAD_CLIP not in names:
        fail(f"{label}: {RELOAD_CLIP} missing; the reload would play the default clip")
    clip, start, end, _ = group_clip(model, RELOAD_CLIP)
    stc = cast("m3.STC_", clip)
    if stc.priority != RELOAD_PRIORITY:
        fail(f"{label}: {RELOAD_CLIP} has priority {stc.priority}, want {RELOAD_PRIORITY}")
    _, lower = classify_bones(model, rig.upper_roots, rig.lower_roots)
    if lower & set(stc.animIds):
        fail(f"{label}: {RELOAD_CLIP} keys lower body bones; the legs must keep their clips")
    lengths = {sequence.name: sequence.animEndInMS - sequence.animStartInMS for sequence in model.sequences}
    want_ms = lengths[rig.reload_source]
    if lengths[RELOAD_CLIP] != want_ms:
        fail(f"{label}: {RELOAD_CLIP} is {lengths[RELOAD_CLIP]} ms, {rig.reload_source} is {want_ms} ms")
    moving_tracks(stc, f"{label} {RELOAD_CLIP}", fail)
    arm = check_reload_arm(model, label, rig, stc, fail)
    grip = check_reload_grip(model, label, rig, stc, fail)
    if f'const string c_MAG_CLIP = "{script_clip(RELOAD_CLIP)}";' not in galaxy:
        fail(f'the script does not ask for the baked reload clip: c_MAG_CLIP is not "{script_clip(RELOAD_CLIP)}"')
    if "MakeMsgAnimPlay(c_ANIM_BRACKET_UPPER, c_MAG_CLIP" not in galaxy:
        fail("the reload must play on the upper bracket (c_ANIM_BRACKET_UPPER), replacing the aim pose")
    base = f"{label}: reload idle {RELOAD_CLIP} from {rig.reload_source}, {end - start} ms"
    return f"{base}, priority {RELOAD_PRIORITY}, {arm}, {grip}"


def check_throw(model: RigModel[L, R], label: str, rig: HeroRig, fail: Fail) -> str:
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
    check_pose_steps(model, label, names, fail)
    return f"{label}: grenade throw {THROW_CLIP} from {rig.throw_source}, {AIM_PITCH_STEPS} pose steps"


def check_pose_steps(model: RigModel[L, R], label: str, names: set[str | None], fail: Fail) -> None:
    """One held grenade pose clip per aim pitch step, above the aim shot."""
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


def strafe_rig(key: str, rig: HeroRig) -> StrafeRig:
    """The walk direction clips of a hero, for the rigid-legs check."""
    return StrafeRig(
        label=key,
        turn_bone=rig.turn_bone,
        leg_roots=rig.leg_roots,
        source=WALK_LEG,
        clips=tuple(("Attack Walk " + name, yaw, reverse) for name, yaw, reverse in AIM_DIRECTIONS),
    )


def load_heroes(map_dir: Path, fail: Fail) -> dict[Path, m3.MODL]:
    """Each built hero model, loaded once for every check of the validate layer. No check changes a model."""
    models: dict[Path, m3.MODL] = {}
    for rig in HEROES.values():
        path = map_dir / rig.target
        if not path.is_file():
            fail(f"missing generated model: {rig.target}")
        models[rig.target] = m3.loadModel(str(path))
    return models


def check_heroes(models: Mapping[Path, m3.MODL], galaxy: str, fail: Fail) -> None:
    check_throw_script(galaxy, fail)
    for key, rig in HEROES.items():
        model = models[rig.target]
        print(f"hero: {check_throw(model, key, rig, fail)}")
        print(f"hero: {check_nod(model, key, rig, fail)}")
        if rig.throw_source:
            print(f"hero: {check_nod(model, key, rig, fail, POSE_NOD)}")
        print(f"hero: {check_strafe(model, strafe_rig(key, rig), fail)}")
        print(f"hero: {check_breath(model, key, rig, fail)}")
        print(f"hero: {check_melee(model, key, rig, galaxy, fail)}")
        print(f"hero: {check_reload(model, key, rig, galaxy, fail)}")
        print(f"hero: {check_dark(model, key, rig.dark_lights, fail)}")
    print(f"hero: {check_breath_script(galaxy, fail)}")
