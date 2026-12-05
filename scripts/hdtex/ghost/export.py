"""What the Ghost build's models draw with, by NODExport (SPEC-HD-TEXTURES 6.2, R-HD-151).

The catalog names the models and the templates. `nod` names each model's
materials. One `materials` call finds every material by the lookup of
SPEC-VIEWER-GHOST 4.4. Nothing here reads a NOD, NSA or NOT file: the
lookup is NODExport's alone. The texture coordinates of each model's
export say which of its materials repeat their texture (`repeating`).

The listing is kept in the game's index folder, named by the signature
of the files it read. A listing of another signature is removed.
"""

from __future__ import annotations

import hashlib
import json
import logging
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict, ValidationError
from pydantic.alias_generators import to_camel

from hdtex.core.doc import Frozen
from hdtex.core.store import write_json

from .build import MODELS, Build, BuildError, by_lower, files, signature

LOG = logging.getLogger(__name__)
FORMAT = 2  # 2: `repeats`, the materials of each model that repeat their texture
# A vertex of `NODExport nod`'s binary: float3 position, float3 normal, float2 uv, uint8[4] bones, float[4] weights.
STRIDE = 52
UV_AT = 24
INDEX_BYTES = 4  # an index of the binary is a uint32
# How far past a whole number a triangle's u or v may reach and still not repeat the texture: Nova's
# eyelashes reach 1.004 from 0.103 (measured 2026-11-26).
SPAN_SLACK = 0.02
PREFIX = "listing-"
JOBS = 8
SAID = 400  # how much of NODExport's error output an error repeats
DONE, REFUSED = 0, 1  # NODExport's exit statuses; any other is an error
# The material keys NODExport exports as texture files (nodexport_materials.cpp).
TEXTURE_KEYS = ("texture", "texture2", "glow", "envmap", "detail")
SHADER = "shader"


class Answer(BaseModel):
    """NODExport's JSON, as far as this module reads it. Keys it does not read are left."""

    model_config = ConfigDict(
        extra="ignore",
        frozen=True,
        strict=True,
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
    )


class Refusal(Answer):
    """Why NODExport refused a call."""

    error: str


class Group(Answer):
    material: int
    first_index: int
    index_count: int


class NodAnswer(Answer):
    """`nod`: one model's materials and how its binary is laid out (nodexport_nod.cpp)."""

    materials: list[str]
    vertex_stride: int
    index_count: int
    index_offset: int
    groups: list[Group]


class CatalogModel(Answer):
    file: str


class CatalogRefused(Answer):
    name: str
    error: str


class CatalogTemplate(Answer):
    name: str
    model: str | None


class CatalogAnswer(Answer):
    """`catalog`: the models and templates of the build (nodexport_catalog.cpp)."""

    models: list[CatalogModel]
    refused_models: list[CatalogRefused]
    templates: list[CatalogTemplate]


class MaterialAnswer(Answer):
    name: str
    step: str
    properties: list[tuple[str, str]]
    textures: dict[str, str | None]


class MaterialsAnswer(Answer):
    """`materials`: each material by the lookup of SPEC-VIEWER-GHOST 4.4 (nodexport_materials.cpp)."""

    materials: list[MaterialAnswer]


class Refused(Frozen):
    """A model file NODExport refused, and why."""

    name: str
    error: str


class Exported(Frozen):
    """The material names of one model and those of them that repeat their texture."""

    names: list[str]
    repeats: list[str]


class Material(Frozen):
    step: str  # the lookup step that found it; "none": no step did
    shader: str  # lower case; empty: the material names none
    textures: dict[str, str | None]  # key -> its file, relative to the build; None: the file is missing


class Template(Frozen):
    name: str
    model: str  # the model file, relative to the build


class Listing(Frozen):
    """What the build's models draw with: the file kept in the index folder."""

    format: int
    models: dict[str, list[str]]  # model file -> its material names
    repeats: dict[str, list[str]]  # model file -> the materials that repeat their texture
    refused: list[Refused]
    templates: list[Template]
    materials: dict[str, Material]


class ExporterFailed(BuildError):
    def __init__(self, mode: str, code: int, said: str) -> None:
        super().__init__(f"NODExport {mode} ended with exit status {code}: {said}")


class NotAnswer(BuildError):
    def __init__(self, path: Path, error: ValueError) -> None:
        super().__init__(f"NODExport wrote no answer this module reads to {path.name}: {error}")


class ExportFields(BuildError):
    def __init__(self, rel: str, error: ValidationError) -> None:
        super().__init__(f"{rel}: the export has not the fields this module reads: {error}")


class BinarySize(BuildError):
    def __init__(self, rel: str, binary: bytes, answer: NodAnswer) -> None:
        super().__init__(
            f"{rel}: the export's binary is {len(binary)} bytes, not {answer.index_offset} of {STRIDE}-byte vertices "
            f"and {answer.index_count} indices"
        )


class IndexPastVertices(BuildError):
    def __init__(self, rel: str) -> None:
        super().__init__(f"{rel}: a group of the export names indices past its vertices")


class ModeRefused(BuildError):
    def __init__(self, mode: str, error: str) -> None:
        super().__init__(f"NODExport {mode} refused: {error}")


class NotListing(BuildError):
    def __init__(self, path: Path, error: ValidationError) -> None:
        super().__init__(f"{path} is no listing of format {FORMAT}: {error}")


def _run(build: Build, *args: str) -> bool:
    """One NODExport call. False: it refused, and its JSON says why. Any other end is an error."""
    try:
        subprocess.run([str(build.exporter), *args], capture_output=True, text=True, check=True)
    except subprocess.CalledProcessError as error:
        if error.returncode != REFUSED:
            raise ExporterFailed(args[0], error.returncode, error.stderr.strip()[-SAID:]) from error
        exported = False
    else:
        exported = True
    return exported


def _read[Read: Answer](path: Path, shape: type[Read]) -> Read:
    """NODExport's JSON. A material with a key twice names its file twice; the last counts, as the viewer's JSON.parse
    reads it."""
    try:
        return shape.model_validate_json(path.read_text(encoding="utf-8"))
    except ValidationError as error:
        raise NotAnswer(path, error) from error


def repeating(answer: NodAnswer, binary: bytes, rel: str) -> list[str]:
    """The materials of one exported model whose texture repeats: a triangle of theirs spans a whole-number line of u
    or v.

    A triangle that spans one samples across the texture's border, so the texture tiles there. A triangle moved
    whole by a whole number does not (SPEC-HD-TEXTURES 6.2).
    """
    offset = answer.index_offset
    if answer.vertex_stride != STRIDE or offset % STRIDE or len(binary) != offset + INDEX_BYTES * answer.index_count:
        raise BinarySize(rel, binary, answer)
    data = np.frombuffer(binary, dtype=np.uint8)
    uv = data[:offset].reshape(-1, STRIDE)[:, UV_AT : UV_AT + 8].copy().view(np.float32).reshape(-1, 2)
    indices = data[offset:].copy().view(np.uint32)
    found: set[str] = set()
    for group in answer.groups:
        triangles = indices[group.first_index : group.first_index + group.index_count]
        if len(triangles) % 3 or (len(triangles) and int(triangles.max()) >= len(uv)):
            raise IndexPastVertices(rel)
        corners = uv[triangles.reshape(-1, 3)]
        low, high = corners.min(axis=1), corners.max(axis=1)
        if (np.floor(high - SPAN_SLACK) > np.floor(low + SPAN_SLACK)).any():
            found.add(answer.materials[group.material])
    return sorted(found)


def _model_materials(build: Build, rel: str, scratch: Path) -> Exported | Refused:
    """The material names of one model and those of them that repeat their texture; or why NODExport refused it."""
    out = scratch / f"{hashlib.sha256(rel.encode()).hexdigest()}.json"
    binary = out.with_suffix(".bin")
    ok = _run(build, "nod", str(build.root / rel), str(out), str(binary))
    try:
        if not ok:
            return Refused(name=rel, error=_read(out, Refusal).error)
        answer = _read(out, NodAnswer)
        return Exported(names=answer.materials, repeats=repeating(answer, binary.read_bytes(), rel))
    finally:
        binary.unlink(missing_ok=True)
        out.unlink(missing_ok=True)


def _material(found: MaterialAnswer) -> Material:
    # A material that names no shader property draws with none: no shader is hidden then (game.hidden).
    shader = next((value for key, value in found.properties if key.lower() == SHADER), "")
    textures = {key: found.textures[key] for key in TEXTURE_KEYS if key in found.textures}
    return Material(step=found.step, shader=shader.lower(), textures=textures)


def _materials(build: Build, names: list[str], scratch: Path) -> dict[str, Material]:
    """Each material name: its lookup step, its shader and its texture files (relative to the build; None when
    missing)."""
    listed, out = scratch / "names.txt", scratch / "materials.json"
    listed.write_text("".join(f"{name}\n" for name in names), encoding="utf-8")
    if not _run(build, "materials", str(build.root), str(listed), str(out)):
        raise ModeRefused("materials", _read(out, Refusal).error)
    return {material.name: _material(material) for material in _read(out, MaterialsAnswer).materials}


def _find(lower: dict[str, str], folder: str, name: str, ext: str) -> str | None:
    """A file named by another file, without regard to case; `ext` appended to a name without one
    (SPEC-VIEWER-GHOST 4.6)."""
    exact = lower.get(f"{folder}/{name}".lower())
    if exact is not None or "." in name.rsplit("/", 1)[-1]:
        return exact
    return lower.get(f"{folder}/{name}{ext}".lower())


def _make(build: Build, listed: list[str], scratch: Path) -> Listing:
    out = scratch / "catalog.json"
    if not _run(build, "catalog", str(build.root), str(out)):
        raise ModeRefused("catalog", _read(out, Refusal).error)
    catalog = _read(out, CatalogAnswer)
    lower = by_lower(listed)
    refused = [Refused(name=one.name, error=one.error) for one in catalog.refused_models]
    rels = [f"{MODELS}/{model.file}" for model in catalog.models]
    with ThreadPoolExecutor(max_workers=JOBS) as pool:
        named = list(pool.map(lambda rel: _model_materials(build, rel, scratch), rels))
    models: dict[str, list[str]] = {}
    repeats: dict[str, list[str]] = {}
    for rel, read in zip(rels, named, strict=True):
        if isinstance(read, Refused):
            refused.append(read)
        else:
            models[rel] = read.names
            repeats[rel] = read.repeats
    templates = []
    for template in catalog.templates:
        found = _find(lower, MODELS, template.model, ".nod") if template.model else None
        if found is not None and found in models:
            templates.append(Template(name=template.name, model=found))
    every = sorted({name for names in models.values() for name in names})
    return Listing(
        format=FORMAT,
        models=models,
        repeats=repeats,
        refused=refused,
        templates=templates,
        materials=_materials(build, every, scratch),
    )


def _kept(path: Path) -> Listing | None:
    """The listing kept at `path`. None: there is none, or one of another format."""
    if not path.is_file():
        return None
    found = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(found, dict) or found.get("format") != FORMAT:
        return None
    try:
        return Listing.model_validate(found)
    except ValidationError as error:
        raise NotListing(path, error) from error


def listing(build: Build, index: Path) -> tuple[Listing, list[str]]:
    """The listing of the build, made when its files changed; and the files it read."""
    listed = files(build.root)
    kept = index / f"{PREFIX}{signature(build.root, listed)}.json"
    found = _kept(kept)
    if found is not None:
        return found, listed
    index.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=index, prefix=".export-") as scratch:
        made = _make(build, listed, Path(scratch))
    for old in index.glob(f"{PREFIX}*.json"):
        old.unlink()
    write_json(kept, made.model_dump(mode="json"))
    LOG.info(
        "ghost: %d models (%d refused), %d templates, %d materials listed by NODExport",
        len(made.models),
        len(made.refused),
        len(made.templates),
        len(made.materials),
    )
    return made, listed
