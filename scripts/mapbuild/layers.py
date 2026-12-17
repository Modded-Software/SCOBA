"""The layers of the map build and their steps, in order (SPEC-BUILD 3.2).

This file is the one place of the build order (R-BLD-2). A step module
holds what its step does; why a step stands where it stands is said here.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Mapping
from pathlib import Path

import footfall.build
import hdtex.sc2.model_backfaces
from flora.lift import lift_doodads, sink_trees
from hdtex.sc2.game import package_map as package_hd_textures
from heroanim import assets as hero_assets
from mapgen import footprint_splat, skybox_flip, slow_death_assets
from mapgen.attack_cooldown_link import apply as apply_attack_cooldown_link
from mapgen.bootstrap_galaxy import write_bootstrap
from mapgen.cine_dot import apply as apply_cine_dot
from mapgen.cinematic_expansion import clear as cine_clear
from mapgen.doodad_occlusion import disable_doodad_occlusion, disable_unit_silhouettes
from mapgen.footprints.build import apply_scaled_footprints
from mapgen.hero_arrow import apply as apply_hero_arrow
from mapgen.hurt_textures import apply as apply_hurt_textures
from mapgen.key_caps import apply as apply_key_caps
from mapgen.melee_map import apply as apply_melee_map
from mapgen.minimap_border import apply as apply_minimap_border
from mapgen.player_slots import apply as apply_player_slots
from mapgen.props_expand import expand_props
from mapgen.radial_arc import apply as apply_radial_arc
from mapgen.reload_icon import apply as apply_reload_icon
from mapgen.rimfalls.build import apply_rim_falls
from mapgen.spore_scale import scale_psi_destroyer, scale_spores, slow_psi_destroyer_animations
from mapgen.squad_attack_status import apply as apply_squad_attack_status
from mapgen.strip_gui_triggers import strip_triggers
from mapgen.unitscale.apply import apply as apply_unit_scale
from mapgen.wasd_hotkeys import apply as apply_wasd_hotkeys
from mapgen.water_splashes import apply as apply_water_splashes
from mapgen.waterfeatures.build import apply_water_features
from mapgen.zone_flag import apply as apply_zone_flag
from terrain import sync_height

from . import package, publish, source, stock, terrain, validate, world
from .audio import import_audio
from .pipeline import BuildContext, Layer, Pipeline, Step
from .terrain_grid import expand_fluff, expand_texture_masks, expand_vertcol, expand_water

Action = Callable[[BuildContext], object]
StockGenerator = Callable[[Path, Mapping[str, Path]], object]

# The model generators of the assets layer. Each names the stock models it
# reads (its STOCK); the stock step extracts them all at once.
GENERATORS = (
    hero_assets,
    slow_death_assets,
    skybox_flip,
    footfall.build,
    footprint_splat,
    hdtex.sc2.model_backfaces,
)
STOCK_ENTRIES = tuple(entry for module in GENERATORS for entry in module.STOCK)


def on_map(function: Callable[[Path], object]) -> Action:
    """A step that works on the staging folder alone."""
    return lambda ctx: function(ctx.map_dir)


def on_ground(function: Callable[[Path, float], object]) -> Action:
    """A step on the staging folder that reads the ground: it gets the calibrated offset."""
    return lambda ctx: function(ctx.map_dir, ctx.ground_offset)


def from_stock(generate: StockGenerator) -> Action:
    """A model generator: the staging folder and the extracted stock models."""
    return lambda ctx: generate(ctx.map_dir, ctx.stock)


def doubled(function: Callable[[Path, Path], object], name: str) -> Action:
    """A terrain step: the source component `name` into the staging folder, doubled."""
    return lambda ctx: function(ctx.source / name, ctx.map_dir / name)


def component(title: str, function: Callable[[Path, Path], object], name: str) -> Step:
    """A terrain step on one component: reads it from the source, writes it to the map."""
    return Step(title, doubled(function, name), reads=(f"src:{name}",), writes=(f"map:{name}",))


def report(name: str) -> str:
    """The declaration of a report beside the map (mapbuild/reports.py)."""
    return f"rep:{name}"


# File patterns of the step declarations (mapbuild/access.py). `*` crosses `/`.
GAME_DATA = "map:Base.SC2Data/GameData/"
ACTORS = GAME_DATA + "ActorData.xml"
MODELS = GAME_DATA + "ModelData.xml"
UNITS = GAME_DATA + "UnitData.xml"
FOOTPRINTS = GAME_DATA + "FootprintData.xml"
WATER = GAME_DATA + "WaterData.xml"
CATALOGS = GAME_DATA + "*"
ASSET_FILES = "map:Assets/*"
SCRIPT_DATA = "map:scripts/app/data/"
LOCALES = ("map:*.SC2Data", "map:*.SC2Data/LocalizedData", "map:.", "map:Base.SC2Data")
OBJECTS = "map:Objects"
PRELOAD = "map:Preload.xml"
# What a ground reader reads (flora/terrain.py, terrain/ground.py).
GROUND = ("map:t3HeightMap", "map:t3Terrain.xml", "map:t3Water", "map:t3CellFlags", "map:Regions", WATER)
EVERYTHING = ("map:*", "src:*")


def cell_attributes(ctx: BuildContext) -> None:
    for path in sorted(ctx.source.glob("CellAttribute_*")):
        terrain.expand_cell_attributes(path, ctx.map_dir / path.name)


def drop_sync_height(ctx: BuildContext) -> None:
    # The 128 map's engine ground is no 256 ground: the finish layer bakes it new.
    (ctx.map_dir / "t3SyncHeightMap").unlink(missing_ok=True)


SOURCE = Layer(
    "source",
    "Copy the source map",
    (
        Step("bootstrap include", source.check_bootstrap, reads=("src:MapScript.galaxy",)),
        Step("copy", source.copy_source, reads=("src:*",), writes=("map:*",)),
    ),
)

TERRAIN = Layer(
    "terrain",
    "Double the terrain to 256",
    (
        Step("engine ground out", drop_sync_height, writes=("map:t3SyncHeightMap",)),
        component("map info", terrain.expand_mapinfo, "MapInfo"),
        # The loading screen text of every locale (REQ-LOADING-SCREEN R-LOAD-7).
        Step(
            "document header",
            on_map(terrain.expand_document_header),
            reads=("map:*.SC2Data/LocalizedData/GameStrings.txt",),
            writes=("map:DocumentHeader",),
        ),
        Step("player slots", on_map(apply_player_slots), writes=("map:Attributes", "map:MapInfo")),
        component("terrain xml", terrain.expand_terrain_xml, "t3Terrain.xml"),
        component("height map", terrain.expand_heightmap, "t3HeightMap"),
        component("cell flags", terrain.expand_cell_flags, "t3CellFlags"),
        Step(
            "cell attributes", cell_attributes, reads=("src:.", "src:CellAttribute_*"), writes=("map:CellAttribute_*",)
        ),
        component("cliff levels", terrain.expand_cliff_level, "t3SyncCliffLevel"),
        component("texture info", terrain.expand_sync_texture_info, "t3SyncTextureInfo"),
        component("texture masks", expand_texture_masks, "t3TextureMasks"),
        component("vertex colours", expand_vertcol, "t3VertCol"),
        component("fluff", expand_fluff, "t3FluffDoodad"),
        component("hard tile", shutil.copy2, "t3HardTile"),
        component("water", expand_water, "t3Water"),
        component("objects", terrain.scale_xml_objects, "Objects"),
        component("regions", terrain.scale_xml_regions, "Regions"),
        component("minimap", terrain.expand_minimap, "Minimap.tga"),
        # Last: the editor trees and the height map are doubled and no step
        # has moved them yet. Every ground reader after gets this offset.
        Step("ground calibration", terrain.calibrate_ground, reads=(OBJECTS, "map:t3HeightMap", "map:t3Terrain.xml")),
    ),
)

DATA = Layer(
    "data",
    "Edit the catalogs and the script",
    (
        Step("melee map", on_map(apply_melee_map), reads=("map:Regions",), writes=(OBJECTS, "map:MapInfo")),
        Step("gui triggers", on_map(strip_triggers), writes=("map:Triggers",)),
        Step("bootstrap", on_map(write_bootstrap), writes=("map:MapScript.galaxy",)),
        Step(
            "water splashes",
            on_map(apply_water_splashes),
            switch="WATER_SPLASHES",
            reads=("map:PreloadAssetDB.txt",),
            writes=(ACTORS,),
        ),
        Step("attack cooldown link", on_map(apply_attack_cooldown_link), reads=(GAME_DATA + "WeaponData.xml",)),
        # R-SQUAD-10: the Attack button on every melee unit, shown only while
        # the unit is a driven squad member.
        Step("squad attack status", on_map(apply_squad_attack_status), writes=(UNITS,)),
        # R-SQUAD-18: unit hotkeys off W/A/S/D (scripts/data/wasd_hotkeys.json).
        Step(
            "wasd hotkeys",
            on_map(apply_wasd_hotkeys),
            reads=LOCALES,
            writes=("map:*.SC2Data/LocalizedData/GameHotkeys.txt",),
        ),
        # REQ-UNIT-SCALE: before the scaled footprints, which measure the hall
        # legs at the scale written here.
        Step(
            "unit scale",
            on_map(apply_unit_scale),
            writes=(CATALOGS, "map:Assets/UnitScale/*", report("unit_scale_report.txt")),
        ),
    ),
)

ASSETS = Layer(
    "assets",
    "Make the map's models, textures and sounds",
    (
        # R-CINE-12: the disc texture of the cinematic crosshair's dots.
        Step("cinematic dot", on_map(apply_cine_dot), writes=("map:Ico/ScobaCineDot.dds",)),
        # R-ZONE-10: the flag of the zone markers on the minimap.
        Step("zone flag", on_map(apply_zone_flag), writes=("map:Ico/ScobaZoneFlag.dds",)),
        # R-WPN-2: the magazine icon of the Weapon Reload button.
        Step("reload icon", on_map(apply_reload_icon), writes=("map:Ico/ScobaReloadIcon.dds",)),
        # The minimap hero direction arrow (operator 2026-12-13).
        Step("hero arrow", on_map(apply_hero_arrow), writes=("map:Ico/ScobaHeroArrow.dds",)),
        # The minimap panel border, hollow centre (operator 2026-12-14).
        Step("minimap border", on_map(apply_minimap_border), writes=("map:Ico/ScobaMinimapBorder.dds",)),
        # R-HURT-9: the blood, crack and arc textures of the damage indicators.
        Step("hurt textures", on_map(apply_hurt_textures), writes=("map:Ico/ScobaHurt*.dds",)),
        # R-RAD-7, R-RAD-12: the arcs of the radial menu, one per arc count.
        Step("radial arc", on_map(apply_radial_arc), writes=("map:Ico/ScobaRadialArc*.dds",)),
        # R-RAD-11: the key glyph backgrounds (mapgen/key_caps BACKGROUNDS).
        Step("key caps", on_map(apply_key_caps), writes=("map:Ico/ScobaKey*.dds",)),
        # R-BLD-20: one extraction for the generators below.
        Step("stock models", lambda ctx: stock.extract(ctx, STOCK_ENTRIES)),
        Step("hero rigs", from_stock(hero_assets.generate), writes=(MODELS, ASSET_FILES)),
        Step("slow deaths", from_stock(slow_death_assets.generate), writes=(ASSET_FILES,)),
        Step("skybox flip", from_stock(skybox_flip.generate), writes=(ASSET_FILES,)),
        Step(
            "footfall effects",
            from_stock(footfall.build.generate),
            writes=(
                ACTORS,
                MODELS,
                GAME_DATA + "SoundData.xml",
                GAME_DATA + "AttachMethodData.xml",
                ASSET_FILES,
                report("footfall_report.json"),
                SCRIPT_DATA + "foot_points.galaxy",
            ),
        ),
        # REQ-FLORA-CRUSH 19: the footprint decal, our own textures on the stock splat model.
        Step("footprint splat", from_stock(footprint_splat.generate), writes=(ASSET_FILES,)),
        Step("back faces", from_stock(hdtex.sc2.model_backfaces.generate), writes=(ASSET_FILES,)),
        Step("audio", on_map(import_audio), writes=("map:Assets/Sounds/*",)),
    ),
)

WORLD = Layer(
    "world",
    "Place props, water, resources and flora",
    (
        Step("props", on_map(expand_props), switch="PROPS", writes=(OBJECTS, "map:t3FluffDoodad")),
        # The placed units and doodads at their final scale and height before
        # any step reads them: the water features measure the psi destroyer's
        # pipes at its placed Scale, and the later steps place their doodads
        # at their final height (flora/lift.py).
        Step("psi destroyer scale", on_map(scale_psi_destroyer), writes=(OBJECTS,)),
        Step("doodad lift", on_map(lift_doodads), writes=(OBJECTS,)),
        # REQ-WATER-FEATURES: positions are in 256-map units by now. Before
        # resources, footprints and flora: the step carves the ground they read.
        Step(
            "water features",
            on_ground(apply_water_features),
            switch="WATER_FEATURES",
            reads=GROUND,
            writes=(
                OBJECTS,
                PRELOAD,
                WATER,
                "map:CellAttribute_Pnp",
                "map:t3HeightMap",
                "map:t3TextureMasks",
                report("water_features_report.txt"),
            ),
        ),
        Step("spores", on_map(scale_spores), switch="SPORES", writes=(OBJECTS, GAME_DATA + "MoverData.xml")),
        # R-BASE-31: resource lines first (all trees and units are in place by
        # now), then tree blockers at the fitted tree spots, then flora. The
        # halls and zones go on as a value (ctx.resources).
        Step(
            "resources",
            world.resources,
            reads=GROUND,
            writes=(
                OBJECTS,
                SCRIPT_DATA + "base_sites.galaxy",
                SCRIPT_DATA + "zones.galaxy",
                report("base_sites_report.txt"),
            ),
        ),
        # REQ-RIM-FALLS: after the water features (their pools are kept clear)
        # and the resources (geysers are kept clear, operator 2026-11-20),
        # before footprints and flora: the step cuts the ground they read.
        Step(
            "rim falls",
            on_ground(apply_rim_falls),
            switch="RIM_FALLS",
            reads=GROUND,
            writes=(OBJECTS, PRELOAD, ACTORS, FOOTPRINTS, "map:t3HeightMap", report("rim_falls_report.txt")),
        ),
        # R-INTRO-17: before footprints and flora. Flora plans from the trees
        # and its validator re-plans from the built map, so both see the same
        # trees. The cinematic set (tree clearing + jungle grass) also runs on
        # its own: make cinematic-expansion. The clearing goes before the
        # footprints, the grass after them (the scene reads them). The grass
        # goes on to flora as a value (ctx.cine_grass).
        Step("intro tree clearing", on_map(cine_clear), switch="CINEMATIC_EXPANSION", writes=(OBJECTS,)),
        Step(
            "scaled footprints",
            on_map(apply_scaled_footprints),
            writes=(OBJECTS, PRELOAD, ACTORS, UNITS, FOOTPRINTS, report("footprint_report.txt")),
        ),
        Step(
            "jungle grass",
            world.jungle_grass,
            switch="CINEMATIC_EXPANSION",
            reads=(*GROUND, ACTORS, FOOTPRINTS),
            writes=(OBJECTS, report("cinematic_expansion_report.txt")),
        ),
        Step(
            "flora",
            world.flora,
            switch="FLORA",
            reads=GROUND,
            writes=(
                OBJECTS,
                PRELOAD,
                ACTORS,
                FOOTPRINTS,
                "map:t3TextureMasks",
                SCRIPT_DATA + "flora_crush.galaxy",
                SCRIPT_DATA + "lane_gates.galaxy",
                report("flora_report.txt"),
            ),
        ),
        Step("tree sink", on_map(sink_trees), writes=(OBJECTS,)),
    ),
)

FINISH = Layer(
    "finish",
    "Finish the map: occlusion, HD textures, engine ground",
    (
        # Occlusion goes off after every step that places doodads: a doodad
        # model added later would fade when it hides a unit.
        Step("doodad occlusion off", on_map(disable_doodad_occlusion), reads=(OBJECTS, ACTORS), writes=(MODELS,)),
        Step("unit silhouettes off", on_map(disable_unit_silhouettes), writes=(MODELS,)),
        Step("psi destroyer slowdown", on_map(slow_psi_destroyer_animations), writes=(MODELS,)),
        # The texture store's bakes go in after every step that makes or
        # changes a model or a catalog (R-HD-101). It reads the whole map.
        # `.hd_prior` is the pack's undo record (hdtex/sc2/packaged.py): it
        # travels with the map for the repack tool.
        Step(
            "hd textures",
            on_map(package_hd_textures),
            reads=("map:*",),
            writes=(CATALOGS, ASSET_FILES, "map:.hd_prior"),
        ),
        # Engine ground from the render mesh, last: after every step that
        # carves the height map.
        Step(
            "engine ground",
            lambda ctx: sync_height.bake(ctx.source, ctx.map_dir, ctx.ground_offset),
            switch="SYNC_HEIGHT",
            reads=("src:t3SyncHeightMap", "map:t3HeightMap", "map:t3Terrain.xml"),
            writes=("map:t3SyncHeightMap",),
        ),
    ),
)

PACKAGE = Layer(
    "package",
    "Stamp, line endings, manifest",
    (
        # The stamp first: line endings are the last change to text (R-BLD-12).
        # The stamp digest reads every copied source file.
        Step("stamp", package.write_stamp, reads=("src:*",), writes=("map:" + str(package.STAMP_GALAXY),)),
        Step("line endings", package.normalize_line_endings, writes=("map:*",)),
        Step("stamp file", package.write_stamp_file, writes=("map:" + package.STAMP_FILE,)),
        Step("manifest", package.write_manifest, reads=("map:*",), writes=("map:" + package.MANIFEST,)),
    ),
)

# The validators read the finished map and write nothing in it.
VALIDATE = Layer(
    "validate",
    "Validate the map",
    tuple(
        Step(name, check, reads=EVERYTHING)
        for name, check in (
            ("structure", validate.structure),
            ("data", validate.data),
            ("models", validate.models),
            ("hd textures", validate.hd_textures),
            ("world", validate.world),
            ("flora", validate.flora),
            ("features", validate.features),
            ("stamp", validate.stamp),
        )
    ),
)

PUBLISH = Layer(
    "publish",
    "Publish the built map",
    (
        # The staging folder and its reports become the built map and its reports.
        Step("swap", publish.swap_in, writes=("map:*", "rep:*")),
        Step("stamp record", publish.record_stamp, reads=("map:*",)),
    ),
)

PIPELINE = Pipeline((SOURCE, TERRAIN, DATA, ASSETS, WORLD, FINISH, PACKAGE, VALIDATE, PUBLISH))
