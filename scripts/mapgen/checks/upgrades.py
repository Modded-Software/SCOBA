"""Build check: the Upgrades button and panel (REQ-UPGRADES R-UPG-1, R-UPG-4,
SPEC-UPGRADES 6).

The third HUD button is "Upgrades" and opens the panel. The old name is in
no file of the map's own script (scripts/app). The panel is a command card
of icon buttons, 5 x 3 cells, not a table of text rows. Returns its faults
as texts.
"""

from __future__ import annotations

import re
from pathlib import Path

from .report import read

APP = Path("scripts") / "app"
OLD_NAME = re.compile(r"inventory", re.IGNORECASE)
# The engine's own frame name: the stock panel the map hides.
ENGINE_NAMES = ("c_syncFrameTypeInventoryPanel",)

# file -> the lines it must hold.
HOOKS = {
    APP / "core" / "upgrades.galaxy": ('const string c_UPG_BUTTON_TIP = "Upgrades";',),
    APP / "ui" / "hud_buttons.galaxy": (
        "void gf_SBDialogCreateUpgradesButton () {",
        "lv_tooltip = gf_Tip(c_UPG_BUTTON_TIP, c_HUD_TIP_UPGRADES);",
    ),
    APP / "ui" / "stats_dialog.galaxy": (
        "gf_SBDialogCreateUpgradesButton();",
        "gf_UpgPanelCreate();",
        "gf_UpgPanelToggle(EventPlayer());",
    ),
    APP / "ui" / "upgrades_dialog.galaxy": (
        "void gf_UpgPanelToggle (int lp_player) {",
        # The card: an upgrade is an icon button; so is a group of the strip.
        "gv_upgSlotButton[lv_i] = gf_UpgIconButtonCreate(",
        "gv_upgGroupButton[lv_g] = gf_UpgIconButtonCreate(",
        "if (lv_control == gv_upgSlotButton[lv_i]) {",
    ),
    APP / "ui" / "upgrades_card.galaxy": (
        "libNtve_gf_SetDialogItemImage(gv_upgSlotIcon[lp_slot], lv_icon, lp_one);",
        "libNtve_gf_SetDialogItemDesaturated(gv_upgSlotIcon[lp_slot], lp_closed, lp_one);",
        "libNtve_gf_SetDialogItemText(gv_upgSlotRank[lp_slot], StringToText(lv_rank), lv_one);",
        "libNtve_gf_SetDialogItemTooltip(gv_upgSlotButton[lp_slot], gf_UpgRowTip(lp_player, lv_row), lv_one);",
    ),
    APP / "main.galaxy": (
        'include "scripts/app/core/upgrades"',
        'include "scripts/app/ui/upgrades_card"',
        'include "scripts/app/ui/upgrades_dialog"',
        "gt_UpgDialog_Init();",
    ),
    Path("Base.SC2Data") / "UI" / "FontStyles.SC2Style": ('<Style name="SCOBAUpgRank" ',),
}

# The panel is a command card of icon buttons (operator 2026-12-02). These
# are the names of the table of text rows it was: none may come back.
TABLE_NAMES = ("gv_upgSlotName", "gv_upgSlotCost", "gv_upgSlotBuy", "c_UPG_BUY_TEXT", "c_UPG_SLOT_NAME_W")
CARD_CONSTANT = re.compile(
    r"^const int (c_UPG_(?:COLS|CARD_ROWS|SLOTS|CELL|CELL_GAP|CARD_W|CARD_H)) = (\d+);", re.MULTILINE
)


def card_problems(core: str) -> list[str]:
    """The card's shape as core/upgrades.galaxy states it: 5 x 3 cells, as a
    command card, and a width and height that are those cells and their gaps."""
    got = {name: int(value) for name, value in CARD_CONSTANT.findall(core)}
    names = (
        "c_UPG_COLS",
        "c_UPG_CARD_ROWS",
        "c_UPG_SLOTS",
        "c_UPG_CELL",
        "c_UPG_CELL_GAP",
        "c_UPG_CARD_W",
        "c_UPG_CARD_H",
    )
    missing = [name for name in names if name not in got]
    if missing:
        return [f"upgrades: core/upgrades.galaxy lacks the card constant {name}" for name in missing]
    cols, rows, cell, gap = got["c_UPG_COLS"], got["c_UPG_CARD_ROWS"], got["c_UPG_CELL"], got["c_UPG_CELL_GAP"]
    problems = []
    if (cols, rows) != (5, 3):
        problems.append(f"upgrades: the card is {cols} x {rows} cells, a command card is 5 x 3")
    if got["c_UPG_SLOTS"] != cols * rows:
        problems.append(f"upgrades: c_UPG_SLOTS {got['c_UPG_SLOTS']} is not {cols} x {rows}")
    for name, count in (("c_UPG_CARD_W", cols), ("c_UPG_CARD_H", rows)):
        want = cell * count + gap * (count - 1)
        if got[name] != want:
            problems.append(f"upgrades: {name} {got[name]} is not {count} cells and their gaps ({want})")
    return problems


def old_name_lines(text: str) -> list[int]:
    """The lines of a script text that still hold the old name."""
    lines = []
    for number, line in enumerate(text.splitlines(), start=1):
        rest = line
        for name in ENGINE_NAMES:
            rest = rest.replace(name, "")
        if OLD_NAME.search(rest):
            lines.append(number)
    return lines


def check(map_dir: Path) -> list[str]:
    problems: list[str] = []
    for rel, wanted in HOOKS.items():
        path = map_dir / rel
        body = read(path) if path.is_file() else ""  # a missing file lacks every line
        problems.extend(f"upgrades: {rel} lacks {line}" for line in wanted if line not in body)
    core = map_dir / APP / "core" / "upgrades.galaxy"
    problems += card_problems(read(core) if core.is_file() else "")
    for path in sorted((map_dir / APP).rglob("*.galaxy")):
        text = read(path)
        problems.extend(
            f"upgrades: {path.relative_to(map_dir)}:{number} holds the old name of the Upgrades button"
            for number in old_name_lines(text)
        )
        for name in TABLE_NAMES:
            if name in text:
                problems.append(
                    f"upgrades: {path.relative_to(map_dir)} holds {name}: the panel is a command card "
                    "of icon buttons, not a table of text rows"
                )
    return problems
