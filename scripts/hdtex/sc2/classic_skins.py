"""Show the classic ("Remastered") collection skins on the map's Terran and Zerg units.

The game swaps a skin in by model entry: a skin lists pairs of CModel ids,
From and To. A map cannot count on a player owning a skin, so this tool
writes the swap into the map's own ModelData.xml instead: every From entry
gets the fields of its To entry that differ, the model file first. The
From entry keeps its id, so the map's own changes to it stay (scale,
animation speed), and the tooling that follows unit to actor to model
(hit volumes, footprints, HD textures) finds the classic model.

The pairs come from the game's skin data. The result is written into
src/SCOBA.SC2Map and committed, so the build never reads the game install.

usage: make classic-skins [ARGS=--list]
"""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import workpaths
from project_root import project_root

sys.path.insert(0, str(project_root() / "scripts"))

from hdtex.core.doc import Frozen
from hdtex.sc2.casc import Casc
from hdtex.sc2.catalog import TOKEN, Catalog, CatalogError, Entry, NoField, OpenToken
from hdtex.sc2.sources import map_archives

MAP = project_root() / "src" / "SCOBA.SC2Map"
MODEL_DATA = Path("Base.SC2Data") / "GameData" / "ModelData.xml"
GAMEDATA = "\\base.sc2data\\gamedata\\"

# Operator 2026-11-20: every Terran and Zerg unit that has a classic skin.
# CommandCenterRemastered: the hall keeps the leg footprint measured on the
# stock model (operator 2026-11-20: "pretty much the same 4 legs";
# footprints.config.HALL_FOOTPRINTS_ON).
SKINS = (
    "CommandCenterRemastered",
    "MarineRemastered",
    "SCVRemastered",
    "BattlecruiserRemastered",
    "HydraliskRemastered",
    "UltraliskRemastered",
    "DroneRemastered",
    "HatcheryRemastered",
)

# Fields that say how the collection shows a model, not how the game draws it.
IGNORED_FIELDS = frozenset({"EditorCategories"})
# A list field the From entry has and the To entry lacks is emptied. Only
# this one is known to matter: animations made for the other rig.
REMOVABLE = "RequiredAnims"
LIGHT_FIELD = "Lighting"
BEGIN = "    <!-- classic skins: written by scripts/classic_skins.py. Do not edit. -->"
END = "    <!-- classic skins: end -->"
LINE_MARK = " <!-- classic skins -->"


class SkinError(RuntimeError):
    """The skin data does not resolve to model files."""


class NotXml(SkinError):
    def __init__(self, error: ET.ParseError) -> None:
        super().__init__(f"a catalog text is not XML: {error}")


class NoSkin(SkinError):
    def __init__(self, skin: str) -> None:
        super().__init__(f"skin {skin} is not in the game data")


class NoReplacementSide(SkinError):
    def __init__(self, skin: str, line: str) -> None:
        super().__init__(f"skin {skin} has a model replacement without From and To: {line}")


class NoModelFile(SkinError):
    def __init__(self, shows: str) -> None:
        super().__init__(f"{shows} names no model file")


class OpenFields(SkinError):
    def __init__(self, shows: str, names: list[str]) -> None:
        super().__init__(f"{shows}: {', '.join(names)} holds a token without a value")


class CannotUnset(SkinError):
    def __init__(self, entry: str, unknown: list[str], shows: str) -> None:
        super().__init__(f"{entry} has {', '.join(unknown)} and {shows} does not; this tool cannot unset a plain field")


class TwoSkins(SkinError):
    def __init__(self, entry: str, first: str, shows: str) -> None:
        super().__init__(f"two skins swap {entry}: {first} and {shows}")


class BadCatalog(SkinError):
    def __init__(self, error: CatalogError) -> None:
        super().__init__(str(error))


class EmptyElement(SkinError):
    def __init__(self, entry: str) -> None:
        super().__init__(f"{entry}: the map's entry is an empty element; give it a body")


class NoCatalogEnd(SkinError):
    def __init__(self) -> None:
        super().__init__("ModelData.xml has no </Catalog>")


class Clashes(SkinError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("; ".join(problems))


class Swap(Frozen):
    """One model entry of the map and what it must show."""

    entry: str  # CModel id that keeps its name
    shows: str  # CModel id of the skin
    fields: tuple[tuple[str, str], ...]  # field values the entry takes over
    removed: tuple[str, ...]  # list fields the entry empties


class SwapList(Frozen):
    """The swaps of the named skins, and what is left out or kept as written."""

    swaps: list[Swap]
    left: list[str]  # the pairs left out because one side is not in the game data
    kept_open: list[str]  # the fields of both sides of every pair that `resolved` keeps as written


def class_text(texts: list[str], cls: str) -> list[str]:
    """Each catalog text cut down to the entries of one class. Ids repeat across classes."""
    found = []
    for text in texts:
        parser = ET.XMLParser(target=ET.TreeBuilder(insert_pis=True))
        try:
            root = ET.fromstring(text, parser=parser)
        except ET.ParseError as error:
            raise NotXml(error) from error
        kept = ET.Element("Catalog")
        kept.extend(node for node in root if node.tag == cls)
        if len(kept):
            found.append(ET.tostring(kept, encoding="unicode"))
    return found


def _replacements(node: ET.Element, skin: str) -> list[tuple[str, str]]:
    """The model replacements of one skin line: (From, To)."""
    found = []
    for item in node.findall("ReplacementArray"):
        if item.get("Catalog") != "Model":
            continue
        source, target = item.get("From"), item.get("To")
        if source is None or target is None:
            raise NoReplacementSide(skin, ET.tostring(item, encoding="unicode").strip())
        found.append((source, target))
    return found


def skin_pairs(texts: list[str], skins: Catalog, skin: str) -> dict[str, str]:
    """From -> To of every model replacement a skin makes. The skin's own lines win over its parents'."""
    lines: dict[str, list[tuple[str, str]]] = {}
    for text in texts:
        for node in ET.fromstring(text):
            if entry := node.get("id"):
                lines.setdefault(entry, []).extend(_replacements(node, entry))
    chain: list[str] = []
    current: str | None = skin
    while current is not None:
        if current not in skins.entries:
            raise NoSkin(current)
        chain.append(current)
        current = skins.entries[current].parent

    def fill(value: str) -> str:
        return TOKEN.sub(lambda match: skins.token(skin, match.group(1)), value)

    pairs: dict[str, str] = {}
    for entry in reversed(chain):
        for source, target in lines.get(entry, []):
            pairs[fill(source)] = fill(target)
    return pairs


def _field(models: Catalog, chain: list[Entry], entry: str, name: str) -> str:
    """One field of an entry, resolved; as written when a token of it has no value (`resolved`)."""
    try:
        value = models.field(entry, name)
    except OpenToken:
        return next(item.fields[name] for item in chain if name in item.fields)
    if value is None:
        raise NoField(entry, name)
    return value


def resolved(models: Catalog, entry: str) -> dict[str, str]:
    """Every plain field of a model entry, parents and tokens resolved.

    A field with a token no entry of the chain gives a value is open in the
    game data (ten ragdoll LowQualityModel fields hold ##low##): it is kept as
    written, and `open_fields` names it. Every other catalog error raises.
    """
    chain = models.chain(entry)
    return {
        name: _field(models, chain, entry, name) for name in sorted({name for item in chain for name in item.fields})
    }


def open_fields(models: Catalog, entry: str) -> list[str]:
    """The fields of an entry that `resolved` keeps as written, as `entry.field: value`."""
    return [f"{entry}.{name}: {value}" for name, value in resolved(models, entry).items() if TOKEN.search(value)]


def swap_for(models: Catalog, entry: str, shows: str, lights: frozenset[str]) -> Swap:
    old, new = resolved(models, entry), resolved(models, shows)
    if not new.get("Model"):
        raise NoModelFile(shows)
    changed = tuple(
        (name, value)
        for name, value in new.items()
        if old.get(name) != value
        and name not in IGNORED_FIELDS
        # The light of a model is named after the model by default. Most skins have none of their own.
        and (name != LIGHT_FIELD or value in lights)
    )
    if open_names := [name for name, value in changed if TOKEN.search(value)]:
        raise OpenFields(shows, open_names)
    gone = sorted(name for name in old if name not in new and name not in IGNORED_FIELDS)
    if unknown := [name for name in gone if name != REMOVABLE]:
        raise CannotUnset(entry, unknown, shows)
    return Swap(entry=entry, shows=shows, fields=changed, removed=tuple(gone))


def swaps(
    skin_texts: list[str],
    model_texts: list[str],
    names: tuple[str, ...],
    lights: frozenset[str] = frozenset(),
) -> SwapList:
    """The swaps of the named skins, the pairs left out because one side is not in the game data, and the open fields.

    `lights` are the CLight ids of the game. A pair whose entries differ in
    nothing is no swap. The open fields are those of both sides of every pair
    that `resolved` keeps as written.
    """
    skins, models = Catalog(skin_texts), Catalog(model_texts)
    found: dict[str, Swap] = {}
    left = []
    kept_open: set[str] = set()
    try:
        for skin in names:
            for entry, shows in sorted(skin_pairs(skin_texts, skins, skin).items()):
                if entry not in models.entries or shows not in models.entries:
                    left.append(f"{skin}: {entry} -> {shows}")
                    continue
                kept_open.update(open_fields(models, entry), open_fields(models, shows))
                swap = swap_for(models, entry, shows, lights)
                if not swap.fields and not swap.removed:
                    continue
                if found.setdefault(entry, swap) != swap:
                    raise TwoSkins(entry, found[entry].shows, shows)
    except CatalogError as error:
        raise BadCatalog(error) from error
    return SwapList(swaps=[found[entry] for entry in sorted(found)], left=left, kept_open=sorted(kept_open))


def swap_lines(swap: Swap, mark: str = "") -> list[str]:
    lines = [f"        <!-- shows {swap.shows} -->{mark}"]
    lines.extend(f'        <{name} value="{value}"/>{mark}' for name, value in swap.fields)
    lines.extend(f'        <{name} index="0" removed="1"/>{mark}' for name in swap.removed)
    return lines


def stripped(text: str) -> str:
    """The catalog text without what this tool wrote: the marked block and the marked lines."""
    text = re.sub(re.escape(BEGIN) + r".*?" + re.escape(END) + r"\r?\n", "", text, flags=re.DOTALL)
    return re.sub(r"[^\n]*" + re.escape(LINE_MARK) + r"\r?\n", "", text)


def merged(text: str, found: list[Swap]) -> str:
    """The catalog text with the swaps written in.

    An entry the map sets itself takes the lines into its own element: one
    id must not stand twice in a file. The other entries go into one marked
    block before the end. What an earlier run wrote is taken out first.
    """
    text = stripped(text)
    block = [BEGIN]
    for swap in found:
        opening = re.search(r'[ \t]*<CModel id="' + re.escape(swap.entry) + r'"[^>]*>\r?\n', text)
        if opening is None:
            block += [
                f'    <CModel id="{swap.entry}">',
                *swap_lines(swap),
                "    </CModel>",
            ]
            continue
        if opening.group(0).rstrip().endswith("/>"):
            raise EmptyElement(swap.entry)
        lines = "".join(line + "\n" for line in swap_lines(swap, LINE_MARK))
        text = text[: opening.end()] + lines + text[opening.end() :]
    block.append(END)
    close = text.rfind("</Catalog>")
    if close < 0:
        raise NoCatalogEnd
    return text[:close] + "\n".join(block) + "\n" + text[close:]


def clashes(text: str, found: list[Swap]) -> list[str]:
    """Fields a swap sets that the map's own entry of the same id sets too."""
    own = stripped(text)
    problems: list[str] = []
    for swap in found:
        for body in re.findall(
            r'<CModel id="' + re.escape(swap.entry) + r'"[^>]*>(.*?)</CModel>',
            own,
            re.DOTALL,
        ):
            names = [*(name for name, _value in swap.fields), *swap.removed]
            problems.extend(
                f"{swap.entry}: the map sets {name} itself"
                for name in names
                if re.search(rf"<{re.escape(name)}\b", body)
            )
    return problems


def game_texts(casc: Casc, map_dir: Path, work: Path) -> list[str]:
    """Every game data file of the archives the map loads, in load order."""
    archives = map_archives(map_dir)
    stored = [path for path in casc.find([".xml"]) if GAMEDATA in path]
    wanted = [path for archive in archives for path in sorted(stored) if path.startswith(archive + GAMEDATA)]
    extracted = casc.extract(wanted, work)
    return [extracted[path].read_text(encoding="utf-8-sig") for path in wanted]


def _read(catalog: Path) -> tuple[SwapList, str]:
    """The swaps of SKINS, and the map's catalog text they go into."""
    with tempfile.TemporaryDirectory(prefix="classicskins-", dir=workpaths.path("SC2_TMP")) as scratch:
        texts = game_texts(Casc(), MAP, Path(scratch))
    lights = frozenset(re.findall(r'<CLight id="([^"]+)"', "".join(class_text(texts, "CLight"))))
    found = swaps(class_text(texts, "CSkin"), class_text(texts, "CModel"), SKINS, lights)
    text = catalog.read_text(encoding="utf-8-sig")
    if problems := clashes(text, found.swaps):
        raise Clashes(problems)
    return found, text


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="print the swaps and write nothing")
    args = parser.parse_args()
    catalog = MAP / MODEL_DATA
    try:
        found, text = _read(catalog)
    except SkinError as error:
        print(f"classic skins: error: {error}", file=sys.stderr)
        return 1
    for swap in found.swaps:
        fields = ", ".join(f"{name}={value}" for name, value in swap.fields)
        print(
            f"{swap.entry} -> {swap.shows}: {fields}" + (f"; removes {', '.join(swap.removed)}" if swap.removed else "")
        )
    for line in found.left:
        print(f"left out, not in the game data: {line}")
    for line in found.kept_open:
        print(f"kept as written, a token the game data gives no value: {line}")
    if not args.list:
        catalog.write_text(merged(text, found.swaps), encoding="utf-8")
        print(f"{catalog}: {len(found.swaps)} model entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
