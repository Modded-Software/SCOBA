#!/usr/bin/env python3
"""Port editor changes to placed objects from original/ into src/.

Compares the Objects file of two packed maps: the base (default: original/
as committed at HEAD) and the edited map (default: original/SCOBA.SC2Map).
Objects are matched by Id. Removed objects are deleted from src/Objects,
changed Position attributes are copied, objects whose Flag children changed
are replaced by the edited element, and added objects are appended as the
editor wrote them. --skip ID leaves one object's change out. Every other
kind of change, any src/ object that does not match the base, and any added
Id already in src/ stops the script with no write.

Run: PYTHONPATH=scripts uv run python -m mapgen.port_original_objects
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import mpyq

import workpaths
from project_root import project_root
from records import Frozen

ROOT = project_root()
SRC_OBJECTS = ROOT / "src" / "SCOBA.SC2Map" / "Objects"
EDITED = ROOT / "original" / "SCOBA.SC2Map"
PORTABLE = {"Position"}


class NoObjects(SystemExit):
    def __init__(self, path: Path) -> None:
        super().__init__(f"no Objects in {path}")


class NoId(SystemExit):
    def __init__(self, tag: str) -> None:
        super().__init__(f"{tag} without an Id")


class IdNotFound(SystemExit):
    def __init__(self, oid: str) -> None:
        super().__init__(f"Id {oid} not found in {SRC_OBJECTS}")


class NoClosingTag(SystemExit):
    def __init__(self, oid: str) -> None:
        super().__init__(f"Id {oid} has no closing tag")


class UnknownSkip(SystemExit):
    def __init__(self, unknown: list[str]) -> None:
        super().__init__(f"--skip Ids not in base or edited map: {unknown}")


class AddedTaken(SystemExit):
    def __init__(self, taken: list[str]) -> None:
        super().__init__(f"added Ids already in src/: {taken}")


class Refused(SystemExit):
    """One object's change cannot be ported."""

    def __init__(self, oid: str, why: str) -> None:
        super().__init__(f"Id {oid}: {why}")


class NoPlacedObjectsEnd(SystemExit):
    def __init__(self) -> None:
        super().__init__("no </PlacedObjects> in src/ Objects")


class WrongIdSet(SystemExit):
    def __init__(self) -> None:
        super().__init__("result Id set is wrong, nothing written")


class Plan(Frozen):
    """What the port does: by object Id."""

    added: list[str]
    removed: list[str]
    moved: dict[str, str]  # Id -> new Position
    reflagged: list[str]


def objects_text(path: Path) -> str:
    """Objects of a packed map, or of an unpacked map folder."""
    if path.is_dir():
        return (path / "Objects").read_bytes().decode("utf-8")
    data = mpyq.MPQArchive(str(path)).read_file("Objects")
    if data is None:
        raise NoObjects(path)
    return data.decode("utf-8")


def parse_objects(text: str) -> dict[str, ET.Element]:
    found: dict[str, ET.Element] = {}
    for el in ET.fromstring(text.encode("utf-8")):
        oid = el.get("Id")
        if oid is None:
            raise NoId(el.tag)
        found[oid] = el
    return found


def objects_from_archive(path: Path) -> dict[str, ET.Element]:
    return parse_objects(objects_text(path))


def kids(el: ET.Element) -> list[tuple[str, dict[str, str]]]:
    return [(c.tag, dict(c.attrib)) for c in el]


def base_from_git(rev: str) -> Path:
    out = subprocess.run(
        ["git", "show", f"{rev}:original/SCOBA.SC2Map"], cwd=ROOT, check=True, capture_output=True
    ).stdout
    tmp = Path(tempfile.mkdtemp(prefix="port_objects_", dir=workpaths.path("SC2_TMP"))) / "base.SC2Map"
    tmp.write_bytes(out)
    return tmp


def element_span(text: str, oid: str) -> tuple[int, int]:
    """Span of the element with this Id, including its indent and line end."""
    m = re.search(rf'^[ \t]*<(\w+) [^>]*?\bId="{re.escape(oid)}"[^>]*?(/?)>', text, re.MULTILINE)
    if not m:
        raise IdNotFound(oid)
    end = m.end()
    if not m.group(2):
        close = text.find(f"</{m.group(1)}>", end)
        if close < 0:
            raise NoClosingTag(oid)
        end = close + len(f"</{m.group(1)}>")
    nl = re.match(r"\r?\n", text[end:])
    return m.start(), end + (nl.end() if nl else 0)


def portable_diff(oid: str, a: ET.Element, b: ET.Element) -> set[str]:
    """Changed attribute names; refuses any change outside PORTABLE."""
    diff = {k for k in a.attrib.keys() | b.attrib.keys() if a.get(k) != b.get(k)}
    if diff - PORTABLE:
        raise Refused(oid, f"unsupported attribute change {sorted(diff - PORTABLE)}")
    return diff


def is_reflagged(oid: str, a: ET.Element, b: ET.Element) -> bool:
    """True when the children changed; refuses a change to non-Flag children."""
    if kids(a) == kids(b):
        return False
    if {tag for tag, _ in kids(a) + kids(b)} - {"Flag"}:
        raise Refused(oid, "non-Flag child elements changed")
    return True


def new_position(oid: str, b: ET.Element) -> str:
    pos = b.get("Position")
    if pos is None:
        raise Refused(oid, "Position removed, refusing to port")
    return pos


def plan(
    base: dict[str, ET.Element], edited: dict[str, ET.Element], src: dict[str, ET.Element], skip: set[str]
) -> Plan:
    """The port, or a refusal: only Position and Flag changes port, onto src/ objects that match the base."""
    unknown = skip - (set(base) | set(edited))
    if unknown:
        raise UnknownSkip(sorted(unknown))
    added = sorted(set(edited) - set(base) - skip)
    taken = [oid for oid in added if oid in src]
    if taken:
        raise AddedTaken(taken)
    removed = sorted(set(base) - set(edited) - skip)
    moved: dict[str, str] = {}
    reflagged: list[str] = []
    for oid in sorted((set(base) & set(edited)) - skip):
        a, b = base[oid], edited[oid]
        diff = portable_diff(oid, a, b)
        if is_reflagged(oid, a, b):
            reflagged.append(oid)
        elif diff:
            moved[oid] = new_position(oid, b)
    for oid in removed + sorted(moved) + reflagged:
        if oid not in src or src[oid].attrib != base[oid].attrib or kids(src[oid]) != kids(base[oid]):
            raise Refused(oid, "src/ object differs from base, refusing to port")
    return Plan(added=added, removed=removed, moved=moved, reflagged=reflagged)


def kind(el: ET.Element) -> str | None:
    """A unit's type, or a point's."""
    unit_type = el.get("UnitType")
    return el.get("Type") if unit_type is None else unit_type


def report(port: Plan, base: dict[str, ET.Element], edited: dict[str, ET.Element], skip: set[str]) -> None:
    for oid in port.removed:
        el = base[oid]
        print(f"remove {oid} {el.tag} {kind(el)} at {el.get('Position')}")
    for oid, pos in sorted(port.moved.items()):
        el = base[oid]
        print(f"move   {oid} {el.tag} {kind(el)} {el.get('Position')} -> {pos}")
    for oid in port.reflagged:
        el = edited[oid]
        print(f"flags  {oid} {el.tag} {el.get('Type')} {[c.get('Index') for c in el]} at {el.get('Position')}")
    for oid in port.added:
        el = edited[oid]
        print(f"add    {oid} {el.tag} {kind(el)} at {el.get('Position')}")
    for oid in sorted(skip):
        print(f"skip   {oid}")
    print(
        f"removed={len(port.removed)} moved={len(port.moved)} reflagged={len(port.reflagged)}"
        f" added={len(port.added)} skipped={len(skip)}"
    )


def edited_block(edited_text: str, oid: str, newline: str) -> str:
    """The edited map's element, with src/'s line ends."""
    start, end = element_span(edited_text, oid)
    block = edited_text[start:end].replace("\r\n", "\n").rstrip("\n") + "\n"
    return block.replace("\n", newline)


def rewrite(src_text: str, edited_text: str, port: Plan) -> str:
    for oid, pos in port.moved.items():
        start, end = element_span(src_text, oid)
        new = re.sub(r'Position="[^"]*"', f'Position="{pos}"', src_text[start:end], count=1)
        src_text = src_text[:start] + new + src_text[end:]
    newline = "\r\n" if "\r\n" in src_text else "\n"
    for oid in port.reflagged:
        start, end = element_span(src_text, oid)
        src_text = src_text[:start] + edited_block(edited_text, oid, newline) + src_text[end:]
    for oid in port.removed:
        start, end = element_span(src_text, oid)
        src_text = src_text[:start] + src_text[end:]
    if port.added:
        blocks = [edited_block(edited_text, oid, newline) for oid in port.added]
        close = src_text.rfind("</PlacedObjects>")
        if close < 0:
            raise NoPlacedObjectsEnd
        src_text = src_text[:close] + "".join(blocks) + src_text[close:]
    return src_text


def verify(
    result: dict[str, ET.Element], src: dict[str, ET.Element], edited: dict[str, ET.Element], port: Plan
) -> None:
    """The rewritten Objects hold exactly the planned change."""
    if set(result) != (set(src) - set(port.removed)) | set(port.added):
        raise WrongIdSet
    for oid, pos in port.moved.items():
        if result[oid].get("Position") != pos:
            raise Refused(oid, "position not applied, nothing written")
    for oid in port.reflagged:
        if result[oid].attrib != edited[oid].attrib or kids(result[oid]) != kids(edited[oid]):
            raise Refused(oid, "flags not applied, nothing written")
    for oid in port.added:
        if ET.tostring(result[oid]).strip() != ET.tostring(edited[oid]).strip():
            raise Refused(oid, "added object differs from the edited map, nothing written")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, help="base packed map or unpacked folder (default: original/ at --rev)")
    parser.add_argument("--rev", default="HEAD", help="git revision for the default base")
    parser.add_argument("--edited", type=Path, default=EDITED)
    parser.add_argument("--check", action="store_true", help="report only, write nothing")
    parser.add_argument(
        "--skip", action="append", default=[], metavar="ID", help="leave this object's change out (repeatable)"
    )
    args = parser.parse_args()

    base = objects_from_archive(args.base or base_from_git(args.rev))
    edited_text = objects_text(args.edited)
    edited = parse_objects(edited_text)
    src_text = SRC_OBJECTS.read_bytes().decode("utf-8")
    src = parse_objects(src_text)
    skip = set(args.skip)
    port = plan(base, edited, src, skip)
    report(port, base, edited, skip)
    if args.check:
        return 0
    src_text = rewrite(src_text, edited_text, port)
    verify(parse_objects(src_text), src, edited, port)
    SRC_OBJECTS.write_bytes(src_text.encode("utf-8"))
    print(f"wrote {SRC_OBJECTS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
