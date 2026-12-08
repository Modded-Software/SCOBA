"""The stock data stack and the map's own catalogs, read as one by id.

Inheritance: a later entry with the same id wins, field by field; a field
missing on an entry is read from its parent. An array child with an `index`
is merged by index, nearest first.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from hdtex.sc2.packaged import own_catalog
from hitvolumes.resolve import STACK

CATALOGS = {
    "abil": ("abildata.xml", "AbilData.xml", "CAbil"),
    "effect": ("effectdata.xml", "EffectData.xml", "CEffect"),
    "behavior": ("behaviordata.xml", "BehaviorData.xml", "CBehavior"),
    "unit": ("unitdata.xml", "UnitData.xml", "CUnit"),
    "actor": ("actordata.xml", "ActorData.xml", "CActor"),
    "model": ("modeldata.xml", "ModelData.xml", "CModel"),
    "weapon": ("weapondata.xml", "WeaponData.xml", "CWeapon"),
    "footprint": ("footprintdata.xml", "FootprintData.xml", "CFootprint"),
    "upgrade": ("upgradedata.xml", "UpgradeData.xml", "CUpgrade"),
}


class Stack:
    """Every entry of one catalog along the stack, then the map, by id."""

    def __init__(self, roots: list[ET.Element], prefix: str) -> None:
        self.entries: dict[str, list[ET.Element]] = {}
        # Class defaults (`default="1"`, no id), by class tag. A value
        # `##id##` in one stands for the id of the entry that reads it.
        self.defaults: dict[str, list[ET.Element]] = {}
        for root in roots:
            for el in root:
                if not isinstance(el.tag, str) or not el.tag.startswith(prefix):
                    continue
                ident = el.get("id")
                if ident:
                    self.entries.setdefault(ident, []).append(el)
                elif el.get("default") == "1":
                    self.defaults.setdefault(el.tag, []).append(el)

    def chain(self, ident: str) -> list[ET.Element]:
        """The entry, its parents' entries, then its class defaults, nearest first."""
        out: list[ET.Element] = []
        seen: set[str] = set()
        cur: str | None = ident
        while cur and cur in self.entries and cur not in seen:
            seen.add(cur)
            els = list(reversed(self.entries[cur]))
            out.extend(els)
            cur = next((el.get("parent") for el in els if el.get("parent")), None)
        cls = self.cls(ident)
        # CAbilEffectTarget, then CAbilEffect, then CAbil: longest class first.
        for tag in sorted((t for t in self.defaults if cls.startswith(t)), key=len, reverse=True):
            out.extend(reversed(self.defaults[tag]))
        return out

    def cls(self, ident: str) -> str:
        els = self.entries.get(ident, [])
        return els[-1].tag if els else ""

    def attr(self, ident: str, name: str) -> str | None:
        """The nearest value of an attribute on the entry itself (`unit`, `unitName`)."""
        for el in self.chain(ident):
            value = el.get(name)
            if value is not None:
                return value
        return None

    def first(self, ident: str, path: str, attr: str = "value") -> str | None:
        """The nearest value of `attr` at `path` (ElementTree path)."""
        for el in self.chain(ident):
            found = el.find(path)
            value = None if found is None else found.get(attr)
            if value is not None:
                return value.replace("##id##", ident)
        return None

    def children(self, ident: str, tag: str) -> list[ET.Element]:
        """Children with this tag; indexed ones merged by index, nearest first.

        A child with no index is the array's first item, so an indexed child
        anywhere along the chain overrides the plain ones (a class default's
        `##id##`); else the plain children of the nearest entry with any.
        """
        by_index: dict[str, ET.Element] = {}
        plain: list[ET.Element] = []
        for el in self.chain(ident):
            found = el.findall(tag)
            for child in found:
                index = child.get("index")
                if index is not None:
                    by_index.setdefault(index, child)
            if not plain:
                plain = [c for c in found if c.get("index") is None]
        return list(by_index.values()) if by_index else plain


class SheetError(Exception):
    """The data the sheet reads is not as the sheet needs it."""


class CatalogMissing(SheetError, FileNotFoundError):
    def __init__(self, path: Path) -> None:
        super().__init__(f'stock catalog missing: {path} (make game-res ARGS="extract ...")')


def load(stock_dir: Path, map_dir: Path | None, key: str) -> Stack:
    """The stock stack, then the map's own catalog; map_dir None: stock only."""
    stock_name, map_name, prefix = CATALOGS[key]
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_pis=False))
    roots: list[ET.Element] = []
    for layer in STACK:
        path = stock_dir / Path(*layer.split("/")) / "base.sc2data" / "gamedata" / stock_name
        if not path.is_file():
            raise CatalogMissing(path)
        roots.append(ET.parse(path, parser).getroot())
        parser = ET.XMLParser(target=ET.TreeBuilder(insert_pis=False))
    own = None if map_dir is None else own_catalog(map_dir, map_name)
    if own is not None:
        roots.append(ET.fromstring(own))
    return Stack(roots, prefix)
