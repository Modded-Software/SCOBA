"""The dot of the cinematic crosshair (REQ-CINEMATIC R-CINE-12).

Each point of the crosshair is a round dot of radius 1 (operator
2026-12-01). The game data lists no plain disc texture, so the build makes
one: white, with the disc in the alpha. The layout draws it 2 x 2 and tints
it (`ScobaTps.SC2Layout`, `CineDotTemplate`).

One DXT5 block, as the map's other icons are DDS. `apply` writes it into
the built map; `check` holds the built map to it.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from hdtex.core import bc3, dds

TEXTURE = Path("Ico") / "ScobaCineDot.dds"
ASSET = "Ico\\ScobaCineDot.dds"     # the name the layout uses
SIZE = 4                            # texels a side: one block
SAMPLES = 8                         # samples a side per texel, for the edge


def alpha() -> np.ndarray:
    """The share of each texel inside the disc that fills the texture, 0..255."""
    # Whole numbers: sample centres in units of 1 / (2 * SAMPLES) texel.
    unit = 2 * SAMPLES
    centres = np.arange(SIZE * SAMPLES, dtype=np.int64) * 2 + 1
    off = centres - SIZE * unit // 2
    inside = (off[:, None] ** 2 + off[None, :] ** 2) <= (SIZE * unit // 2) ** 2
    share = inside.reshape(SIZE, SAMPLES, SIZE, SAMPLES).sum(axis=(1, 3))
    return ((share * 255 + SAMPLES * SAMPLES // 2) // (SAMPLES * SAMPLES)).astype(np.uint8)


def pixels() -> np.ndarray:
    """(SIZE, SIZE, 4) RGBA: white everywhere, so a blended edge stays the tint's colour."""
    image = np.full((SIZE, SIZE, 4), 255, dtype=np.uint8)
    image[:, :, 3] = alpha()
    return image


def texture() -> bytes:
    return dds.build(SIZE, SIZE, [bc3.encode(pixels())])


def apply(map_dir: Path) -> None:
    path = map_dir / TEXTURE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(texture())


def check(map_dir: Path) -> list[str]:
    path = map_dir / TEXTURE
    if not path.is_file():
        return [f"cinematic crosshair: missing {TEXTURE}"]
    if path.read_bytes() != texture():
        return [f"cinematic crosshair: {TEXTURE} is not the texture of scripts/mapgen/cine_dot.py"]
    return []
