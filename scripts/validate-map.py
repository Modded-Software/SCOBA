#!/usr/bin/env python3
"""Validate an expanded SCOBA map folder before staging.

This file is the entry and the order of the checks. The checks are in their
own modules: scripts/mapgen/checks/ and the modules named below.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from cinematic_expansion import check as check_cinematic_expansion
from flora.build import check_flora
from flora.config import MARKER as FLORA_MARKER
from hdtex.sc2.check import check_hd_textures
from heroanim.validate import check_heroes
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
from mapgen.footprints.build import check_scaled_footprints
from mapgen.hero_save import check as check_hero_save
from mapgen.hurt_textures import check as check_hurt_textures
from mapgen.loading_screen import check as check_loading_screen
from mapgen.melee_map import check as check_melee_map
from mapgen.player_slots import check as check_player_slots
from mapgen.player_slots import check_script as check_roster_script
from mapgen.resources.build import check as check_resources
from mapgen.squad_attack_status import check as check_squad_attack_status
from mapgen.zone_flag import check as check_zone_flag
from validate_assets import (
    check_actor_events,
    check_control_icons,
    check_footfall_fx,
    check_skybox_flip,
    check_stamp,
)
from validate_slow_deaths import check_slow_deaths


def check_data(map_dir: Path) -> None:
    """The game data and the assets it names."""
    check_hero_data(map_dir)
    check_control_icons(map_dir)
    check_skybox_flip(map_dir)
    check_footfall_fx(map_dir)
    check_actor_events(map_dir)
    fail_all(check_squad_attack_status(map_dir))


def check_models(map_dir: Path, script: str) -> None:
    """The made models and their clips."""
    check_animation_names(map_dir, script)
    fail_all(animation_actor_problems(map_dir, GAMEPLAY_ACTORS))
    check_jump(map_dir, script)
    check_heroes(map_dir, script, fail)
    check_slow_deaths(map_dir)
    fail_all(check_pod_actor(map_dir))
    check_hd_textures(map_dir)


def check_world(map_dir: Path, script: str) -> None:
    """What is placed on the map, and the script parts that go with it."""
    fail_all(check_scaled_footprints(map_dir))
    fail_all(check_player_slots(map_dir))
    fail_all(check_melee_map(map_dir))
    fail_all(check_resources(map_dir))
    fail_all(check_zone_flag(map_dir))
    fail_all(check_hurt_textures(map_dir))
    fail_all(check_roster_script(script))
    fail_all(check_base_mode(script))
    fail_all(check_input_gate(script))
    fail_all(check_drop_path(map_dir))
    fail_all(check_loading_screen(map_dir))
    # A build with SC2_NO_FLORA=1 has no flora marker and no flora to check.
    if (map_dir / FLORA_MARKER).exists():
        fail_all(check_flora(map_dir))


def check_features(map_dir: Path, script: str) -> None:
    """The map script and the features with a check of their own."""
    check_script(map_dir, script)
    fail_all(check_cinematic_expansion(map_dir))
    fail_all(check_hero_save(map_dir))
    fail_all(check_upgrades(map_dir))
    fail_all(check_upgrade_data(map_dir))
    fail_all(intro_problems(map_dir))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("map_dir", type=Path)
    args = parser.parse_args()
    map_dir = args.map_dir
    if not map_dir.is_dir():
        fail(f"map folder not found: {map_dir}")
    check_structure(map_dir)
    script = galaxy_text(map_dir)
    check_data(map_dir)
    check_models(map_dir, script)
    check_world(map_dir, script)
    check_features(map_dir, script)
    check_stamp(map_dir)
    print(f"OK: validated {map_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
