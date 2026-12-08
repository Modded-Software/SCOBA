"""What the unit profiles reach past the unit (R-USC-45, R-USC-48).

Shared entries: an entry another unit also uses is scaled in place only when
every other user is foreign: a unit outside the ladder roster that the map
does not define (a campaign unit the map never shows). An entry shared with
a ladder unit outside the profiles, or with a map unit, is left and reported,
unless the profile declares why that user never shows it (`shared`). An
entry two scaled units reach with different factors is left and reported.

Abilities: the ability's range and the damage and area of its effect chain.
Missiles: the actor of each missile a scaled launch effect fires. Upgrades:
each list item that adds to a scaled field gets the field's factor; an item
is written by its position, as the stock data overrides them (void
ZergMeleeWeaponsLevel1: EffectArray index 3). Pins: a map unit that
inherits from a scaled unit keeps the stock values on its own entry.
"""

from __future__ import annotations

import re

from skillsheet.stack import Stack

from .config import Rule
from .entries import Field
from .links import Data
from .values import field, num

# Catalog of an upgrade Reference kind.
KINDS = {"Unit": "unit", "Weapon": "weapon", "Effect": "effect", "Abil": "abil"}
# Upgrade Reference fields that are quantities, by catalog, -> the Rule factor.
UPGRADE_FIELDS = {
    "unit": {"LifeArmor": "armor", "Speed": "speed", "Sight": "sight", "LifeMax": "life", "EnergyMax": "energy"},
    "weapon": {"Range": "weapon", "MinScanRange": "weapon"},
    "effect": {"Amount": "weapon", "AttributeBonus": "weapon", "AreaArray": "weapon"},
    "abil": {"Range": "abilities"},
}
ADDS = (None, "Add", "Subtract")

# A Reference is Kind,Id,Field.
REF_PARTS = 3
NUMBER = re.compile(r"-?\d+(\.\d+)?")
# The stock data's map-wide ability range.
GLOBAL_RANGE = 500


def foreign(data: Data, ladder: frozenset[str], unit: str) -> bool:
    return unit not in ladder and unit not in data.map_units


def blockers(data: Data, ladder: frozenset[str], users: set[str], ok: str | None) -> set[str]:
    """The other users that forbid scaling a shared entry in place."""
    return set() if ok else {u for u in users if not foreign(data, ladder, u)}


def ranges(stack: Stack, abil: str, factor: float) -> list[Field]:
    why = f"abilities x{num(factor)}"
    out: list[Field] = []
    for child in stack.children(abil, "Range"):
        value = child.get("value")
        # A map-wide range (Hyperjump, DeepTunnel) stays map-wide.
        if value and 0 < float(value) < GLOBAL_RANGE:
            out.append(field("Range", num(float(value) * factor), value, why, child.get("index")))
    return out


def upgrade_items(stack: Stack, upgrade: str) -> list[dict[str, str]]:
    """The resolved EffectArray of an upgrade: the farthest parent's items
    first, an indexed item merged into its position, plain items appended."""
    items: list[dict[str, str]] = []
    for el in reversed(stack.chain(upgrade)):
        for child in el.findall("EffectArray"):
            index = child.get("index")
            attrs = {k: v for k, v in child.attrib.items() if k != "index"}
            if index is not None and index.isdigit() and int(index) < len(items):
                items[int(index)] = {**items[int(index)], **attrs}
            elif index is None:
                items.append(attrs)
    return items


def upgrade_factor(item: dict[str, str], owners: dict[tuple[str, str], Rule]) -> tuple[float, str] | None:
    """The factor of one upgrade item and its why, or None when it adds to no scaled field."""
    parts = (item.get("Reference") or "").split(",")
    value = item.get("Value") or ""
    if len(parts) != REF_PARTS or item.get("Operation") not in ADDS or not NUMBER.fullmatch(value):
        return None
    if not float(value):
        return None
    kind, ident, path = parts
    catalog = KINDS.get(kind)
    rule = owners.get((catalog or "", ident))
    if catalog is None or rule is None:
        return None
    name = UPGRADE_FIELDS[catalog].get(path.split("[")[0].split(".")[0])
    if name is None:
        return None
    factor = rule.factor(name)
    return (factor, f"upgrade {kind},{ident},{path} x{num(factor)}") if factor != 1 else None


def upgrade_fields(stack: Stack, upgrade: str, owners: dict[tuple[str, str], Rule]) -> list[Field]:
    out: list[Field] = []
    for position, item in enumerate(upgrade_items(stack, upgrade)):
        found = upgrade_factor(item, owners)
        if found is None:
            continue
        factor, why = found
        stock = item["Value"]
        attrs = (("index", str(position)), ("Value", num(float(stock) * factor)))
        out.append(Field(tag="EffectArray", attrs=attrs, stock=stock, why=why))
    return out


def own_sets(stack: Stack, unit: str, f: Field) -> bool:
    """The unit's own entries (not its parents) set the field."""
    index = f.attr("index")
    for el in stack.entries.get(unit, []):
        for child in el.findall(f.tag):
            if child.get("index") == index:
                return True
    return False


def pin_fields(stack: Stack, child: str, fields: tuple[Field, ...] | list[Field]) -> list[Field]:
    """The stock value of every parent field the child does not set itself."""
    out: list[Field] = []
    for f in fields:
        if not f.stock or own_sets(stack, child, f):
            continue
        attrs = tuple((k, f.stock if k == "value" else v) for k, v in f.attrs)
        out.append(Field(tag=f.tag, attrs=attrs, stock=f.stock, why="pinned: a map unit keeps the stock value"))
    return out


def map_children(stack: Stack, scaled: set[str], map_units: frozenset[str]) -> dict[str, str]:
    """Map unit -> the nearest scaled unit it inherits from."""
    out: dict[str, str] = {}
    for unit in sorted(map_units - scaled):
        parent = next((ident for el in stack.chain(unit) if (ident := el.get("id") or "") in scaled), None)
        if parent is not None:
            out[unit] = parent
    return out
