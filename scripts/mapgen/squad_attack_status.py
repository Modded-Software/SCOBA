"""The squad buttons on every unit (REQ-SQUAD R-SQUAD-10, 12, 13, 14).

The engine cannot add an ability to a unit at runtime, so the build gives
`SCOBASquadAttackStatus` (AbilData: the member copy of the hero's
`SCOBAAutoAttackStatus`) to every unit a player can drive, with
`SCOBAAutoAttackToggle` (no button) and `SCOBASquadChaseToggle` (the member
copy of the hero's Chase toggle). The attack sits in the Move slot (row 0,
column 0), the Chase toggle in the stock attack slot (column 4). The member
copies' commands carry the requirement `SCOBASquadDriven`: shown and usable
only while the unit has the behavior of the same name. A requirement on
the layout button gates nothing in the engine (squad run 20261206-202852).
No unit has the behavior by default; the script adds it when a squad
member is taken into control and removes it on release (systems/squad).

Two steps:

- `make squad-attack-units` reads the map's data stack (stock data in
  `$SC2RES/extract`, then the map) and writes the unit list,
  `scripts/data/squad_attack_units.json`: every unit that is selectable,
  no structure, and moves or has a weapon (operator 2026-12-06: "all
  units"). Only the heroes, which list the hero ability themselves, are
  left out.
- The build (`apply`) adds the abilities and the buttons to each listed
  unit in the built map's UnitData.xml; `check` holds the built map to it.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import workpaths
from project_root import project_root
from skillsheet.stack import Stack, load

ABIL = "SCOBASquadAttackStatus"
HERO_ABIL = "SCOBAAutoAttackStatus"
FACE = HERO_ABIL
ATTACK_TOGGLE = "SCOBAAutoAttackToggle"
CHASE = "SCOBASquadChaseToggle"
HERO_CHASE = "SCOBARightClickToggle"
REQUIREMENT = "SCOBASquadDriven"
# Script helpers that never join a squad and keep an exact ability list
# (mapgen/checks/upgrade_data: the Guardian Angel Medivac, R-UPG-63).
SCRIPT_UNITS = frozenset({"SCOBAAngelMedivac"})
UNIT_LIST = Path("scripts") / "data" / "squad_attack_units.json"
UNIT_DATA = Path("Base.SC2Data") / "GameData" / "UnitData.xml"
ABIL_DATA = Path("Base.SC2Data") / "GameData" / "AbilData.xml"
MARKER = f'AbilCmd="{ABIL},Execute"'
CHASE_ON = f'AbilCmd="{CHASE},On"'
CHASE_OFF = f'AbilCmd="{CHASE},Off"'


MOVE_CMD = "move,Move"
MoveCard = dict[str, str]  # index, Face, Row, Column of the inherited Move button


def card_buttons(stack: Stack, ident: str) -> list[ET.Element | None]:
    """The first card's buttons as the unit inherits them, farthest first.

    A plain LayoutButtons appends; one with an index replaces that entry;
    `removed="1"` drops it (None keeps the positions).
    """
    out: list[ET.Element | None] = []
    for el in reversed(stack.chain(ident)):
        for card in el.findall("CardLayouts"):
            if card.get("index") not in (None, "0"):
                continue
            for button in card.findall("LayoutButtons"):
                index = button.get("index")
                if index is None:
                    out.append(button)
                    continue
                pos = int(index)
                out.extend([None] * (pos + 1 - len(out)))
                out[pos] = None if button.get("removed") == "1" else button
    return out


def move_card(stack: Stack, ident: str) -> MoveCard | None:
    """The inherited Move button at row 0, column 0, if the unit has one."""
    for pos, button in enumerate(card_buttons(stack, ident)):
        if button is None or button.get("AbilCmd") != MOVE_CMD:
            continue
        if (button.get("Row"), button.get("Column")) != ("0", "0"):
            continue
        return {"index": str(pos), "Face": button.get("Face") or "Move", "Row": "0", "Column": "0"}
    return None


def lines(move: MoveCard | None = None, indent: str = "        ") -> list[str]:
    """The children each listed unit gets.

    The attack sits in the Move slot (column 0), the Chase toggle in the
    hero's slot (column 4, the stock attack's). Both are hidden unless
    driven. Attack auto/single has no button: it is the attack's autocast.

    Two buttons in one slot: the engine draws the earlier one that is shown
    (squad run 20261206-222136: the stock Move, entry 0, drew over the
    appended attack). So the attack replaces the inherited Move entry, and
    Move is appended after it, in the same slot. Move stays on the card and
    shown: a command hidden by a requirement refuses WASD orders (run
    20261206-221107). Undriven, the attack is hidden and Move draws.
    """
    attack = f'Face="{FACE}" Type="AbilCmd" {MARKER} Row="0" Column="0"'
    card = [f"{indent}    <LayoutButtons {attack}/>"]
    if move is not None:
        again = f'Face="{move["Face"]}" Type="AbilCmd" AbilCmd="{MOVE_CMD}" Row="0" Column="0"'
        card = [
            f'{indent}    <LayoutButtons index="{move["index"]}" {attack}/>',
            f"{indent}    <LayoutButtons {again}/>",
        ]
    return [
        f'{indent}<AbilArray Link="{ABIL}"/>',
        f'{indent}<AbilArray Link="{ATTACK_TOGGLE}"/>',
        f'{indent}<AbilArray Link="{CHASE}"/>',
        f'{indent}<CardLayouts index="0">',
        *card,
        f'{indent}    <LayoutButtons Face="SCOBARightClickMove" Type="AbilCmd" {CHASE_ON} Row="0" Column="4"/>',
        f'{indent}    <LayoutButtons Face="SCOBARightClickStand" Type="AbilCmd" {CHASE_OFF} Row="0" Column="4"/>',
        f"{indent}</CardLayouts>",
    ]


def flag_on(stack: Stack, ident: str, tag: str, index: str) -> bool:
    for child in stack.children(ident, tag):
        if child.get("index") == index:
            return child.get("value") == "1"
    return False


def has_weapon(stack: Stack, ident: str) -> bool:
    """Any weapon slot whose nearest entry links a weapon.

    A plain child is the slot of its position: swarm's Reaper clears slot 1
    (`index="1" Link=""`) and keeps liberty's plain slot 0.
    """
    slots: dict[str, str] = {}
    for el in stack.chain(ident):
        for pos, child in enumerate(el.findall("WeaponArray")):
            slots.setdefault(child.get("index") or str(pos), child.get("Link") or "")
    return any(slots.values())


def map_holders(map_text: str) -> set[str]:
    """Map units that list the hero ability themselves: the heroes.

    Their parents are kept: the member copies stay hidden and refused
    without SCOBASquadDriven, and no hero ever gets that behavior.
    """
    out: set[str] = set()
    root = ET.fromstring(map_text)
    for el in root:
        ident = el.get("id")
        if el.tag != "CUnit" or ident is None:
            continue
        if any(c.get("Link") == HERO_ABIL for c in el.findall("AbilArray")):
            out.add(ident)
    return out


def moves(stack: Stack, ident: str) -> bool:
    speed = stack.first(ident, "Speed")
    try:
        return speed is not None and float(speed) > 0
    except ValueError:
        return False


def qualifies(stack: Stack, ident: str, held: set[str]) -> bool:
    """Any unit a player can drive: selectable, no structure, and it moves
    or has a weapon. No unit type list: every unit of the map's data."""
    if ident in held or ident in SCRIPT_UNITS or ident not in stack.entries or stack.cls(ident) != "CUnit":
        return False
    if flag_on(stack, ident, "Attributes", "Structure"):
        return False
    if flag_on(stack, ident, "FlagArray", "Unselectable"):
        return False
    return moves(stack, ident) or has_weapon(stack, ident)


def ancestors(stack: Stack, ident: str) -> list[str]:
    """The parent ids of a unit, nearest first."""
    out: list[str] = []
    for el in stack.chain(ident):
        parent = el.get("parent")
        if parent and parent != ident and parent not in out:
            out.append(parent)
    return out


def generate(stock_dir: Path, root: Path) -> list[str]:
    """The unit list, sorted: every qualifying unit of the map's data stack.

    A unit whose parent is listed inherits the abilities and buttons, so
    only the topmost listed unit of a chain gets them (no double entries).
    """
    src = root / "src" / "SCOBA.SC2Map"
    stack = load(stock_dir, src, "unit")
    held = map_holders((src / UNIT_DATA).read_text(encoding="utf-8"))
    kept = {ident for ident in stack.entries if qualifies(stack, ident, held)}
    # A hero body (ToshSCOBA, child of Tosh) is a hero too.
    kept = {ident for ident in kept if not held.intersection(ancestors(stack, ident))}
    return sorted(ident for ident in kept if not kept.intersection(ancestors(stack, ident)))


def generate_moves(stock_dir: Path, root: Path, units: list[str]) -> dict[str, MoveCard]:
    """The inherited Move button of each listed unit that has one in (0, 0)."""
    stack = load(stock_dir, root / "src" / "SCOBA.SC2Map", "unit")
    out: dict[str, MoveCard] = {}
    for ident in units:
        move = move_card(stack, ident)
        if move is not None:
            out[ident] = move
    return out


class BadUnitList(SystemExit):
    def __init__(self, path: Path) -> None:
        super().__init__(f"{path}: units must be a list of unit ids")


def read_list(root: Path | None = None) -> list[str]:
    path = (root or project_root()) / UNIT_LIST
    data = json.loads(path.read_text(encoding="utf-8"))
    units = data["units"]
    if not isinstance(units, list) or not all(isinstance(u, str) for u in units):
        raise BadUnitList(path)
    return units


def read_moves(root: Path | None = None) -> dict[str, MoveCard]:
    """Per unit, the inherited Move button the attack takes the place of."""
    data = json.loads(((root or project_root()) / UNIT_LIST).read_text(encoding="utf-8"))
    moves_by_unit: dict[str, MoveCard] = data.get("move_cards", {})
    return moves_by_unit


def list_text(units: list[str], moves_by_unit: dict[str, MoveCard] | None = None) -> str:
    body = {
        "source": "scripts/mapgen/squad_attack_status.py (make squad-attack-units)",
        "units": units,
        "move_cards": moves_by_unit or {},
    }
    return json.dumps(body, indent=2) + "\n"


def newline(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def entry_span(text: str, ident: str) -> tuple[int, int] | None:
    """Start and end of the map's own `<CUnit id=ident ...>...</CUnit>`."""
    match = re.search(rf'<CUnit id="{re.escape(ident)}"[^>]*?(/?)>', text)
    if match is None:
        return None
    if match.group(1) == "/":
        return match.start(), match.end()
    close = text.index("</CUnit>", match.end())
    return match.start(), close + len("</CUnit>")


def patch_unit(text: str, ident: str, move: MoveCard | None = None) -> str:
    eol = newline(text)
    span = entry_span(text, ident)
    if span is None:
        block = eol.join([f'    <CUnit id="{ident}">', *lines(move), "    </CUnit>"]) + eol
        end = text.rindex("</Catalog>")
        return text[:end] + block + text[end:]
    start, end = span
    entry = text[start:end]
    if MARKER in entry:
        return text
    if entry.endswith("/>"):
        entry = entry[:-2] + ">" + eol + "    </CUnit>"
    close = entry.rindex("</CUnit>")
    head = entry[:close].rstrip(" \t")
    new = head + eol.join(lines(move)) + eol + "    " + entry[close:]
    return text[:start] + new + text[end:]


def patch(text: str, units: list[str], moves_by_unit: dict[str, MoveCard] | None = None) -> str:
    found = read_moves() if moves_by_unit is None else moves_by_unit
    for ident in units:
        text = patch_unit(text, ident, found.get(ident))
    return text


def apply(map_dir: Path) -> int:
    path = Path(map_dir) / UNIT_DATA
    with path.open(encoding="utf-8", newline="") as handle:
        before = handle.read()
    after = patch(before, read_list())
    if after == before:
        return 0
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(after)
    return 1


MEMBER_ABILS = ((ABIL, HERO_ABIL, ("Execute",)), (CHASE, HERO_CHASE, ("On", "Off")))


def ability_problems(abil_text: str) -> list[str]:
    """The member abilities: children of the hero's, every command gated."""
    entries = {el.get("id"): el for el in ET.fromstring(abil_text)}
    problems: list[str] = []
    for ident, parent, cmds in MEMBER_ABILS:
        el = entries.get(ident)
        if el is None:
            problems.append(f"squad attack status: missing ability {ident}")
            continue
        if el.get("parent") != parent:
            problems.append(f"squad attack status: {ident} parent must be {parent}")
        for index in cmds:
            cmd = el.find(f"CmdButtonArray[@index='{index}']")
            if cmd is None or cmd.get("Requirements") != REQUIREMENT:
                problems.append(f"squad attack status: {ident} {index} must require {REQUIREMENT}")
    return problems


def check(map_dir: Path) -> list[str]:
    text = (Path(map_dir) / UNIT_DATA).read_text(encoding="utf-8")
    problems = ability_problems((Path(map_dir) / ABIL_DATA).read_text(encoding="utf-8"))
    found = read_moves()
    for ident in read_list():
        span = entry_span(text, ident)
        body = "" if span is None else text[span[0] : span[1]]
        if MARKER not in body or CHASE_OFF not in body:
            problems.append(f"squad attack status: {ident} has no {ABIL} or {CHASE} button")
            continue
        move = found.get(ident)
        if move is None:
            continue
        # The attack takes the Move entry's place; Move comes after it.
        taken = f'index="{move["index"]}" Face="{FACE}" Type="AbilCmd" {MARKER}'
        appended = f'AbilCmd="{MOVE_CMD}" Row="0" Column="0"'
        if taken not in body or appended not in body or body.index(taken) > body.index(appended):
            problems.append(f"squad attack status: {ident} attack must replace Move entry {move['index']}")
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail when the list differs from the stock data")
    args = parser.parse_args(argv[1:])
    root = project_root()
    stock = workpaths.path("SC2RES") / "extract"
    units = generate(stock, root)
    text = list_text(units, generate_moves(stock, root, units))
    path = root / UNIT_LIST
    if args.check:
        if path.read_text(encoding="utf-8") != text:
            print(f"ERROR: {UNIT_LIST} is out of date: make squad-attack-units", file=sys.stderr)
            return 1
        print(f"OK: {len(units)} units")
        return 0
    path.write_text(text, encoding="utf-8")
    print(f"wrote {UNIT_LIST}: {len(units)} units")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
