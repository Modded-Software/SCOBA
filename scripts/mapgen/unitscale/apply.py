"""Apply the plan to a built map (R-USC-11): a build step.

Each planned entry is merged into the map's one entry with that id, or added
when the map has none. A map line for a field the tool owns fails the build
(R-USC-10): the tool replaces the hand values, it does not stack on them.
The slow death files are made from the game storage, as slow_death_assets
does. A second run is a no-op (R-USC-2): the tool's note in the catalogs
says the map has the plan. The report goes beside the map (mapbuild/reports.py).
"""

from __future__ import annotations

import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path, PureWindowsPath
from xml.sax.saxutils import quoteattr

from hdtex.sc2.casc import Casc
from mapbuild import document, reports
from mapgen.footprints.catalog import append_catalog
from mapgen.slow_death_assets import generate_model

from . import config
from .entries import Death, Entry, Field, Plan
from .plan import TIME_SCALE, sha
from .report import text as report_text

CATALOG_FILES = {
    "unit": "UnitData.xml",
    "actor": "ActorData.xml",
    "model": "ModelData.xml",
    "weapon": "WeaponData.xml",
    "effect": "EffectData.xml",
    "footprint": "FootprintData.xml",
    "abil": "AbilData.xml",
    "upgrade": "UpgradeData.xml",
}
NOTE = "<!-- unit scale: scripts/mapgen/unitscale (REQ-UNIT-SCALE) -->"
INDENT = "        "


class ApplyError(ValueError):
    """The map cannot take the plan."""


class HandValue(ApplyError):
    def __init__(self, path: Path, ident: str, tag: str) -> None:
        super().__init__(
            f"{path.name} {ident}: the map sets {tag}, which the unit scale tool owns (R-USC-10); remove the hand value"
        )


class ManyEntries(ApplyError):
    def __init__(self, path: Path, ident: str, count: int) -> None:
        super().__init__(f"{path.name} has {count} entries with id {ident}")


class NoCatalogEnd(ApplyError):
    def __init__(self, path: Path) -> None:
        super().__init__(f"{path.name} has no </Catalog>")


class StalePlan(ApplyError):
    def __init__(self) -> None:
        super().__init__(f"{config.PLAN.name} is older than {config.PROFILES.name}: run make unit-scale")


def line(f: Field) -> str:
    attrs = " ".join(f"{name}={quoteattr(value)}" for name, value in f.attrs)
    return f"<{f.tag} {attrs}/>"


def same_field(el: ET.Element, f: Field) -> bool:
    """The map line sets the field f writes: same tag and index; for On, a time scale."""
    if el.tag != f.tag:
        return False
    if f.tag == "On":
        return (el.get("Send") or "").strip().startswith(TIME_SCALE)
    return el.get("index") == f.attr("index")


def _entry_pattern(ident: str) -> re.Pattern[str]:
    return re.compile(r"<(C[A-Za-z]+)\b[^>]*?\bid=\"" + re.escape(ident) + r"\"[^>]*?(/?)>")


def _drop(body: str, tag: str) -> str:
    return re.sub(r"[ \t]*<" + tag + r"\b[^>]*/>[^\n]*\n?", "", body)


def merge(text: str, entry: Entry, path: Path) -> str:
    """The catalog text with the entry's fields merged in."""
    found = list(_entry_pattern(entry.id).finditer(text))
    if len(found) > 1:
        raise ManyEntries(path, entry.id, len(found))
    lines = "".join(f"{INDENT}{line(f)}\n" for f in entry.fields)
    if not found:
        if "</Catalog>" not in text:
            raise NoCatalogEnd(path)
        parent = f' parent="{entry.parent}"' if entry.parent else ""
        block = f'    <{entry.cls} id="{entry.id}"{parent}>\n{INDENT}{NOTE}\n{lines}    </{entry.cls}>\n'
        return text.replace("</Catalog>", block + "</Catalog>", 1)
    match = found[0]
    tag = match.group(1)
    if match.group(2) == "/":
        opened = match.group(0)[:-2].rstrip() + ">"
        return text[: match.start()] + f"{opened}\n{INDENT}{NOTE}\n{lines}    </{tag}>" + text[match.end() :]
    close = text.index(f"</{tag}>", match.end())
    body = text[match.end() : close]
    children = list(ET.fromstring(f"<x>{body}</x>"))
    for f in entry.fields:
        if any(same_field(child, f) for child in children):
            if not f.replace:
                raise HandValue(path, entry.id, f.tag)
            body = _drop(body, f.tag)
    body = body.rstrip() + f"\n{INDENT}{NOTE}\n{lines}    "
    return text[: match.end()] + body + text[close:]


def hand_values(map_dir: Path, plan: Plan) -> list[str]:
    """Every map line that sets a field the plan owns (R-USC-10), as text."""
    data_dir = Path(map_dir) / "Base.SC2Data" / "GameData"
    out: list[str] = []
    for entry in plan.entries:
        path = data_dir / CATALOG_FILES[entry.catalog]
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for match in _entry_pattern(entry.id).finditer(text):
            if match.group(2) == "/":
                continue
            close = text.index(f"</{match.group(1)}>", match.end())
            children = list(ET.fromstring(f"<x>{text[match.end() : close]}</x>"))
            out.extend(
                f"{path.name} {entry.id} {ET.tostring(child, encoding='unicode').strip()}"
                for f in entry.fields
                for child in children
                if not f.replace and same_field(child, f)
            )
    return out


def write_entries(data_dir: Path, entries: tuple[Entry, ...]) -> int:
    """Merge every catalog first, then write them: a hand value stops the
    apply before any catalog holds the note (R-USC-2)."""
    by_file: dict[str, list[Entry]] = {}
    for entry in entries:
        by_file.setdefault(CATALOG_FILES[entry.catalog], []).append(entry)
    merged: dict[str, str] = {}
    for name, group in sorted(by_file.items()):
        path = data_dir / name
        text = document.read_catalog(data_dir, name)
        for entry in group:
            text = merge(text, entry, path)
        merged[name] = text
    for name, text in merged.items():
        document.write(data_dir, name, text)
    return len(entries)


def make_deaths(map_dir: Path, deaths: tuple[Death, ...]) -> None:
    """The slow death files: every part retimed by the same stretch (R-USC-8)."""
    if not deaths:
        return
    scratch = Path(tempfile.mkdtemp(prefix="unit scale ", dir=map_dir.parent))
    try:
        files = Casc().extract(sorted({d.entry for d in deaths}), scratch)
        for death in deaths:
            target = map_dir / Path(*PureWindowsPath(death.target).parts)
            generate_model(files[death.entry], target, death.stretch, death.stretch)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def applied(data_dir: Path, plan: Plan) -> bool:
    """The map has the plan: the tool's note stands in a catalog it writes (R-USC-2)."""
    names = sorted({CATALOG_FILES[entry.catalog] for entry in plan.entries})
    return any((data_dir / name).is_file() and NOTE in (data_dir / name).read_text(encoding="utf-8") for name in names)


def apply(map_dir: Path, plan: Plan | None = None, deaths: bool = True) -> bool:
    """Apply the plan; False when the map has it already. The report goes beside the map."""
    map_dir = Path(map_dir)
    if plan is None:
        plan = Plan.model_validate_json(config.PLAN.read_text(encoding="utf-8"))
        if plan.profiles_sha != sha(config.PROFILES.read_text(encoding="utf-8")):
            raise StalePlan
    data_dir = map_dir / "Base.SC2Data" / "GameData"
    if applied(data_dir, plan):
        return False
    write_entries(data_dir, plan.entries)
    if plan.footprints:
        append_catalog(data_dir / "FootprintData.xml", "".join(xml for _, xml in plan.footprints))
    if deaths:
        make_deaths(map_dir, plan.deaths)
    reports.write(map_dir, config.REPORT, report_text(plan))
    return True
