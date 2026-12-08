"""Unit hotkeys off W, A, S and D (operator 2026-12-07).

W, A, S and D move the controlled unit, so a command card button on one of
those keys fires with every step. Each such button gets a key of the hero
line-up Q, E, C, F, V instead (R stays unbound). The stock Attack and Stop
buttons keep their keys: a controlled unit has our Attack & Cooldown
button in their place and the stock ones hidden (REQ-SQUAD R-SQUAD-10, 12).

A hotkey belongs to a hotkey name (`Button/Hotkey/<name>` in
GameHotkeys.txt). A button reads the name its `Hotkey` field gives, else
its `HotkeyAlias`, else its own id. One
key serves every card the button is on, so the new key is the first of the
line-up that no other button uses on any of those cards. A button with no
free key takes the line-up key on the fewest of its cards; the plan lists
those units under `clashes`.

Two steps:

- `make wasd-hotkeys` reads the stock hotkeys of every layer of the map's
  dependency (`<layer>/enus.sc2data/localizeddata/gamehotkeys.txt` in
  `$SC2RES/extract`), the map's own, the button aliases and every unit
  card, and writes `scripts/data/wasd_hotkeys.json`.
- The build (`apply`) writes the new keys into every GameHotkeys.txt of
  the built map; `check` holds the built map to the plan.
"""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import workpaths
from hdtex.sc2.packaged import own_catalog
from hitvolumes.resolve import STACK
from project_root import project_root
from records import Frozen
from skillsheet.stack import Stack, load

WASD = frozenset({"W", "A", "S", "D"})
LINEUP = ("Q", "E", "C", "F", "V")
# Hidden on a controlled unit and replaced by the squad Attack & Cooldown
# button (systems/squad, mapgen/squad_attack_status).
KEEP = ("AcquireMove", "Attack", "AttackBuilding", "Stop")
PREFIX = "Button/Hotkey/"
STOCK_HOTKEYS = Path("enus.sc2data") / "localizeddata" / "gamehotkeys.txt"
MAP_HOTKEYS = Path("enUS.SC2Data") / "LocalizedData" / "GameHotkeys.txt"
HOTKEY_GLOB = "*.SC2Data/LocalizedData/GameHotkeys.txt"
PLAN = Path("scripts") / "data" / "wasd_hotkeys.json"
CLASH_UNITS = 8  # units listed per clashing button
BOM = "\ufeff"


class HotkeysMissing(FileNotFoundError):
    def __init__(self, path: Path) -> None:
        super().__init__(
            f'stock hotkeys missing: {path} (make game-res ARGS="extract gamehotkeys.txt --out $SC2RES/extract")'
        )


class Plan(Frozen):
    source: str
    lineup: tuple[str, ...]
    keep: tuple[str, ...]
    hotkeys: dict[str, str]  # button name -> new key
    was: dict[str, str]  # button name -> old key
    clashes: dict[str, list[str]]  # button name -> units where the key is shared


Card = tuple[str, frozenset[str]]  # unit id, button names on one card


def parse_hotkeys(text: str) -> dict[str, str]:
    """`Button/Hotkey/<name>=<value>` lines, by name."""
    out: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.lstrip(BOM).strip()
        if not line.startswith(PREFIX) or "=" not in line:
            continue
        name, value = line[len(PREFIX) :].split("=", 1)
        out[name] = value
    return out


def read_hotkeys(stock_dir: Path, src: Path) -> dict[str, str]:
    """The keys the map plays with: every stock layer, then the map's own."""
    merged: dict[str, str] = {}
    for layer in STACK:
        path = stock_dir / Path(*layer.split("/")) / STOCK_HOTKEYS
        if not path.is_file():
            raise HotkeysMissing(path)
        merged.update(parse_hotkeys(path.read_text(encoding="utf-8-sig")))
    own = src / MAP_HOTKEYS
    if own.is_file():
        merged.update(parse_hotkeys(own.read_text(encoding="utf-8-sig")))
    return merged


def aliases_of(root: ET.Element) -> dict[str, str]:
    """Per button, the hotkey name it reads: its `Hotkey` field
    (`Button/Hotkey/<name>`), else its `HotkeyAlias`."""
    out: dict[str, str] = {}
    for el in root:
        ident = el.get("id")
        if el.tag != "CButton" or not ident:
            continue
        hotkey = el.find("Hotkey")
        field = "" if hotkey is None else hotkey.get("value") or ""
        alias = el.find("HotkeyAlias")
        if field.startswith(PREFIX):
            out[ident] = field[len(PREFIX) :]
        elif alias is not None and alias.get("value"):
            out[ident] = alias.get("value") or ""
    return out


def read_aliases(stock_dir: Path, src: Path) -> dict[str, str]:
    """`HotkeyAlias` per button, the nearest layer winning."""
    merged: dict[str, str] = {}
    for layer in STACK:
        path = stock_dir / Path(*layer.split("/")) / "base.sc2data" / "gamedata" / "buttondata.xml"
        if path.is_file():
            merged.update(aliases_of(ET.parse(path).getroot()))
    own = own_catalog(src, "ButtonData.xml")
    if own is not None:
        merged.update(aliases_of(ET.fromstring(own)))
    return merged


def holder(face: str, hotkeys: dict[str, str], aliases: dict[str, str]) -> str | None:
    """The hotkey name a button uses: its alias, else its own; None: no key."""
    alias = aliases.get(face)
    if alias is not None and alias in hotkeys:
        return alias
    return face if face in hotkeys else None


def unit_cards(stack: Stack, ident: str) -> list[frozenset[str]]:
    """The faces of each card as the unit inherits them.

    A plain LayoutButtons appends; one with an index replaces that entry;
    `removed="1"` drops it (as mapgen/squad_attack_status.card_buttons).
    """
    cards: dict[str, list[ET.Element | None]] = {}
    for el in reversed(stack.chain(ident)):
        for pos, card in enumerate(el.findall("CardLayouts")):
            buttons = cards.setdefault(card.get("index") or str(pos), [])
            for button in card.findall("LayoutButtons"):
                index = button.get("index")
                if index is None:
                    buttons.append(button)
                    continue
                at = int(index)
                buttons.extend([None] * (at + 1 - len(buttons)))
                buttons[at] = None if button.get("removed") == "1" else button
    return [frozenset(b.get("Face") or "" for b in buttons if b is not None) - {""} for buttons in cards.values()]


def read_cards(stack: Stack, hotkeys: dict[str, str], aliases: dict[str, str]) -> list[Card]:
    """Every unit card, as the hotkey names its buttons use."""
    out: list[Card] = []
    for ident in sorted(stack.entries):
        if stack.cls(ident) != "CUnit":
            continue
        for faces in unit_cards(stack, ident):
            names = {holder(face, hotkeys, aliases) for face in faces}
            out.append((ident, frozenset(n for n in names if n is not None)))
    return out


def taken(name: str, key: str, at: list[int], cards: list[Card], keys: dict[str, str]) -> list[int]:
    """The cards (of `at`) where another button already has `key`."""
    return [i for i in at if any(keys.get(o) == key for o in cards[i][1] if o != name)]


def make_plan(hotkeys: dict[str, str], cards: list[Card]) -> Plan:
    """New keys for every W/A/S/D button on a card, Attack and Stop kept."""
    keys = dict(hotkeys)
    on: dict[str, list[int]] = {}
    for i, (_, names) in enumerate(cards):
        for name in names:
            on.setdefault(name, []).append(i)
    targets = [n for n in on if keys.get(n) in WASD and n not in KEEP]
    moved: dict[str, str] = {}
    was: dict[str, str] = {}
    clashes: dict[str, list[str]] = {}
    for name in sorted(targets, key=lambda n: (-len(on[n]), n)):
        shared = {k: taken(name, k, on[name], cards, keys) for k in LINEUP}
        free = [k for k in LINEUP if not shared[k]]
        key = free[0] if free else min((len(shared[k]), LINEUP.index(k), k) for k in LINEUP)[2]
        if not free:
            clashes[name] = sorted({cards[i][0] for i in shared[key]})[:CLASH_UNITS]
        was[name] = keys[name]
        keys[name] = key
        moved[name] = key
    return Plan(
        source="scripts/mapgen/wasd_hotkeys.py (make wasd-hotkeys)",
        lineup=LINEUP,
        keep=KEEP,
        hotkeys=dict(sorted(moved.items())),
        was=dict(sorted(was.items())),
        clashes=dict(sorted(clashes.items())),
    )


def generate(stock_dir: Path, root: Path) -> Plan:
    src = root / "src" / "SCOBA.SC2Map"
    hotkeys = read_hotkeys(stock_dir, src)
    aliases = read_aliases(stock_dir, src)
    return make_plan(hotkeys, read_cards(load(stock_dir, src, "unit"), hotkeys, aliases))


def plan_text(plan: Plan) -> str:
    return plan.model_dump_json(indent=2) + "\n"


def read_plan(root: Path | None = None) -> Plan:
    return Plan.model_validate_json(((root or project_root()) / PLAN).read_text(encoding="utf-8"))


def set_hotkeys(text: str, moved: dict[str, str]) -> str:
    """The file with each moved name set; missing names appended in order."""
    eol = "\r\n" if "\r\n" in text else "\n"
    bom = BOM if text.startswith(BOM) else ""
    lines = text.lstrip(BOM).splitlines()
    done: set[str] = set()
    for i, line in enumerate(lines):
        if not line.startswith(PREFIX) or "=" not in line:
            continue
        name = line[len(PREFIX) :].split("=", 1)[0]
        if name in moved:
            lines[i] = f"{PREFIX}{name}={moved[name]}"
            done.add(name)
    lines += [f"{PREFIX}{name}={key}" for name, key in moved.items() if name not in done]
    return bom + eol.join(lines) + eol


def hotkey_files(map_dir: Path) -> list[Path]:
    return sorted(Path(map_dir).glob(HOTKEY_GLOB))


def apply(map_dir: Path) -> int:
    """Writes the plan into every GameHotkeys.txt of the map; files changed."""
    moved = read_plan().hotkeys
    changed = 0
    for path in hotkey_files(map_dir):
        with path.open(encoding="utf-8", newline="") as handle:
            before = handle.read()
        after = set_hotkeys(before, moved)
        if after == before:
            continue
        with path.open("w", encoding="utf-8", newline="") as handle:
            handle.write(after)
        changed += 1
    return changed


def plan_problems(plan: Plan) -> list[str]:
    """Every new key is of the line-up; none is W, A, S, D or R."""
    return [
        f"wasd hotkeys: {name} gets {key}, outside the line-up {'/'.join(LINEUP)}"
        for name, key in plan.hotkeys.items()
        if key not in LINEUP
    ]


def check(map_dir: Path) -> list[str]:
    plan = read_plan()
    problems = plan_problems(plan)
    files = hotkey_files(map_dir)
    # The locale folder of each file: the first part of its path in the map.
    locales = {path: path.relative_to(map_dir).parts[0] for path in files}
    if MAP_HOTKEYS.parts[0] not in locales.values():
        problems.append(f"wasd hotkeys: no {MAP_HOTKEYS} in the map")
    for path in files:
        found = parse_hotkeys(path.read_text(encoding="utf-8-sig"))
        for name, key in plan.hotkeys.items():
            if found.get(name) != key:
                problems.append(f"wasd hotkeys: {locales[path]} {name}={found.get(name)}, want {key}")
    return problems


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail when the plan differs from the data")
    args = parser.parse_args(argv[1:])
    root = project_root()
    plan = generate(workpaths.path("SC2RES") / "extract", root)
    text = plan_text(plan)
    path = root / PLAN
    if args.check:
        if path.read_text(encoding="utf-8") != text:
            print(f"ERROR: {PLAN} is out of date: make wasd-hotkeys", file=sys.stderr)
            return 1
        print(f"OK: {len(plan.hotkeys)} buttons, {len(plan.clashes)} clashes")
        return 0
    path.write_text(text, encoding="utf-8")
    print(f"wrote {PLAN}: {len(plan.hotkeys)} buttons, {len(plan.clashes)} clashes")
    for name, units in plan.clashes.items():
        print(f"clash: {name}={plan.hotkeys[name]} shared on {', '.join(units)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
