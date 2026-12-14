"""Weapon mechanics profile (REQ-WEAPONS): the magazine and Weapon Reload.

Tosh only. Infinite ammo: a shot leaves the loaded count at the capacity.
The reload is the engine ability's cast and cooldown; the upper body holds
its idle clip on the SCOBAReload bracket for the cast. The label frames'
shown state is the engine's own answer; the loaded count and the bracket
counters are the map's, banked beside the engine cooldown and command state.

The framework lives here: the group list, the map spec, the dispatcher. One
check module per subsystem lives in this package, mirroring the harness
split in galaxy/weapons/.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import workpaths
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.profiles.registry import PROFILE_BANKS, profile_output
from testkit.runner import TestContext, TestRunSpec

from .aux import check_aux
from .crosshair import check_crosshair
from .grenade import check_grenade
from .magazine import check_magazine
from .minimap import check_minimap
from .recoil import check_recoil
from .reload import check_reload

ROOT = project_root()
GROUPS = ("magazine", "reload", "recoil", "crosshair", "grenade", "aux", "minimap")


class UnknownGroup(SystemExit):
    """A group name the profile has no scenarios for."""

    def __init__(self, group: str) -> None:
        super().__init__(f"unknown weapons group: {group}; choose all or one of {', '.join(GROUPS)}")


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="weapons",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("weapons"),
        bank_names=PROFILE_BANKS["weapons"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "weapons" / "weapons_common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "weapons" / "weapons_magazine.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "weapons" / "weapons_reload.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "weapons" / "weapons_recoil.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "weapons" / "weapons_crosshair.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "weapons" / "weapons_grenade.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "weapons" / "weapons_aux.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "weapons" / "weapons_minimap.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "weapons" / "weapons.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/weapons/common",
            "scripts/test/weapons/weapons_common",
            "scripts/test/weapons/weapons_magazine",
            "scripts/test/weapons/weapons_reload",
            "scripts/test/weapons/weapons_recoil",
            "scripts/test/weapons/weapons_crosshair",
            "scripts/test/weapons/weapons_grenade",
            "scripts/test/weapons/weapons_aux",
            "scripts/test/weapons/weapons_minimap",
            "scripts/test/weapons/weapons",
        ),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_WeaponsTest_Init();"),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


CHECKS: dict[str, Callable[[Checks], None]] = {
    "magazine": check_magazine,
    "reload": check_reload,
    "recoil": check_recoil,
    "crosshair": check_crosshair,
    "grenade": check_grenade,
    "aux": check_aux,
    "minimap": check_minimap,
}


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.raw("meta", "", ("group", "RealClicks"))
    group = selected_group()
    for name in GROUPS:
        if group in ("all", name):
            CHECKS[name](checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="weapons",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("weapons"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["weapons"],
        ready_section="meta",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
