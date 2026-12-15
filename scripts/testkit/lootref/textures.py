"""Rounded panel textures of the loot reference UI (operator 2026-12-14).

White NineSlice textures; the layout tints them with Color. A NineSlice keeps
its corners at texture size (sc2mapster wiki, TextureType: each corner 40%
of the texture), so a 32 px texture gives corners of about 13 px, enough for
the rounding radius.
- fill: a rounded rectangle, opaque (the tooltip);
- fill50: the same at 50% alpha (the bag panels);
- border: a thin line along the same rounded edge (the tooltip border).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

from hdtex.core import bc3, dds

SIZE = 32
RADIUS = 6.0
LINE = 1.0  # border width, px
HALF = 128
FILL = Path("Assets/Textures/loot_round_fill.dds")
FILL50 = Path("Assets/Textures/loot_round_fill50.dds")
BORDER = Path("Assets/Textures/loot_round_border.dds")


def _inside() -> np.ndarray:
    """Signed distance (px) from the rounded rectangle's edge; > 0 inside."""
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64) + 0.5
    edge = np.minimum(np.minimum(x, SIZE - x), np.minimum(y, SIZE - y))
    cx = np.clip(x, RADIUS, SIZE - RADIUS)
    cy = np.clip(y, RADIUS, SIZE - RADIUS)
    corner = RADIUS - np.hypot(x - cx, y - cy)
    in_corner = (np.abs(x - cx) > 0) & (np.abs(y - cy) > 0)
    out: np.ndarray = np.where(in_corner, corner, edge)
    return out


def _rgba(alpha: np.ndarray) -> np.ndarray:
    image = np.full((SIZE, SIZE, 4), 255, dtype=np.uint8)
    image[..., 3] = np.rint(np.clip(alpha, 0.0, 1.0) * 255.0).astype(np.uint8)
    return image


def fill(scale: float = 1.0) -> np.ndarray:
    return _rgba(np.clip(_inside(), 0.0, 1.0) * scale)


def border() -> np.ndarray:
    d = _inside()
    return _rgba(np.clip(d, 0.0, 1.0) * np.clip(LINE + 1.0 - d, 0.0, 1.0))


def _dds(rgba: np.ndarray) -> bytes:
    return dds.build(SIZE, SIZE, [bc3.encode(rgba)])


@lru_cache(maxsize=1)
def textures() -> dict[Path, bytes]:
    return {
        FILL: _dds(fill()),
        FILL50: _dds(fill(HALF / 255.0)),
        BORDER: _dds(border()),
    }


def apply(map_root: Path) -> None:
    for name, data in textures().items():
        path = map_root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def layout_path(name: Path) -> str:
    return "\\".join(name.parts)
