"""Loot reference profile (REQ-LOOT-UI).

A from-scratch reference map: the loot profile copies the built map for its
engine shell, then scripts/testkit/lootref/build.py replaces scripts/app with the
loot reference code. The harness reads the loot backend state and the engine
dialog visibility. One scenario group per run, or all.

The framework lives here: the group list, the map spec, the dispatcher. The
per-group check functions and their wanted-value tables live in checks.py.
"""

from __future__ import annotations

import os
from pathlib import Path

import workpaths
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.lootref.build import install
from testkit.map_builder import TestMapSpec
from testkit.profiles.registry import PROFILE_BANKS, profile_output
from testkit.runner import TestContext, TestRunSpec

from .checks import GROUP_CHECKS

ROOT = project_root()
GALAXY_DIR = ROOT / "scripts" / "testkit" / "lootref" / "galaxy"
HARNESS_DIR = ROOT / "scripts" / "testkit" / "galaxy" / "loot"
HARNESS = ("loot_base", "loot_slotui", "loot_dragdrop", "loot_dragdrop2", "loot_dragprobe", "loot_rawlog", "loot")
GROUPS = (
    "bags",
    "cursor",
    "loot",
    "rolls",
    "master",
    "history",
    "paperdoll",
    "bank",
    "ui",
    "drag",
    "items",
    "dummy",
    "tooltip",
    "hover",
    "slotui",
    "dragdrop",
    "dragprobe",
)


class UnknownGroup(SystemExit):
    """SC2_TEST_GROUP names no loot group."""

    def __init__(self, group: str) -> None:
        super().__init__(f"unknown loot group: {group}")


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def _patch(root: Path) -> None:
    install(root, GALAXY_DIR)


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="loot",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("loot"),
        bank_names=PROFILE_BANKS["loot"],
        galaxy_files=tuple(HARNESS_DIR / f"{name}.galaxy" for name in HARNESS),
        galaxy_includes=tuple(f"scripts/test/loot/{name}" for name in HARNESS),
        init_calls=(f'gv_lootGroup = "{selected_group()}";', "gt_LootTest_Init();"),
        patch=_patch,
    )


def _no_input(ctx: TestContext, data: BankData) -> None:
    """The loot reference needs no real input."""


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.eq("meta", "", "hero", 1)
    for group, run in GROUP_CHECKS.items():
        if group in data:
            run(checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="loot",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("loot"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["loot"],
        ready_section="loot_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=_no_input,
        check=check,
    )
