"""Hero save checks for scripts/mapbuild/validate.py (REQ-PROGRESSION 3.6,
SPEC-PROGRESSION 8).

The played map has the save on, its bank listed for each hero seat, and
every write and load hook in place. A test map turns the save off
(testkit/map_builder.patch_hero_save); this check runs on the played map.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

APP = Path("scripts") / "app"
CORE_FILE = APP / "core" / "hero_save.galaxy"
SWITCH_ON = "const bool c_HERO_SAVE_ENABLED = true;"
BANK = "SCOBAHERO"
SEATS = ("1", "2", "3", "4", "5", "6")

# file -> the calls it must hold: where progress changes and where it loads.
HOOKS = {
    APP / "app" / "init.galaxy": ("gf_HeroSaveLoad(",),
    APP / "systems" / "progress" / "xp.galaxy": ("gf_HeroSaveWrite(", "gf_HeroSaveMark("),
    APP / "ui" / "unit_selection_dialog.galaxy": ("gf_HeroSaveWrite(",),
    # The pick writes; the click and the load are picks.
    APP / "systems" / "progress" / "skills.galaxy": ("gf_HeroSaveWrite(", "bool gf_AbilityLearn ("),
    APP / "ui" / "abilities_dialog_update.galaxy": ("gf_AbilityLearn(", "gf_HeroSaveMark("),
    # The hero upgrade ranks ride in the hero save (REQ-UPGRADES R-UPG-15):
    # written with it, loaded with it, and a buy writes at once.
    APP / "systems" / "progress" / "hero_save.galaxy": (
        "gf_AbilityLearn(",
        '"minerals"',
        '"vespene"',
        "gf_UpgSaveWrite(",
        "gf_UpgSaveRead(",
        "gf_UpgHeroSync(",
    ),
    APP / "systems" / "upgrades" / "buy.galaxy": ("gf_HeroSaveWrite(",),
    APP / "systems" / "progress" / "wallet.galaxy": ("gv_heroSaveWallet[", "gf_HeroSaveWalletKnown("),
    APP / "main.galaxy": ("gt_HeroSave_Init();", 'include "scripts/app/systems/progress/hero_save"'),
}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def bank_seats(banklist: Path) -> set[str]:
    """The players the save bank is listed for."""
    root = ET.parse(banklist).getroot()
    return {str(node.get("Player")) for node in root.findall("Bank") if node.get("Name") == BANK}


def check(map_dir: Path) -> list[str]:
    problems: list[str] = []
    core = map_dir / CORE_FILE
    if not core.is_file():
        return [f"hero save: missing {CORE_FILE}"]
    text = _read(core)
    if text.count(SWITCH_ON) != 1:
        problems.append(f"hero save: {CORE_FILE} must hold '{SWITCH_ON}' once")
    if not re.search(rf'const string c_HERO_SAVE_BANK = "{BANK}";', text):
        problems.append(f"hero save: c_HERO_SAVE_BANK must be {BANK}")
    missing = [seat for seat in SEATS if seat not in bank_seats(map_dir / "BankList.xml")]
    if missing:
        problems.append(f"hero save: BankList.xml lacks {BANK} for player {', '.join(missing)}")
    for rel, calls in HOOKS.items():
        path = map_dir / rel
        body = _read(path) if path.is_file() else ""  # a missing file lacks every call
        problems.extend(f"hero save: {rel} lacks {call}" for call in calls if call not in body)
    return problems
