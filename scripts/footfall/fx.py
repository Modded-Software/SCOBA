"""Footfall effects for walking units: three shared sizes, one row per unit.

Operator 2026-11-16: Goliath footfalls get a heavy thump; the Queen's six
legs get the same effects, lighter and smaller. Operator 2026-12-08: the
effects are shared sets, small (Queen), medium (Goliath) and large, for any
unit with any number of legs. Another unit is one more FootfallUnit row
that names its size and its foot bones.

Shared, written once for every size (SIZES) and every foot index:
- ModelData: ScobaFoot<Size>Dust/Splash/Ripple at the size's scales;
- SoundData: ScobaFootstep<Size>, and one more sound per extra layer;
- AttachMethodData: one index filter per foot index;
- ActorData: per foot index a site op (attach, hold, drop to ground or
  water) and, per size, its dust, splash, ripple and sound actors.

Per unit:
- m3: a stock model copy with one attach point per foot (Ref_Hardpoint
  <index>, on its own zero-offset bone under the foot bone; attach keywords
  are a fixed engine set, so feet are told apart by index). The indices
  count down from HARDPOINT_LAST, away from the stock hardpoints;
- ModelData: Custom "Walk" events, one per measured landing
  (footfall/soles.py: the sole is planted), named ScobaFoot<n> for foot n;
- ActorData: the unit actor answers each footstep event with its size's
  actors (splash in water, dust elsewhere, the sounds always) and the
  script's "Signal ScobaRipple" (idle ripples at every foot).

The script (systems/quake.galaxy) sets two actor statuses; each event tests
one (the engine drops an event with two IsStatus terms at map load):
- ScobaFootGround: 0 effects off, 1 dry ground (dust), 2 in water (splash).
  The engine's own water detection never fired for these units.
- ScobaFootFx: 1 effects on (sounds, ripples).
Whether a unit type plays the effects at all is runtime config,
gf_StompConfig (systems/stomp.galaxy). Shake and doodad crushing too.

Here: the sizes, the table, the model work and the report. The data written
into the map and the build step: footfall/build.py.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Mapping
from pathlib import Path

from footfall import soles
from mapbuild import reports
from mapgen import unitpatch
from records import Frozen
from vendor.m3addon import m3

NO_ADDON = 0xFFFF
STATUS = "ScobaFootGround"  # dust / splash gate (script, systems/quake.galaxy)
GROUND_OFF = 0  # effects off
GROUND_DRY = 1  # effects on, dry ground: dust
GROUND_WET = 2  # effects on, in water: splash
FX_STATUS = "ScobaFootFx"  # 1: footfall effects on (script, gf_StompConfig)
RIPPLE_SIGNAL = "ScobaRipple"
DROP_OP = "SOpHigherOfTerrainAndWater"
ACTOR_PREFIX = "ScobaFoot"  # every footfall effect actor and model id starts with it
# The engine knows a fixed list of attach point names: Ref_Hardpoint 01 to 19
# and no higher (e_attachRef_Hardpoint_01..19). A point with another name is
# not found and the effect plays at the unit origin (crushtest/20261208-160153:
# Ref_Hardpoint 21 and up, every dust on the walk line).
# Foot n (from 1) is Ref_Hardpoint <HARDPOINT_LAST + 1 - n>: 19, 18, ... The
# stock models count up from 01 (the Colossus has 01 to 04), so the feet stay
# clear of them; add_points refuses a model that already has the name.
HARDPOINT_LAST = 19
KINDS = ("Dust", "Splash", "Ripple")


class Sound(Frozen):
    files: tuple[str, ...]  # wave assets (Assets\Sounds\...)
    volume: tuple[float, float]  # dB range
    pitch: tuple[float, float]  # semitone range


class FootSize(Frozen):
    """One shared effect set. Every unit of the size plays the same entries."""

    name: str  # "Small", "Medium", "Large": part of every id of the set
    dust: tuple[float, float]  # scale range of JumpLandDust
    splash: tuple[float, float]  # scale range of WaterSplashLarge
    ripple: tuple[float, float]  # scale range of WaterRippleLarge
    sounds: tuple[Sound, ...]  # layered on every footstep; at least one

    def model_id(self, kind: str) -> str:
        return f"{ACTOR_PREFIX}{self.name}{kind}"

    def sound_id(self, layer: int) -> str:
        return f"ScobaFootstep{self.name}" + ("" if layer == 0 else str(layer + 1))

    def actor_id(self, kind: str, foot: int) -> str:
        """The effect actor of foot `foot` (from 0): kind Dust, Splash or Ripple."""
        return f"{ACTOR_PREFIX}{self.name}{kind}{foot + 1}"

    def sound_actor_id(self, layer: int, foot: int) -> str:
        return f"{ACTOR_PREFIX}{self.name}Sound{foot + 1}" + ("" if layer == 0 else f"Layer{layer + 1}")


class FootfallUnit(Frozen):
    unit: str  # unit type, and the default model and actor id
    entry: str  # stock m3 in CASC
    target: Path  # model path inside the map
    feet: tuple[str, ...]  # foot bones in the stock model, one per leg; foot n is entry n - 1
    size: FootSize
    clip: str = "Walk"
    # The stock file that holds the clips when the model has none (CASC
    # entry; Brakk: PrimalZerg_RequiredAnims.m3a). None: the model's own.
    anims: str | None = None
    model: str | None = None  # CModel id that gets the footstep events; None: the unit
    actors: tuple[str, ...] | None = None  # CActorUnit ids that play the effects; None: (unit,)
    types: tuple[str, ...] | None = None  # unit types that share the model (Thor, ThorAP); None: (unit,)

    @property
    def model_id(self) -> str:
        return self.unit if self.model is None else self.model

    @property
    def actor_ids(self) -> tuple[str, ...]:
        return (self.unit,) if self.actors is None else self.actors

    @property
    def unit_types(self) -> tuple[str, ...]:
        """The unit types the row gives effects: `types`, or the unit alone."""
        return (self.unit,) if self.types is None else self.types


class NoRefBone(ValueError):
    def __init__(self) -> None:
        super().__init__("model has no Ref_ bone to copy")


class HasPoint(ValueError):
    def __init__(self, point: str) -> None:
        super().__init__(f"model already has {point}")


class TooManyFeet(ValueError):
    def __init__(self, foot: int) -> None:
        super().__init__(f"foot {foot}: the engine has attach points for {HARDPOINT_LAST} feet at most")


HEAVY_FILES = tuple(f"Assets\\Sounds\\MonsterHuge_BaseFootstepFS0{i}.wav" for i in range(1, 9))
HEAVY = Sound(files=HEAVY_FILES, volume=(0.0, 2.0), pitch=(-2.0, 0.0))
LIGHT = Sound(
    files=tuple(f"Assets\\Sounds\\StoneZealot_Footstep0{i}.wav" for i in range(1, 10)),
    volume=(-8.0, -5.0),
    pitch=(0.0, 2.0),
)
# Large (operator 2026-12-08: "a more appropriate sound or layer two with
# higher volume"): the heavy footstep lower and louder, and the stock Thor
# landing thud (CSound Thor_Land) on top.
HUGE = Sound(files=HEAVY_FILES, volume=(3.0, 5.0), pitch=(-4.0, -2.0))
THUD = Sound(
    files=tuple(f"Assets\\Sounds\\Titan_LandingThud_0{i}.wav" for i in range(4)),
    volume=(2.0, 4.0),
    pitch=(-2.0, 0.0),
)

SMALL = FootSize(name="Small", dust=(0.75, 0.9), splash=(0.75, 0.9), ripple=(0.7, 0.7), sounds=(LIGHT,))
MEDIUM = FootSize(name="Medium", dust=(1.25, 1.5), splash=(1.25, 1.5), ripple=(1.0, 1.0), sounds=(HEAVY,))
LARGE = FootSize(name="Large", dust=(2.0, 2.5), splash=(2.0, 2.5), ripple=(1.5, 1.5), sounds=(HUGE, THUD))
SIZES = (SMALL, MEDIUM, LARGE)


def patched(unit: str, rule: FootSize) -> FootSize:
    """The size the roster rule gives, or the unit's patch (scripts/data/unit_patches.toml)."""
    name = unitpatch.footfall_size(unit)
    return rule if name is None else next(size for size in SIZES if size.name == name)


FOOTFALL_UNITS = (
    FootfallUnit(
        unit="Goliath",
        entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\terran\goliath\goliath.m3",
        target=Path("Assets") / "Units" / "Terran" / "Goliath" / "Goliath.m3",
        feet=("Bone Foot L", "Bone Foot R"),
        size=MEDIUM,
    ),
    FootfallUnit(
        unit="Queen",
        entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\zerg\queen\queen.m3",
        target=Path("Assets") / "Units" / "Zerg" / "Queen" / "Queen.m3",
        # Six legs: the lower segment of each pelvis leg chain. "(mirrored)"
        # is front to back for 03 and 07: left are 03, 11, 03(mirrored).
        feet=("Bone03", "Bone07", "Bone11", "Bone03(mirrored)", "Bone07(mirrored)", "Bone11(mirrored)"),
        size=SMALL,
    ),
    # The units above 2 supply (operator 2026-12-08; footfall/roster.py): the
    # feet are measured (make measure-foot-bones), left before right.
    FootfallUnit(
        unit="Thor",
        entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\terran\thorex1\thorex1.m3",
        target=Path("Assets") / "Units" / "Terran" / "ThorEx1" / "ThorEx1.m3",
        feet=("Unit_Terran_Thor_Foot09", "Unit_Terran_Thor_Foot13"),
        size=LARGE,
        types=("Thor", "ThorAP"),  # one actor and model for both modes
    ),
    FootfallUnit(
        unit="Ultralisk",
        entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\zerg\ultralisk_remastered\ultralisk_remastered.m3",
        target=Path("Assets") / "Units" / "Zerg" / "Ultralisk_Remastered" / "Ultralisk_Remastered.m3",
        # "Left001" is the right foot of each pair.
        feet=("Bone_Front_Foot_Left", "Bone_Front_Foot_Left001", "Bone_Rear_Foot_Left", "Bone_Rear_Foot_Left001"),
        size=LARGE,
    ),
    FootfallUnit(
        unit="Ravager",
        entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\zerg\ravager\ravager.m3",
        target=Path("Assets") / "Units" / "Zerg" / "Ravager" / "Ravager.m3",
        feet=(
            "Bone_LegFoot_Front_L",
            "Bone_LegFoot_Front_R",
            "Bone_LegFoot_Center_L",
            "Bone_LegFoot_Center_R",
            "Bone_LegFoot_Back_L",
            "Bone_LegFoot_Back_R",
        ),
        size=MEDIUM,
    ),
    FootfallUnit(
        unit="LurkerMP",
        entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\zerg\lurker_ex2\lurker_ex2.m3",
        target=Path("Assets") / "Units" / "Zerg" / "Lurker_Ex2" / "Lurker_Ex2.m3",
        # Four walking legs; Bone05 to 07 and their mirrors are the raised claws.
        feet=("Bone02(mirrored)01", "Bone11", "Bone05(mirrored)01", "Bone14"),
        size=MEDIUM,
    ),
    FootfallUnit(
        unit="SwarmHostMP",
        entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\zerg\swarmhost\swarmhost.m3",
        target=Path("Assets") / "Units" / "Zerg" / "SwarmHost" / "SwarmHost.m3",
        feet=("Bone016(mirrored)", "Bone016", "Bone009(mirrored)", "Bone009"),
        size=MEDIUM,
    ),
    # In by its scale (x3 at 2 supply): the scale clause gives small; its
    # patch makes it medium (operator 2026-12-09, unit_patches.toml).
    FootfallUnit(
        unit="VikingAssault",
        entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\terran\vikingassault\vikingassault.m3",
        target=Path("Assets") / "Units" / "Terran" / "VikingAssault" / "VikingAssault.m3",
        # The lowest bone of each leg chain; Bone_Box43 and 31 are the toes.
        feet=("Bone_Box53", "Bone_Box45"),
        size=patched("VikingAssault", SMALL),
    ),
    # The map's hand-scaled walkers, in by a scale patch (operator 2026-12-09,
    # unit_patches.toml; footfall/roster.py). Not the Predator: roster.EXCLUDED.
    FootfallUnit(
        unit="Brakk",  # x2.2: the scale clause gives small
        entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\zerg\primalking\primalking.m3",
        target=Path("Assets") / "Units" / "Zerg" / "PrimalKing" / "PrimalKing.m3",
        # The model has no clips: they are in its RequiredAnims file.
        anims=r"mods\liberty.sc2mod\base.sc2assets\assets\units\zerg\primalzerg_requiredanims\primalzerg_requiredanims.m3a",
        # Stock Brakk applies AnimGroupApply Cover at creation: it walks with
        # Cover Walk (crushtest/20261209-163807: AnimGroups[Cover], no Walk event fired).
        clip="Cover Walk",
        # Each foot is the dummy over its three toes: front Dummy013 (left)
        # and Dummy014, back Dummy04 (left) and Dummy03.
        feet=("Dummy013", "Dummy014", "Dummy04", "Dummy03"),
        size=SMALL,
    ),
    *(
        # Three sizes of one Kraith model (x2.5: the scale clause gives small);
        # each has its own CModel and actor.
        FootfallUnit(
            unit=unit,
            entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\zerg\kraith\kraith.m3",
            target=Path("Assets") / "Units" / "Zerg" / "Kraith" / "Kraith.m3",
            # The lowest bone of each leg chain: Bone006 front, Bone002 back;
            # the mirrored bone is the left one (side +).
            feet=("Bone006(mirrored)", "Bone006", "Bone002(mirrored)", "Bone002"),
            size=SMALL,
        )
        for unit in ("Mitosaurus", "MitosaurusB", "MitosaurusC")
    ),
)


def foot_count(units: tuple[FootfallUnit, ...] = FOOTFALL_UNITS) -> int:
    """The feet of the unit with the most legs: the shared actors cover them all."""
    return max((len(spec.feet) for spec in units), default=0)


def event_name(index: int) -> str:
    return f"ScobaFoot{index + 1}"


def foot_index(index: int) -> int:
    """The hardpoint index of foot `index` (from 0): 19 down to 1."""
    if not 0 <= index < HARDPOINT_LAST:
        raise TooManyFeet(index + 1)
    return HARDPOINT_LAST - index


def foot_point(index: int) -> str:
    """The attach point of foot `index` (from 0)."""
    return f"Ref_Hardpoint {foot_index(index):02d}"


def filter_id(index: int) -> str:
    return f"ScobaAMFilterFoot{index + 1:02d}"


def site_op(index: int) -> str:
    return f"SOpAttachScobaFoot{index + 1}"


# --- m3 --------------------------------------------------------------------


def clone[Structure: m3.M3Structure](structure: Structure) -> Structure:
    """Copy of an m3 structure that shares its structure descriptions."""
    # The shared structure descriptions are pre-seeded in the memo, so
    # deepcopy keeps them shared and copies only the instance data.
    memo: dict[int, m3.M3StructureDescription] = {}
    for history in m3.structures.values():
        for description in history.versionToStructureDescriptionMap.values():
            memo[id(description)] = description
    return copy.deepcopy(structure, memo)


def anim_ids(model: m3.MODL) -> set[int]:
    return {
        track.header.animId for bone in model.bones for track in (bone.location, bone.rotation, bone.scale, bone.ar1)
    }


def template_bone(model: m3.MODL) -> m3.BONE:
    """A Ref_ bone to copy (any: the copy is reset to zero offset)."""
    for bone in model.bones:
        if bone.name is not None and bone.name.lower().startswith("ref_"):
            return bone
    raise NoRefBone


def add_points(model: m3.MODL, feet: tuple[str, ...]) -> list[tuple[str, int]]:
    """Each foot bone gets an attach point on its own zero-offset child bone.

    Stock models attach every Ref_ point to a bone of the same name (the
    Colossus Ref_Hardpoint 01..04 bones are children of its leg bones); a
    point on a plain skin bone is not picked up.
    """
    bones = [b.name for b in model.bones]
    have = {a.name for a in model.attachmentPoints} | set(bones)
    template = template_bone(model)
    next_id = max(anim_ids(model)) + 1
    added: list[tuple[str, int]] = []
    for i, foot in enumerate(feet):
        name = foot_point(i)
        if name in have:
            raise HasPoint(name)
        parent = bones.index(foot)
        bone = clone(template)
        bone.name = name
        bone.parent = parent
        for value in (bone.location.initValue, bone.location.nullValue):
            value.x = value.y = value.z = 0.0
        for quat in (bone.rotation.initValue, bone.rotation.nullValue):
            quat.x = quat.y = quat.z = 0.0
            quat.w = 1.0
        for track in (bone.location, bone.rotation, bone.scale, bone.ar1):
            track.header.animId = next_id
            next_id += 1
        model.bones.append(bone)
        model.absoluteInverseBoneRestPositions.append(clone(model.absoluteInverseBoneRestPositions[parent]))
        index = len(model.bones) - 1
        point = clone(model.attachmentPoints[0])
        point.name = name
        point.boneIndex = index
        model.attachmentPoints.append(point)
        model.attachmentPointAddons.append(NO_ADDON)
        added.append((name, index))
    return added


class FootStep(Frozen):
    """One foot of a unit, measured in its walk clip."""

    bone: str
    point: str  # its attach point
    times: tuple[float, ...]  # contact times in the clip, seconds
    side: float  # where it lands across the model, mean; left positive
    along: float = 0.0  # where it lands along the model, mean; the model walks toward negative


PACE_SLACK = 0.5  # a foot's own stance speed is within this share of the clip's


class FeetDisagree(ValueError):
    """The feet of a row do not walk as one: a wrong bone, most likely."""

    def __init__(self, unit: str, why: str, found: list[soles.Sole]) -> None:
        rows = "".join(f"\n{soles.sole_line(sole)}" for sole in found)
        super().__init__(f'{unit}: {why} (make measure-foot-bones ARGS="--unit {unit} --soles"){rows}')


def check_feet(unit: str, found: list[soles.Sole]) -> None:
    """Every foot lands, as often as the others, and slides back at the clip's pace."""
    counts = {len(sole.lands) for sole in found}
    if 0 in counts:
        raise FeetDisagree(unit, "a foot never lands", found)
    if len(counts) != 1:
        raise FeetDisagree(unit, "the feet land a different number of times", found)
    off = [sole.bone for sole in found if abs(sole.stance - sole.pace) > PACE_SLACK * abs(sole.pace)]
    if off:
        raise FeetDisagree(unit, f"{off} do not slide back at the clip's pace {found[0].pace:.2f}/s", found)


def steps(source: Path, spec: FootfallUnit, anims: Path | None = None) -> list[FootStep]:
    """Per foot: when and where it lands in the walk clip, measured by its sole (footfall/soles.py).
    `anims`: the extracted spec.anims file, when the row names one."""
    found = soles.soles(source, spec.clip, list(spec.feet), anims)
    check_feet(spec.unit, found)
    out = []
    for i, sole in enumerate(found):
        times = tuple(sorted(round(ms / 1000.0, 3) for ms in sole.lands))
        # Where the engine plays the dust: the bone's origin (Sole.anchors).
        side = round(sum(x for x, _y in sole.anchors) / len(sole.anchors), 3)
        along = round(sum(y for _x, y in sole.anchors) / len(sole.anchors), 3)
        out.append(FootStep(bone=sole.bone, point=foot_point(i), times=times, side=side, along=along))
    return out


def contacts(source: Path, spec: FootfallUnit) -> list[list[float]]:
    """Per foot: contact times (seconds) in the walk clip, measured."""
    return [list(step.times) for step in steps(source, spec)]


# --- report ------------------------------------------------------------------

REPORT = "footfall_report.json"


def report_text(found: Mapping[str, list[FootStep]], clips: Mapping[str, float]) -> str:
    """Per unit the measured feet and the walk clip's length: for tools after
    the build (the crushtest foot probe)."""
    body = {unit: [step.model_dump() for step in feet] for unit, feet in found.items()}
    return json.dumps({"units": body, "clips": dict(clips)}, indent=1, sort_keys=True) + "\n"


def read_report(map_dir: Path) -> dict[str, list[FootStep]]:
    body = json.loads(reports.read(map_dir, REPORT))
    return {unit: [FootStep.model_validate(step) for step in feet] for unit, feet in body["units"].items()}


def read_clips(map_dir: Path) -> dict[str, float]:
    """Per unit the length of its walk clip in seconds (the build's report)."""
    return {unit: float(s) for unit, s in json.loads(reports.read(map_dir, REPORT))["clips"].items()}
