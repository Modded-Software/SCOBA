"""Put the shared hero attack cooldown link on the hero weapons."""

from __future__ import annotations

import re
from pathlib import Path

from mapbuild import document

COOLDOWN_LINK = "SCOBA/Attack"
HERO_WEAPONS = ("Tosh", "RazorTalons", "QueenOfBladesPsiBlast")
WEAPONS = str(document.GAME_DATA / "WeaponData.xml")


class NoEntry(SystemExit):
    def __init__(self, tag: str, entry_id: str) -> None:
        super().__init__(f"{tag} {entry_id} not found")


def newline(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def add_child(text: str, tag: str, entry_id: str, marker: str, lines: tuple[str, ...]) -> str:
    """Append child lines to an existing entry unless the marker is present."""
    pattern = re.compile(
        rf'(<{tag}\b[^>]*\bid="{re.escape(entry_id)}"[^>]*>)(.*?)([ \t]*</{tag}>)',
        re.DOTALL,
    )
    match = pattern.search(text)
    if match is None:
        raise NoEntry(tag, entry_id)
    if marker in match.group(2):
        return text
    eol = newline(text)
    body = match.group(2).rstrip() + eol + eol.join(lines) + eol
    return text[: match.start()] + match.group(1) + body + match.group(3) + text[match.end() :]


def patch_weapons(text: str) -> str:
    lines = (
        "        <Cost>",
        f'            <Cooldown Link="{COOLDOWN_LINK}" Location="Unit"/>',
        "        </Cost>",
    )
    for weapon in HERO_WEAPONS:
        text = add_child(text, "CWeaponLegacy", weapon, COOLDOWN_LINK, lines)
    return text


def apply(map_dir: Path) -> int:
    return int(document.edit(map_dir, WEAPONS, patch_weapons))
