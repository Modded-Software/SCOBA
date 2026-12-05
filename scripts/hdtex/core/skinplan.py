"""What a skin upscale asks for (SPEC-HD-TEXTURES 4.6, R-HD-134).

For each texture of the owner: the input is what the source skin names,
else the original; the variant is the input joined with one model at one
factor of its input's side, `fast` for a texture without a colour plane
(R-HD-122). A texture
that cannot have it keeps what the source names, with the reason.
"""

from __future__ import annotations

from collections.abc import Callable

from . import progress, skins, variants
from .doc import Frozen
from .interfaces import Texture
from .results import Made, Original, made_refusal, served


class Ask(Frozen):
    """What a skin upscale asks of each texture: one model, at `factor` times its input's side."""

    model: str
    factor: int


class Sources(Frozen):
    """Where a plan reads a texture, what was read of its original, and its recipes."""

    texture: Callable[[str], Texture]
    # What was read of a texture's original; one whose header cannot be read is kept.
    original: Callable[[Texture], Original]
    made: Callable[[Texture, Original], dict[str, Made]]


class AsksNothing(skins.SkinError):
    def __init__(self, owner: str, factor: int, why: str) -> None:
        super().__init__(f"{owner}: {factor}x asks for no texture, so no skin is made ({why})")


def plan(shows: dict[str, str], sources: Sources, ask: Ask, cap: int) -> tuple[dict[str, str], dict[str, str]]:
    """The variants to name and request, and the textures kept with the reason.

    `shows`: asset -> what the source skin shows of it.
    Each variant is `ask.factor` times its input's side, at most `cap`.
    The skin names the id that serves the request (results.served): a kept
    variant that cannot is not made again. A serving variant that is made
    and that a bake would refuse is kept with that reason (R-HD-162).
    """
    named: dict[str, str] = {}
    kept: dict[str, str] = {}
    for asset, given in sorted(shows.items()):
        found = sources.texture(asset)
        if found.role is None:
            kept[asset] = f"it cannot be upscaled: {found.reason}"
            continue
        chosen = ask.model if progress.has_colour(found) else variants.DATA_MODEL
        recipe = variants.extended(given, chosen)
        read = sources.original(found)
        if read.unreadable:
            kept[asset] = read.unreadable
            continue
        most = read.longest
        if reason := progress.refusal(found, recipe, most):
            kept[asset] = reason
            continue
        side, reason = variants.factor_side(recipe, ask.factor, most, cap)
        if reason:
            kept[asset] = reason
            continue
        recipes = sources.made(found, read)
        serving = served(recipes, variants.variant_id(recipe, side))
        # Made already, and a bake would refuse it: the skin never names it (R-HD-162).
        if reason := made_refusal(recipes, serving):
            kept[asset] = reason
            continue
        named[asset] = serving
    return named, kept


def refuse_empty(owner: str, factor: int, named: dict[str, str], kept: dict[str, str]) -> None:
    """An upscale that names no variant makes no skin: it is refused with each texture's reason (no empty New Skin)."""
    if named:
        return
    why = "; ".join(f"{asset}: {reason}" for asset, reason in sorted(kept.items()))
    raise AsksNothing(owner, factor, why or "it has no texture")
