"""Texel work shared by the textures the build makes itself."""

from __future__ import annotations

import numpy as np
from PIL import Image


class NotRGBA(ValueError):
    def __init__(self, what: str, shape: tuple[int, ...]) -> None:
        super().__init__(f"{what}: {shape} is no (H, W, 4) image")


IMAGE_DIMS = 3
RGBA_CHANNELS = 4


def resize_rgba(rgba: np.ndarray, width: int, height: int, what: str) -> np.ndarray:
    """(height, width, 4) uint8 RGBA: Lanczos, colour weighted by alpha.

    The colour is premultiplied before the filter and divided out after, so
    a blended edge keeps the colour of its covered part. Whole numbers only.
    """
    if rgba.ndim != IMAGE_DIMS or rgba.shape[2] != RGBA_CHANNELS:
        raise NotRGBA(what, rgba.shape)
    if rgba.shape[:2] == (height, width):
        return rgba.copy()
    share = rgba[..., 3:4].astype(np.float64) / 255.0
    pre = np.concatenate([rgba[..., :3] * share, rgba[..., 3:4]], axis=2)
    small = Image.fromarray(np.rint(pre).astype(np.uint8), "RGBA").resize((width, height), Image.Resampling.LANCZOS)
    out = np.asarray(small, dtype=np.float64)
    alpha = out[..., 3:4] / 255.0
    lit = np.where(alpha > 0.0, out[..., :3] / np.maximum(alpha, 1e-6), 0.0)
    return np.rint(np.concatenate([np.clip(lit, 0.0, 255.0), out[..., 3:4]], axis=2)).astype(np.uint8)


class NotTileable(ValueError):
    def __init__(self, what: str, w: int, h: int, size: int) -> None:
        super().__init__(f"{what}: {w}x{h} is no multiple of {size}")


def box_shrink(rgba: np.ndarray, size: int, what: str) -> np.ndarray:
    """(size, size, 4) uint8 RGBA: box filter, colour weighted by alpha.

    A texel half covered keeps the colour of its covered part, so a blended
    edge has no dark fringe. Whole numbers only: the same bytes each time.
    """
    h, w = rgba.shape[:2]
    if h % size or w % size:
        raise NotTileable(what, w, h, size)
    fy, fx = h // size, w // size
    px = rgba.astype(np.int64).reshape(size, fy, size, fx, 4)
    a = px[..., 3]
    a_sum = a.sum(axis=(1, 3))
    out = np.zeros((size, size, 4), dtype=np.int64)
    for c in range(3):
        weighted = (px[..., c] * a).sum(axis=(1, 3))
        plain = px[..., c].sum(axis=(1, 3)) // (fy * fx)
        out[..., c] = np.where(a_sum > 0, (weighted + a_sum // 2) // np.maximum(a_sum, 1), plain)
    out[..., 3] = (a_sum + (fy * fx) // 2) // (fy * fx)
    return out.astype(np.uint8)
