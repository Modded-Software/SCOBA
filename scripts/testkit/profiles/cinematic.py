"""Cinematic mode profile (REQ-CINEMATIC): F9 hides the UI, Shift+F9 the
16:8 bars. The look of the screen is an operator check."""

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
S = "cine"
WALK_MIN_100 = 100  # x + y walked in the mode, x100
HUD_RAW = ("Arm100", "DofNear100", "DofFar100", "CineKind", "CineTints", "TargetBarHides", "TargetBarFlag")


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="cinematic",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("cinematic"),
        bank_names=PROFILE_BANKS["cinematic"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "cinematic.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/cinematic/common",
            "scripts/test/cinematic/cinematic",
        ),
        init_calls=("gt_CineTest_Init();",),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def _ui_shown(checks: Checks, tag: str, dialogs: int | None) -> None:
    checks.gt(S, tag, "Dialogs", 0)
    checks.eq(S, tag, "Dialogs", dialogs)
    checks.true(S, tag, "Minimap")
    checks.true(S, tag, "TextTags")
    checks.true(S, tag, "Reticle")
    checks.eq(S, tag, "Bars", 0)


def _mode_hud(checks: Checks, tag: str, target: bool) -> None:
    """In the mode with TPS on: no target bar, the pixel crosshair in place
    of the regular one, the near DOF at aim strength without aiming."""
    checks.true(S, tag, "On")
    checks.eq(S, tag, "Target", target)
    checks.false(S, tag, "TargetBar")
    checks.false(S, tag, "ReticleVisible")
    checks.true(S, tag, "CineReticleVisible")
    checks.false(S, tag, "Aim")
    checks.true(S, tag, "DofCine")
    checks.eq(S, tag, "DofNear100", 100)


def _regular_hud(checks: Checks, tag: str, target: bool) -> None:
    """Out of the mode with TPS on: the bar with a target and only then,
    the regular crosshair, no pixel one, the regular near DOF."""
    checks.false(S, tag, "On")
    checks.eq(S, tag, "Target", target)
    checks.eq(S, tag, "TargetBar", target)
    checks.true(S, tag, "ReticleVisible")
    checks.false(S, tag, "CineReticleVisible")
    checks.false(S, tag, "DofCine")
    checks.lt(S, tag, "DofNear100", 100)


def check_hud(checks: Checks) -> None:
    """R-CINE-11 to 13. Raw beside each: the arm, the far DOF, the tints."""
    for tag in ("hud0", "hud1", "hud2", "hud3", "hud4", "hud5"):
        checks.raw(S, tag, HUD_RAW)
    # The first F9 of the run had no target: the pixel crosshair alone.
    checks.true(S, "on", "CineReticleVisible")
    checks.false(S, "on", "ReticleVisible")
    checks.false(S, "base", "CineReticleVisible")
    checks.false(S, "offDone", "CineReticleVisible")
    _regular_hud(checks, "hud0", True)
    _mode_hud(checks, "hud1", True)
    checks.gt(S, "hud1", "CineTints", 0)
    checks.gt(S, "hud1", "TargetBarHides", 0)
    # Negative: a target taken in the mode shows no bar.
    _mode_hud(checks, "hud2", True)
    # Negative: TPS off in the mode: no crosshair of either kind, no bar.
    checks.false(S, "hud3", "Tps")
    checks.false(S, "hud3", "CineReticleVisible")
    checks.false(S, "hud3", "ReticleVisible")
    checks.false(S, "hud3", "TargetBar")
    # Off with the target held: the bar and the regular DOF are back.
    _regular_hud(checks, "hud4", True)
    # Negative: the target was dropped in the mode: the leave shows no bar.
    _regular_hud(checks, "hud5", False)


def _on(checks: Checks) -> None:
    # R-CINE-6: Shift+F9 with the mode off: refused, no bars.
    checks.eq(S, "boxOff", "BoxRefused", 1)
    checks.eq(S, "boxOff", "Bars", 0)
    checks.false(S, "boxOff", "Box")
    # R-CINE-1, 2: on, everything hidden.
    checks.true(S, "on", "On")
    checks.eq(S, "on", "Dialogs", 0)
    checks.false(S, "on", "Minimap")
    checks.false(S, "on", "TextTags")
    checks.false(S, "on", "Reticle")
    checks.false(S, "on", "TpsTexts")
    checks.eq(S, "on", "Bars", 0)
    # R-CINE-3: no hold, the hero walked.
    checks.false(S, "on", "InputHeld")
    move = checks.nums(S, [("moveA", "X100"), ("moveB", "X100"), ("moveA", "Y100"), ("moveB", "Y100")])
    dist = None if move is None else abs(move[1] - move[0]) + abs(move[3] - move[2])
    moved = dist is not None and dist >= WALK_MIN_100
    checks.report(S, "hero moved in the mode", moved, f"d100={dist} want>={WALK_MIN_100}")


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    for key in sorted(data.get(S, {})):
        print(f"  {key}: {data[S][key]}")
    base = checks.whole(S, "base", "Dialogs")
    # Before: UI shown, mode off, no hold (R-CINE-4 baseline).
    checks.false(S, "base", "On")
    checks.false(S, "base", "InputHeld")
    _ui_shown(checks, "base", base)
    _on(checks)
    # R-CINE-5, 10: bars slide in. The 120 height (16:10 to 16:8) is a
    # host check: test_cine_bars reads the layout, no engine getter.
    checks.eq(S, "box1", "Bars", 2)
    checks.eq(S, "box1", "SlideIns", 1)
    checks.false(S, "box1", "Leaving")
    # R-CINE-10: a slide out keeps them shown, then hides them.
    checks.false(S, "box2", "Box")
    checks.eq(S, "box2", "SlideOuts", 1)
    checks.eq(S, "box2", "Bars", 2)
    checks.true(S, "box2", "Leaving")
    checks.eq(S, "box2done", "Bars", 0)
    checks.false(S, "box2done", "Leaving")
    checks.eq(S, "box3", "Bars", 2)
    checks.eq(S, "box3", "BoxToggles", 3)
    checks.eq(S, "box3", "SlideIns", 2)
    # The bars do not bring any UI back.
    checks.eq(S, "box3", "Dialogs", 0)
    # Negative: in during a slide out; the old hide must not fire.
    checks.true(S, "box5", "Box")
    checks.eq(S, "box5", "Bars", 2)
    checks.false(S, "box5", "Leaving")
    checks.eq(S, "box5", "SlideIns", 3)
    checks.eq(S, "box5", "SlideOuts", 2)
    # R-CINE-4, 7: off, bars slide out, the same UI as before.
    checks.false(S, "off", "On")
    checks.false(S, "off", "Box")
    checks.true(S, "off", "TpsTexts")
    checks.eq(S, "off", "SlideOuts", 3)
    checks.true(S, "off", "Leaving")
    checks.eq(S, "offDone", "Bars", 0)
    _ui_shown(checks, "offDone", base)
    checks.eq(S, "offDone", "Toggles", 2)
    check_hud(checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="cinematic",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("cinematic"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["cinematic"],
        ready_section="meta",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
