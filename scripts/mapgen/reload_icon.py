"""The Weapon Reload button icon (REQ-WEAPONS R-WPN-2).

Source: `assets/ui/reload-clip.jpeg` (operator 2026-12-12, a white AK magazine
on black). The grayscale luminance becomes the alpha mask, as the map's other
button textures; the colour is white so the button's racial tint takes it. The
build crops to the magazine, pads it square, encodes DXT5 and writes
Ico/ScobaReloadIcon.dds. `check` holds the built map to it.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from hdtex.core import bc3, dds
from project_root import project_root

SOURCE = Path("assets") / "ui" / "reload-clip.jpeg"
TEXTURE = Path("Ico") / "ScobaReloadIcon.dds"
ASSET = "Ico\\ScobaReloadIcon.dds"  # the name ButtonData uses
SIZE = 64  # texels a side
CUTOFF = 25  # luminance under this is the black background, not the magazine
PAD = 6  # source pixels of margin kept around the magazine


def source() -> np.ndarray:
    """(H, W) uint8 luminance of the source image."""
    with Image.open(project_root() / SOURCE) as image:
        return np.asarray(image.convert("L"), dtype=np.uint8)


def pixels() -> np.ndarray:
    """(SIZE, SIZE, 4) RGBA: white, the magazine's luminance in the alpha."""
    lum = source()
    ys, xs = np.where(lum > CUTOFF)
    top = max(0, int(ys.min()) - PAD)
    left = max(0, int(xs.min()) - PAD)
    bottom = min(lum.shape[0] - 1, int(ys.max()) + PAD)
    right = min(lum.shape[1] - 1, int(xs.max()) + PAD)
    crop = lum[top : bottom + 1, left : right + 1]
    # Pad to square so the magazine keeps its shape in the square button.
    height, width = crop.shape
    side = max(height, width)
    square = np.zeros((side, side), dtype=np.uint8)
    oy, ox = (side - height) // 2, (side - width) // 2
    square[oy : oy + height, ox : ox + width] = crop
    alpha = np.asarray(
        Image.fromarray(square, "L").resize((SIZE, SIZE), Image.Resampling.LANCZOS),
        dtype=np.uint8,
    )
    rgba = np.full((SIZE, SIZE, 4), 255, dtype=np.uint8)
    rgba[:, :, 3] = alpha
    return rgba


def texture() -> bytes:
    return dds.build(SIZE, SIZE, [bc3.encode(pixels())])


def apply(map_dir: Path) -> None:
    path = map_dir / TEXTURE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(texture())


def check(map_dir: Path) -> list[str]:
    path = map_dir / TEXTURE
    if not path.is_file():
        return [f"reload icon: missing {TEXTURE}"]
    if path.read_bytes() != texture():
        return [f"reload icon: {TEXTURE} is not the texture of scripts/mapgen/reload_icon.py"]
    return []
