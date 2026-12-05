"""What the pack step writes into a map folder, and the map folder without it.

The pack step copies texture files and model files into two folders of
their own and sets catalog lines that name them. It notes what each line
replaced. Whoever asks what the map itself holds reads it through this
module: the texture pipeline, when it lists a dataset, and the hit volume
data, whose shapes do not depend on which textures are picked.

Nothing here is guessed. A catalog that names a packaged file without a
note of what stood there is refused.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from pydantic import ValidationError

from hdtex.core.doc import Frozen
from hdtex.core.interfaces import GameError

from .sources import HD_DIR, stored_name

GAMEDATA = Path("Base.SC2Data") / "GameData"
# Model copies go here in the map. A `CModel` line names them.
HD_MODEL_DIR = "Assets\\Models\\scoba_hd"
FOLDERS = (stored_name(HD_DIR) + "\\", stored_name(HD_MODEL_DIR) + "\\")
# File in a packaged map: what its catalogs held before the pack step set its lines.
PRIOR = ".hd_prior"
FORMAT = 1

# (catalog file, element) -> (entry id, field) -> the packaged file or the made entry the field names.
type Lines = dict[tuple[str, str], dict[tuple[str, str], str]]
# (catalog file, element) -> id of an entry the pack step makes -> its parent.
type Made = dict[tuple[str, str], dict[str, str]]
# What the note holds of one catalog file. Field -> its value before; None: the entry had no such field.
type Fields = dict[str, str | None]
# Entry id -> its fields before; None: the pack step made the entry.
type Entries = dict[str, Fields | None]
# Element -> its entries. A catalog file the pack step made is noted as None.
type Elements = dict[str, Entries]

PACKAGED_VALUE = re.compile(
    r'value="(?:' + "|".join(re.escape(folder) for folder in (HD_DIR, HD_MODEL_DIR)) + r")\\",
    re.IGNORECASE,
)


class Prior(Frozen):
    """The note of a packaged map (PRIOR): catalog file -> what the pack step replaced in it."""

    format: int
    catalogs: dict[str, Elements | None]


class PackagedError(GameError):
    """A map folder whose packaged lines cannot be set or taken back."""


class PackagedAlready(PackagedError):
    def __init__(self, map_dir: Path) -> None:
        super().__init__(f"{map_dir} is packaged already; package a fresh folder")


class EntryThere(PackagedError):
    def __init__(self, catalog: str, element: str, entry: str) -> None:
        super().__init__(f"{catalog}: {element} {entry} is there already; the pack step makes it")


class NotPackagedValue(PackagedError):
    def __init__(self, catalog: str, line: tuple[str, str], value: str) -> None:
        entry, field = line
        super().__init__(
            f"{catalog}: {entry}.{field} would name {value}, which is no packaged file and no entry the pack step makes"
        )


class NoValueToNote(PackagedError):
    def __init__(self, catalog: str, entry: str, field: str) -> None:
        super().__init__(f"{catalog}: {entry}.{field} has no value to note")


class OtherFormat(PackagedError):
    def __init__(self, path: Path, found: object) -> None:
        super().__init__(f"{path} has the format {found}, not {FORMAT}; build the map again")


class NotPrior(PackagedError):
    def __init__(self, path: Path, error: ValidationError) -> None:
        super().__init__(f"{path} is no note of the pack step: {error}; build the map again")


class NotedEntryGone(PackagedError):
    def __init__(self, path: Path, element: str, entry: str) -> None:
        super().__init__(f"{path} has no {element} {entry}, which {PRIOR} lists; build the map again")


class NotedFieldGone(PackagedError):
    def __init__(self, path: Path, entry: str, field: str) -> None:
        super().__init__(f"{path}: {entry} has no {field}, which {PRIOR} lists; build the map again")


class UnnotedPackaged(PackagedError):
    def __init__(self, path: Path) -> None:
        super().__init__(
            f"{path} names a packaged file, but {PRIOR} does not say what stood there; build the map again"
        )


def is_packaged(asset: str) -> bool:
    """Is this asset path a file the pack step wrote?"""
    return stored_name(asset).startswith(FOLDERS)


def require_unpackaged(map_dir: Path) -> None:
    """A folder is packaged once: a second time would note the first one's lines as the map's own."""
    if (map_dir / PRIOR).exists():
        raise PackagedAlready(map_dir)


def _entry(root: ET.Element, element: str, entry: str) -> ET.Element | None:
    return next((node for node in root.findall(element) if node.get("id") == entry), None)


def _make_entries(root: ET.Element, catalog: str, entries_made: Made, replaced: Elements) -> None:
    """Make the entries the pack step makes in one catalog file, and note each as made."""
    for (name, element), parents in sorted(entries_made.items()):
        if name != catalog:
            continue
        for entry, parent in sorted(parents.items()):
            if _entry(root, element, entry) is not None:
                raise EntryThere(catalog, element, entry)
            ET.SubElement(root, element, {"id": entry, "parent": parent})
            replaced.setdefault(element, {})[entry] = None


def _set_line(root: ET.Element, place: tuple[str, str], line: tuple[str, str], value: str, entries: Entries) -> None:
    """Set one field of `place` (catalog file, element), and note what it held.

    An entry the step makes stays noted as made.
    """
    catalog, element = place
    entry, field = line
    node = _entry(root, element, entry)
    if node is None:
        node = ET.SubElement(root, element, {"id": entry})
        entries[entry] = None
    child = node.find(field)
    if child is not None and child.get("value") is None:
        raise NoValueToNote(catalog, entry, field)
    fields = entries.setdefault(entry, {})
    if fields is not None:
        fields[field] = None if child is None else child.get("value")
    if child is None:
        child = ET.SubElement(node, field)
    child.set("value", value)


def _set_lines(root: ET.Element, catalog: str, lines: Lines, new_ids: set[str], replaced: Elements) -> None:
    """Set the lines of one catalog file."""
    for (name, element), values in sorted(lines.items()):
        if name != catalog:
            continue
        entries = replaced.setdefault(element, {})
        for line, value in sorted(values.items()):
            if not is_packaged(value) and value not in new_ids:
                raise NotPackagedValue(catalog, line, value)
            _set_line(root, (catalog, element), line, value, entries)


def name_files(map_dir: Path, lines: Lines, entries_made: Made | None = None) -> None:
    """Set the catalog fields that name packaged files or made entries, and note what each of them replaced.

    `entries_made`: entries to make, each with its parent; None: none. An
    entry or a catalog file that is missing is made. The note says so: it
    goes again with its lines when the map is read without them.
    """
    require_unpackaged(map_dir)
    made_entries: Made = {} if entries_made is None else entries_made
    new_ids = {entry for found in made_entries.values() for entry in found}
    prior: dict[str, Elements | None] = {}
    for catalog in sorted({name for name, _element in [*lines, *made_entries]}):
        path = map_dir / GAMEDATA / catalog
        made = not path.is_file()
        root = ET.Element("Catalog") if made else ET.parse(path).getroot()
        replaced: Elements = {}
        _make_entries(root, catalog, made_entries, replaced)
        _set_lines(root, catalog, lines, new_ids, replaced)
        ET.indent(root, space="    ")
        path.parent.mkdir(parents=True, exist_ok=True)
        # Empty lines as the map's own catalogs spell them (`"/>`): the
        # build's checks read catalogs by text. ElementTree escapes `>` in
        # text and values, so `" />` stands only at the end of a line.
        body = ET.tostring(root, encoding="unicode").replace(" />", "/>")
        path.write_text(f'<?xml version="1.0" encoding="us-ascii"?>\n{body}\n', encoding="ascii")
        prior[catalog] = None if made else replaced
    note = Prior(format=FORMAT, catalogs=prior)
    (map_dir / PRIOR).write_text(json.dumps(note.model_dump(), indent=1, sort_keys=True) + "\n", encoding="utf-8")


def noted(map_dir: Path) -> dict[str, Elements | None]:
    """Catalog file -> what the pack step noted for it. Empty: the folder is not packaged."""
    path = map_dir / PRIOR
    if not path.is_file():
        return {}
    note = json.loads(path.read_text(encoding="utf-8"))
    found = note.get("format") if isinstance(note, dict) else None
    if found != FORMAT:
        raise OtherFormat(path, found)
    try:
        return dict(Prior.model_validate(note).catalogs)
    except ValidationError as error:
        raise NotPrior(path, error) from error


def _restore(root: ET.Element, path: Path, elements: Elements) -> None:
    """Put back what the note says each packaged line replaced."""
    for element, entries in elements.items():
        for entry, fields in entries.items():
            node = _entry(root, element, entry)
            if node is None:
                raise NotedEntryGone(path, element, entry)
            if fields is None:
                root.remove(node)
                continue
            for field, value in fields.items():
                child = node.find(field)
                if child is None:
                    raise NotedFieldGone(path, entry, field)
                if value is None:
                    node.remove(child)
                else:
                    child.set("value", value)


def own_catalog(map_dir: Path, name: str) -> str | None:
    """One catalog file of the map as it was before the pack step. None: the map had no such file.

    The layout and the comments of a file the pack step wrote are not kept.
    A line that names a packaged file and is not in the note is refused.
    """
    path = map_dir / GAMEDATA / name
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8-sig")
    notes = noted(map_dir)
    if name in notes and notes[name] is None:
        return None  # the pack step made the file
    if elements := notes.get(name):
        root = ET.fromstring(text)
        _restore(root, path, elements)
        text = ET.tostring(root, encoding="unicode")
    if PACKAGED_VALUE.search(text):
        raise UnnotedPackaged(path)
    return text
