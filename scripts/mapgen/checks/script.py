"""Build check: the map script.

Names the script must hold and names it must not, by subject: the map's
bounds and start, the toggle defaults, the aim shot, the orders and the
attack clip. The aim shot and the TPS overlay have their own modules.
"""

from __future__ import annotations

import re
from pathlib import Path

from .aim_shot import check_aim_shot_script
from .messages_layout import check_messages_layout
from .report import GAMEDATA, fail, read
from .tps_overlay import check_tps_overlay

# Toggles change through their toggle commands only (gf_ToggleSet).
TOGGLE_CONSTANTS = ("c_SCOBA_SINGLE_BEHAVIOR", "c_SCOBA_STAND_BEHAVIOR")
NO_SUPPRESS = "aiming must not suppress the hero attack: the aim shot is a hero attack"


def need(text: str, message: str, *names: str) -> None:
    """Every name is in the text."""
    if any(name not in text for name in names):
        fail(message)


def ban(text: str, message: str, *names: str) -> None:
    """No name is in the text."""
    if any(name in text for name in names):
        fail(message)


def check_start(bootstrap: str, combined: str) -> None:
    need(
        combined,
        "MapScript.galaxy missing expanded playable region",
        "RegionPlayableMapSet(RegionRect(0.0, 0.0, 254.0, 254.0));",
    )
    need(
        combined,
        "MapScript.galaxy missing expanded camera bounds",
        "CameraSetBounds(PlayerGroupAll(), RegionRect(0.0, 0.0, 254.0, 254.0), true);",
    )
    need(bootstrap, "MapScript.galaxy missing InitTriggers", "void InitTriggers ()")
    need(combined, "scripts missing toggle command init", "gt_ToggleCommands_Init();")


def check_defaults(combined: str) -> None:
    need(combined, "scripts missing default Chase stand", "gf_ChaseStandSet(gv_tPSUNIT[lv_localPlayer], true);")
    need(combined, "scripts missing default Attack single", "gf_AttackSingleSet(gv_tPSUNIT[lv_localPlayer], true);")
    need(
        combined,
        "scripts must keep the text tag frame visible",
        "UISetFrameVisible(PlayerGroupAll(), c_syncFrameTypeTextTag, true);",
    )


def check_aim(map_dir: Path, combined: str) -> None:
    need(combined, "scripts missing aim shot press handler", "gf_AimShotPress")
    need(combined, "scripts missing aim crosshair point", "gf_AimCrosshairPoint")
    check_aim_shot_script(map_dir, combined)
    need(combined, "scripts missing aim UI selection gate", "gf_SelectionUIApply", "UISetSelectionTypeEnabled")
    ban(combined, "aim must not change per-unit Selectable state", "gf_AimSelectBlock", "gf_AimSelectClear")
    ban(combined, NO_SUPPRESS, "gf_AimNoAttackApply", "SCOBAAimNoAttack")
    ban(read(map_dir / GAMEDATA / "BehaviorData.xml"), NO_SUPPRESS, "SCOBAAimNoAttack")
    need(combined, "scripts missing selection and action status helpers", "gf_SelectHeroForce", "gf_TpsStatusIs")


def check_orders(combined: str) -> None:
    need(combined, "scripts missing PNC target pitch", "gf_AnimTargetPitchTick")
    need(combined, "scripts missing point and click attack and cancel", "gf_PncAttack", "gf_PncCancel")
    ban(
        combined,
        "scripts must not run a script combat loop or acquire-move",
        'AbilityCommand("move", 3)',
        "gf_CombatStep",
    )
    for constant in TOGGLE_CONSTANTS:
        if re.search(rf"UnitBehavior(Add|Remove)\s*\([^;]*{constant}", combined):
            fail(f"scripts must not add or remove a toggle behavior directly: {constant}")
    need(combined, "scripts missing toggle setters", "gf_AttackSingleSet", "gf_ChaseStandSet")


ANIM_SET_TIME_CALLS = 2  # fewest "AnimSetTime " sends the windup skip needs


def check_attack_clip(combined: str) -> None:
    if "c_ANIM_ATTACK_START_TIME" not in combined or combined.count("AnimSetTime ") < ANIM_SET_TIME_CALLS:
        fail("scripts missing attack windup skip")
    need(combined, "scripts missing shared floater helper", "gf_FloaterCreate")


def check_script(map_dir: Path, combined: str) -> None:
    """`combined`: the whole map script (report.galaxy_text)."""
    check_start(read(map_dir / "MapScript.galaxy"), combined)
    check_defaults(combined)
    check_aim(map_dir, combined)
    check_tps_overlay(map_dir, combined)
    check_messages_layout(map_dir)
    check_orders(combined)
    check_attack_clip(combined)
