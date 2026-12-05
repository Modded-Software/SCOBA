"""Upgrades profile (REQ-UPGRADES).

The Upgrades button, its panel with two tabs, the hero upgrades and the army
upgrades. Every check reads the test bank. Dialog visibility, unit state and
player resources are engine state. The texts sent to a dialog item are
script state (the engine gives no text back). How the panel looks is an
operator check.

This package is the profile: the groups, the test map, the run. The checks
of each group are its modules, one per harness file of
`testkit/galaxy/upgrades/`.
"""

from __future__ import annotations

import os
from pathlib import Path

import workpaths
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.profiles.registry import PROFILE_BANKS, profile_output
from testkit.runner import TestContext, TestRunSpec

from .upgrades_angel import check_angel
from .upgrades_army import check_army
from .upgrades_buy import check_buy
from .upgrades_dash import check_dash
from .upgrades_grenade import check_grenade
from .upgrades_jump import check_jump
from .upgrades_panel import check_panel
from .upgrades_passive import check_passive
from .upgrades_save import check_save

ROOT = project_root()
# The groups in their run order. The angel group is last: it kills the hero.
CHECKS = {
    "panel": check_panel,
    "buy": check_buy,
    "save": check_save,
    "passive": check_passive,
    "jump": check_jump,
    "dash": check_dash,
    "grenade": check_grenade,
    "army": check_army,
    "angel": check_angel,
}
GROUPS = tuple(CHECKS)
HARNESS = ROOT / "scripts" / "testkit" / "galaxy"
# The harness files in their include order: what the groups share, the
# groups, then the runner that calls them.
HARNESS_FILES = (
    HARNESS / "common.galaxy",
    HARNESS / "upgrades" / "upgrades_base.galaxy",
    *(HARNESS / "upgrades" / f"upgrades_{name}.galaxy" for name in GROUPS),
    HARNESS / "upgrades" / "upgrades.galaxy",
)
# Counts of the whole run that stay 0: an engine upgrade the data lacks, an
# army entry the catalog lacks, a rank with no upgrade, a research list the
# catalog lacks, a real mouse click.
END_ZERO = ("TechMissing", "ArmyBadTech", "ArmyHoles", "ArmyMissing", "RealClicks")


class UnknownGroup(SystemExit):
    def __init__(self, group: str) -> None:
        super().__init__(f"unknown upgrades group: {group}; choose all or one of {', '.join(GROUPS)}")


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="upgrades",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("upgrades"),
        bank_names=PROFILE_BANKS["upgrades"],
        galaxy_files=HARNESS_FILES,
        galaxy_includes=tuple(f"scripts/test/upgrades/{path.stem}" for path in HARNESS_FILES),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_UpgradesTest_Init();"),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.true("meta", "", "hero")
    for key in END_ZERO:
        checks.eq("upgrades_end", "", key, 0)
    group = selected_group()
    for name in GROUPS:
        if group in ("all", name):
            CHECKS[name](checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="upgrades",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("upgrades"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["upgrades"],
        ready_section="upgrades_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
