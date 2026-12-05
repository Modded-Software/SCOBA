"""Jump leg clips for the split-body heroes (REQ-JUMP R-JUMP-10 to 12, 16, 18).

The jump poses are built from the hero's own lower clips: the stand and the
eight walk directions. No donor model is used. Three operations shape a pose:

- crouch: the pelvis (`Root`) moves down and back, as the hips do when they
  flex; a foot on the ground stays where it is, a foot in the air moves with
  the pelvis. Down sets the knee bend, back sets how far the shin leans;
- tuck: the feet rise toward the pelvis;
- point: the foot turns at the ankle, toes down.

Crouch and tuck are solved per leg with two-bone inverse kinematics (thigh,
calf). On the ground the foot keeps its world rotation: the ankle bends as
the shin leans (dorsiflexion). A stand jump keeps the stand stance and a walk
jump keeps the stride of the walk.

How far the joints bend comes from motion capture (`REFERENCE`): CMU Graphics
Lab Motion Capture Database, mocap.cs.cmu.edu, subject 16 trials 01, 02
(jump), 03, 04 (high jump), 05 (forward jump); subject 75 trials 01-03 (run
jump), 12 (hops). Angles are changes from the standing pose, mean of the legs:

    trial            crouch knee ankle   flight knee hip ankle   landing knee ankle
    16_01 16_02 16_05   +64 +71 +53 / -17   +9 +12 +19 / +35       +40 +38 +44 / -15
    16_03 high jump     +71 / -17           +19 (max +23), hip +17, ankle +34   +52 / -16
    16_04 high jump     +70 / -21           +13, hip +8, ankle +29              +47 / -22
    75_12 hops          up to +85           +25 to +35, hip +6                  up to +64
    75_03 run jump      +30 (run-up)        +39, hip +4, ankle +39              +49

Operator 2026-11-17 (the jump was stiff): the targets are the strongest
trials: high jump crouch and landing, tucked air knee. The feet stay under
the hips in flight; the thigh goes forward by about half the knee bend.
The ankle is flat through the crouch, swings toes down at liftoff, and is
flat again about 70 ms around touchdown (toes first). At liftoff the knees
are about 70% extended.

Three phases per base:

- Start: crouch on the ground, extend through liftoff, point the feet;
- Air: knees slightly bent, feet pointed, held;
- End: feet flat, impact crouch, recover.

Stand base: the stand clip runs under all three phases.

Walk base (R-JUMP-18). The walk is a jog with two flight frames per cycle,
half a cycle apart (`FLIGHT_PHASE`; the back walks are the walk reversed,
`FLIGHT_PHASE_BACK`); in each, one foot is ahead. A walk jump exists once
per stride (the flight frame it uses):

- Start plays the walk from mid-stance to the flight frame (`PUSH_CYCLE`)
  during the crouch: the stance leg pushes off;
- Air holds the flight frame: the legs are split along the walk direction;
- End plays the walk on from the flight frame (`LAND_CYCLE`): the lead foot
  lands first and the walk continues.

The script picks the stride whose Start begins nearest the walk phase it
tracks, as the left or right foot variants of a locomotion system do.
Forward kinematics of the feet proves the poses at build time
(scripts/jumpanim/validate.py).
"""

from __future__ import annotations

import math

from pydantic import BaseModel, ConfigDict

from animation_tokens import validate_animation_name
from character_anim_m3 import (
    TRACK_LOC,
    TRACK_ROT,
    Groups,
    Vec3,
    append_stc,
    clone_block,
    clone_group,
    clone_sequence,
    clone_stc,
    sequences_by_name,
)
from jumpanim.ik import (
    PoseShape,
    Rig,
    body_forward,
    bone_named,
    crouch_shift,
    make_rig,
    shape_pose,
)
from jumpanim.kin import (
    LEGS,
    PELVIS,
    SAMPLE_MS,
    BaseTracks,
    L,
    Pose,
    R,
    RigModel,
    add,
    base_ms,
    clip_pose,
    gait_flights,
    group_clip,
    sample_times,
    smoothstep,
    unit,
)
from vendor.m3addon import m3

# Gait (mirrored in core/jump.galaxy, checked by jumpanim/validate.py).
STRIDES = 2
FLIGHT_PHASE = 0.05  # walk phase of stride 0's flight frame; stride k: + k / STRIDES
FLIGHT_PHASE_BACK = 0.95  # the back walks are the walk reversed
# Start and End play the walk at walk rate 1 (operator 2026-11-16: the feet
# slid): the script plays them at the walk clip rate, as the walk itself.
# PUSH_CYCLE = CROUCH_MS / cycle; LAND_CYCLE - AIR_CYCLE = End length / cycle.
PUSH_CYCLE = 0.225  # walk cycle part Start plays before the flight frame
LAND_CYCLE = 0.405  # walk cycle part End ends at, after the flight frame
# Walk cycle part the legs move on in the air, liftoff to touchdown: about
# 4% of the walk rate (operator 2026-11-16: not a freeze frame). The legs
# swing fast at the flight frame: 0.08 closed the stride below the build
# limit (jumpanim.validate.MIN_STRIDE_SPLIT).
AIR_CYCLE = 0.03

# Timing (ms), from core/jump.galaxy: c_JUMP_CROUCH, _RISE_TIME, _LAND_TIME.
CROUCH_MS = 150
# Flight, from core/jump.galaxy: c_JUMP_TIME_UP, c_JUMP_FALL_GAIN. The fall
# takes the rise time / sqrt(gain).
TIME_UP_MS = 300
FALL_GAIN = 1.6
APEX_MS = CROUCH_MS + TIME_UP_MS
TOUCHDOWN_MS = APEX_MS + TIME_UP_MS / math.sqrt(FALL_GAIN)


class JumpBase(BaseModel):
    model_config = ConfigDict(frozen=True)

    token: str  # name token(s) in the baked clip
    group: str  # the model group the base is sampled from
    walk: bool  # walk bases exist once per stride
    flight: float = 0.0  # walk phase of stride 0's flight frame


class JumpClip(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str  # phase prefix; the baked clip is "<name> <base> [<stride>] Leg"
    length_ms: int
    looping: bool


# One baked clip: the phase, the base it is sampled from, the stride (walk bases only).
PlannedClip = tuple[JumpClip, JumpBase, int | None]


class WalkWithoutStride(ValueError):
    def __init__(self, base: JumpBase) -> None:
        super().__init__(f"walk base {base.token} needs a stride")


class AirHasNoWalkRate(ValueError):
    def __init__(self) -> None:
        super().__init__("the air clip has no walk rate")


class MissingJumpTracks(ValueError):
    def __init__(self, group: str, missing: int) -> None:
        super().__init__(f"{group} has no track for {missing} of the jump bones")


START = JumpClip(name="Jump Start", length_ms=267, looping=False)
# Air covers the whole flight after Start (TOUCHDOWN_MS - 267 = 420 ms; up to
# 60 ms more when a walk jump plays Start faster) plus one game loop, so it
# never wraps in a jump: its pose can change over time.
AIR = JumpClip(name="Jump", length_ms=533, looping=True)
END = JumpClip(name="Jump End", length_ms=250, looping=False)
JUMP_PHASES = (START, AIR, END)
# Heroes with jump clips (keys of heroanim.rig.HEROES).
JUMP_HEROES = frozenset({"tosh"})

# Walk directions, as character_anim_assets.AIM_DIRECTIONS.
WALK_DIRECTIONS = ("Forward", "Forward Left", "Left", "Back Left", "Back", "Back Right", "Right", "Forward Right")
STAND_BASE = JumpBase(token="Stand", group="Attack Stand", walk=False)
JUMP_BASES = (
    STAND_BASE,
    *(
        JumpBase(
            token="Walk " + name,
            group="Attack Walk " + name,
            walk=True,
            flight=FLIGHT_PHASE_BACK if name.startswith("Back") else FLIGHT_PHASE,
        )
        for name in WALK_DIRECTIONS
    ),
)


def baked_name(phase: JumpClip, base: JumpBase, stride: int | None = None) -> str:
    suffix = "" if stride is None else f" {stride + 1:02d}"
    return f"{phase.name} {base.token}{suffix} Leg"


def clip_plan() -> list[PlannedClip]:
    plan: list[PlannedClip] = []
    for phase in JUMP_PHASES:
        for base in JUMP_BASES:
            strides: tuple[int | None, ...] = tuple(range(STRIDES)) if base.walk else (None,)
            plan.extend((phase, base, stride) for stride in strides)
    return plan


JUMP_GROUPS = tuple(baked_name(phase, base, stride) for phase, base, stride in clip_plan())


CROUCH_PEAK_MS = 60  # deepest takeoff crouch
CROUCH_EXTEND_MS = 165  # legs straight, just after liftoff
LAND_PEAK_MS = 60  # deepest landing crouch
LAND_RECOVER_MS = 220  # standing again
FEET_DOWN_MS = 66  # touchdown to feet flat and down (toes first); liftoff to toes pointed


def punch(peak: float, done: float, ms: float) -> float:
    """0 -> 1 -> 0: fast down, slowing into the peak (the legs brake);
    slow out of the peak, fastest at the end (the legs push)."""
    if ms <= 0.0 or ms >= done:
        return 0.0
    if ms <= peak:
        return 1.0 - (1.0 - ms / peak) ** 2
    return 1.0 - ((ms - peak) / (done - peak)) ** 2


def crouch_weight(phase: JumpClip, ms: float) -> float:
    """Crouch depth (0..1) at ms into the phase clip.

    Operator 2026-11-16: explosive, not eased. Start: down by CROUCH_PEAK_MS,
    then the legs extend faster and faster through liftoff; at liftoff
    (CROUCH_MS) about 30% is left, as in the reference. End: the impact
    takes the legs down by LAND_PEAK_MS; standing again by LAND_RECOVER_MS."""
    if phase is START:
        return punch(CROUCH_PEAK_MS, CROUCH_EXTEND_MS, ms)
    if phase is END:
        return punch(LAND_PEAK_MS, LAND_RECOVER_MS, ms)
    return 0.0


def walk_rate(phase: JumpClip, cycle_ms: float) -> float:
    """Walk rate under the walk part of Start or End at clip time scale 1.

    1.0: the feet move as in the walk clip, so they keep the ground speed
    when the script plays the clip at the walk clip rate."""
    if phase is START:
        return PUSH_CYCLE * cycle_ms / CROUCH_MS
    if phase is END:
        return (LAND_CYCLE - AIR_CYCLE) * cycle_ms / END.length_ms
    raise AirHasNoWalkRate


def tuck_weight(phase: JumpClip, ms: float) -> float:
    """Foot rise (0..1) at ms into the phase clip: only while airborne."""
    if phase is START:
        return smoothstep(CROUCH_MS, START.length_ms, ms)
    if phase is END:
        return 1.0 - smoothstep(0.0, FEET_DOWN_MS, ms)
    return 1.0


def point_weight(phase: JumpClip, ms: float) -> float:
    """Ankle swing toes down (0..1) at ms into the phase clip.

    Flat on the ground; down over FEET_DOWN_MS from liftoff; flat again FEET_DOWN_MS into
    the landing, while the feet are still raised by the tuck (toes first)."""
    if phase is START:
        return smoothstep(CROUCH_MS, CROUCH_MS + FEET_DOWN_MS, ms)
    if phase is END:
        return 1.0 - smoothstep(0.0, FEET_DOWN_MS, ms)
    return 1.0


def gather_weight(phase: JumpClip, ms: float) -> float:
    """Legs together (0..1) at ms into the phase clip of a stand jump.

    It follows the flight: 0 at liftoff, 1 at the apogee, 0 at touchdown.
    The feet leave and reach the ground in the stand stance."""
    if phase is END:
        return 0.0
    at = ms + (START.length_ms if phase is AIR else 0)
    return smoothstep(CROUCH_MS, APEX_MS, at) * (1.0 - smoothstep(APEX_MS, TOUCHDOWN_MS, at))


def flight_phase(base: JumpBase, stride: int) -> float:
    return (base.flight + stride / STRIDES) % 1.0


def air_drift(ms: float) -> float:
    """Walk cycle part the legs have moved on in the air, ms after the press:
    0 at liftoff, AIR_CYCLE at touchdown, at a steady slow rate."""
    return AIR_CYCLE * min(1.0, max(0.0, (ms - CROUCH_MS) / (TOUCHDOWN_MS - CROUCH_MS)))


def walk_phase(phase: JumpClip, base: JumpBase, stride: int, ms: float) -> float:
    """Walk cycle phase (0..1) under a walk jump clip at ms."""
    flight = flight_phase(base, stride)
    if phase is START and ms <= CROUCH_MS:
        return (flight - PUSH_CYCLE * (1.0 - ms / CROUCH_MS)) % 1.0
    if phase is END:
        # From where the air left the legs, on to the end of the landing.
        return (flight + AIR_CYCLE + (LAND_CYCLE - AIR_CYCLE) * min(ms, END.length_ms) / END.length_ms) % 1.0
    return (flight + air_drift(ms + (START.length_ms if phase is AIR else 0))) % 1.0


def base_time(phase: JumpClip, base: JumpBase, stride: int | None, ms: float, cycle: int) -> float:
    """Time (ms) in the base clip under a jump clip at ms."""
    if base.walk:
        if stride is None:
            raise WalkWithoutStride(base)
        return walk_phase(phase, base, stride, ms) * cycle
    # The stand runs on: Air continues where Start left it.
    return ms + (START.length_ms if phase is AIR else 0)


# --- Bake ---


def crouch_depth(phase: JumpClip, rig: Rig) -> tuple[float, float]:
    return rig.land if phase is END else rig.crouch


def clip_forward(model: RigModel[L, R], group: str) -> Vec3:
    """The way the knees bend over a whole clip, along the ground.

    The walk directions turn the legs at the waist: the crouch moves the
    pelvis back along the legs, not along the model."""
    _, start, end, _ = group_clip(model, group)
    total = (0.0, 0.0, 0.0)
    for ms in range(0, max(1, end - start), SAMPLE_MS):
        total = add(total, body_forward(model, clip_pose(model, group, ms)))
    return unit((total[0], total[1], 0.0))


class JumpKeys:
    """The shaped keys of one jump clip, per track, one per sample time."""

    def __init__(self, bases: BaseTracks[m3.VEC3, m3.QUAT]) -> None:
        self.locations: dict[int, list[m3.VEC3]] = {anim_id: [] for anim_id in bases.locations}
        self.rotations: dict[int, list[m3.QUAT]] = {anim_id: [] for anim_id in bases.rotations}

    def add(self, pose: Pose[m3.VEC3, m3.QUAT]) -> None:
        for anim_id, locations in self.locations.items():
            locations.append(pose.locations[anim_id])
        for anim_id, rotations in self.rotations.items():
            rotations.append(pose.rotations[anim_id])


def jump_keys(model: m3.MODL, source: m3.STC_, planned: PlannedClip, rig: Rig) -> JumpKeys:
    """The base clip under the jump, sampled at the bake times and shaped."""
    phase, base, stride = planned
    base_sequence = sequences_by_name(model)[base.group]
    start, end = base_sequence.animStartInMS, base_sequence.animEndInMS
    looping = not (base_sequence.flags & 1)
    bases = BaseTracks(source)
    owned = {bone_named(model, PELVIS).location.header.animId}
    owned.update(bone_named(model, bone).rotation.header.animId for chain in LEGS for bone in chain)
    missing = owned - bases.ids()
    if missing:
        raise MissingJumpTracks(base.group, len(missing))

    forward = clip_forward(model, base.group)
    keys = JumpKeys(bases)
    for ms in sample_times(phase.length_ms):
        pose = bases.pose(base_ms(start, end, base_time(phase, base, stride, ms, end - start), looping))
        shape = PoseShape(
            shift=crouch_shift(forward, crouch_depth(phase, rig), crouch_weight(phase, ms)),
            tuck=tuck_weight(phase, ms) * rig.tuck,
            point=point_weight(phase, ms),
            # Only the stand jump gathers: a walk jump keeps its stride.
            gather=0.0 if base.walk else gather_weight(phase, ms),
        )
        shape_pose(model, pose, rig, shape)
        keys.add(pose)
    return keys


def jump_tracks(source: m3.STC_, name: str, phase: JumpClip, keys: JumpKeys) -> m3.STC_:
    """The base clip with every location and rotation track replaced by the jump keys.

    Other key blocks are dropped. Events (footsteps) too: the thump is the landing sound."""
    times = sample_times(phase.length_ms)
    stc = clone_stc(source)
    stc.sdev = []
    stc.sd2v = []
    stc.sd3v = []
    stc.sd4q = []
    stc.sdcc = []
    stc.sdr3 = []
    stc.sds6 = []
    stc.sdu6 = []
    stc.sdu3 = []
    stc.sdfg = []
    stc.sdmb = []
    stc.name = name
    stc.animIds = []
    stc.animRefs = []
    for anim_id, ref in zip(source.animIds, source.animRefs, strict=True):
        kind = (ref >> 16) & 0xFFFF
        if kind == TRACK_LOC:
            location = clone_block(source.sd3v[ref & 0xFFFF])
            location.frames, location.keys, location.fend = list(times), keys.locations[anim_id], phase.length_ms
            stc.sd3v.append(location)
            index = len(stc.sd3v) - 1
        elif kind == TRACK_ROT:
            rotation = clone_block(source.sd4q[ref & 0xFFFF])
            rotation.frames, rotation.keys, rotation.fend = list(times), keys.rotations[anim_id], phase.length_ms
            stc.sd4q.append(rotation)
            index = len(stc.sd4q) - 1
        else:
            continue
        stc.animIds.append(anim_id)
        stc.animRefs.append((kind << 16) | index)
    return stc


def make_baked_clip(model: m3.MODL, groups: Groups, planned: PlannedClip, rig: Rig) -> int:
    """One phase on one base (and stride). Returns the track count."""
    phase, base, stride = planned
    name = baked_name(phase, base, stride)
    validate_animation_name(name)
    group_source = groups[base.group]
    source = model.sequenceTransformationCollections[group_source.stcIndices[0]]
    stc = jump_tracks(source, name, phase, jump_keys(model, source, planned, rig))
    stc_index = append_stc(model, stc, 0)

    group = clone_group(group_source)
    group.name = name
    group.stcIndices = [stc_index]
    model.sequenceTransformationGroups.append(group)
    groups[name] = group

    sequence = clone_sequence(sequences_by_name(model)[base.group])
    sequence.name = name
    sequence.animStartInMS = 0
    sequence.animEndInMS = phase.length_ms
    sequence.movementSpeed = 0.0
    sequence.frequency = 100
    sequence.flags = 0 if phase.looping else 1
    model.sequences.append(sequence)
    return len(stc.animIds)


def make_jump_groups(model: m3.MODL, groups: Groups) -> str:
    """Adds the jump clips for every base and stride. Returns a build log line."""
    rig = make_rig(model, clip_pose(model, STAND_BASE.group, 0))
    counts = sorted({make_baked_clip(model, groups, planned, rig) for planned in clip_plan()})
    flights = " ".join(f"{value:.2f}" for value in gait_flights(model, JUMP_BASES[1].group))
    depths = (
        f"crouch down {rig.crouch[0]:.3f} back {rig.crouch[1]:.3f},"
        f" land down {rig.land[0]:.3f} back {rig.land[1]:.3f}, tuck {rig.tuck:.3f}"
    )
    return (
        f"jump: {len(JUMP_GROUPS)} clips, tracks {counts}, leg {rig.leg:.3f}, hips {rig.hips:.3f},"
        f" {depths}, flights {flights}"
    )
