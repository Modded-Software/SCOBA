"""Progression profile (REQ-PROGRESSION).

Hero start values, kill XP by distance, the percent stats, the hero-kill
bounty, the hire cost, Tosh's weapon damage, the arc of a damage number and
the hero save. Every check reads the test bank: unit properties, player
minerals and gas, unit owner and life are engine state. The texts sent to a
dialog item or a text tag are script state (the engine gives no text back).
How the panel, the floater and the icons look is an operator check.

This package is the profile: the groups, the test map, the run. The checks of
each group are its modules, one per harness file of
`testkit/galaxy/progress/`. Their names are also names of the package, so a
caller needs the package only.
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

from .progress_balance import check_balance
from .progress_base import (
    FLOATER_ICON_SIZE,
    ICON,
    ICON_SIZE,
    STRAY_ROWS,
    TOL_1000,
    resource_text,
)
from .progress_bounty import (
    BOUNTY_PERCENT,
    HIRE_OK,
    HIRE_OWN,
    HIRE_POOR,
    bounty_share,
    check_bounty,
    check_hire,
)
from .progress_floater import (
    ARC_GRAVITY,
    ARC_LOOP,
    ARC_MANY,
    ARC_MATH_STARTS,
    ARC_OLD_HEIGHT_1000,
    ARC_POOL,
    ARC_SIDE,
    ARC_UP,
    TOSH_HITS,
    TOSH_MAX_1000,
    TOSH_MIN_1000,
    arc_flight,
    arc_height,
    arc_top,
    check_floater,
    check_floater_math,
    check_floater_start,
    check_weapon,
    volume_mid,
)
from .progress_kill_line import check_kill_line
from .progress_reset import check_reset
from .progress_save import check_save
from .progress_skills import check_skills
from .progress_stats import (
    ENERGY,
    ENERGY_REGEN,
    HERO_START,
    LIFE,
    LIFE_REGEN,
    RANDOM,
    REGEN_BASE_1000,
    REGEN_STEP,
    SPEED,
    STAT_STEP,
    STATS,
    check_hero,
    check_stat_nocap,
    check_stat_pct,
    check_stat_pool,
    check_stat_random,
    check_stat_regen,
    check_stat_switch,
)
from .progress_tips import check_tips
from .progress_tree import check_tree
from .progress_wallet import check_wallet
from .progress_wol import check_wol
from .progress_xp import (
    XP_DIVISOR,
    XP_FAR_FLOOR,
    XP_FAR_R,
    XP_FLOOR_LIFE,
    XP_FULL_R,
    XP_LIFE,
    XP_MULT,
    check_xp,
    check_xp_heal,
    heal_xp,
    kill_xp,
    xp_factor,
)

# The names of the parts that are names of this module too.
__all__ = [
    "ARC_GRAVITY",
    "ARC_LOOP",
    "ARC_MANY",
    "ARC_MATH_STARTS",
    "ARC_OLD_HEIGHT_1000",
    "ARC_POOL",
    "ARC_SIDE",
    "ARC_UP",
    "BOUNTY_PERCENT",
    "CHECKS",
    "ENERGY",
    "ENERGY_REGEN",
    "FLOATER_ICON_SIZE",
    "GROUPS",
    "HARNESS_FILES",
    "HERO_START",
    "HIRE_OK",
    "HIRE_OWN",
    "HIRE_POOR",
    "ICON",
    "ICON_SIZE",
    "LIFE",
    "LIFE_REGEN",
    "RANDOM",
    "REGEN_BASE_1000",
    "REGEN_STEP",
    "SPEED",
    "STATS",
    "STAT_STEP",
    "STRAY_ROWS",
    "TOL_1000",
    "TOSH_HITS",
    "TOSH_MAX_1000",
    "TOSH_MIN_1000",
    "XP_DIVISOR",
    "XP_FAR_FLOOR",
    "XP_FAR_R",
    "XP_FLOOR_LIFE",
    "XP_FULL_R",
    "XP_LIFE",
    "XP_MULT",
    "arc_flight",
    "arc_height",
    "arc_top",
    "bounty_share",
    "check",
    "check_balance",
    "check_bounty",
    "check_floater",
    "check_floater_math",
    "check_floater_start",
    "check_hero",
    "check_hire",
    "check_kill_line",
    "check_reset",
    "check_save",
    "check_skills",
    "check_stat_nocap",
    "check_stat_pct",
    "check_stat_pool",
    "check_stat_random",
    "check_stat_regen",
    "check_stat_switch",
    "check_stats",
    "check_tips",
    "check_tree",
    "check_wallet",
    "check_weapon",
    "check_wol",
    "check_xp",
    "check_xp_heal",
    "heal_xp",
    "kill_xp",
    "map_spec",
    "on_ready",
    "resource_text",
    "run_spec",
    "selected_group",
    "volume_mid",
    "xp_factor",
]

ROOT = project_root()
GROUPS = (
    "hero",
    "stats",
    "xp",
    "bounty",
    "hire",
    "weapon",
    "floater",
    "save",
    "wallet",
    "killline",
    "skills",
    "wol",
    "tree",
    "reset",
    "balance",
    "tips",
)
HARNESS = ROOT / "scripts" / "testkit" / "galaxy"
# The harness files in their include order: what the groups share, the
# groups, then the runner that calls them.
HARNESS_FILES = (
    HARNESS / "common.galaxy",
    HARNESS / "progress" / "progress_base.galaxy",
    HARNESS / "progress" / "progress_stats.galaxy",
    HARNESS / "progress" / "progress_xp.galaxy",
    HARNESS / "progress" / "progress_bounty.galaxy",
    HARNESS / "progress" / "progress_floater.galaxy",
    HARNESS / "progress" / "progress_save.galaxy",
    HARNESS / "progress" / "progress_wallet.galaxy",
    HARNESS / "progress" / "progress_kill_line.galaxy",
    HARNESS / "progress" / "progress_skills.galaxy",
    HARNESS / "progress" / "progress_wol.galaxy",
    HARNESS / "progress" / "progress_tree.galaxy",
    HARNESS / "progress" / "progress_reset.galaxy",
    HARNESS / "progress" / "progress_balance.galaxy",
    HARNESS / "progress" / "progress_tips.galaxy",
    HARNESS / "progress" / "progress.galaxy",
)


class UnknownGroup(SystemExit):
    """SC2_TEST_GROUP names no group of this profile."""

    def __init__(self, group: str) -> None:
        super().__init__(f"unknown progress group: {group}; choose all or one of {', '.join(GROUPS)}")


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="progress",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("progress"),
        bank_names=PROFILE_BANKS["progress"],
        galaxy_files=HARNESS_FILES,
        galaxy_includes=tuple(f"scripts/test/progress/{path.stem}" for path in HARNESS_FILES),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_ProgressTest_Init();"),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def check_stats(checks: Checks) -> None:
    check_stat_pct(checks)
    check_stat_regen(checks)
    check_stat_nocap(checks)
    check_stat_random(checks)
    check_stat_pool(checks)
    check_stat_switch(checks)


CHECKS = {
    "hero": check_hero,
    "stats": check_stats,
    "xp": check_xp,
    "bounty": check_bounty,
    "hire": check_hire,
    "weapon": check_weapon,
    "floater": check_floater,
    "save": check_save,
    "wallet": check_wallet,
    "killline": check_kill_line,
    "skills": check_skills,
    "wol": check_wol,
    "tree": check_tree,
    "reset": check_reset,
    "balance": check_balance,
    "tips": check_tips,
}


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.true("meta", "", "hero")
    group = selected_group()
    for name in GROUPS:
        if group in ("all", name):
            CHECKS[name](checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="progress",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("progress"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["progress"],
        ready_section="progress_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
