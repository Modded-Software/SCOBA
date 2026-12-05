"""Intro profile (REQ-INTRO, SPEC-INTRO 4.2).

Every check reads the test bank. Camera yaw, pitch, distance and target are
engine getters; FOV, height offset and depth of field have no getter and are
script state (SPEC-INTRO F5). How a shot looks, the blur, the music and the
prompt's look are operator checks (REQ-INTRO 4).

This module is the profile: the groups, the test map, the host's key loop,
the run. The checks are in `intro_parts`, one module per subject, as the
harness files of `testkit/galaxy/intro/`:

- `intro_loop`: boot (always runs), rhythm, wrap, gate;
- `intro_shots`: shots, motion;
- `intro_deploy`: seats, deploy. Deploy ends the intro and runs last.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

import workpaths
from project_root import project_root
from testkit import input_driver
from testkit.bank import BankData, poll_bank
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .intro_parts.intro_deploy import check_deploy, check_seats
from .intro_parts.intro_loop import check_boot, check_gate, check_rhythm, check_wrap
from .intro_parts.intro_shots import check_motion, check_shots
from .registry import PROFILE_BANKS, profile_output

ROOT = project_root()
# In the order they run and are checked.
GROUPS = ("boot", "rhythm", "shots", "motion", "wrap", "gate", "seats", "deploy")
HOST_DEADLINE_S = 240.0
HOST_POLL_S = 0.05
HARNESS = ROOT / "scripts" / "testkit" / "galaxy"
# The harness files in their include order: what the groups share, the
# groups, then the runner that calls them.
HARNESS_FILES = (
    HARNESS / "common.galaxy",
    HARNESS / "intro" / "intro_base.galaxy",
    HARNESS / "intro" / "intro_loop.galaxy",
    HARNESS / "intro" / "intro_shots.galaxy",
    HARNESS / "intro" / "intro_seats.galaxy",
    HARNESS / "intro" / "intro_deploy.galaxy",
    HARNESS / "intro" / "intro.galaxy",
)


class UnknownGroup(SystemExit):
    def __init__(self, group: str) -> None:
        super().__init__(f"unknown intro group: {group}; choose all or one of {', '.join(GROUPS)}")


CHECKS = {
    "boot": check_boot,
    "rhythm": check_rhythm,
    "shots": check_shots,
    "motion": check_motion,
    "wrap": check_wrap,
    "gate": check_gate,
    "seats": check_seats,
    "deploy": check_deploy,
}


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="intro",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("intro"),
        bank_names=PROFILE_BANKS["intro"],
        galaxy_files=HARNESS_FILES,
        galaxy_includes=tuple(f"scripts/test/intro/{path.stem}" for path in HARNESS_FILES),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_IntroTest_Init();"),
    )


def _docs() -> Path:
    return workpaths.path("SC2_DOCUMENTS")


class HostRequest(BaseModel):
    """One key request the harness banked in intro_host (gf_ItHost)."""

    model_config = ConfigDict(frozen=True, extra="ignore", populate_by_name=True)

    req: int
    keys: str
    hold_ms: int = Field(alias="holdMs")
    gap_ms: int = Field(alias="gapMs")


def _press(request: HostRequest) -> None:
    keys = [k for k in request.keys.split(",") if k]
    input_driver.focus()
    for i, key in enumerate(keys):
        if i:
            time.sleep(request.gap_ms / 1000.0)
        input_driver.key(key, request.hold_ms)
    print(f"host keys req={request.req} keys={keys} hold={request.hold_ms} gap={request.gap_ms}", flush=True)


def on_ready(ctx: TestContext, data: BankData) -> None:
    """Inject the keys the harness asks for, until the run is done."""
    docs = _docs()
    seen = 0
    deadline = time.monotonic() + HOST_DEADLINE_S
    while time.monotonic() < deadline:
        bank = poll_bank(docs, PROFILE_BANKS["intro"][0], "host key loop")
        if bank is not None and bank.get("meta", {}).get("done") == 1:
            return
        host = {} if bank is None else bank.get("intro_host", {})
        req = host.get("req")
        if isinstance(req, int) and req > seen:
            try:
                request = HostRequest.model_validate(host)
            except ValidationError as exc:
                ctx.errors.append(f"host key loop: request {req} incomplete: {exc}")
                return
            seen = request.req
            _press(request)
        time.sleep(HOST_POLL_S)
    ctx.errors.append("host key loop: run not done before the deadline")


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.eq("intro_end", "", "RealClicks", 0)
    # Every host key request reached the game before its snapshot.
    checks.eq("intro_end", "", "HostLate", 0)
    group = selected_group()
    for name in GROUPS:
        # Boot always runs: it is the map start.
        if name == "boot" or group in ("all", name):
            CHECKS[name](checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="intro",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("intro"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["intro"],
        ready_section="intro_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
