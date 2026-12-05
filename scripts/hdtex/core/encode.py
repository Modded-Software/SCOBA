"""Join the planes of a result into a file of its original's layout, and measure it.

The file keeps the original's format and the bytes after its last mip. It
has a full mip chain. The same chain without its largest levels is the
result at a smaller size. A file is made for the size its caller names
(`Encoded.file`), and for no other (R-HD-123).
"""

from __future__ import annotations

import math

import numpy as np

from . import dds, lowfreq, metrics
from .doc import Arrays, Frozen
from .interfaces import Planes, Role
from .limits import Numbers

ENCODER_VERSION = 1  # raise it when the same planes would give another file
OPAQUE = 255  # the alpha of a fully opaque pixel


class EncodeError(ValueError):
    """The planes do not make a texture of the original's layout."""


class NoLevel(EncodeError):
    def __init__(self, size: tuple[int, int], longest: int) -> None:
        super().__init__(f"a result of {size[0]}x{size[1]} has no level with a longest side of {longest}")


class NotMultiple(EncodeError):
    def __init__(self, made: tuple[int, int], source: tuple[int, int]) -> None:
        super().__init__(
            f"a result of {made[0]}x{made[1]} is not a whole multiple of the original's {source[0]}x{source[1]}"
        )


class TransparentOpaque(EncodeError):
    def __init__(self, fmt: str) -> None:
        super().__init__(f"the original is {fmt} with transparent pixels, which the encoder cannot write")


class Matching(Arrays):
    """How a result is joined to its original.

    `reference`: the planes the result is matched to and measured against.
    None: the original's own. A model's variant made from a person's edit
    is given the edit's planes (SPEC-PHOTOCRAFT 10, R-PC-83).
    `matched`: False for a person's edit. Its coarse content stays as the
    planes have it: matching would take a part of the edit back.
    `tiles`: the texture repeats. Its coarse content is matched across the
    border too; one that does not repeat is matched with its edges apart.
    """

    reference: Planes | None
    matched: bool
    tiles: bool


class Encoded(Frozen):
    format: str
    size: tuple[int, int]  # width, height at its own size
    mips: int
    source_size: tuple[int, int]
    numbers: Numbers
    shapes: tuple[tuple[int, int], ...]  # width, height of each level, largest first
    levels: tuple[bytes, ...]  # each level, encoded
    trailer: bytes

    def file(self, longest: int) -> bytes:
        """The texture file with that longest side: the chain from that level down."""
        for skip, (width, height) in enumerate(self.shapes):
            if max(width, height) == longest:
                return dds.build(width, height, list(self.levels[skip:]), self.trailer, self.format)
        raise NoLevel(self.size, longest)


def read_texture(data: bytes) -> tuple[dds.Dds, np.ndarray]:
    """A texture file and its largest level as (H, W, 4) uint8."""
    texture = dds.parse(data)
    return texture, texture.codec.decode(texture.level_bytes(0), texture.width, texture.height)


def _level(levels: list[np.ndarray], width: int) -> np.ndarray:
    """The level of a chain that is `width` wide, or the largest one below it."""
    return next(level for level in levels if level.shape[1] <= width)


def _finite(value: float) -> float | None:
    return value if math.isfinite(value) else None


def measure(
    levels: list[np.ndarray],
    decoded: np.ndarray,
    source: np.ndarray,
    reference: list[np.ndarray],
) -> Numbers:
    """The numbers of `limits`. `decoded` is the largest level after the codec; `reference` the original's own chain."""
    width = levels[0].shape[1]
    shrunk = metrics.shrink(levels[0], width // source.shape[1])
    coarse = max(1, source.shape[1] // lowfreq.LOW_CELL)
    return Numbers(
        encode_psnr=metrics.channel_psnr(levels[0], decoded),
        fidelity_psnr=metrics.channel_psnr(shrunk, source),
        fidelity_corr=metrics.channel_correlation(shrunk, source),
        coarse_rmse=metrics.rmse(_level(levels, coarse), _level(reference, coarse)),
        seam_source=_finite(metrics.seam_ratio(source)),
        seam=_finite(metrics.seam_ratio(levels[0])),
    )


def encode(original: bytes, role: Role, planes: Planes, matching: Matching) -> Encoded:
    """The result of `planes` for the texture file `original`: its levels and its numbers.

    `matching`: how it is joined to the original. The file's format, its
    trailer and what `finish` restores are always the original's.
    """
    source, source_rgba = read_texture(original)
    reference, tiles = matching.reference, matching.tiles
    source_planes = role.split(source_rgba) if reference is None else reference
    # A texture that repeats is joined across its border, as the upscaler made its edges match;
    # one that does not, apart.
    levels = role.finish(role.join(planes, source_planes if matching.matched else None, tiles), source_rgba)
    reference_levels = role.finish(role.join(source_planes, None, tiles), source_rgba)
    compared = source_rgba if reference is None else reference_levels[0]
    height, width = levels[0].shape[:2]
    if width % source.width or height % source.height or width * source.height != height * source.width:
        raise NotMultiple((width, height), (source.width, source.height))
    codec = source.codec
    if codec.opaque:
        if int(source_rgba[:, :, 3].min()) < OPAQUE:
            raise TransparentOpaque(source.format)
        for level in levels:
            level[:, :, 3] = 255
    blobs = [codec.encode(level) for level in levels]
    numbers = measure(levels, codec.decode(blobs[0], width, height), compared, reference_levels)
    return Encoded(
        format=source.format,
        size=(width, height),
        mips=len(levels),
        source_size=(source.width, source.height),
        numbers=numbers,
        shapes=tuple((level.shape[1], level.shape[0]) for level in levels),
        levels=tuple(blobs),
        trailer=source.trailer,
    )
