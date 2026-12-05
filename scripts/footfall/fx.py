#!/usr/bin/env python3
"""Footfall effects for walking units, from one table (FOOTFALL_UNITS).

Operator 2026-11-16: Goliath footfalls get a heavy thump; the Queen's six
legs get the same effects, lighter and smaller. Everything a footfall needs
is generated into the built map from the table, so another unit is one
more FootfallUnit row:

- m3: a stock model copy with one attach point per foot (Ref_Hardpoint
  <tag>, on its own zero-offset bone under the foot bone; attach keywords
  are a fixed engine set, so feet are told apart by Left/Right or an index);
- ModelData: Custom "Walk" events, one per measured contact
  (footfall/m3_footfalls.py), named ScobaFoot<n> for foot n; effect models
  <Unit>FootDust/Splash/Ripple at the unit's scales;
- AttachMethodData: an index filter per indexed foot;
- SoundData: <Unit>Footstep from the unit's wave files;
- ActorData: per foot a site op (attach, hold, drop to ground or water) and
  dust, splash, ripple and sound actors; the unit actor answers each
  footstep event (splash in water, dust elsewhere, the sound always) and
  the script's "Signal ScobaRipple" (idle ripples at every foot).

The script (systems/quake.galaxy) sets two actor statuses; each event tests
one (the engine drops an event with two IsStatus terms at map load):
- ScobaFootGround: 0 effects off, 1 dry ground (dust), 2 in water (splash).
  The engine's own water detection never fired for these units.
- ScobaFootFx: 1 effects on (sound, thumps, ripples).
Whether a unit type plays the effects at all is runtime config,
gf_StompConfig (systems/stomp.galaxy). Shake and doodad crushing too.
"""

from __future__ import annotations

import argparse
import copy
import re
import shutil
import tempfile
from pathlib import Path

import workpaths
from character_anim_assets import extract_model
from footfall import m3_footfalls
from records import Frozen
from vendor.m3addon import m3

MARKER = ".footfall_fx"
# 7: one IsStatus per event (ScobaFootGround); 6: thumps; 5: ScobaFootFx gate, model/actor ids; 4: engine squibs off
MARKER_VERSION = "7\n"


def extract_root() -> Path:  # operator: extract into ws-fast (SPEC-PATHS)
    return workpaths.path("SC2_TMP")


NO_ADDON = 0xFFFF
STATUS = "ScobaFootGround"  # dust / splash gate (script, systems/quake.galaxy)
GROUND_OFF = 0  # effects off
GROUND_DRY = 1  # effects on, dry ground: dust
GROUND_WET = 2  # effects on, in water: splash
FX_STATUS = "ScobaFootFx"  # 1: footfall effects on (script, gf_StompConfig)
RIPPLE_SIGNAL = "ScobaRipple"
DROP_OP = "SOpHigherOfTerrainAndWater"


class Foot(Frozen):
    bone: str  # foot bone in the stock model
    tag: str  # attach point "Ref_Hardpoint <tag>": "Left", "Right" or "01".."99"

    @property
    def point(self) -> str:
        return f"Ref_Hardpoint {self.tag}"

    def filter_id(self, unit: str) -> str:
        """Stock filters for Left/Right; an own index filter otherwise."""
        if self.tag in ("Left", "Right"):
            return f"AMFilterHardpoint{self.tag}"
        return f"ScobaAMFilter{unit}Foot{self.tag}"


class Sound(Frozen):
    files: tuple[str, ...]  # wave assets (Assets\Sounds\...)
    volume: tuple[float, float]  # dB range
    pitch: tuple[float, float]  # semitone range


class FootfallUnit(Frozen):
    unit: str  # name key of the generated entries (and default model/actor id)
    entry: str  # stock m3 in CASC
    target: Path  # model path inside the map
    feet: tuple[Foot, ...]
    dust: tuple[float, float]  # scale range of JumpLandDust
    splash: tuple[float, float]  # scale range of WaterSplashLarge
    ripple: tuple[float, float]  # scale range of WaterRippleMedium
    sound: Sound
    clip: str = "Walk"
    model: str | None = None  # CModel id that gets the footstep events; None: the unit
    actors: tuple[str, ...] | None = None  # CActorUnit ids that play the effects; None: (unit,)
    thumps: tuple[str, ...] = ()  # extra stock CSound ids layered on every footstep

    @property
    def model_id(self) -> str:
        return self.unit if self.model is None else self.model

    @property
    def actor_ids(self) -> tuple[str, ...]:
        return (self.unit,) if self.actors is None else self.actors


class NoRefBone(ValueError):
    def __init__(self) -> None:
        super().__init__("model has no Ref_ bone to copy")


class HasPoint(ValueError):
    def __init__(self, point: str) -> None:
        super().__init__(f"model already has {point}")


class NoContact(ValueError):
    def __init__(self, unit: str, bone: str, clip: str) -> None:
        super().__init__(f"{unit} {bone}: no contact in {clip}")


class NoCatalogEnd(ValueError):
    def __init__(self) -> None:
        super().__init__("catalog has no </Catalog>")


class AlreadyGenerated(ValueError):
    def __init__(self, root: Path) -> None:
        super().__init__(f"{root} already has footfall data ({MARKER}); rebuild the map from src")


HEAVY = Sound(
    files=tuple(f"Assets\\Sounds\\MonsterHuge_BaseFootstepFS0{i}.wav" for i in range(1, 9)),
    volume=(0.0, 2.0),
    pitch=(-2.0, 0.0),
)
# Operator 2026-11-18: the hero Viking's thump louder than the Goliath's.
HEAVIER = Sound(files=HEAVY.files, volume=(4.0, 6.0), pitch=(-4.0, -2.0))
LIGHT = Sound(
    files=tuple(f"Assets\\Sounds\\StoneZealot_Footstep0{i}.wav" for i in range(1, 10)),
    volume=(-8.0, -5.0),
    pitch=(0.0, 2.0),
)

FOOTFALL_UNITS = (
    FootfallUnit(
        unit="Goliath",
        entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\terran\goliath\goliath.m3",
        target=Path("Assets") / "Units" / "Terran" / "Goliath" / "Goliath.m3",
        feet=(Foot(bone="Bone Foot L", tag="Left"), Foot(bone="Bone Foot R", tag="Right")),
        dust=(1.25, 1.5),
        splash=(1.25, 1.5),
        ripple=(1.0, 1.0),
        sound=HEAVY,
    ),
    FootfallUnit(
        unit="Queen",
        entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\zerg\queen\queen.m3",
        target=Path("Assets") / "Units" / "Zerg" / "Queen" / "Queen.m3",
        # Six legs: the lower segment of each pelvis leg chain.
        feet=tuple(
            Foot(bone=bone, tag=f"{i:02d}")
            for i, bone in enumerate(
                ("Bone03", "Bone07", "Bone11", "Bone03(mirrored)", "Bone07(mirrored)", "Bone11(mirrored)"), start=1
            )
        ),
        dust=(0.75, 0.9),
        splash=(0.75, 0.9),
        ripple=(0.7, 0.7),
        sound=LIGHT,
    ),
    # Landed Alt+4 hero Viking (operator 2026-11-18): the Goliath's thump,
    # dust, splash and ripple, louder (Thor_Land layered) and sized x2 for
    # its feet (model 0.85 x actor 3 = 2.55 vs the Goliath's 1.4). Its stock Ref_Hardpoint
    # Left/Right are on the arms, so the feet are indexed. Foot bones: the
    # lowest point of each leg in Walk (Bone_Box30 0.077, Bone_Box42 0.075);
    # Walk comes from the m3 (VikingAssault_SwarmAnims.m3a: Stand Dance only).
    FootfallUnit(
        unit="VikingHero",
        entry=r"mods\liberty.sc2mod\base.sc2assets\assets\units\terran\vikingassault\vikingassault.m3",
        target=Path("Assets") / "Units" / "Terran" / "VikingAssault" / "VikingAssault.m3",
        feet=(Foot(bone="Bone_Box30", tag="01"), Foot(bone="Bone_Box42", tag="02")),
        dust=(2.5, 3.0),
        splash=(2.5, 3.0),
        ripple=(2.0, 2.0),
        sound=HEAVIER,
        model="VikingAssault",
        actors=("SCOBAVikingHeroAssault",),
        thumps=("Thor_Land",),
    ),
)


def event_name(index: int) -> str:
    return f"ScobaFoot{index + 1}"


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


def add_points(model: m3.MODL, feet: tuple[Foot, ...]) -> list[tuple[str, int]]:
    """Each point gets its own zero-offset bone under the foot bone.

    Stock models attach every Ref_ point to a bone of the same name (the
    Colossus Ref_Hardpoint 01..04 bones are children of its leg bones); a
    point on a plain skin bone is not picked up.
    """
    bones = [b.name for b in model.bones]
    have = {a.name for a in model.attachmentPoints} | set(bones)
    template = template_bone(model)
    next_id = max(anim_ids(model)) + 1
    added: list[tuple[str, int]] = []
    for foot in feet:
        if foot.point in have:
            raise HasPoint(foot.point)
        parent = bones.index(foot.bone)
        bone = clone(template)
        bone.name = foot.point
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
        point.name = foot.point
        point.boneIndex = index
        model.attachmentPoints.append(point)
        model.attachmentPointAddons.append(NO_ADDON)
        added.append((foot.point, index))
    return added


def contacts(source: Path, spec: FootfallUnit) -> list[list[float]]:
    """Per foot: contact times (seconds) in the walk clip, measured."""
    measured = m3_footfalls.footfalls(source, spec.clip, [f.bone for f in spec.feet])
    out = [[round(ms / 1000.0, 3) for ms in measured[f.bone]] for f in spec.feet]
    for foot, times in zip(spec.feet, out, strict=True):
        if not times:
            raise NoContact(spec.unit, foot.bone, spec.clip)
    return out


# --- XML ---------------------------------------------------------------------


def scale_xml(lo: float, hi: float) -> str:
    return (
        f'        <ScaleMax value="{hi:.6f},{hi:.6f},{hi:.6f}"/>\n'
        f'        <ScaleMin value="{lo:.6f},{lo:.6f},{lo:.6f}"/>\n'
    )


def model_events_xml(spec: FootfallUnit, times: list[list[float]]) -> str:
    out = ""
    for i, foot_times in enumerate(times):
        for t in foot_times:
            out += (
                "        <Events>\n"
                f'            <Anim value="{spec.clip}"/>\n'
                f'            <Name value="{event_name(i)}"/>\n'
                '            <Type value="Custom"/>\n'
                f'            <Time value="{t:.6f}"/>\n'
                "        </Events>\n"
            )
    return out


def fx_models_xml(spec: FootfallUnit) -> str:
    u = spec.unit
    return (
        f'    <CModel id="{u}FootDust" parent="JumpLandDust" Race="Other">\n'
        '        <Model value="Assets\\Effects\\Other\\JumpLandDust\\JumpLandDust.m3"/>\n'
        + scale_xml(*spec.dust)
        + "    </CModel>\n"
        f'    <CModel id="{u}FootSplash" parent="WaterSplashLarge">\n'
        '        <Model value="Assets\\Doodads\\WaterSplashLarge\\WaterSplashLarge.m3"/>\n'
        + scale_xml(*spec.splash)
        + "    </CModel>\n"
        f'    <CModel id="{u}FootRipple" parent="WaterRippleMedium">\n'
        '        <Model value="Assets\\Doodads\\WaterRippleLarge\\WaterRippleLarge.m3"/>\n'
        + scale_xml(*spec.ripple)
        + "    </CModel>\n"
    )


def sound_xml(spec: FootfallUnit) -> str:
    s = spec.sound
    assets = "".join(f'        <AssetArray File="{f}" FacialGroup=""/>\n' for f in s.files)
    return (
        f'    <CSound id="{spec.unit}Footstep" parent="Spell">\n' + assets + '        <Category value="Combat"/>\n'
        f'        <Pitch value="{s.pitch[0]:.6f},{s.pitch[1]:.6f}"/>\n'
        f'        <Volume value="{s.volume[0]:.6f},{s.volume[1]:.6f}"/>\n'
        "    </CSound>\n"
    )


def filters_xml(spec: FootfallUnit) -> str:
    out = ""
    for foot in spec.feet:
        if foot.tag in ("Left", "Right"):
            continue
        out += (
            f'    <CAttachMethodFilter id="{foot.filter_id(spec.unit)}">\n'
            f'        <Keys Keyword="Hardpoint" Index="{int(foot.tag)}"/>\n'
            "    </CAttachMethodFilter>\n"
        )
    return out


def site_op(spec: FootfallUnit, i: int) -> str:
    return f"SOpAttachScoba{spec.unit}Foot{i + 1}"


def fx_actors_xml(spec: FootfallUnit) -> str:
    u = spec.unit
    out = ""
    for i, foot in enumerate(spec.feet):
        op = site_op(spec, i)
        out += (
            f'    <CActorSiteOpAttach id="{op}">\n'
            f'        <AttachQuery Methods="{foot.filter_id(u)}"/>\n'
            '        <HoldPosition value="1"/>\n'
            '        <HoldRotation value="1"/>\n'
            "    </CActorSiteOpAttach>\n"
        )
        for kind in ("Dust", "Splash", "Ripple"):
            out += (
                f'    <CActorModel id="{u}Foot{kind}{i + 1}" parent="ModelAnimationStyleOneShotUNIT">\n'
                f'        <Model value="{u}Foot{kind}"/>\n'
                f'        <HostSiteOps Ops="{op} {DROP_OP}"/>\n'
                "    </CActorModel>\n"
            )
        out += (
            f'    <CActorSound id="{u}FootSound{i + 1}" parent="SoundOneShot">\n'
            f'        <Sound value="{u}Footstep"/>\n'
            f'        <HostSiteOps Ops="{op} {DROP_OP}"/>\n'
            "    </CActorSound>\n"
        )
        for k, sound in enumerate(spec.thumps):
            out += (
                f'    <CActorSound id="{u}FootThump{k + 1}_{i + 1}" parent="SoundOneShot">\n'
                f'        <Sound value="{sound}"/>\n'
                f'        <HostSiteOps Ops="{op} {DROP_OP}"/>\n'
                "    </CActorSound>\n"
            )
    return out


def unit_on_xml(spec: FootfallUnit, actor: str) -> str:
    """Splash in water, dust on dry ground (ScobaFootGround 2 / 1, set by
    the script; 0 when the effects are off). Sound, thumps and ripples need
    ScobaFootFx 1 (the script sets it per unit from its stomp config,
    systems/stomp.galaxy, gf_StompConfig lp_fx)."""
    u = spec.unit
    out = f'        <On Terms="ActorCreation" Send="StatusSet {STATUS} {GROUND_OFF}"/>\n'
    out += f'        <On Terms="ActorCreation" Send="StatusSet {FX_STATUS} 0"/>\n'
    # Engine ripples off (stock Queen activates them on birth): the script's
    # ripples, which check water above the ground, are the only ones.
    out += '        <On Terms="ActorCreation" Send="TerrainSquibDeactivate"/>\n'
    out += f'        <On Terms="UnitBirth.{actor}" Send="TerrainSquibDeactivate"/>\n'
    # One IsStatus per event: the engine dropped events with two at map load
    # ("Has event without a triggering message", every run since 2026-11-18
    # 15:36; no dust or splash). The ground status holds both conditions.
    on = f"IsStatus {FX_STATUS} 1"
    for i in range(len(spec.feet)):
        foot = f"ModelEvent; ModelEventName {event_name(i)}"
        ev = f"{foot}; {on}"
        out += (
            f'        <On Terms="{foot}; IsStatus {STATUS} {GROUND_WET}" Send="Create {u}FootSplash{i + 1}"/>\n'
            f'        <On Terms="{foot}; IsStatus {STATUS} {GROUND_DRY}" Send="Create {u}FootDust{i + 1}"/>\n'
            f'        <On Terms="{ev}" Send="Create {u}FootSound{i + 1}"/>\n'
            f'        <On Terms="Signal.*.{RIPPLE_SIGNAL}; {on}" Send="Create {u}FootRipple{i + 1}"/>\n'
        )
        for k in range(len(spec.thumps)):
            out += f'        <On Terms="{ev}" Send="Create {u}FootThump{k + 1}_{i + 1}"/>\n'
    return out


def merge_block(text: str, tag: str, ident: str, inner: str) -> str:
    """Add inner to the <tag id="ident"> block, or append a new block."""
    pattern = re.compile(r"(<" + tag + r' id="' + re.escape(ident) + r'"[^>]*?)(/>|>(.*?)</' + tag + r">)", re.DOTALL)
    match = pattern.search(text)
    if match is None:
        return text.replace("</Catalog>", f'    <{tag} id="{ident}">\n{inner}    </{tag}>\n</Catalog>', 1)
    if match.group(2) == "/>":
        block = f"{match.group(1)}>\n{inner}    </{tag}>"
    else:
        block = f"{match.group(1)}>{match.group(3).rstrip()}\n{inner}    </{tag}>"
    return text[: match.start()] + block + text[match.end() :]


def catalog(path: Path) -> str:
    if path.exists():
        return path.read_text(encoding="utf-8")
    return '<?xml version="1.0" encoding="us-ascii"?>\n<Catalog>\n</Catalog>\n'


def append(text: str, entries: str) -> str:
    if "</Catalog>" not in text:
        raise NoCatalogEnd
    return text.replace("</Catalog>", entries + "</Catalog>", 1)


def write_data(root: Path, spec: FootfallUnit, times: list[list[float]]) -> None:
    data = root / "Base.SC2Data" / "GameData"
    models = data / "ModelData.xml"
    text = merge_block(catalog(models), "CModel", spec.model_id, model_events_xml(spec, times))
    models.write_text(append(text, fx_models_xml(spec)), encoding="utf-8")
    sounds = data / "SoundData.xml"
    sounds.write_text(append(catalog(sounds), sound_xml(spec)), encoding="utf-8")
    filters = filters_xml(spec)
    if filters:
        methods = data / "AttachMethodData.xml"
        methods.write_text(append(catalog(methods), filters), encoding="utf-8")
    actors = data / "ActorData.xml"
    text = catalog(actors)
    for actor in spec.actor_ids:
        text = merge_block(text, "CActorUnit", actor, unit_on_xml(spec, actor))
    actors.write_text(append(text, fx_actors_xml(spec)), encoding="utf-8")


# --- build -------------------------------------------------------------------


def generate_unit(root: Path, spec: FootfallUnit, temp_root: Path) -> None:
    source = extract_model(spec.entry, temp_root)
    model = m3.loadModel(str(source))
    print(f"{spec.unit}: attach points {add_points(model, spec.feet)}")
    target = root / spec.target
    target.parent.mkdir(parents=True, exist_ok=True)
    m3.saveAndInvalidateModel(model, str(target))
    times = contacts(source, spec)
    print(f"{spec.unit}: contacts {times}")
    write_data(root, spec, times)


def generate(root: Path, force: bool) -> None:
    marker = root / MARKER
    if marker.exists() and not force and marker.read_text() == MARKER_VERSION:
        return
    if marker.exists():
        raise AlreadyGenerated(root)
    extract_root().mkdir(parents=True, exist_ok=True)
    temp_root = Path(tempfile.mkdtemp(prefix="footfall-", dir=extract_root()))
    try:
        for spec in FOOTFALL_UNITS:
            generate_unit(root, spec, temp_root)
        marker.write_text(MARKER_VERSION)
    finally:
        shutil.rmtree(temp_root)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--map", type=Path, required=True)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    generate(args.map.resolve(), args.force)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
