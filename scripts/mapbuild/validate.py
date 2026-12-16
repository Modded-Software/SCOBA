"""The validate layer (SPEC-BUILD 3.2): the checks of the staged map.

This file is the order of the checks. The checks are in their own modules:
scripts/mapgen/checks/ and the modules named below. A failed check ends
the build with its reason.
"""

from __future__ import annotations

from flora.build import check_flora
from hdtex.sc2.check import check_hd_textures
from heroanim.validate import check_heroes, load_heroes
from hitvolumes.drop_path_check import check as check_drop_path
from hitvolumes.validate_intro import animation_actor_problems, intro_problems
from hitvolumes.validate_pod_actor import check_pod_actor
from input_gate_check import gated as check_input_gate
from jumpanim.validate import check_jump
from mapgen.base_mode import check_script as check_base_mode
from mapgen.checks.animation import check_animation_names
from mapgen.checks.hero_data import GAMEPLAY_ACTORS, check_hero_data
from mapgen.checks.report import fail, fail_all, galaxy_text
from mapgen.checks.script import check_script
from mapgen.checks.structure import check_structure
from mapgen.checks.upgrade_data import check as check_upgrade_data
from mapgen.checks.upgrades import check as check_upgrades
from mapgen.cinematic_expansion import check as check_cinematic_expansion
from mapgen.footprints.build import check_scaled_footprints
from mapgen.hero_arrow import check as check_hero_arrow
from mapgen.hero_save import check as check_hero_save
from mapgen.hurt_textures import check as check_hurt_textures
from mapgen.key_caps import check as check_key_caps
from mapgen.loading_screen import check as check_loading_screen
from mapgen.melee_map import check as check_melee_map
from mapgen.minimap_border import check as check_minimap_border
from mapgen.player_slots import check as check_player_slots
from mapgen.player_slots import check_script as check_roster_script
from mapgen.radial_arc import check as check_radial_arc
from mapgen.reload_icon import check as check_reload_icon
from mapgen.resources.build import check as check_resources
from mapgen.squad_attack_status import check as check_squad_attack_status
from mapgen.wasd_hotkeys import check as check_wasd_hotkeys
from mapgen.zone_flag import check as check_zone_flag
from validate_assets import (
    check_actor_events,
    check_control_icons,
    check_footfall_fx,
    check_skybox_flip,
    check_stamp,
)
from validate_slow_deaths import check_slow_deaths

from .pipeline import BuildContext, switched_off
from .world import flora_inputs, placed


def structure(ctx: BuildContext) -> None:
    """The components and their sizes; then the whole map script, once, for the checks after."""
    # The switch of the finish layer's engine ground step (layers.py).
    check_structure(ctx.map_dir, ground_baked=not switched_off("SYNC_HEIGHT"), offset=ctx.ground_offset)
    ctx.script = galaxy_text(ctx.map_dir)


def data(ctx: BuildContext) -> None:
    """The game data and the assets it names."""
    map_dir = ctx.map_dir
    check_hero_data(map_dir)
    check_control_icons(map_dir)
    check_skybox_flip(map_dir)
    check_footfall_fx(map_dir)
    check_actor_events(map_dir)
    fail_all(check_squad_attack_status(map_dir))
    fail_all(check_wasd_hotkeys(map_dir))


def models(ctx: BuildContext) -> None:
    """The made models and their clips."""
    map_dir, script = ctx.map_dir, ctx.script
    heroes = load_heroes(map_dir, fail)
    check_animation_names(heroes, script)
    fail_all(animation_actor_problems(map_dir, GAMEPLAY_ACTORS))
    check_jump(map_dir, heroes, script)
    check_heroes(heroes, script, fail)
    check_slow_deaths(map_dir)
    fail_all(check_pod_actor(map_dir))


def hd_textures(ctx: BuildContext) -> None:
    check_hd_textures(ctx.map_dir)


def world(ctx: BuildContext) -> None:
    """What is placed on the map, and the script parts that go with it."""
    map_dir, script = ctx.map_dir, ctx.script
    fail_all(check_scaled_footprints(map_dir))
    fail_all(check_player_slots(map_dir))
    fail_all(check_melee_map(map_dir))
    fail_all(check_resources(map_dir, placed(ctx)))
    fail_all(check_zone_flag(map_dir))
    fail_all(check_reload_icon(map_dir))
    fail_all(check_hero_arrow(map_dir))
    fail_all(check_minimap_border(map_dir))
    fail_all(check_hurt_textures(map_dir))
    fail_all(check_radial_arc(map_dir))
    fail_all(check_key_caps(map_dir))
    fail_all(check_roster_script(script))
    fail_all(check_base_mode(script))
    fail_all(check_input_gate(script))
    fail_all(check_drop_path(map_dir))
    fail_all(check_loading_screen(map_dir))


def flora(ctx: BuildContext) -> None:
    # The switch of the world layer's flora step (layers.py): no flora to check.
    if not switched_off("FLORA"):
        fail_all(check_flora(ctx.map_dir, ctx.ground_offset, flora_inputs(ctx)))


def features(ctx: BuildContext) -> None:
    """The map script and the features with a check of their own."""
    map_dir = ctx.map_dir
    check_script(map_dir, ctx.script)
    fail_all(check_cinematic_expansion(map_dir, ctx.ground_offset, placed(ctx), ctx.cine_grass))
    fail_all(check_hero_save(map_dir))
    fail_all(check_upgrades(map_dir))
    fail_all(check_upgrade_data(map_dir))
    fail_all(intro_problems(map_dir))


def stamp(ctx: BuildContext) -> None:
    check_stamp(ctx.map_dir)
