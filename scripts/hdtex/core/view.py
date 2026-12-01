"""The state of a texture and of an owner as a reader shows them (SPEC-HD-TEXTURES 4.9), in the shapes of webviewer/src/shared/textures.ts.

The pipeline's rules decide every field here: which models and sizes may
be asked for, what a skin shows, whether the package holds a bake. A
reader only shows them. The state index keeps what this module works out.

Nothing here reads a dataset's files: a state comes from the texture's
description, what is known of its original, and the files of the store.
"""

from __future__ import annotations

import functools
import hashlib
from collections.abc import Callable, Sequence
from typing import TypedDict

from project_root import project_root

from . import limits, progress, results, skins, variants
from .bakes import Bake, Bakes
from .interfaces import FAILED, Owner, Runner, Texture
from .results import Made, Original
from .store import GameStore

# What a state says of an open request. `pid` and `started` name its program, while it has not failed.
# `log` is the path of its log: the reader serves the file and keeps the path from the page.
REQUEST_KEYS = (
    "state", "reason", "step", "steps", "planes", "done", "variant", "since", "log", "pid", "started",
)  # fmt: skip


class VariantState(TypedDict):
    """One variant in a texture's state (TextureVariant in shared/textures.ts)."""

    id: str
    input: str
    title: str
    recipe: str
    models: list[str]
    size: int
    own: bool
    stale: bool
    remake: str  # the id that serves a request of it (results.served)
    numbers: list[limits.Band]
    problems: list[limits.Missed]
    accepted: str  # why its problems do not refuse a bake; empty: they do
    edited: bool  # a person made it: its numbers have no band and make no problem
    reference: str  # the variant its numbers compare with; empty: the original
    path: str
    sha256: str


class FactorAsk(TypedDict):
    size: int  # the side the factor gives, at most the largest side
    reason: str  # why it cannot be asked for; "" when it may be


class ModelAsk(TypedDict):
    reason: str
    factors: dict[str, FactorAsk]  # factor -> what it gives


class InputAsk(TypedDict):
    """What a request on one input may ask for (TextureAsk in shared/textures.ts)."""

    input: str
    models: dict[str, ModelAsk]


def _variants(game: GameStore, texture: Texture, made: dict[str, Made]) -> list[VariantState]:
    found: list[VariantState] = []
    for recipe, one in sorted(made.items()):
        entry = one.entry
        edited = results.user_made(entry)
        numbers = limits.bands(entry["numbers"], texture.tiles)
        if edited:
            numbers = limits.unbound(numbers)
        for size in sorted(one.sizes(), reverse=True):
            variant = variants.variant_id(recipe, size)
            found.append({
                "id": variant,
                "input": variants.input_of(variant),
                "title": variants.title(variant),
                "recipe": recipe,
                "models": entry["models"],
                "size": size,
                "own": one.own,
                "stale": one.stale,
                "staleWhy": one.why_stale,
                "edgesOff": one.edges_off,
                # The id that serves a request of it: its own when it is sound, else a revision (R-HD-158).
                "remake": results.served(made, variant),
                "numbers": numbers,
                "problems": list(one.missed),
                "accepted": one.accepted,
                "edited": edited,
                "reference": str(entry.get("reference", "")),
                "path": str(game.variant_file(texture.origin, recipe, size)),
                "sha256": entry["files"][str(size)]["sha256"],
            })  # fmt: skip
    return found


def _asks(
    texture: Texture, original: Original | None, made: dict[str, Made]
) -> list[InputAsk]:
    """For each input a request may take, each model with why it is refused, and the side each factor gives with why it cannot be had (R-VIEW-116)."""
    if texture.role is None or original is None or original.unreadable:
        return []  # a request is refused with the reason (`reason`), or the texture was never asked for
    cap = variants.max_side()
    inputs = [variants.ORIGINAL] + [
        variants.variant_id(recipe, size)
        for recipe, one in sorted(made.items())
        if not one.stale
        for size in sorted(one.sizes(), reverse=True)
    ]
    found: list[InputAsk] = []
    for given in inputs:
        models: dict[str, ModelAsk] = {}
        for model in variants.MODELS:
            recipe = (
                model
                if given == variants.ORIGINAL
                else f"{given}{variants.JOIN}{model}"
            )
            reason = progress.refusal(texture, recipe, original.longest)
            factors: dict[str, FactorAsk] = {}
            if not reason:
                for factor in variants.FACTORS:
                    side, why = variants.factor_side(recipe, factor, original.longest, cap)
                    factors[str(factor)] = {"size": side, "reason": why}
            models[model] = {"reason": reason, "factors": factors}
        found.append({"input": given, "models": models})
    return found


class NamedBy(TypedDict):
    """One owner that names a variant of a texture (R-HD-156)."""

    owner: str
    skin: str
    variant: str
    baked: bool  # the line is the owner's bake; False: a skin of it


def named_by(baked: Bakes, skinned: dict[str, dict[str, skins.Skin]]) -> dict[str, list[NamedBy]]:
    """By asset: each owner of a dataset whose bake or skin names a variant of it other than the original (R-HD-156).

    `skinned`: owner -> its skins. Sorted by owner, the bake before the
    skins, the skins by name. A skin that names what the bake names is
    listed too: the bake holds the skin as it was, the skin is as it is.
    """
    found: dict[str, list[NamedBy]] = {}

    def add(owner: str, skin: str, textures: dict[str, str], is_bake: bool) -> None:
        for asset, variant in sorted(textures.items()):
            if variant != variants.ORIGINAL:
                found.setdefault(asset, []).append({"owner": owner, "skin": skin, "variant": variant, "baked": is_bake})

    for owner in sorted(set(baked.owners) | set(skinned)):
        bake = baked.owners.get(owner)
        if bake is not None:
            add(owner, bake.skin, bake.textures, True)
        for skin in sorted(skinned.get(owner, {}).values()):
            add(owner, skin.name, skin.textures, False)
    return found


def texture_state(
    game: GameStore,
    texture: Texture,
    original: Original | None,
    baked: Bakes,
    record: dict | None,
    runner: Callable[[], Runner],
    named: Sequence[NamedBy] = (),
) -> dict:
    """The state of one texture of one dataset.

    `original`: None when nobody read it yet. Then the texture must have no
    variant: whether a variant is stale is a fact of the original.
    `baked` and `record`: the dataset's bakes and its package record.
    `named`: the owners of the dataset that name a variant of it (`named_by`).
    """
    if original is None and game.recipes(texture.origin):
        raise ValueError(
            f"{texture.asset} has variants and its original at {texture.origin} was not read"
        )
    made = {} if original is None else results.of(game, texture, original.sha256)
    open_requests = {}
    for recipe in progress.asked(game, texture.origin):
        # A request that is done leaves no state: None.
        state = progress.read(game, runner, texture.origin, recipe)
        if state is not None:
            open_requests[recipe] = {
                key: state[key] for key in REQUEST_KEYS if key in state
            }
    found = _variants(game, texture, made)
    bake = baked.textures.get(texture.asset)
    held = None if record is None else record["textures"].get(texture.asset)
    return {
        "asset": texture.asset,
        "kind": texture.kind,
        "users": list(texture.users),
        "tiles": texture.tiles,
        # False: its role or its size is not read yet, so `reason` and `asks` are empty. Asking for it by name reads them.
        "judged": texture.judged and (original is not None or texture.role is None),
        # Why it cannot be upscaled: its role was not found, or its original's header cannot be read.
        "reason": texture.reason if texture.role is None or original is None else original.unreadable,
        "colour": progress.has_colour(texture),
        "variants": found,
        "asks": _asks(texture, original, made) if texture.judged else [],
        "requests": open_requests,
        "bake": bake,
        "bakeProblem": results.refusal(made, bake) if bake else "",
        "terrainPackage": _held(held, bake, found),
        "namedBy": list(named),
    }


def _held(held: dict | None, bake: str | None, found: list[VariantState]) -> dict | None:
    """What the package holds of a terrain texture, and whether it is the file the bake names."""
    if held is None:
        return None
    want = next((item["sha256"] for item in found if item["id"] == bake), None)
    return {
        "variant": held.get("variant"),
        "held": want is not None
        and held.get("sha256") == want
        and held.get("variant") == bake,
    }


def shown_now(owner: Owner, asset: str, baked: Bakes) -> str:
    """What an owner shows of one texture in the game now: its own bake, then the nearest bake below that names it, then the texture's own bake, then the original.

    The single bake-chain resolver (D44): `owner_state` writes it per asset as
    `shows`, and the viewer reads `shows` everywhere (the In game tile, the pick
    baseline `applyBase`, the tile actions). No viewer code walks the chain again.
    The skin chain (`namedIn`) and the preview's availability rules are
    presentation, not a second bake-chain resolution.
    """
    for name in (owner.id, *owner.below):
        bake = baked.owners.get(name)
        if bake is not None and asset in bake.textures:
            return bake.textures[asset]
    return baked.textures.get(asset, variants.ORIGINAL)


def owner_state(
    owner: Owner,
    found: dict[str, skins.Skin],
    baked: Bakes,
    record: dict | None,
    current_sha: Callable[[str, str], str | None] | None = None,
) -> dict:
    """The state of one owner: its skins, what it shows now, its bake (SPEC-VIEWER 17.2).

    `held` and `packaged` follow the bake the owner shows: its own, else the
    nearest bake below (O-VSPEC-7, operator 2026-11-29). `held` also compares
    the packaged file's hash with the variant file's hash now, so a bake
    modified outside the editor since the build reads not held (R-VIEW-131,
    B19). `current_sha(asset, variant)` gives that hash now; None skips the
    hash check. `baker` names the owner and skin whose bake the owner shows.
    """
    below = {name: baked.owners.get(name) for name in owner.below}
    shows = {asset: shown_now(owner, asset, baked) for asset in owner.textures}
    listed = [{"name": skin.name, "textures": skin.textures} for skin in sorted(found.values())]
    bake = baked.owners.get(owner.id)
    # The bake the owner shows: its own, else the nearest below that has one (O-VSPEC-7).
    serving_owner, serving_bake = owner.id, bake
    if bake is None:
        for name in owner.below:
            below_bake = baked.owners.get(name)
            if below_bake is not None:
                serving_owner, serving_bake = name, below_bake
                break
    held = None if record is None else record.get("owners", {}).get(serving_owner)
    packaged_files = {} if record is None else {(f["asset"], f["variant"]): f["sha256"] for f in record.get("files", [])}

    def hashes_hold(bake: Bake) -> bool:
        # The packaged file is the variant file as it is now (R-HD-160, B19).
        if current_sha is None:
            return True
        for asset, variant in bake.textures.items():
            if variant == variants.ORIGINAL:
                continue
            now = current_sha(asset, variant)
            recorded = packaged_files.get((asset, variant))
            if now is None or recorded is None or now != recorded:
                return False
        return True

    return {
        "owner": owner.id,
        "title": owner.title,
        "layer": owner.layer,
        "textures": list(owner.textures),
        "below": [
            {"owner": name, "bake": None if bake is None else bake.skin}
            for name, bake in below.items()
        ],
        "skins": listed,
        # The name a skin made without one gets now (R-HD-137): the viewer shows it, it does not work it out.
        "next": skins.next_new(found),
        "shows": shows,
        "bake": None
        if bake is None
        else {"skin": bake.skin, "textures": bake.textures},
        "held": held is not None
        and serving_bake is not None
        and held.get("textures") == serving_bake.textures
        and hashes_hold(serving_bake),
        # The package holds the bake the owner shows (its own or one below);
        # `held` says it holds this one as it is (SPEC-VIEWER 17.6.1).
        "packaged": held is not None,
        # Whose bake the owner shows: the In game tile names it (O-VSPEC-7).
        "baker": None if serving_bake is None else {"owner": serving_owner, "skin": serving_bake.skin},
    }


@functools.cache  # one process runs one code
def code() -> str:
    """The hash of the code that works states out: every `.py` under scripts/hdtex/ and every file under
    sql/texture-index/, by path from the repository root, in path order. Any change gives another hash, so
    the viewer indexes a head of other code again (webviewer/src/server/core/textures.ts `pipelineCode`)."""
    root = project_root()
    files = sorted(
        [*(root / "scripts" / "hdtex").rglob("*.py"), *(f for f in (root / "sql" / "texture-index").rglob("*") if f.is_file())],
        key=lambda one: one.relative_to(root).as_posix(),
    )  # fmt: skip
    digest = hashlib.sha256()
    for one in files:
        digest.update(one.relative_to(root).as_posix().encode() + b"\0")
        digest.update(one.read_bytes() + b"\0")
    return digest.hexdigest()


def head(bake: str) -> dict:
    """What holds for every texture of a dataset: the words a reader offers.

    `bake`: why the dataset's game bakes nothing; empty: it bakes (R-HD-115).
    """
    return {
        "bake": bake,
        "factors": list(variants.FACTORS),
        # The largest side a request may ask for; a head with another one is indexed again.
        "maxSide": variants.max_side(),
        # The code that wrote its states; a head of other code is indexed again.
        "code": code(),
        "models": [
            {"id": model.id, "title": model.title, "note": model.note}
            for model in variants.MODELS.values()
        ],
        "limits": [
            {"limit": limit, "info": info} for limit, info in limits.INFO.items()
        ],
        "failed": FAILED,
    }
