"""Aim near-DOF tuning profile (REQ-CAMERA-DOF R-DOF-2).

Cycles 5 labelled near-DOF candidates with aim on. The blur is an operator
check; the program checks only that aim was on and every candidate ran.
"""

from __future__ import annotations

from pathlib import Path

import workpaths
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .registry import PROFILE_BANKS, profile_output

ROOT = project_root()
CANDIDATES = 10  # banked candidate rows, keys "1" to "10"
CANDIDATE_PARTS = 5  # comma-separated fields per row; field 3 is arm x100, field 4 the aim flag
ARM_100 = 100  # arm 1.0, x100
ARM_TOL_100 = 10


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="aimdof",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("aimdof"),
        bank_names=PROFILE_BANKS["aimdof"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "aimdof.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/aimdof/common",
            "scripts/test/aimdof/aimdof",
        ),
        init_calls=("gt_AimDofTest_Init();",),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.eq("ad_end", "", "RealClicks", 0)
    for k in (str(i) for i in range(1, CANDIDATES + 1)):
        raw = checks.text("ad", "", k)
        parts = raw.split(",") if raw is not None else []
        ok = (
            len(parts) == CANDIDATE_PARTS
            and parts[3].lstrip("-").isdigit()
            and abs(int(parts[3]) - ARM_100) <= ARM_TOL_100
            and parts[4] == "1"
        )
        checks.report("ad", f"candidate {k} arm 1 and aiming (blur: operator check)", ok, f"raw={raw}")


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="aimdof",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("aimdof"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["aimdof"],
        ready_section="ad_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
