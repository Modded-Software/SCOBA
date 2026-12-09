"""The footfall effects written into the map (the table and the model work: footfall/fx.py).

Shared, once for every size and foot index (write_shared): the effect
models, the sounds, the attach filters, the site ops and the effect actors.
Per unit (generate_unit): the model copy with its attach points, the
footstep events on its model and the events of its actors. generate() is
the build step; it also writes the footfall report beside the map.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path

import workpaths
from footfall import m3_footfalls, points
from footfall.fx import (
    ACTOR_PREFIX,
    DROP_OP,
    FOOTFALL_UNITS,
    FX_STATUS,
    GROUND_DRY,
    GROUND_OFF,
    GROUND_WET,
    KINDS,
    REPORT,
    RIPPLE_SIGNAL,
    SIZES,
    STATUS,
    FootfallUnit,
    FootSize,
    FootStep,
    add_points,
    event_name,
    filter_id,
    foot_count,
    foot_index,
    report_text,
    site_op,
    steps,
)
from mapbuild import document, reports
from mapgen.unitscale import pace
from skillsheet.stack import load
from vendor.m3addon import m3

# The stock models of FOOTFALL_UNITS (mapbuild/stock.py).
STOCK = tuple(
    dict.fromkeys(e for spec in FOOTFALL_UNITS for e in (spec.entry, spec.anims) if e is not None)
)  # once each (Mitosaurus A/B/C share one model)


class NoCatalogEnd(ValueError):
    def __init__(self) -> None:
        super().__init__("catalog has no </Catalog>")


# --- XML: shared -------------------------------------------------------------


def scale_xml(lo: float, hi: float) -> str:
    return (
        f'        <ScaleMax value="{hi:.6f},{hi:.6f},{hi:.6f}"/>\n'
        f'        <ScaleMin value="{lo:.6f},{lo:.6f},{lo:.6f}"/>\n'
    )


def fx_models_xml(size: FootSize) -> str:
    return (
        f'    <CModel id="{size.model_id("Dust")}" parent="JumpLandDust" Race="Other">\n'
        '        <Model value="Assets\\Effects\\Other\\JumpLandDust\\JumpLandDust.m3"/>\n'
        + scale_xml(*size.dust)
        + "    </CModel>\n"
        f'    <CModel id="{size.model_id("Splash")}" parent="WaterSplashLarge">\n'
        '        <Model value="Assets\\Doodads\\WaterSplashLarge\\WaterSplashLarge.m3"/>\n'
        + scale_xml(*size.splash)
        + "    </CModel>\n"
        f'    <CModel id="{size.model_id("Ripple")}" parent="WaterRippleMedium">\n'
        '        <Model value="Assets\\Doodads\\WaterRippleLarge\\WaterRippleLarge.m3"/>\n'
        + scale_xml(*size.ripple)
        + "    </CModel>\n"
    )


def sound_xml(size: FootSize) -> str:
    out = ""
    for layer, s in enumerate(size.sounds):
        assets = "".join(f'        <AssetArray File="{f}" FacialGroup=""/>\n' for f in s.files)
        out += (
            f'    <CSound id="{size.sound_id(layer)}" parent="Spell">\n'
            + assets
            + '        <Category value="Combat"/>\n'
            f'        <Pitch value="{s.pitch[0]:.6f},{s.pitch[1]:.6f}"/>\n'
            f'        <Volume value="{s.volume[0]:.6f},{s.volume[1]:.6f}"/>\n'
            "    </CSound>\n"
        )
    return out


def filters_xml(feet: int) -> str:
    """One index filter per foot index, shared by every unit and size."""
    out = ""
    for i in range(feet):
        out += (
            f'    <CAttachMethodFilter id="{filter_id(i)}">\n'
            f'        <Keys Keyword="Hardpoint" Index="{foot_index(i)}"/>\n'
            "    </CAttachMethodFilter>\n"
        )
    return out


def site_ops_xml(feet: int) -> str:
    """One site op per foot index, shared by every unit and size."""
    out = ""
    for i in range(feet):
        out += (
            f'    <CActorSiteOpAttach id="{site_op(i)}">\n'
            f'        <AttachQuery Methods="{filter_id(i)}"/>\n'
            '        <HoldPosition value="1"/>\n'
            '        <HoldRotation value="1"/>\n'
            "    </CActorSiteOpAttach>\n"
        )
    return out


def fx_actors_xml(size: FootSize, feet: int) -> str:
    """The effect actors of one size, for `feet` foot indices."""
    out = ""
    for i in range(feet):
        ops = f"{site_op(i)} {DROP_OP}"
        for kind in KINDS:
            out += (
                f'    <CActorModel id="{size.actor_id(kind, i)}" parent="ModelAnimationStyleOneShotUNIT">\n'
                f'        <Model value="{size.model_id(kind)}"/>\n'
                f'        <HostSiteOps Ops="{ops}"/>\n'
                "    </CActorModel>\n"
            )
        for layer in range(len(size.sounds)):
            out += (
                f'    <CActorSound id="{size.sound_actor_id(layer, i)}" parent="SoundOneShot">\n'
                f'        <Sound value="{size.sound_id(layer)}"/>\n'
                f'        <HostSiteOps Ops="{ops}"/>\n'
                "    </CActorSound>\n"
            )
    return out


# --- XML: per unit -------------------------------------------------------------


def event_anim(clip: str) -> str:
    """A clip name as CModel Events name it: its tokens joined by commas, the
    action first (stock: Stand,Cover,02 for the clip Stand Cover 02). Clip
    Cover Walk: Walk,Cover (crushtest/20261209-165015: "Cover Walk" fired no event)."""
    tokens = clip.split()
    action = [t for t in tokens if t == "Walk"]
    return ",".join(action + [t for t in tokens if t != "Walk"])


def model_events_xml(spec: FootfallUnit, times: list[list[float]]) -> str:
    out = ""
    for i, foot_times in enumerate(times):
        for t in foot_times:
            out += (
                "        <Events>\n"
                f'            <Anim value="{event_anim(spec.clip)}"/>\n'
                f'            <Name value="{event_name(i)}"/>\n'
                '            <Type value="Custom"/>\n'
                f'            <Time value="{t:.6f}"/>\n'
                "        </Events>\n"
            )
    return out


def unit_on_xml(spec: FootfallUnit, actor: str) -> str:
    """Splash in water, dust on dry ground (ScobaFootGround 2 / 1, set by
    the script; 0 when the effects are off). Sounds and ripples need
    ScobaFootFx 1 (the script sets it per unit from its stomp config,
    systems/stomp.galaxy, gf_StompConfig lp_fx)."""
    size = spec.size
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
            f'        <On Terms="{foot}; IsStatus {STATUS} {GROUND_WET}" Send="Create {size.actor_id("Splash", i)}"/>\n'
            f'        <On Terms="{foot}; IsStatus {STATUS} {GROUND_DRY}" Send="Create {size.actor_id("Dust", i)}"/>\n'
        )
        for layer in range(len(size.sounds)):
            out += f'        <On Terms="{ev}" Send="Create {size.sound_actor_id(layer, i)}"/>\n'
        out += f'        <On Terms="Signal.*.{RIPPLE_SIGNAL}; {on}" Send="Create {size.actor_id("Ripple", i)}"/>\n'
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


def append(text: str, entries: str) -> str:
    if "</Catalog>" not in text:
        raise NoCatalogEnd
    return text.replace("</Catalog>", entries + "</Catalog>", 1)


DATA = Path("Base.SC2Data") / "GameData"


def append_to(root: Path, catalog: str, entries: str) -> None:
    name = str(DATA / catalog)
    document.write(root, name, append(document.read_catalog(root, name), entries))


def write_shared(root: Path, feet: int) -> None:
    """The effect sets of every size, for `feet` foot indices: once per map."""
    append_to(root, "ModelData.xml", "".join(fx_models_xml(size) for size in SIZES))
    append_to(root, "SoundData.xml", "".join(sound_xml(size) for size in SIZES))
    append_to(root, "AttachMethodData.xml", filters_xml(feet))
    append_to(root, "ActorData.xml", site_ops_xml(feet) + "".join(fx_actors_xml(size, feet) for size in SIZES))


def write_unit(root: Path, spec: FootfallUnit, times: list[list[float]]) -> None:
    """One unit's footstep events and the events of its actors."""
    models = str(DATA / "ModelData.xml")
    text = merge_block(document.read_catalog(root, models), "CModel", spec.model_id, model_events_xml(spec, times))
    document.write(root, models, text)
    actors = str(DATA / "ActorData.xml")
    text = document.read_catalog(root, actors)
    for actor in spec.actor_ids:
        text = merge_block(text, "CActorUnit", actor, unit_on_xml(spec, actor))
    document.write(root, actors, text)


# --- build -------------------------------------------------------------------


def generate_unit(
    root: Path, spec: FootfallUnit, source: Path, anims: Path | None = None
) -> tuple[list[FootStep], float]:
    """One unit's model copy and data; `source` is its extracted stock model,
    `anims` the extracted file of its clips when the row names one.

    Returns its measured feet and the length of its walk clip in seconds.
    """
    model = m3.loadModel(str(source))
    moves = model if anims is None else m3.loadModel(str(anims))
    start, end = m3_footfalls.clip_span(moves, spec.clip)
    print(f"{spec.unit}: attach points {add_points(model, spec.feet)}")
    target = root / spec.target
    target.parent.mkdir(parents=True, exist_ok=True)
    m3.saveAndInvalidateModel(model, str(target))
    found = steps(source, spec, anims)
    times = [list(step.times) for step in found]
    print(f"{spec.unit}: {spec.size.name} contacts {times} sides {[step.side for step in found]}")
    write_unit(root, spec, times)
    return found, (end - start) / 1000.0


def foot_rows(root: Path, found: Mapping[str, list[FootStep]], clips: Mapping[str, float]) -> list[points.FootRow]:
    """Every unit type's feet at the actor's drawn scale in the map `root`."""
    extract = workpaths.path("SC2RES") / "extract"
    actors, models = load(extract, root, "actor"), load(extract, root, "model")
    out: list[points.FootRow] = []
    for spec in FOOTFALL_UNITS:
        actor = spec.actor_ids[0]
        scale = pace.drawn_scale(actors, models, actor)
        sides = [(step.side, step.along) for step in found[spec.unit]]
        walk = pace.read(actors, models, actor)
        if walk is None:
            raise NoWalkPace(spec.unit, actor)
        clip = clips[spec.unit]
        times = tuple(step.times for step in found[spec.unit])
        row_walk = points.Walk(times=times, clip=clip, pace_k=walk.k, time_scale=walk.global_scale)
        prefix = f"{ACTOR_PREFIX}{spec.size.name}"
        out.extend(points.row(unit, prefix, sides, scale, row_walk) for unit in spec.unit_types)
    return out


class NoWalkPace(ValueError):
    """A footfall unit's actor has no WalkAnimMoveSpeed: the script cannot clock its feet."""

    def __init__(self, unit: str, actor: str) -> None:
        super().__init__(f"{unit}: actor {actor} has no walk pace; the footfall clock needs one")


def generate(root: Path, stock: Mapping[str, Path]) -> None:
    """Every footfall unit into the map `root`, from the extracted `stock` (STOCK).

    It appends to the catalogs: the build runs it once on a fresh copy.
    """
    write_shared(root, foot_count())
    made = {
        spec.unit: generate_unit(root, spec, stock[spec.entry], None if spec.anims is None else stock[spec.anims])
        for spec in FOOTFALL_UNITS
    }
    found = {unit: feet for unit, (feet, _clip) in made.items()}
    reports.write(root, REPORT, report_text(found, {unit: clip for unit, (_feet, clip) in made.items()}))
    rows = foot_rows(root, found, {unit: clip for unit, (_feet, clip) in made.items()})
    print(f"foot points: {[(r.unit, r.places, r.times, r.clip, r.pace_k) for r in rows]}")
    (root / points.DATA_FILE).write_text(points.galaxy(rows), encoding="utf-8")
