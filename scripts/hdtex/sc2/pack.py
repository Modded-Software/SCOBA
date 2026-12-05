"""Put baked texture files into a map folder, with what makes the game load them (SPEC-HD-TEXTURES 5.2).

What a model file shows, per texture, is decided by layer: the bake of the
unit, then of the actor, then of the model file, then the texture's own
bake, then the original. A texture baked on its own is named by a catalog
field (terrain): the field is set to the packaged file. A model file that
shows a packaged texture is copied, the copy names the packaged file, and
the `CModel` that shows it is pointed at the copy (`owned.py` for a unit
or an actor). All files of such a `CModel` are copied, because its
variations share one base path.
"""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

from hdtex.core.interfaces import MODEL, OwnerBake, Packed

from . import m3tex, modelindex, owned, packaged, terrain
from .check import hd_references, mixed_terrain
from .owned import Baked, Key, Packaging
from .owners import model_key
from .packaged import HD_MODEL_DIR
from .sources import (
    HD_DIR,
    HD_MARK,
    MODEL_MARK,
    SourceError,
    file_name,
    marked_name,
    stored_name,
    tagged_mark,
)

TERRAIN = "terrain"
MODEL_KIND = "model"
MARKS = {TERRAIN: HD_MARK, MODEL_KIND: MODEL_MARK}

LOG = logging.getLogger(__name__)


class NoPackageRule(SourceError):
    def __init__(self, asset: str, kind: str) -> None:
        super().__init__(f"{asset}: no rule packages a texture of kind {kind}")


class SharedName(SourceError):
    def __init__(self, asset: str, other: str, name: str) -> None:
        super().__init__(f"{asset} and {other} share the file name {name}; one of them must keep its original")


class SharedModelName(SourceError):
    def __init__(self, origin: str, other: str, name: str) -> None:
        super().__init__(
            f"the model files {origin} and {other} share the name {name}; their textures cannot both be packaged"
        )


class MixedTerrain(SourceError):
    def __init__(self, dataset: str, mixed: list[tuple[str, str]]) -> None:
        places = ", ".join(f"{entry}.{field}" for entry, field in mixed)
        super().__init__(
            f"the bakes of {dataset} upscale some terrain textures the map paints with, but not {places}: "
            "sharp and soft ground would lie side by side. Bake a variant of each, or unbake all of them"
        )


class CopyUnread(m3tex.ModelError):
    def __init__(self, name: str) -> None:
        super().__init__(f"{name}: the written copy does not read back with the new texture paths")


def map_file(map_dir: Path, map_path: str) -> Path:
    return map_dir.joinpath(*map_path.replace("/", "\\").split("\\"))


def packaged_paths(files: list[Packed], first: dict[str, str], spelled: dict[str, str]) -> dict[Key, str]:
    """(asset, variant) -> the path its packaged file gets in the map. Two files must not get one path.

    `first`: asset -> the variant that keeps the plain marked name; another
    variant of that texture gets a tag of its id. `spelled`: asset -> its
    file name as a catalog spells it. Other build steps and data files name
    packaged files that way. A texture only model files name keeps the
    storage's spelling.
    """
    paths: dict[Key, str] = {}
    owners: dict[str, Key] = {}
    for item in sorted(
        files,
        key=lambda one: (
            one.texture.asset,
            one.variant != first.get(one.texture.asset),
            one.variant,
        ),
    ):
        asset = item.texture.asset
        if item.texture.kind not in MARKS:
            raise NoPackageRule(asset, item.texture.kind)
        name = spelled[asset] if asset in spelled else file_name(asset)
        mark = MARKS[item.texture.kind]
        if first.setdefault(asset, item.variant) != item.variant:
            mark = tagged_mark(item.variant)
        path = f"{HD_DIR}\\{marked_name(name, mark)}"
        if owners.setdefault(path.lower(), (asset, item.variant)) != (asset, item.variant):
            raise SharedName(asset, owners[path.lower()][0], name)
        paths[asset, item.variant] = path
    return paths


def _model_bakes(owners: list[OwnerBake]) -> dict[str, dict[str, str]]:
    """Model owner id -> asset -> variant, for the bakes of model files."""
    return {bake.owner.id: bake.textures for bake in owners if bake.owner.layer == MODEL}


def _copy_models(packing: Packaging, baked: Baked) -> dict[tuple[str, str], str]:
    """Copy every model file of every `CModel` whose files show a packaged texture.

    Returns the Model value of each such entry. A file shows, per texture,
    its model file's bake, else the texture's own bake. A file that reads a
    texture with other flip book cells than its variant has keeps the
    original of it (R-HD-56).
    """
    storage = packing.storage
    # Only the models the map shows get a copy (R-HD-54).
    files = modelindex.model_files(storage, shown_only=True)
    layers = modelindex.layers(storage, files, packing.index)
    apart = {(file.origin, asset) for asset, use in packing.uses.items() for file in use.others}
    shows: dict[str, dict[str, str]] = {}
    for file in files:
        # A model file without a bake of its own shows what its textures' own bakes show.
        named = baked.models.get(model_key(file.base), {})
        assets = {stored_name(layer.path) for layer in layers[file.origin]}
        wanted = {}
        for asset in sorted(assets):
            variant = named.get(asset) or packing.alone.get(asset)
            if variant and (asset, variant) in baked.paths and (file.origin, asset) not in apart:
                wanted[asset] = baked.paths[asset, variant]
        shows[file.origin] = wanted
    if apart:
        LOG.info(
            "%s: %d model files keep the original of a packaged texture: they read it with other cells "
            "(first: %s reads %s)",
            storage.name,
            len({origin for origin, _asset in apart}),
            *min(apart),
        )
    touched = {file.entry for file in files if shows[file.origin]}
    owners: dict[str, str] = {}
    names: dict[str, str] = {}
    values: dict[tuple[str, str], str] = {}
    for file in files:
        if file.entry not in touched:
            continue
        # The copy keeps the file name as the catalog spells it: other build steps and data files name it so.
        name = names.setdefault(file.origin, file.name)
        if owners.setdefault(name.lower(), file.origin) != file.origin:
            raise SharedModelName(file.origin, owners[name.lower()], name)
        copy = map_file(packing.target, f"{HD_MODEL_DIR}\\{name}")
        # Several entries may show one file. The copy is read again: it must name the new textures.
        if not copy.is_file() and not owned.copy_model(
            storage, file.origin, copy, shows[file.origin], layers[file.origin]
        ):
            raise CopyUnread(name)
        values[file.entry, "Model"] = f"{HD_MODEL_DIR}\\{file_name(file.base)}"
    return values


def package(packing: Packaging, files: list[Packed], owners: list[OwnerBake]) -> dict[Key, str]:
    """Copy the baked files into the map folder `packing.target` and name them there.

    Returns (asset, variant) -> path in the map. A folder is packaged once
    (packaged.require_unpackaged).
    """
    storage, target, alone = packing.storage, packing.target, packing.alone
    packaged.require_unpackaged(target)
    in_terrain = {
        asset for asset in alone if any(item.texture.asset == asset and item.texture.kind == TERRAIN for item in files)
    }
    ground = {use.asset: use for use in terrain.uses(storage)} if in_terrain else {}
    paths = packaged_paths(files, dict(alone), {asset: ground[asset].name for asset in in_terrain})
    if not paths:
        LOG.info("%s: no bake names a variant; nothing is copied into %s", storage.name, target)
        return {}
    # Found here before a file is written; `check` finds the same in a built map.
    upscaled = {place for asset in in_terrain for place in ground[asset].fields}
    if mixed := mixed_terrain(storage.layer, upscaled) if storage.layer is not None else []:
        raise MixedTerrain(storage.name, mixed)
    lines: packaged.Lines = {}
    for asset in sorted(in_terrain):
        for entry, field in ground[asset].fields:
            lines.setdefault((terrain.TEXTURES, terrain.ELEMENT), {})[entry, field] = paths[asset, alone[asset]]
    baked = Baked(paths=paths, models=_model_bakes(owners))
    # A model file may name a terrain texture too (zerus_4 on ZerusWaterfall): its copy names the same packaged file.
    values = _copy_models(packing, baked)
    made = owned.package(packing, baked, [bake for bake in owners if bake.owner.layer != MODEL])
    values.update(made.values)
    if values:
        lines[modelindex.CATALOG, "CModel"] = values
    for key, found in made.lines.items():
        lines.setdefault(key, {}).update(found)
    packaged.name_files(target, lines, made.entries)
    # A variant goes in when a catalog line or a model copy names it. One that
    # only a hidden layer names (an actor's bake under its unit's original) stays out.
    named = hd_references(target)
    shown = {key: path for key, path in paths.items() if path.rsplit("\\", 1)[-1].lower() in named}
    for item in files:
        key = (item.texture.asset, item.variant)
        if key not in shown:
            LOG.info(
                "%s: %s %s is baked and nothing shows it; it is not packaged",
                storage.name,
                *key,
            )
            continue
        copy = map_file(target, shown[key])
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(item.file, copy)
    LOG.info(
        "%s: %d files and %d model entries packaged into %s",
        storage.name,
        len(shown),
        len(values),
        target,
    )
    return shown
