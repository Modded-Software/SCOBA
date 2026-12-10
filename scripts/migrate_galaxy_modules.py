#!/usr/bin/env python3
"""Split the generated Galaxy monoliths into the new module tree."""

from __future__ import annotations

import re
from pathlib import Path

from pydantic import BaseModel, Field

from project_root import project_root
from records import Frozen

ROOT = project_root()
SRC = ROOT / "src" / "SCOBA.SC2Map"
OUT = SRC / "scripts" / "app"

MAPSCRIPT = SRC / "MapScript.galaxy"
COMBAT = SRC / "scripts" / "combat.galaxy"

FUNC_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_ ]*?)\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(([^;]*)\)\s*\{\s*$")
PROTO_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_ ]*\s+[A-Za-z_][A-Za-z0-9_]*\s*\([^;]*\)\s*;\s*$")
GLOBAL_RE = re.compile(
    r"^[A-Za-z_][A-Za-z0-9_]*(?:[ ]*\[[^\]]*\])*[ ]+"
    r"[A-Za-z_][A-Za-z0-9_]*(?:[ ]*\[[^\]]*\])*[ ]*;[ ]*$"
)

SKIP_FUNCS = {"InitLibs", "InitGlobals", "InitTriggers", "InitMap"}
INIT_FUNCS = ("InitGlobals", "InitLibs")  # kept for core/config and app/init

MODULE = {
    "gf_InitializeLevelingInterface": "ui/stats_dialog",
    "gf_ShowStasLevelingInterface": "ui/stats_dialog",
    "gf_GetLifeandEnergyStatFormula": "ui/stats_dialog",
    "gf_GetToolTipLifeandEnergyFormula": "ui/stats_dialog",
    "gf_GetMovementStatFormula": "ui/stats_dialog",
    "gf_GetRegenStatFormula": "ui/stats_dialog",
    "gf_SBDialogShowStatsButton": "ui/stats_dialog",
    "gt_SBDialogStatsCallback_Func": "ui/stats_dialog",
    "gt_SBDialogStatsCallback_Init": "ui/stats_dialog",
    "gf_PlayerBarsCreate": "ui/player_bars",
    "gf_PlayerBarsUpdate": "ui/player_bars",
    "gt_PlayerBars_Func": "ui/player_bars",
    "gt_PlayerBars_Init": "ui/player_bars",
    "gf_SBDialogCreateStatsButton": "ui/hud_buttons",
    "gf_SBDialogCreateAbilitiesButton": "ui/hud_buttons",
    "gf_SBDialogCreateUpgradesButton": "ui/hud_buttons",
    "gf_UnitSelectionDialogUpdateToolTip": "ui/unit_selection_dialog",
    "gf_UnitSelectionDialogShow": "ui/unit_selection_dialog",
    "gf_UnitSelectionDialogCreate": "ui/unit_selection_dialog",
    "gf_InitializeUnitButtons": "ui/unit_selection_dialog",
    "gf_AddUnitButton": "ui/unit_selection_dialog",
    "gt_UserSelectionDialogCallback_Func": "ui/unit_selection_dialog",
    "gt_UserSelectionDialogCallback_Init": "ui/unit_selection_dialog",
    "gf_Createalinefordialog": "ui/dialog_helpers",
    "gf_GetTalentTreeType": "ui/abilities_dialog",
    "gf_GetNextRow": "ui/abilities_dialog",
    "gf_CanLevelAbility": "ui/abilities_dialog",
    "gf_ShowAbilityLevelingInterface": "ui/abilities_dialog",
    "gf_SBDialogShowAbilitiesButton": "ui/abilities_dialog",
    "gf_AbilitiesSelectionDialogLockAbilities": "ui/abilities_dialog_update",
    "gf_AbilitiesSelectionDialogUnlockAbilities": "ui/abilities_dialog_update",
    "gf_AbilitiesSelectionDialogUpdateButtonsandIcons": "ui/abilities_dialog_update",
    "gf_AbilitiesSelectionDialogUnlockUltimates": "ui/abilities_dialog_update",
    "gf_AbilitiesSelectionDialogAddLinestoDialog": "ui/abilities_dialog",
    "gf_AbilitiesSelectionDialogAddButtonstoDialog": "ui/abilities_dialog",
    "gf_AbilitiesSelectionDialogAddKeyColumn": "ui/abilities_dialog",
    "gf_AbilitiesSelectionDialogUpdateKeyColumn": "ui/abilities_dialog_update",
    "gf_AbilitiesSelectionDialogHide": "ui/abilities_dialog_update",
    "gf_AbilitiesSelectionDialogShow": "ui/abilities_dialog_update",
    "gf_AbilitiesSelectionDialogCreate": "ui/abilities_dialog",
    "gf_InitializeAbilitiesButtons": "ui/abilities_dialog",
    "gf_AddAbilitiesButton": "ui/abilities_dialog",
    "gt_AbilitiesandStatsTriggerDevelopment_Func": "ui/abilities_dialog_update",
    "gt_AbilitiesandStatsTriggerDevelopment_Init": "ui/abilities_dialog_update",
    "gt_AbilitiesandStatsCreateTrigger_Func": "ui/abilities_dialog",
    "gt_AbilitiesandStatsCreateTrigger_Init": "ui/abilities_dialog",
    "gt_SBDialogAbilitiesCallback_Func": "ui/abilities_dialog_update",
    "gt_SBDialogAbilitiesCallback_Init": "ui/abilities_dialog_update",
    "gt_AbilitiesSelectionDialogCallback_Func": "ui/abilities_dialog_update",
    "gt_AbilitiesSelectionDialogCallback_Init": "ui/abilities_dialog_update",
    "gf_UnlockSupportTalentTree": "ui/ability_talent_trees",
    "gf_UnlockDefenseTalentTree": "ui/ability_talent_trees",
    "gf_UnlockOffenseTalentTree": "ui/ability_talent_trees",
    "gf_UnlockSpecialistTalentTree": "ui/ability_talent_trees",
    "gt_MapInit_Func": "app/init",
    "gt_MapInit_Init": "app/init",
    "gt_SetAlliances_Func": "app/alliances",
    "gt_SetAlliances_Init": "app/alliances",
    "gt_GUIEnvironmentSetup_Func": "systems/gui_environment",
    "gt_GUIEnvironmentSetup_Init": "systems/gui_environment",
    "gt_UnitSelection_Func": "systems/selection",
    "gt_UnitSelection_Init": "systems/selection",
    "gt_NewUnitSelection_Func": "systems/selection",
    "gt_NewUnitSelection_Init": "systems/selection",
    "gt_KeepHeroSelected_Func": "systems/selection",
    "gt_KeepHeroSelected_Init": "systems/selection",
    "gt_UnitHighlightOn_Init": "systems/status_bar",
    "gt_UnitHighlightOff_Init": "systems/status_bar",
    "gt_CameraFollowDistance_Func": "systems/camera/camera",
    "gt_CameraFollowDistance_Init": "systems/camera/camera",
    "gt_Jump_Func": "systems/camera/camera",
    "gt_Jump_Init": "systems/camera/camera",
    "gt_ZoomEnd_Func": "systems/camera/camera",
    "gt_ZoomEnd_Init": "systems/camera/camera",
    "gt_ZoomStart_Func": "systems/camera/camera",
    "gt_ZoomStart_Init": "systems/camera/camera",
    "gt_CursorStart_Func": "systems/camera/camera",
    "gt_CursorStart_Init": "systems/camera/camera",
    "gt_CursorEnd_Func": "systems/camera/camera",
    "gt_CursorEnd_Init": "systems/camera/camera",
    "gt_XCenterUnitOrders_Func": "systems/camera/camera",
    "gt_XCenterUnitOrders_Init": "systems/camera/camera",
    "gt_XTopUnitOrders_Func": "systems/camera/camera",
    "gt_XTopUnitOrders_Init": "systems/camera/camera",
    "gt_XBottomUnitOrders_Func": "systems/camera/camera",
    "gt_XBottomUnitOrders_Init": "systems/camera/camera",
    "gt_DisableClickMove_Func": "systems/movement",
    "gt_DisableClickMove_Init": "systems/movement",
    "gt_ForwardStart_Func": "systems/movement",
    "gt_ForwardStart_Init": "systems/movement",
    "gt_ForwardEnd_Func": "systems/movement",
    "gt_ForwardEnd_Init": "systems/movement",
    "gt_BackwardStart_Func": "systems/movement",
    "gt_BackwardStart_Init": "systems/movement",
    "gt_BackwardEnd_Func": "systems/movement",
    "gt_BackwardEnd_Init": "systems/movement",
    "gt_LeftStart_Func": "systems/movement",
    "gt_LeftStart_Init": "systems/movement",
    "gt_LeftEnd_Func": "systems/movement",
    "gt_LeftEnd_Init": "systems/movement",
    "gt_RightStart_Func": "systems/movement",
    "gt_RightStart_Init": "systems/movement",
    "gt_RightEnd_Func": "systems/movement",
    "gt_RightEnd_Init": "systems/movement",
    "gt_Target_Func": "systems/targeting",
    "gt_Target_Init": "systems/targeting",
    "gt_ClearTarget_Func": "systems/targeting",
    "gt_ClearTarget_Init": "systems/targeting",
    "gf_UnitTargetSet": "systems/targeting",
    "gt_TargetClick_Func": "systems/targeting",
    "gt_TargetClick_Init": "systems/targeting",
    "gt_TargetRing_Func": "systems/targeting",
    "gt_TargetRing_Init": "systems/targeting",
    "gt_ZerusSpawn_Func": "systems/spawns",
    "gt_ZerusSpawn_Init": "systems/spawns",
    "gt_TerranSpawn_Func": "systems/spawns",
    "gt_TerranSpawn_Init": "systems/spawns",
    "gt_JungleCatsLeft_Func": "systems/spawns",
    "gt_JungleCatsLeft_Init": "systems/spawns",
    "gt_JungleCatsRight_Func": "systems/spawns",
    "gt_JungleCatsRight_Init": "systems/spawns",
    "gt_JungleCatsLeftInit_Func": "systems/spawns",
    "gt_JungleCatsLeftInit_Init": "systems/spawns",
    "gt_JungleCatsRightInit_Func": "systems/spawns",
    "gt_JungleCatsRightInit_Init": "systems/spawns",
    "gt_SummonCompanion_Func": "systems/companion",
    "gt_SummonCompanion_Init": "systems/companion",
    "gt_EnableCloakingField_Func": "systems/companion",
    "gt_EnableCloakingField_Init": "systems/companion",
    "gt_DisableCloakingField_Func": "systems/companion",
    "gt_DisableCloakingField_Init": "systems/companion",
    "gt_RefreshEnergyBar_Func": "systems/energy_bar",
    "gt_RefreshEnergyBar_Init": "systems/energy_bar",
    "gf_IsHeroPlayer": "systems/xp",
    "gf_DamageKey": "systems/xp",
    "gf_ClearDamageRecord": "systems/xp",
    "gf_AwardExperience": "systems/xp",
    "gt_DamageTrack_Func": "systems/xp",
    "gt_DamageTrack_Init": "systems/xp",
    "gt_HealAward_Func": "systems/xp",
    "gt_HealAward_Init": "systems/xp",
    "gt_DeathAward_Func": "systems/xp",
    "gt_DeathAward_Init": "systems/xp",
    "gt_DamageCleanup_Func": "systems/xp",
    "gt_DamageCleanup_Init": "systems/xp",
    "gf_OrderCreate": "systems/orders",
    "gf_OrderEnter": "systems/orders",
    "gf_OrderExit": "systems/orders",
    "gf_OrderToggle": "systems/orders",
    "gf_OrderExecute": "systems/orders",
    "gf_HeroPlayerFromUnit": "systems/orders",
    "gf_MovementKeyHeld": "systems/combat/combat_tick",
    "gf_HeroWeaponIndex": "systems/combat_cooldown",
    "gt_ToggleCommands_Init": "systems/combat_attack",
    "gt_AutoOnCmd_Func": "systems/combat_attack",
    "gt_AutoOffCmd_Func": "systems/combat_attack",
    "gt_StandCmd_Func": "systems/combat_attack",
    "gt_WalkCmd_Func": "systems/combat_attack",
    "gt_AttackEvent_Init": "systems/combat_attack",
    "gt_AttackCooldown_Func": "systems/combat_cooldown",
    "gt_CooldownSync_Func": "systems/combat_cooldown",
    "gt_CooldownSync_Init": "systems/combat_cooldown",
    "gt_AutoAttackTick_Func": "systems/combat/combat_tick",
    "gt_CombatTick_Init": "systems/combat/combat_tick",
    "gt_OrderKey_Func": "systems/input",
    "gt_OrderKey_Init": "systems/input",
    "gt_OrderCancel_Func": "systems/input",
    "gt_OrderCancel_Init": "systems/input",
    "gt_OrderButton_Func": "systems/input",
    "gt_OrderButton_Init": "systems/input",
    "gf_BossBarSetup": "ui/boss_bar",
    "gf_BossBarEnsure": "ui/boss_bar",
    "gf_BossBarUpdate": "ui/boss_bar",
    "gf_MedicSpawn": "systems/medic",
    "gt_MedicSpawn_Func": "systems/medic",
    "gt_MedicSpawn_Init": "systems/medic",
}

MODULES = sorted(set(MODULE.values()))

INIT_CALLS = [
    "gt_MapInit_Init",
    "gt_SetAlliances_Init",
    "gt_AbilitiesandStatsTriggerDevelopment_Init",
    "gt_AbilitiesandStatsCreateTrigger_Init",
    "gt_SBDialogStatsCallback_Init",
    "gt_UserSelectionDialogCallback_Init",
    "gt_SBDialogAbilitiesCallback_Init",
    "gt_AbilitiesSelectionDialogCallback_Init",
    "gt_GUIEnvironmentSetup_Init",
    "gt_UnitSelection_Init",
    "gt_NewUnitSelection_Init",
    "gt_KeepHeroSelected_Init",
    "gt_UnitHighlightOn_Init",
    "gt_UnitHighlightOff_Init",
    "gf_OrderCreate",
    "gf_BossBarSetup",
    "gt_OrderKey_Init",
    "gt_OrderButton_Init",
    "gt_OrderCancel_Init",
    "gt_CombatTick_Init",
    "gt_CooldownSync_Init",
    "gt_MedicSpawn_Init",
    "gt_TargetRing_Init",
    "gt_TargetClick_Init",
    "gt_CameraFollowDistance_Init",
    "gt_RefreshEnergyBar_Init",
    "gt_PlayerBars_Init",
    "gt_Jump_Init",
    "gt_DisableClickMove_Init",
    "gt_ForwardStart_Init",
    "gt_ForwardEnd_Init",
    "gt_BackwardStart_Init",
    "gt_BackwardEnd_Init",
    "gt_LeftStart_Init",
    "gt_LeftEnd_Init",
    "gt_RightStart_Init",
    "gt_RightEnd_Init",
    "gt_ZoomEnd_Init",
    "gt_ZoomStart_Init",
    "gt_CursorStart_Init",
    "gt_CursorEnd_Init",
    "gt_Target_Init",
    "gt_ZerusSpawn_Init",
    "gt_TerranSpawn_Init",
    "gt_XCenterUnitOrders_Init",
    "gt_XTopUnitOrders_Init",
    "gt_XBottomUnitOrders_Init",
    "gt_JungleCatsLeft_Init",
    "gt_JungleCatsRight_Init",
    "gt_JungleCatsLeftInit_Init",
    "gt_JungleCatsRightInit_Init",
    "gt_SummonCompanion_Init",
    "gt_EnableCloakingField_Init",
    "gt_DisableCloakingField_Init",
    "gt_DamageTrack_Init",
    "gt_HealAward_Init",
    "gt_DeathAward_Init",
    "gt_DamageCleanup_Init",
]


class Split(BaseModel):
    """The pieces of one monolith, in file order (an accumulator)."""

    constants: list[str] = Field(default_factory=list)
    types: list[list[str]] = Field(default_factory=list)
    globals: list[str] = Field(default_factory=list)
    prototypes: list[str] = Field(default_factory=list)
    functions: list[tuple[str, list[str]]] = Field(default_factory=list)


def _block(lines: list[str], index: int, end: str) -> tuple[list[str], int]:
    """The lines from index through the first line that is end; the next index."""
    block = [lines[index]]
    index += 1
    while index < len(lines):
        block.append(lines[index])
        if lines[index].rstrip() == end:
            return block, index + 1
        index += 1
    return block, index


def _skipped(stripped: str) -> bool:
    return not stripped or stripped.startswith(("//", "include "))


def _single(result: Split, line: str) -> None:
    """File a one-line piece; other lines are dropped."""
    stripped = line.strip()
    if PROTO_RE.match(line):
        result.prototypes.append(line)
    elif stripped.startswith("const "):
        if "c_SCOBA_BUILD_STAMP" not in line:
            result.constants.append(line)
    elif GLOBAL_RE.match(line):
        result.globals.append(line)


def split_file(path: Path) -> Split:
    lines = path.read_text(encoding="utf-8").splitlines()
    result = Split()
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        func = None if _skipped(stripped) else FUNC_RE.match(line)
        if func is not None:
            block, index = _block(lines, index, "}")
            result.functions.append((func.group(2), block))
        elif not _skipped(stripped) and stripped.startswith("struct "):
            block, index = _block(lines, index, "};")
            result.types.append(block)
        else:
            if not _skipped(stripped):
                _single(result, line)
            index += 1
    return result


class Part(Frozen):
    constants: list[str]
    types: list[list[str]]
    globals: list[str]
    prototypes: list[str]
    modules: dict[str, dict[str, list[str]]]
    init_globals: list[str]
    init_libs: list[str]


class MonolithsRemoved(SystemExit):
    def __init__(self, missing: list[str]) -> None:
        super().__init__("source monoliths already removed: " + ", ".join(missing))


class UnmappedFunction(SystemExit):
    def __init__(self, name: str) -> None:
        super().__init__(f"unmapped function: {name}")


class DuplicateFunction(SystemExit):
    def __init__(self, name: str) -> None:
        super().__init__(f"duplicate function: {name}")


class NoInitFunction(SystemExit):
    def __init__(self, name: str) -> None:
        super().__init__(f"no {name} function in the monoliths")


def collect() -> Part:
    missing = [str(path) for path in (MAPSCRIPT, COMBAT) if not path.is_file()]
    if missing:
        raise MonolithsRemoved(missing)
    data = Split()
    modules: dict[str, dict[str, list[str]]] = {}
    inits: dict[str, list[str]] = {}
    for path in (MAPSCRIPT, COMBAT):
        part = split_file(path)
        data.constants.extend(part.constants)
        data.globals.extend(part.globals)
        data.prototypes.extend(part.prototypes)
        data.types.extend(part.types)
        for name, block in part.functions:
            if name in INIT_FUNCS:
                inits[name] = block
                continue
            if name in SKIP_FUNCS:
                continue
            target = MODULE.get(name)
            if target is None:
                raise UnmappedFunction(name)
            bucket = modules.setdefault(target, {})
            if name in bucket:
                raise DuplicateFunction(name)
            bucket[name] = block
    for name in INIT_FUNCS:
        if name not in inits:
            raise NoInitFunction(name)
    return Part(
        constants=data.constants,
        types=data.types,
        globals=data.globals,
        prototypes=data.prototypes,
        modules=modules,
        init_globals=inits["InitGlobals"],
        init_libs=inits["InitLibs"],
    )


def write_module(name: str, functions: dict[str, list[str]]) -> None:
    path = OUT / f"{name}.galaxy"
    path.parent.mkdir(parents=True, exist_ok=True)
    parts = [f"// Module: {name}"]
    for block in functions.values():
        parts.append("")
        parts.extend(block)
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def write_core(data: Part) -> None:
    core = OUT / "core"
    core.mkdir(parents=True, exist_ok=True)
    types_text = ["// Module: core/types"]
    for block in data.types:
        types_text.append("")
        types_text.extend(block)
    (core / "types.galaxy").write_text("\n".join(types_text) + "\n", encoding="utf-8")

    constants_text = ["// Module: core/constants", ""]
    constants_text.extend(data.constants)
    (core / "constants.galaxy").write_text("\n".join(constants_text) + "\n", encoding="utf-8")

    globals_text = ["// Module: core/globals", ""]
    globals_text.extend(data.globals)
    (core / "globals.galaxy").write_text("\n".join(globals_text) + "\n", encoding="utf-8")

    header_text = ["// Module: header", ""]
    seen: set[str] = set()
    for line in data.prototypes:
        name = line.split("(")[0].split()[-1]
        if name in seen:
            continue
        seen.add(name)
        header_text.append(line)
    for functions in data.modules.values():
        for block in functions.values():
            line = block[0].rsplit("{", 1)[0].rstrip() + ";"
            name = line.split("(")[0].split()[-1]
            if name in seen:
                continue
            seen.add(name)
            header_text.append(line)
    (OUT / "header.galaxy").write_text("\n".join(header_text) + "\n", encoding="utf-8")


def write_main() -> None:
    lines = ["// Module: main", ""]
    lines.append('include "scripts/app/core/types"')
    lines.append('include "scripts/app/core/constants"')
    lines.append('include "scripts/app/core/globals"')
    lines.append('include "scripts/app/core/build_stamp"')
    lines.append('include "scripts/app/header"')
    lines.append('include "scripts/app/core/config"')
    seen = {"app/init"}
    lines.append('include "scripts/app/app/init"')
    for module in MODULES:
        if module in seen:
            continue
        seen.add(module)
        lines.append(f'include "scripts/app/{module}"')
    lines.append("")
    lines.append("void main () {")
    lines.append("    InitGlobals();")
    lines.extend(f"    {call}();" for call in INIT_CALLS)
    lines.append("}")
    (OUT / "main.galaxy").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_init(data: Part) -> None:
    app = OUT / "app"
    app.mkdir(parents=True, exist_ok=True)
    funcs = data.modules["app/init"]  # app/init is a MODULE target
    parts = ["// Module: app/init", ""]
    parts.extend(data.init_libs)
    for block in funcs.values():
        parts.append("")
        parts.extend(block)
    (app / "init.galaxy").write_text("\n".join(parts) + "\n", encoding="utf-8")

    config = OUT / "core" / "config.galaxy"
    config.write_text(
        "// Module: core/config\n\n" + "\n".join(data.init_globals) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    data = collect()
    for module in MODULES:
        write_module(module, data.modules[module])
    write_core(data)
    write_init(data)
    write_main()
    print(f"wrote {len(MODULES)} modules")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
