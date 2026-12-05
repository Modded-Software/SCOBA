"""The skill tooltips against the data (R-PROG-87).

Every skill has its own button face with a name and a tooltip in the map's
enUS GameStrings.txt; no two skills share a name. Every `<d ref>` of a
tooltip names a catalog field that exists in the data stack, so the number
it shows follows the data. A ref may be one field or a product of fields
and numbers (`A*B`, `A*100`).
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from pathlib import Path

from pydantic import BaseModel, ConfigDict

import workpaths

from .sheet import skill_ids
from .stack import Stack, load

STRINGS = Path("enUS.SC2Data") / "LocalizedData" / "GameStrings.txt"
REF_RE = re.compile(r'<d ref="([^"]+)"')
SEG_RE = re.compile(r"(\w+)(?:\[(\w+)\])?")
CATALOG_KEYS = {"Abil": "abil", "Effect": "effect", "Behavior": "behavior"}
# The command of a skill's button: Execute, or On for a toggle.
FACE_CMDS = ("Execute", "On")
# A catalog field ref: Catalog,Id,Field.
FIELD_PARTS = 3


class Ref(BaseModel):
    """One `<d ref>` of a tooltip: its value, or why it has none."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    face: str
    text: str
    value: float | None
    error: str = ""


class NotAField(ValueError):
    def __init__(self, text: str) -> None:
        super().__init__(f"not Catalog,Id,Field: {text}")


class NotAProduct(ValueError):
    def __init__(self, ref: str) -> None:
        super().__init__(f"only products are read: {ref}")


class NoEntry(KeyError):
    def __init__(self, catalog: str, ident: str) -> None:
        super().__init__(f"no {catalog} entry {ident}")


class NoField(KeyError):
    def __init__(self, catalog: str, ident: str, path: str) -> None:
        super().__init__(f"{catalog} {ident} has no field {path}")


def strings(source_map: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in (source_map / STRINGS).read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.partition("=")
        if sep:
            out[key] = value
    return out


def _pick(children: list[ET.Element], idx: str | None) -> ET.Element | None:
    if idx is None:
        return children[0]
    for child in children:
        if child.get("index") == idx:
            return child
    plain = [c for c in children if c.get("index") is None]
    if idx.isdigit() and int(idx) < len(plain):
        return plain[int(idx)]
    return None


def _walk(el: ET.Element, segs: list[str]) -> str | None:
    node = el
    for i, seg in enumerate(segs):
        m = SEG_RE.fullmatch(seg)
        if m is None:
            return None
        name, idx = m.group(1), m.group(2)
        last = i == len(segs) - 1
        children = node.findall(name)
        if not children:
            # The last part may be an attribute: AreaArray[0].Radius.
            return node.get(name) if last and idx is None else None
        picked = _pick(children, idx)
        if picked is None:
            return None
        if last:
            return picked.get("value")
        node = picked
    return None


def field(stack: Stack, ident: str, path: str) -> str | None:
    """The nearest value of a dotted catalog field path along the entry's chain."""
    segs = path.split(".")
    for el in stack.chain(ident):
        got = _walk(el, segs)
        if got is not None:
            return got.replace("##id##", ident)
    return None


def term(stacks: dict[str, Stack], text: str) -> float:
    """One factor of a ref: a number, or Catalog,Id,Field."""
    parts = text.split(",")
    if len(parts) == 1:
        return float(text)
    if len(parts) != FIELD_PARTS or parts[0] not in CATALOG_KEYS:
        raise NotAField(text)
    catalog, ident, path = parts
    stack = stacks[CATALOG_KEYS[catalog]]
    if ident not in stack.entries:
        raise NoEntry(catalog, ident)
    got = field(stack, ident, path)
    if got is None:
        raise NoField(catalog, ident, path)
    return float(got)


def evaluate(stacks: dict[str, Stack], ref: str) -> float:
    if any(op in ref for op in "+/()"):
        raise NotAProduct(ref)
    value = 1.0
    for part in ref.split("*"):
        value *= term(stacks, part.strip())
    return value


def read_ref(stacks: dict[str, Stack], face: str, ref: str) -> Ref:
    """The ref's value, or why the data has none."""
    try:
        return Ref(face=face, text=ref, value=evaluate(stacks, ref))
    except (KeyError, ValueError) as exc:
        return Ref(face=face, text=ref, value=None, error=str(exc))


def check_refs(stacks: dict[str, Stack], texts: dict[str, str], faces: list[str]) -> list[Ref]:
    return [
        read_ref(stacks, face, ref) for face in faces for ref in REF_RE.findall(texts.get(f"Button/Tooltip/{face}", ""))
    ]


def skill_face(abils: Stack, ident: str) -> str | None:
    for cmd in FACE_CMDS:
        face = field(abils, ident, f"CmdButtonArray[{cmd}].DefaultButtonFace")
        if face:
            return face
    return None


def problems(stacks: dict[str, Stack], texts: dict[str, str], skills: Sequence[str]) -> list[str]:
    """Every rule of R-PROG-87 this module can read, broken; empty when all hold."""
    out: list[str] = []
    faces: list[str] = []
    names: dict[str, str] = {}
    for ident in skills:
        face = skill_face(stacks["abil"], ident)
        if face is None:
            out.append(f"{ident}: no button face")
            continue
        faces.append(face)
        name = texts.get(f"Button/Name/{face}")
        if not name:
            out.append(f"{ident}: face {face} has no own name")
        elif name in names:
            out.append(f"{ident}: name {name!r} is also {names[name]}'s")
        else:
            names[name] = ident
        if not texts.get(f"Button/Tooltip/{face}"):
            out.append(f"{ident}: face {face} has no own tooltip")
    out += [f"{r.face}: {r.text}: {r.error}" for r in check_refs(stacks, texts, faces) if r.value is None]
    return out


def main() -> int:
    """Print every tooltip ref with its value, then each problem."""
    stock_dir = workpaths.path("SC2RES") / "extract"
    built = workpaths.path("SC2_BUILT_MAP")
    stacks = {key: load(stock_dir, built, key) for key in ("abil", "effect", "behavior")}
    texts = strings(built)
    skills = skill_ids(built)
    faces = [face for face in (skill_face(stacks["abil"], s) for s in skills) if face]
    for ref in check_refs(stacks, texts, faces):
        print(f"{ref.face}: {ref.text} = {ref.value if ref.value is not None else ref.error}")
    found = problems(stacks, texts, skills)
    for line in found:
        print(f"FAIL: {line}")
    print(f"tips: {len(skills)} skills, {len(found)} problems")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
