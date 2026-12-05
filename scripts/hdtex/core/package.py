"""Package the bakes of a dataset: the baked files, through the game's adapter, and a record of them (R-HD-101 to 106).

The core decides what is packaged. The game decides where a file goes,
which entries it copies for an owner, and what makes the game load it.
"""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

from . import bakes, results, variants
from .dataset import Dataset
from .doc import Frozen
from .interfaces import OwnerBake, Packed
from .store import PACKAGE_RECORD as FILE
from .store import file_sha256, write_json
from .storerecords import PackageRecord, PackedFile, PackedOwner, PackedTexture

FORMAT = 2
FOLDER = "package"  # in a dataset's folder of the store: the package of a dataset no build packages
COMMAND = "scripts/hd_textures.py"

LOG = logging.getLogger(__name__)


class PackageError(RuntimeError):
    """Why the bakes cannot be packaged."""


class NotPackageable(PackageError):
    def __init__(self, dataset: str, problems: list[str]) -> None:
        super().__init__(f"{len(problems)} baked textures of {dataset} cannot be packaged:\n" + "\n".join(problems))


class NotTheFile(PackageError):
    def __init__(self, dataset: Dataset, item: Packed) -> None:
        fix = (
            f"request --game {dataset.adapter.id} --dataset {dataset.name}"
            f" --asset '{item.texture.asset}' --variant {item.variant}"
        )
        super().__init__(
            f"{item.texture.asset}: {item.file} is not the file its entry names;"
            f" remove its folder and run: {COMMAND} {fix}"
        )


class Baker(Frozen):
    """One bake of a variant: who bakes it, how to unbake that (R-HD-157), how to bake it again,
    and the file the bake took (its pin, R-HD-160; None: it has none)."""

    who: str
    unbake: str
    again: str
    pin: str | None


class Plan(Frozen):
    files: list[Packed]  # every (asset, variant) a bake names, once
    owners: list[OwnerBake]
    textures: dict[str, str]  # asset -> variant of a texture baked on its own
    problems: list[str]  # one per texture whose bake cannot be packaged, with the command that fixes it
    unused: list[str]  # owners and textures with a bake that the dataset does not use


class Packaged(Frozen):
    """A package in the store: its record and its folder."""

    record: PackageRecord
    target: str


def _plural(count: int) -> str:
    return "" if count == 1 else "s"


class Wanted(Frozen):
    """What the bakes of a dataset name."""

    bakers: dict[tuple[str, str], list[Baker]]  # (asset, variant) -> everyone who bakes it
    owners: list[OwnerBake]
    textures: dict[str, str]  # asset -> variant of a texture baked on its own
    unused: list[str]


def _wanted(dataset: Dataset) -> Wanted:
    """Everyone who bakes each (asset, variant), the owners' bakes, the textures baked alone, and the unused bakes."""
    baked = dataset.baked
    wanted: dict[tuple[str, str], list[Baker]] = {}
    owners: list[OwnerBake] = []
    unused: list[str] = []
    for owner_id, bake in sorted(baked.owners.items()):
        owner = dataset.owners.get(owner_id)
        if owner is None:
            unused.append(owner_id)
            continue
        # `original` stays in the owner's bake: it hides the bake of the layer below (R-HD-131). It packages no file.
        named = {asset: variant for asset, variant in bake.textures.items() if asset in owner.textures}
        unused += [f"{owner_id}: {asset}" for asset in sorted(set(bake.textures) - set(owner.textures))]
        owners.append(OwnerBake(owner=owner, textures=named))
        pins = baked.pins.owners.get(owner_id, {})
        for asset, variant in named.items():
            if variant == variants.ORIGINAL:
                continue
            # Quoted as it is, not by repr: that doubles each backslash of a model path, and the command names no owner.
            wanted.setdefault((asset, variant), []).append(Baker(
                who=f"{owner_id}, skin {bake.skin}",
                unbake=f"--owner '{owner_id}'",
                again=f"--owner '{owner_id}' --skin '{bake.skin}'",
                pin=pins.get(asset),
            ))  # fmt: skip
    textures: dict[str, str] = {}
    for asset, variant in sorted(baked.textures.items()):
        if asset not in dataset.textures:
            unused.append(asset)
            continue
        textures[asset] = variant
        wanted.setdefault((asset, variant), []).append(Baker(
            who="its own bake",
            unbake=f"--asset '{asset}'",
            again=f"--asset '{asset}' --variant {variant}",
            pin=baked.pins.textures.get(asset),
        ))  # fmt: skip
    return Wanted(bakers=wanted, owners=owners, textures=textures, unused=unused)


def _packed(dataset: Dataset, where: str, key: tuple[str, str], bakers: list[Baker]) -> Packed | str:
    """The file of one baked variant, or the problem that keeps it out of the package."""
    asset, variant = key
    # Everyone who bakes it, with their number and the command that unbakes each (R-HD-157).
    named = "\n".join([
        f"  baked by {len(bakers)} owner{_plural(len(bakers))}:",
        *(f"    {one.who}: {COMMAND} unbake {where} {one.unbake}" for one in bakers),
    ])  # fmt: skip
    if asset not in dataset.textures:
        return (
            f"{asset}: {variant} is baked and the dataset does not list the texture;"
            f" run: {COMMAND} index {where}\n{named}"
        )
    texture = dataset.texture(asset)
    made = dataset.made(texture)
    recipe, size = variants.split(variant)
    if reason := results.refusal(made, variant):
        if recipe not in made or made[recipe].stale:
            fix = f"run: {COMMAND} request {where} --asset '{asset}' --variant {variant}"
        else:  # a variant with a problem is not made better by making it again
            fix = "name another variant of it in each skin and bake again, or unbake"
        return f"{asset}: {reason}; {fix}\n{named}"
    # A bake pins the file it took. The id alone does not say that the file is still that one (R-HD-160).
    now = made[recipe].entry.files[str(size)].sha256
    off = [one for one in bakers if one.pin is not None and one.pin != now]
    if off:
        return (
            f"{asset}: {variant} is not the file {len(off)} bake{_plural(len(off))} took: "
            "its file has another hash now; bake again to take it as it is, or name another variant\n"
            + "\n".join(f"    {one.who}: {COMMAND} bake {where} {one.again}" for one in off)
        )
    return Packed(
        texture=texture,
        variant=variant,
        file=dataset.game.variant_file(texture.origin, recipe, size),
        sha256=now,
    )


def plan(dataset: Dataset) -> Plan:
    """What the bakes mean for the dataset. Nothing is written."""
    where = f"--game {dataset.adapter.id} --dataset {dataset.name}"
    wanted = _wanted(dataset)
    # A variant is checked against its original. Those originals are taken out in one go.
    dataset.adapter.fetch(
        dataset.name,
        [dataset.textures[asset] for asset, _variant in wanted.bakers if asset in dataset.textures],
    )
    files: list[Packed] = []
    problems: list[str] = []
    for key in sorted(wanted.bakers):
        bakers = wanted.bakers[key]
        found = _packed(dataset, where, key, bakers)
        if isinstance(found, str):
            problems.append(found)
        else:
            files.append(found)
    return Plan(files=files, owners=wanted.owners, textures=wanted.textures, problems=problems, unused=wanted.unused)


def package(dataset: Dataset, target: Path) -> PackageRecord:
    """Put what the bakes name into `target`, check it, and keep the record. Returns the record.

    A bake of a missing or stale variant, or of one with a problem that is
    not accepted, fails it, before anything is written (R-HD-102). A game
    that bakes nothing is refused first (R-HD-115).
    """
    bakes.refuse(dataset.adapter)
    planned = plan(dataset)
    if planned.problems:
        raise NotPackageable(dataset.name, planned.problems)
    for item in planned.files:
        if not item.file.is_file() or file_sha256(item.file) != item.sha256:
            raise NotTheFile(dataset, item)
    paths = dataset.adapter.package(dataset.name, planned.files, planned.owners, planned.textures, target)
    dataset.adapter.check(target)
    sha = {(item.texture.asset, item.variant): item.sha256 for item in planned.files}
    baked = dataset.baked
    record = PackageRecord(
        format=FORMAT,
        files=[
            PackedFile(asset=asset, variant=variant, sha256=sha[asset, variant], path=path)
            for (asset, variant), path in sorted(paths.items())
        ],
        owners={
            bake.owner.id: PackedOwner(
                skin=baked.owners[bake.owner.id].skin,
                textures=baked.owners[bake.owner.id].textures,
            )
            for bake in planned.owners
        },
        textures={
            asset: PackedTexture(variant=variant, sha256=sha[asset, variant], path=paths[asset, variant])
            for asset, variant in planned.textures.items()
        },
        unused=planned.unused,
    )
    write_json(dataset.folder / FILE, record.model_dump(mode="json"))
    dataset.changed_all()
    LOG.info(
        "packaged %d files of %s for %d owners and %d textures into %s; %d bakes are unused",
        len(paths),
        dataset.name,
        len(planned.owners),
        len(planned.textures),
        target,
        len(planned.unused),
    )
    return record


def package_in_store(dataset: Dataset) -> Packaged:
    """Package a dataset no build packages, into its own folder of the store. What was there goes first."""
    bakes.refuse(dataset.adapter)
    target = dataset.folder / FOLDER
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    return Packaged(record=package(dataset, target), target=str(target))


def record(dataset: Dataset) -> PackageRecord | None:
    """What the last package of the dataset held. None: it was never packaged."""
    return dataset.game.package_record(dataset.name)
