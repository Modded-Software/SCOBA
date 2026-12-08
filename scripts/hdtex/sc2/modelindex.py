"""The textures the model files of a dataset name (R-HD-3).

The files are those of the `CModel` entries the dataset shows, with
variations: every entry of the game's catalogs, or with a map folder as
layer those the map shows (`shown.py`). No list of units or models is typed
in.

Reading a model file takes time, so what each file names is kept in one
index file. A file of the game's storage is kept by its path there: it does
not change. A file of a dataset's own layer is kept by its hash.
"""

from __future__ import annotations

import logging
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from hdtex.core.doc import Frozen
from hdtex.core.store import file_sha256, read_json, write_json

from . import m3tex, shown
from .catalog import Catalog, CatalogError
from .sources import SourceError, file_name, stored_name
from .storage import GAP_FILES, GAP_MODELS, OWN, Storage

FORMAT = 3  # 3: each layer's `moves`, `spans` and `triangles` (m3tex.layers)
FILE = "model-layers.json"
CATALOG = shown.MODELS
PARALLEL_FROM = 64  # fewer files than this are read in this process: starting others takes longer
PROGRESS = 500  # files between two lines of the log
SINGLE = (1, 1)

LOG = logging.getLogger(__name__)


class NoExtension(SourceError):
    def __init__(self, base: str) -> None:
        super().__init__(f"model path without an extension: {base}")


class ModelFile(Frozen):
    entry: str  # CModel id
    asset: str  # game path of this file, as the storage spells it
    origin: str
    base: str  # the entry's Model value; variations share it
    name: str  # the file name as the catalog spells it


def _file_order(file: ModelFile) -> tuple[str, str, str, str, str]:
    """Model files sort by entry, then asset, origin, base and name."""
    return file.entry, file.asset, file.origin, file.base, file.name


class Use(Frozen):
    """One texture and the model files that read it with the same cells.

    Model files may read one texture with different flip book cells. A
    result has one set of cells. So the cells most files use hold, and a
    file that reads the texture another way keeps the original (R-HD-56).
    """

    asset: str  # as the storage spells it
    origin: str | None  # None: the dataset cannot show the file
    slots: tuple[str, ...]  # of `files`
    materials: tuple[str, ...]  # material lists of `files`, such as standardMaterials
    files: tuple[ModelFile, ...]  # the files that read it with `grid`; all of them when `grid` is None
    video: bool
    flipbook: bool
    # (columns, rows) most files read it with; a layer without a flip book counts as (1, 1).
    # None: no file reads it with known cells, or as many files read it one way as another.
    grid: tuple[int, int] | None
    others: tuple[ModelFile, ...]  # the files that read it with other cells
    repeats: bool  # it tiles: `repeating` of the layers of `files`


class Readable(Frozen):
    """What one model file names."""

    layers: tuple[m3tex.Layer, ...]


class Unread(Frozen):
    """A model file that cannot be read, and why."""

    error: str


class LayerIndex(Frozen):
    """The index file: what each model file names, by its key (`layers`)."""

    format: int
    files: dict[str, Readable | Unread]


def variation_assets(base: str, count: int) -> list[str]:
    """`Dir\\Name.m3` with N variations is `Dir\\Name_00.m3` to `Dir\\Name_<N-1>.m3`."""
    stem, dot, extension = base.rpartition(".")
    if not dot:
        raise NoExtension(base)
    return [f"{stem}_{index:02d}.{extension}" for index in range(count)]


def _assets(catalog: Catalog, entry: str) -> tuple[str, list[str]] | None:
    """The Model value of a `CModel` entry and the model files it names. None: it names no Model."""
    base = catalog.field(entry, "Model")
    stated = catalog.field(entry, "VariationCount")
    count = int(stated) if stated else 0  # the editor leaves out a count of 0
    if not base:
        return None
    return base, variation_assets(base, count) if count else [base]


def model_files(storage: Storage) -> list[ModelFile]:
    """Every model file of the dataset's `CModel` entries, as far as the dataset holds the file.

    Every entry has owners and textures, placed or not (operator
    2026-11-25).
    """
    catalog = storage.catalog(CATALOG)
    every = catalog.ids("CModel")
    files: list[ModelFile] = []
    unnamed: list[str] = []
    absent: list[str] = []
    for entry in every:
        try:
            named = _assets(catalog, entry)
        except (CatalogError, SourceError, ValueError) as error:
            unnamed.append(f"{entry}: {error}")
            continue
        if named is None:
            unnamed.append(f"{entry}: no Model")
            continue
        base, assets = named
        for asset in assets:
            origin = storage.origin(asset)
            if origin is None:
                absent.append(asset)
            else:
                files.append(
                    ModelFile(entry=entry, asset=stored_name(asset), origin=origin, base=base, name=file_name(asset))
                )
    storage.gaps[GAP_MODELS] = tuple(unnamed)
    storage.gaps[GAP_FILES] = tuple(absent)
    LOG.info(
        "%s: %d model files of %d CModel entries; %d entries name no file (first: %s); "
        "%d named files are not there (first: %s)",
        storage.name,
        len(files),
        len(every),
        len(unnamed),
        unnamed[:1],
        len(absent),
        absent[:1],
    )
    return files


def shown_files(storage: Storage, read: Models) -> list[ModelFile]:
    """The model files of the entries the map shows: what a bake must cover in the map (R-HD-54, the package).

    No layer: every file.
    """
    wanted = shown.entries(storage)
    if wanted is None:
        return list(read.files)
    files = [file for file in read.files if file.entry in wanted]
    LOG.info("%s: the map shows %d of %d model files", storage.name, len(files), len(read.files))
    return files


def read_layers(path: str) -> Readable | Unread:
    """What one model file names. A file that cannot be read gives its error."""
    try:
        found = m3tex.layers(m3tex.load(Path(path)))
    except m3tex.ModelError as error:
        return Unread(error=str(error))
    return Readable(layers=tuple(found))


def _kept(path: Path) -> dict[str, Readable | Unread]:
    """What the index file holds. A file of another format is read again."""
    if not path.is_file():
        return {}
    kept = read_json(path)
    if not isinstance(kept, dict) or kept.get("format") != FORMAT:
        return {}
    return dict(LayerIndex.model_validate(kept).files)


def _read_all(storage: Storage, wanted: list[str]) -> list[Readable | Unread]:
    """What each model file names, in the order of `wanted`; many files are read in parallel."""
    if len(wanted) < PARALLEL_FROM:
        return [read_layers(found) for found in wanted]
    start = time.monotonic()
    read: list[Readable | Unread] = []
    # The pool starts one worker a processor.
    with ProcessPoolExecutor() as pool:
        for found in pool.map(read_layers, wanted, chunksize=16):
            read.append(found)
            if len(read) % PROGRESS == 0:
                LOG.info(
                    "%s: read %d of %d model files in %.0f s",
                    storage.name,
                    len(read),
                    len(wanted),
                    time.monotonic() - start,
                )
    return read


def layers(storage: Storage, files: list[ModelFile], index: Path) -> dict[str, list[m3tex.Layer]]:
    """Origin -> the layers of that model file. A file that cannot be read has none, and the log names it."""
    path = index / FILE
    known = _kept(path)
    storage.fetch(file.origin for file in files)
    paths = {file.origin: storage.file(file.origin) for file in files}
    keys = {
        origin: f"sha256:{file_sha256(found)}" if origin.startswith(OWN) else origin for origin, found in paths.items()
    }
    unread = sorted(origin for origin, key in keys.items() if key not in known)
    if unread:
        start = time.monotonic()
        read = _read_all(storage, [str(paths[origin]) for origin in unread])
        known.update({keys[origin]: found for origin, found in zip(unread, read, strict=True)})
        write_json(path, LayerIndex(format=FORMAT, files=known).model_dump(mode="json"))
        LOG.info(
            "%s: read %d model files in %.1f s; %s now holds %d",
            storage.name,
            len(unread),
            time.monotonic() - start,
            path,
            len(known),
        )
    broken = {origin: held for origin, key in sorted(keys.items()) if isinstance(held := known[key], Unread)}
    if broken:
        first = next(iter(broken))
        LOG.info(
            "%s: %d model files cannot be read (first: %s: %s)", storage.name, len(broken), first, broken[first].error
        )
    return {
        origin: list(held.layers) if isinstance(held := known[key], Readable) else [] for origin, key in keys.items()
    }


def cells(
    items: list[tuple[ModelFile, m3tex.Layer]],
) -> tuple[tuple[int, int] | None, set[ModelFile]]:
    """The cells most model files read a texture with, and those files. None and every file: no such cells.

    A file whose layers read it with different cells, or with a flip book of
    unknown cells, agrees with nobody and counts for nothing.
    """
    read: dict[ModelFile, set[tuple[int, int] | None]] = {}
    for file, layer in items:
        read.setdefault(file, set()).add(layer.grid if layer.flipbook else SINGLE)
    votes = Counter(next(iter(grids)) for grids in read.values() if len(grids) == 1 and None not in grids)
    ranked = votes.most_common(2)
    if not ranked or (len(ranked) > 1 and ranked[0][1] == ranked[1][1]):
        return None, set(read)
    return ranked[0][0], {file for file, grids in read.items() if grids == {ranked[0][0]}}


def repeating(layers: list[m3tex.Layer]) -> bool:
    """Whether a texture tiles: a layer that names it tiles or scrolls (m3tex.moves), or at least
    m3tex.TILE_SHARE of the triangles drawn with it span a whole-number line of their coordinates."""
    triangles = sum(layer.triangles for layer in layers)
    spans = sum(layer.spans for layer in layers)
    return any(layer.moves for layer in layers) or (triangles > 0 and spans >= m3tex.TILE_SHARE * triangles)


class Models(Frozen):
    """The model files of a dataset and what each names: read once, for its textures and its owners."""

    files: list[ModelFile]
    layers: dict[str, list[m3tex.Layer]]


def models(storage: Storage, index: Path) -> Models:
    files = model_files(storage)
    return Models(files=files, layers=layers(storage, files, index))


def uses(storage: Storage, read: Models) -> list[Use]:
    """Every texture a model file of the dataset names, in asset order."""
    found = read.layers
    grouped: dict[str, list[tuple[ModelFile, m3tex.Layer]]] = {}
    for file in read.files:
        for layer in found[file.origin]:
            grouped.setdefault(stored_name(layer.path), []).append((file, layer))
    listed = []
    apart = 0
    for asset in sorted(grouped):
        items = grouped[asset]
        grid, agreed = cells(items)
        mine = [layer for file, layer in items if file in agreed]
        others = {file for file, _layer in items} - agreed
        apart += bool(others)
        listed.append(
            Use(
                asset=asset,
                origin=storage.origin(asset),
                slots=tuple(sorted({layer.slot for layer in mine})),
                materials=tuple(sorted({layer.material for layer in mine})),
                files=tuple(sorted(agreed, key=_file_order)),
                video=any(layer.video for layer in mine),
                flipbook=any(layer.flipbook for layer in mine),
                grid=grid,
                others=tuple(sorted(others, key=_file_order)),
                repeats=repeating(mine),
            )
        )
    LOG.info(
        "%s: %d textures named by model files; %d of them are read with other cells by some files, "
        "which keep the original",
        storage.name,
        len(listed),
        apart,
    )
    return listed
