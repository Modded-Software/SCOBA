"""Jump clip checks for scripts/mapbuild/validate.py (REQ-JUMP R-JUMP-10, 11, 16, 18)."""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from pathlib import Path

from animation_tokens import normalized_animation_name
from heroanim.assets import AIM_DIRECTIONS
from jumpanim.bake import (
    AIR,
    APEX_MS,
    CROUCH_MS,
    END,
    FEET_DOWN_MS,
    FLIGHT_PHASE,
    FLIGHT_PHASE_BACK,
    JUMP_BASES,
    JUMP_GROUPS,
    JUMP_PHASES,
    LAND_CYCLE,
    PUSH_CYCLE,
    STAND_BASE,
    START,
    STRIDES,
    TOUCHDOWN_MS,
    JumpClip,
    baked_name,
    base_time,
    clip_plan,
    flight_phase,
)
from jumpanim.donor_check import check_donors
from jumpanim.fling_check import check_fling
from jumpanim.ik import (
    GATHER_REFERENCE,
    REFERENCE,
    Rig,
    ankle_change,
    hip_change,
    joint_width,
    knee_change,
    measure_rig,
)
from jumpanim.kin import (
    FEET,
    LEGS,
    Leg,
    Pose,
    bone_world,
    clip_pose,
    feet_distance,
    foot_positions,
    gait_flights,
    group_clip,
)
from jumpanim.walkcheck import (
    SEAM_TOLERANCE,
    STANCE_TOLERANCE,
    STEP_MS,
    TOSH_MODEL,
    Feet,
    check_walk,
    clip_times,
    ground_gap,
)
from mapgen.checks.report import fail
from vendor.m3addon import m3
from walkanim.slow import check_slow

# Flight frame phase vs the pelvis height maximum of the walk (cycle parts).
FLIGHT_TOLERANCE = 0.03
BONE_LENGTH_TOLERANCE = 1e-3
# Joint angles vs the motion capture reference (jumpanim.bake.REFERENCE):
# the range of the three trials, widened by this margin, degrees.
REFERENCE_MARGIN = 5.0
# The script's walk cycle vs the model's (s): one key at 30 fps rounds.
CYCLE_TOLERANCE = 0.0015
CONST_TOLERANCE = 1e-6
# On the ground the foot stays flat: it turns no more than this (degrees)
# from the stand, in the crouch and in End from this ms on.
FLAT_TOLERANCE_DEG = 1.0
FLAT_FROM_MS = 99
GAIT_CONST_RE = re.compile(r"const (?:fixed|int) (c_JUMP_GAIT_\w+) = ([0-9.]+);")
GAIT_CONSTS = {
    "c_JUMP_GAIT_STRIDES": STRIDES,
    "c_JUMP_GAIT_FLIGHT": FLIGHT_PHASE,
    "c_JUMP_GAIT_FLIGHT_BACK": FLIGHT_PHASE_BACK,
    "c_JUMP_GAIT_PUSH": PUSH_CYCLE,
    "c_JUMP_GAIT_LAND": LAND_CYCLE,
}

UPPER_ROOT = "BoneSpine01"
JUMP_PROFILES = ("c_ANIM_HERO_TOSH", "c_ANIM_HERO_KERRIGAN")
JUMP_CONFIG_RE = re.compile(r'gf_JumpConfigClip\((c_ANIM_HERO_\w+),\s*c_JUMP_\w+,\s*"([^"]+)"\)')
JUMP_DIR_RE = re.compile(r'gv_jumpDirName\[c_ANIM_DIR_\w+\] = "([^"]+)";')

# A pose of the built model.
type ModelPose = Pose[m3.VEC3, m3.QUAT]


def subtree(model: m3.MODL, root: str) -> set[str]:
    names = [bone.name for bone in model.bones]
    inside: set[str] = set()
    for index, bone in enumerate(model.bones):
        cursor = index
        while cursor >= 0:
            if names[cursor] == root:
                inside.add(str(bone.name))
                break
            cursor = model.bones[cursor].parent
    return inside


THUMP_RE = re.compile(r'const string c_JUMP_(THUMP_MODEL|THUMP_SOUND|SWOOSH_SOUND) = "([^"]+)";')
THUMP_CATALOGS = {
    "THUMP_MODEL": ("ModelData.xml", "CModel"),
    "THUMP_SOUND": ("SoundData.xml", "CSound"),
    "SWOOSH_SOUND": ("SoundData.xml", "CSound"),
}


def check_thump(map_dir: Path, galaxy: str) -> None:
    """R-JUMP-8, R-UPG-57: the thump and swoosh ids exist in the built data."""
    found = dict(THUMP_RE.findall(galaxy))
    for kind, (catalog, tag) in THUMP_CATALOGS.items():
        ident = found.get(kind)
        if ident is None:
            fail(f"c_JUMP_{kind} missing from the map script")
        text = (map_dir / "Base.SC2Data" / "GameData" / catalog).read_text(encoding="utf-8")
        if f'<{tag} id="{ident}"' not in text:
            fail(f"jump {kind.lower()} {tag} {ident!r} missing from {catalog}")


def check_camera(map_dir: Path) -> str:
    """R-JUMP-20: the engine adds no smoothing to the follow target or to
    the height offset, so the camera arm is rigid."""
    path = map_dir / "Base.SC2Data" / "GameData" / "CameraData.xml"
    camera = ET.parse(path).getroot().find("CCamera[@id='Dflt']")
    if camera is None:
        fail("CameraData.xml has no Dflt camera")
    fields = {
        "follow target": camera.find("TargetSmooth"),
        "height offset": camera.find("ParamSmooth[@index='HeightOffset']"),
    }
    for label, field in fields.items():
        if field is None:
            fail(f"camera {label} smoothing is not set: the stock value lags the hero")
        for key in ("SmoothTimeMin", "SmoothTimeMax"):
            if float(field.get(key, "-1")) != 0.0:
                fail(f"camera {label} {key} must be 0, found {field.get(key)}")
    return "camera smoothing: follow target 0, height offset 0"


def circular_gap(a: float, b: float) -> float:
    gap = abs(a - b) % 1.0
    return min(gap, 1.0 - gap)


def bone_lengths(model: m3.MODL, pose: ModelPose) -> list[float]:
    out: list[float] = []
    for thigh, calf, foot in LEGS:
        world = bone_world(model, pose, (thigh, calf, foot))
        out.append(math.dist(world[thigh][0], world[calf][0]))
        out.append(math.dist(world[calf][0], world[foot][0]))
    return out


def check_constants(model: m3.MODL, galaxy: str) -> int:
    consts = {name: float(value) for name, value in GAIT_CONST_RE.findall(galaxy)}
    _, start, end, _ = group_clip(model, JUMP_BASES[1].group)
    cycle = end - start
    if abs(consts.get("c_JUMP_GAIT_CYCLE", -1.0) - cycle / 1000.0) > CYCLE_TOLERANCE:
        fail(f"c_JUMP_GAIT_CYCLE {consts.get('c_JUMP_GAIT_CYCLE')} differs from the walk cycle {cycle} ms")
    for name, value in GAIT_CONSTS.items():
        if name not in consts or abs(consts[name] - value) > CONST_TOLERANCE:
            fail(f"{name} {consts.get(name)} differs from the bake value {value}")
    return cycle


def check_flights(model: m3.MODL) -> str:
    """The strides are the flight frames of every walk direction."""
    worst = 0.0
    for base in JUMP_BASES:
        if not base.walk:
            continue
        found = gait_flights(model, base.group)
        for stride in range(STRIDES):
            want = flight_phase(base, stride)
            gap = min(circular_gap(want, phase) for phase in found)
            worst = max(worst, gap)
            if gap > FLIGHT_TOLERANCE:
                fail(f"{TOSH_MODEL} {base.group}: stride {stride + 1} at phase {want:.2f}, flight frames at {found}")
    return f"flight frames off by max {worst:.3f}/{FLIGHT_TOLERANCE}"


def deepest(model: m3.MODL, rig: Rig, name: str, window: tuple[int, int]) -> ModelPose:
    """The pose of most knee bend in the clip between the window's ms."""
    first_ms, last_ms = window
    poses = [clip_pose(model, name, ms) for ms in clip_times(model, name) if first_ms <= ms <= last_ms]
    return max(poses, key=lambda pose: knee_change(model, pose, rig))


def reference_angles(model: m3.MODL, rig: Rig) -> dict[str, float]:
    """Knee and ankle changes from the standing pose at the deepest takeoff
    crouch, in the air, and at the deepest landing crouch."""
    start, air, end = (baked_name(phase, STAND_BASE) for phase in JUMP_PHASES)
    crouch = deepest(model, rig, start, (0, CROUCH_MS))
    # The landing crouch with the feet down: before FEET_DOWN_MS the air tuck
    # still bends the knees and the toes still point.
    landing = deepest(model, rig, end, (FEET_DOWN_MS, END.length_ms))
    flight = clip_pose(model, air, 0)
    # The stand under the air clip at its start: the hip change is the jump's only.
    under = clip_pose(model, STAND_BASE.group, base_time(AIR, STAND_BASE, None, 0, 0))
    return {
        "crouch knee": knee_change(model, crouch, rig),
        "crouch ankle": ankle_change(model, crouch, rig),
        "air knee": knee_change(model, flight, rig),
        "air ankle": ankle_change(model, flight, rig),
        "air hip": hip_change(model, flight, under, rig),
        "landing knee": knee_change(model, landing, rig),
        "landing ankle": ankle_change(model, landing, rig),
    }


def foot_turn(model: m3.MODL, phase: JumpClip, ms: int, leg: Leg) -> float:
    """How far (degrees) the foot of a stand jump clip is turned from the
    stand under it."""
    foot = leg[2]
    pose = clip_pose(model, baked_name(phase, STAND_BASE), ms)
    rotation = bone_world(model, pose, (foot,))[foot][1]
    stand = clip_pose(model, STAND_BASE.group, base_time(phase, STAND_BASE, None, ms, 0))
    base = bone_world(model, stand, (foot,))[foot][1]
    return 2.0 * math.degrees(math.acos(min(1.0, abs(sum(a * b for a, b in zip(rotation, base, strict=True))))))


def check_flat_feet(model: m3.MODL) -> None:
    """Negative: on the ground the foot is flat; the toes never point down."""
    for phase in (START, END):
        name = baked_name(phase, STAND_BASE)
        for ms in clip_times(model, name):
            if (phase is START and ms > CROUCH_MS - STEP_MS) or (phase is END and ms < FLAT_FROM_MS):
                continue
            for leg in LEGS:
                turned = foot_turn(model, phase, ms, leg)
                if turned > FLAT_TOLERANCE_DEG:
                    fail(f"{TOSH_MODEL} {name} at {ms} ms: {leg[2]} turned {turned:.1f} deg on the ground (not flat)")


def check_reference(model: m3.MODL) -> list[str]:
    """Stand jump joint angles match the motion capture reference.

    Knee and ankle changes from the standing pose at the deepest takeoff
    crouch, in the air, and at the deepest landing crouch."""
    rig = measure_rig(model, clip_pose(model, STAND_BASE.group, 0))
    log: list[str] = []
    for name, value in reference_angles(model, rig).items():
        low, high = REFERENCE[name]
        log.append(f"{name} {value:+.1f} (reference {low:+.1f}..{high:+.1f})")
        if not low - REFERENCE_MARGIN <= value <= high + REFERENCE_MARGIN:
            fail(
                f"{TOSH_MODEL} stand jump {name} {value:+.1f} deg, "
                f"reference {low:+.1f}..{high:+.1f} (margin {REFERENCE_MARGIN})"
            )
    check_flat_feet(model)
    return ["reference: " + ", ".join(log)]


class StandJump:
    """Stand jump: stand stance on the ground, legs together at the apogee.

    R-JUMP-16: on the ground (takeoff crouch, landing) the feet are on the
    stand stance. R-JUMP-21: in the air the feet only move sideways, never
    outward; at the apogee feet and knees are as close as the reference."""

    def __init__(self, model: m3.MODL) -> None:
        self.model = model
        stand = clip_pose(model, STAND_BASE.group, 0)
        self.rig = measure_rig(model, stand)
        self.stand_feet = joint_width(model, stand, self.rig.forward, 2)
        self.stand_knees = joint_width(model, stand, self.rig.forward, 1)
        self.worst = 0.0  # feet off the stance on the ground
        self.planted = 0.0  # feet off the ground in the crouch
        self.along = 0.0  # feet along forward in the air

    def check_ground(self, name: str, ms: int, feet: Feet, base: Feet) -> None:
        gap = ground_gap(feet, base)
        self.worst = max(self.worst, gap)
        if gap > STANCE_TOLERANCE:
            fail(f"{TOSH_MODEL} {name} at {ms} ms: feet {gap:.3f} off the stand stance on the ground")

    def check_air(self, name: str, ms: int, poses: tuple[ModelPose, ModelPose]) -> None:
        """In the air: no move along forward, and never wider than the stand."""
        pose, base_pose = poses
        feet, base = foot_positions(self.model, pose), foot_positions(self.model, base_pose)
        forward = self.rig.forward
        for foot in FEET:
            off = abs((feet[foot][0] - base[foot][0]) * forward[0] + (feet[foot][1] - base[foot][1]) * forward[1])
            self.along = max(self.along, off)
            if off > STANCE_TOLERANCE:
                fail(f"{TOSH_MODEL} {name} at {ms} ms: {foot} {off:.3f} off the stand stance along forward")
        wide = joint_width(self.model, pose, forward, 2) - joint_width(self.model, base_pose, forward, 2)
        if wide > STANCE_TOLERANCE:
            fail(f"{TOSH_MODEL} {name} at {ms} ms: feet {wide:.3f} wider than the stand in the air")

    def check_planted(self, name: str, ms: int, feet: Feet, base: Feet) -> None:
        """On the ground in the crouch: the feet do not move at all."""
        lift = max(abs(feet[n][2] - base[n][2]) for n in FEET)
        self.planted = max(self.planted, lift)
        if lift > STANCE_TOLERANCE:
            fail(f"{TOSH_MODEL} {name} at {ms} ms: feet {lift:.3f} off the ground in the crouch")

    def check_phase(self, phase: JumpClip) -> None:
        model = self.model
        name = baked_name(phase, STAND_BASE)
        for ms in clip_times(model, name):
            pose = clip_pose(model, name, ms)
            feet = foot_positions(model, pose)
            base_pose = clip_pose(model, STAND_BASE.group, base_time(phase, STAND_BASE, None, ms, 0))
            base = foot_positions(model, base_pose)
            if phase is END or (phase is START and ms <= CROUCH_MS):
                self.check_ground(name, ms, feet, base)
            else:
                self.check_air(name, ms, (pose, base_pose))
            if phase is START and ms <= CROUCH_MS - STEP_MS:
                self.check_planted(name, ms, feet, base)

    def check_apogee(self) -> dict[str, float]:
        """The apogee, in the air clip: feet and knees in hip widths."""
        rig, air_name = self.rig, baked_name(AIR, STAND_BASE)
        apogee = clip_pose(self.model, air_name, APEX_MS - START.length_ms)
        got = {
            "feet": joint_width(self.model, apogee, rig.forward, 2) / rig.hips,
            "knees": joint_width(self.model, apogee, rig.forward, 1) / rig.hips,
        }
        for what, value in got.items():
            low, high = GATHER_REFERENCE[what]
            if not low <= value <= high:
                fail(
                    f"{TOSH_MODEL} {air_name} at the apogee: {what} {value:.2f} hip widths apart, "
                    f"reference {low}..{high}"
                )
        if got["knees"] * rig.hips >= self.stand_knees - STANCE_TOLERANCE:
            fail(
                f"{TOSH_MODEL} {air_name} at the apogee: knees {got['knees'] * rig.hips:.3f} apart, "
                f"stand {self.stand_knees:.3f} (not closer)"
            )
        return got

    def check_seams(self) -> float:
        """No step between the clips: Start -> Air, and Air at touchdown -> End."""
        model, air_name = self.model, baked_name(AIR, STAND_BASE)
        seams = {
            "Start last frame vs Air": feet_distance(
                model, clip_pose(model, baked_name(START, STAND_BASE), START.length_ms), clip_pose(model, air_name, 0)
            ),
            "Air at touchdown vs End": feet_distance(
                model,
                clip_pose(model, air_name, TOUCHDOWN_MS - START.length_ms),
                clip_pose(model, baked_name(END, STAND_BASE), 0),
            ),
        }
        for what, seam in seams.items():
            if seam > SEAM_TOLERANCE:
                fail(f"{TOSH_MODEL} stand jump {what}: feet {seam:.3f} apart")
        return max(seams.values())


def check_stand(model: m3.MODL) -> list[str]:
    """Stand jump: stand stance on the ground, legs together at the apogee."""
    stand = StandJump(model)
    for phase in JUMP_PHASES:
        stand.check_phase(phase)
    got = stand.check_apogee()
    seam = stand.check_seams()
    if AIR.length_ms < TOUCHDOWN_MS - START.length_ms:
        fail(f"the air clip ({AIR.length_ms} ms) is shorter than the flight after Start: it would wrap")
    hips = stand.rig.hips
    return [
        f"stand jump feet off the stance on the ground max {stand.worst:.4f}/{STANCE_TOLERANCE}, "
        f"in the crouch {stand.planted:.4f}, along forward in the air {stand.along:.4f}",
        f"stand jump apogee: feet {stand.stand_feet:.3f} -> {got['feet'] * hips:.3f} ({got['feet']:.2f} hip widths), "
        f"knees {stand.stand_knees:.3f} -> {got['knees'] * hips:.3f} ({got['knees']:.2f} hip widths), "
        f"seams max {seam:.4f}/{SEAM_TOLERANCE}",
    ]


def check_bones(model: m3.MODL) -> str:
    """The leg bones keep their length in every jump clip (the IK is sound)."""
    want = bone_lengths(model, clip_pose(model, STAND_BASE.group, 0))
    worst = 0.0
    for phase, base, stride in clip_plan():
        name = baked_name(phase, base, stride)
        for ms in clip_times(model, name):
            gap = max(abs(a - b) for a, b in zip(bone_lengths(model, clip_pose(model, name, ms)), want, strict=True))
            worst = max(worst, gap)
            if gap > BONE_LENGTH_TOLERANCE:
                fail(f"{TOSH_MODEL} {name} at {ms} ms: a leg bone changes length by {gap:.4f}")
    return f"leg bone length change max {worst:.5f}/{BONE_LENGTH_TOLERANCE}"


def check_gait(model: m3.MODL, galaxy: str) -> list[str]:
    """R-JUMP-16, 18: stance, stride, seams, and the script constants."""
    cycle = check_constants(model, galaxy)
    return [
        check_flights(model),
        *check_stand(model),
        *check_reference(model),
        *check_walk(model, cycle),
        check_bones(model),
    ]


def check_script_clips(galaxy: str) -> list[tuple[str, str]]:
    """The script configures the baked jump clips for both heroes and the
    baked walk bases. Returns the (profile, prefix) pairs it configures."""
    configured: list[tuple[str, str]] = JUMP_CONFIG_RE.findall(galaxy)
    if not configured:
        fail("no gf_JumpConfigClip calls in the map script")
    by_profile: dict[str, list[str]] = {}
    for profile, prefix in configured:
        by_profile.setdefault(profile, []).append(prefix.replace(",", " "))
    # Tosh: the IK bake; Kerrigan: her own source clip (jumpanim.donor).
    if sorted(by_profile) != sorted(JUMP_PROFILES):
        fail(f"jump clips configured for {sorted(by_profile)}, want {sorted(JUMP_PROFILES)}")
    for profile, prefixes in by_profile.items():
        if sorted(prefixes) != sorted(phase.name for phase in JUMP_PHASES):
            fail(f"script jump prefixes of {profile} {sorted(prefixes)} differ from the baked phases")
    walks = sorted(name.replace(",", " ") for name in JUMP_DIR_RE.findall(galaxy))
    if walks != sorted(base.token for base in JUMP_BASES if base.walk):
        fail(f"script walk bases {walks} differ from the baked bases")
    return configured


def check_model_clips(model: m3.MODL, configured: list[tuple[str, str]], forbidden: set[str]) -> None:
    """Every baked jump clip is there and moves the legs only; no jump clip
    without a base is in the model, so none can play (R-JUMP-16)."""
    groups = {normalized_animation_name(group.name or ""): group for group in model.sequenceTransformationGroups}
    for _, prefix in configured:
        bare = prefix.replace(",", " ") + " Leg"
        if normalized_animation_name(bare) in groups:
            fail(f"{TOSH_MODEL} still has the unmixed jump clip {bare!r}")
    owner: dict[int, str] = {}
    for bone in model.bones:
        for anim_id in (bone.location.header.animId, bone.rotation.header.animId, bone.scale.header.animId):
            owner[anim_id] = str(bone.name)
    for name in JUMP_GROUPS:
        group = groups.get(normalized_animation_name(name))
        if group is None:
            fail(f"{TOSH_MODEL} missing jump group {name!r}")
        stc = model.sequenceTransformationCollections[group.stcIndices[0]]
        if not stc.animIds:
            fail(f"{TOSH_MODEL} {name} has no tracks")
        bad = sorted({owner.get(anim_id, "?") for anim_id in stc.animIds} & forbidden)
        if bad:
            fail(f"{TOSH_MODEL} {name} animates non-leg bones: {bad}")


def check_jump(map_dir: Path, models: Mapping[Path, m3.MODL], galaxy: str) -> None:
    """`models`: the built hero models (heroanim.validate.load_heroes)."""
    check_thump(map_dir, galaxy)
    print(f"jump: {check_camera(map_dir)}")
    configured = check_script_clips(galaxy)
    model = models[TOSH_MODEL]
    forbidden = subtree(model, UPPER_ROOT)
    check_model_clips(model, configured, forbidden)
    # REQ-UPGRADES R-UPG-51: the dash legs, baked on the jump's Air pose.
    for line in check_fling(model, galaxy, fail):
        print(f"fling: {line}")
    for line in check_gait(model, galaxy):
        print(f"jump: {line}")
    # REQ-SLOW-WALK: the slow walk clips live in the same model.
    for line in check_slow(model, galaxy, AIM_DIRECTIONS, forbidden, fail):
        print(f"slow: {line}")
    for line in check_donors(models, galaxy, fail):
        print(f"jump: {line}")
