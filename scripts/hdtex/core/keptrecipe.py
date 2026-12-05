"""What a request takes from a kept recipe, and what it adds to one.

A kept recipe is never made again (R-HD-158). A step before the last is
the input as it is kept (R-HD-159). The last step gets the size asked for
beside its others, with no job (R-HD-123, R-HD-6).
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from . import dds, encode, results, variants
from .doc import Arrays
from .interfaces import Planes, Texture
from .progress import RequestError
from .roles import role_of
from .store import GameStore, RecipeKept, SizeKept
from .storerecords import Entry, EntryBody

LOG = logging.getLogger(__name__)


class NotNamedFile(RequestError):
    def __init__(self, path: Path, use: str) -> None:
        super().__init__(f"{path} is not the file its entry names; {use}")


class NoInput(RequestError):
    def __init__(self, given: str) -> None:
        super().__init__(f"{given} is not kept, and its recipe holds no planes")


class NoCutLevel(RequestError):
    def __init__(self, larger: int, size: int, given: str) -> None:
        super().__init__(
            f"the kept file of {larger} has no level with a longest side of {size}; {given} cannot be cut from it"
        )


class SizeRefused(RequestError):
    def __init__(self, given: str, reason: str) -> None:
        super().__init__(f"{given}: {reason}")


class Work(Arrays):
    """What a request works from: the store of its game, the texture, and its original's file and hash."""

    game: GameStore
    texture: Texture
    original: bytes
    sha256: str  # of `original`


class Held(Arrays):
    """One kept recipe of a texture."""

    game: GameStore
    texture: Texture
    recipe: str
    kept: Entry


def holds(kept: Entry, size: int) -> bool:
    """Whether a kept recipe has the file of `size`."""
    return str(size) in kept.files


def _checked(held: Held, size: int, use: str) -> bytes:
    """The kept file of `size`, when it is the file its entry names."""
    path = held.game.variant_file(held.texture.origin, held.recipe, size)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != held.kept.files[str(size)].sha256:
        raise NotNamedFile(path, use)
    return data


def _kept_planes(game: GameStore, kept: Entry) -> Planes:
    return {name: game.get_plane(key) for name, key in kept.planes.items()}


def planes(held: Held, size: int) -> Planes:
    """The planes a kept recipe gives the next step (R-HD-159).

    Its kept planes, at its own size. One kept without planes is read from
    its file of `size`, checked against the entry: it is whole as a
    variant, and is not made again for its planes.
    """
    if held.kept.planes:
        return _kept_planes(held.game, held.kept)
    given = variants.variant_id(held.recipe, size)
    if not holds(held.kept, size):
        raise NoInput(given)
    data = _checked(held, size, f"{given} cannot be an input")
    LOG.info("%s: kept without planes; its file of %d is the input", given, size)
    return role_of(held.texture).split(encode.read_texture(data)[1])


def input_refusal(made: dict[str, results.Made], recipe: str) -> str:
    """Why a kept step before the last cannot be the input its id names (R-HD-159).

    Empty: it can, or it is not kept and is made first.
    """
    found = variants.parse_recipe(recipe)
    for step, prefix in zip(found[:-1], variants.prefixes(recipe)[:-1], strict=True):
        kept = made.get(prefix)
        if kept is None:
            continue
        given = variants.variant_id(prefix, step.given())
        if kept.stale:
            how = (
                "transfer the edit again"
                if step.edit
                else f"ask for {given} alone first: that makes a new variant of it, and a request then names that one"
            )
            return f"its input {given} is stale: {kept.why_stale}; {how}"
        if not kept.entry.planes and not holds(kept.entry, step.given()):
            sizes = ", ".join(map(str, kept.sizes()))
            return f"its input {given} is not kept; its recipe is kept at {sizes} and holds no planes"
    return ""


def keep(work: Work, recipe: str, entry: EntryBody, files: dict[int, bytes]) -> Entry:
    """Keep what a step made. Returns the kept entry.

    Another program may have kept the recipe while this one made it: the
    store refuses the second write (`RecipeKept`). When the kept one serves
    this request, it is the result, and nothing of it is touched.
    """
    texture = work.texture
    try:
        return work.game.write_recipe(texture.origin, recipe, entry, files)
    except RecipeKept:
        kept = work.game.entry(texture.origin, recipe)
        if kept is None or kept.original.sha256 != work.sha256 or results.edges_off(kept, texture.tiles):
            raise
        LOG.info("%s: another request kept it meanwhile; that one is the result", recipe)
        return kept


def size_refusal(kept: Entry, size: int) -> str:
    """Why a kept recipe that serves a request cannot get `size`. Empty: it holds it, or it can.

    With planes the size is encoded from them, by the encoder that made
    its other files. Without, it is cut from a larger kept file.
    """
    if holds(kept, size):
        return ""
    held = ", ".join(sorted(kept.files, key=int))
    if kept.planes:
        if kept.encoder != encode.ENCODER_VERSION:
            return (
                f"it is not kept; its recipe is kept at {held} by encoder {kept.encoder}, and this is encoder "
                f"{encode.ENCODER_VERSION}: its file would not be of the same mip chain"
            )
        return ""
    if not any(int(one) > size for one in kept.files):
        return f"it is not kept; its recipe is kept at {held} and holds no planes, so no larger size can be made of it"
    return ""


def _cut(held: Held, size: int) -> bytes:
    """The file of `size` of a recipe kept without planes.

    It is the mip chain of its next larger file, from that level down.
    """
    given = variants.variant_id(held.recipe, size)
    larger = min(int(one) for one in held.kept.files if int(one) > size)
    whole = dds.parse(_checked(held, larger, f"{given} cannot be cut from it"))
    for skip, level in enumerate(whole.levels):
        if max(level.width, level.height) == size:
            levels = [whole.level_bytes(index) for index in range(skip, len(whole.levels))]
            return dds.build(level.width, level.height, levels, whole.trailer, whole.format)
    raise NoCutLevel(larger, size, given)


def _encoded(work: Work, kept: Entry, reference: Planes | None) -> encode.Encoded:
    """The kept planes of a recipe, encoded again: matched to `reference`, or to the original for None."""
    matching = encode.Matching(reference=reference, matched=True, tiles=work.texture.tiles)
    return encode.encode(work.original, role_of(work.texture), _kept_planes(work.game, kept), matching)


def with_size(work: Work, kept: Entry, size: int, reference: Planes | None) -> Entry:
    """The kept recipe with the file of `size` beside its others. Returns its entry.

    A request keeps the size it asks for (R-HD-123). One asked for later
    costs no job (R-HD-6), and changes no kept file and no mark (R-HD-158).
    """
    if holds(kept, size):
        return kept
    recipe = kept.recipe
    given = variants.variant_id(recipe, size)
    if reason := size_refusal(kept, size):
        raise SizeRefused(given, reason)
    if kept.planes:
        data = _encoded(work, kept, reference).file(size)
    else:
        data = _cut(Held(game=work.game, texture=work.texture, recipe=recipe, kept=kept), size)
    LOG.info("%s: its recipe is kept; this size is added to it", given)
    try:
        return work.game.add_size(work.texture.origin, recipe, size, data)
    except SizeKept:
        now = work.game.entry(work.texture.origin, recipe)
        if now is None:
            raise
        LOG.info("%s: another request added it meanwhile; that one is the result", given)
        return now


def beside(work: Work, kept: Entry, revision_recipe: str, size: int, reference: Planes | None) -> Entry:
    """A new variant beside a kept recipe, holding `size`, with its own entry (R-HD-86).

    The kept entry is not touched: each size is its own variant. The file is
    encoded from the kept planes, or cut from a larger kept file when the
    recipe holds no planes. The new variant carries no acceptance mark: a
    person marks each variant accepted (R-HD-90).
    """
    given = variants.variant_id(revision_recipe, size)
    if reason := size_refusal(kept, size):
        raise SizeRefused(given, reason)
    role_of(work.texture)  # a texture without a role is refused before anything is read
    if kept.planes:
        encoded = _encoded(work, kept, reference)
        data = encoded.file(size)
        entry = kept.body(numbers=encoded.numbers, size=list(encoded.size), mips=encoded.mips, codec=encoded.format)
    else:
        data = _cut(Held(game=work.game, texture=work.texture, recipe=kept.recipe, kept=kept), size)
        entry = kept.body()
    LOG.info("%s: a new variant beside the kept %s", given, kept.recipe)
    return work.game.write_recipe(work.texture.origin, revision_recipe, entry, {size: data})
