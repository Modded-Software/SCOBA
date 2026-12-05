"""Base AI profile (REQ-BASE-AI, SPEC-BASE-AI 6): the wiring of the test map and the run.

The groups and their checks:
  probe   baseai_probe.py   engine assumptions A1, A3-A8 on a harness-made base
  macro   baseai_macro.py   all six owners under real conditions
  flight  baseai_flight.py  the Alt+4 regular unit
  hall    baseai_hall.py    the measured Command Center footprint
  gas     baseai_gas.py     6x6 geysers (R-BASE-35), the map's gas orders (R-BASE-36)
  mode    baseai_mode.py    the lane mode (R-BASE-37): middle only or 3v3
  repair  baseai_repair.py  the lane turret repair (R-BASE-38)
Switches: baseai_env.py. Data patches: baseai_patch.py, baseai_scan.py.
"""

from __future__ import annotations

from pathlib import Path

import workpaths
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.profiles.registry import PROFILE_BANKS, profile_output
from testkit.runner import TestContext, TestRunSpec

from . import baseai_patch
from .baseai_env import (
    ALL_GROUPS,
    GROUPS,
    gas_extra,
    gas_help,
    gas_ring,
    gas_town,
    selected_group,
)
from .baseai_flight import check_flight_group
from .baseai_gas import check_gas
from .baseai_hall import check_hall
from .baseai_macro import check_macro
from .baseai_mode import check_mode
from .baseai_probe import check_probe
from .baseai_repair import check_repair

ROOT = project_root()
GALAXY = ROOT / "scripts" / "testkit" / "galaxy"
# Include order: a module calls only what comes before it (or what it declares).
HARNESS = (
    "baseai",
    "baseai_live",
    "baseai_macro",
    "baseai_land",
    "baseai_feel",
    "baseai_flight",
    "baseai_hall",
    "baseai_gas",
    "baseai_gas_build",
    "baseai_gas_probe",
    "baseai_gas_help",
    "baseai_gas_map",
    "baseai_gas_main",
    "baseai_mode",
    "baseai_repair",
)

CHECKS = {
    "probe": check_probe,
    "macro": check_macro,
    "flight": check_flight_group,
    "hall": check_hall,
    "gas": check_gas,
    "mode": check_mode,
    "repair": check_repair,
}


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        patch=baseai_patch.patch_ab if baseai_patch.wanted() else None,
        profile="baseai",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("baseai"),
        bank_names=PROFILE_BANKS["baseai"],
        galaxy_files=(GALAXY / "common.galaxy", *(GALAXY / "baseai" / f"{name}.galaxy" for name in HARNESS)),
        galaxy_includes=("scripts/test/baseai/common", *(f"scripts/test/baseai/{name}" for name in HARNESS)),
        init_calls=_init_calls(),
    )


# SC2_BA_GAS_HELP=2: the AI's own workers, not script controlled.
GAS_HELP_OWN = 2


def _init_calls() -> tuple[str, ...]:
    """The harness switches the environment asks for, then the harness init."""
    help_mode = gas_help()
    switches = (
        ("gv_bgHelp = true;", help_mode > 0),
        ("gv_bgHelpOwn = true;", help_mode == GAS_HELP_OWN),
        ("gv_bgRing = true;", gas_ring()),
        ("gv_bgTown = true;", gas_town()),
        ("gv_bgExtraOn = true;", gas_extra()),
    )
    return (
        f'gv_dbgGroup = "{selected_group()}";',
        *(call for call, on in switches if on),
        "gt_BaseAiTest_Init();",
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    group = selected_group()
    if group == "macro":
        # The operator flies the Wraith: input is expected; the macro checks
        # read AI engine state only.
        print(f"ba_end raw RealClicks={checks.value('ba_end', '', 'RealClicks')} (operator input, not asserted)")
    else:
        checks.eq("ba_end", "", "RealClicks", 0)
    print(f"group: {group}")
    for name in GROUPS:
        if (group == "all" and name in ALL_GROUPS) or group == name:
            CHECKS[name](checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="baseai",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("baseai"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["baseai"],
        ready_section="ba_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
