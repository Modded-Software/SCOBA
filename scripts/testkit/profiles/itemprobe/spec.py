"""Engine probes for the item system: map and run specs (SPEC-LOOT-UI 16).

The probes record raw engine values for unconfirmed engine assumptions.
The only verdict is run validity; the raw lines are the output.
"""

from __future__ import annotations

import os
from pathlib import Path

import workpaths
from project_root import project_root
from testkit import input_driver
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.profiles.registry import PROFILE_BANKS, profile_output
from testkit.runner import TestContext, TestRunSpec

from . import host

ROOT = project_root()
GALAXY = ROOT / "scripts" / "testkit" / "galaxy"

GROUPS = ("catalog", "target", "model", "keys")
GALAXY_FILES = ("common", "probe/itemprobe")


class UnknownGroup(SystemExit):
    def __init__(self, group: str) -> None:
        super().__init__(f"unknown itemprobe group: {group}; choose one of {', '.join(GROUPS)}")


def selected_group() -> str:
    """Every group runs alone; there is no full suite."""
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group not in GROUPS:
        raise UnknownGroup(group)
    return group


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="itemprobe",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("itemprobe"),
        bank_names=PROFILE_BANKS["itemprobe"],
        galaxy_files=tuple(GALAXY / f"{name}.galaxy" for name in GALAXY_FILES),
        galaxy_includes=tuple(f"scripts/test/itemprobe/{name.rsplit('/', 1)[-1]}" for name in GALAXY_FILES),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_ItemProbe_Init();"),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    """The host input of the groups that need it; the others need none."""
    group = selected_group()
    if data.get("meta", {}).get("done") == 1:
        return
    if group == "model":
        host.model(input_driver)
    elif group == "keys":
        host.keys(input_driver)


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    group = selected_group()
    raw = data.get(group, {})
    for key in sorted(raw):
        print(f"  {group} {key}: {raw[key]}")
    print(f"  done RealClicks={checks.value('done', 'tend', 'RealClicks')}")


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="itemprobe",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("itemprobe"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["itemprobe"],
        ready_section="meta",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
