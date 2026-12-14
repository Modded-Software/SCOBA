"""The minimap hero direction arrow (operator 2026-12-13).

Source: `assets/ui/hero-arrow-source.dds`, the stock HotS hero tracker arrow
(`ui_ingame_hots_herotrackerarrow.dds`): a bright chevron and dot on a
transparent margin. The build trims the margin, pads square and scales it to
SIZE with the colour weighted by alpha (as the zone flag, no dark fringe),
then encodes it DXT5 to Ico/ScobaHeroArrow.dds. `check` holds the built map to
it.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from hdtex.core import bc3, dds
from mapgen.texels import resize_rgba
from project_root import project_root

SOURCE = Path("assets") / "ui" / "hero-arrow-source.dds"
TEXTURE = Path("Ico") / "ScobaHeroArrow.dds"
ASSET = "Ico\\ScobaHeroArrow.dds"
SIZE = 64
CUTOFF = 90  # alpha over this is the arrow, under it the transparent margin
PAD = 2


def source_rgba() -> np.ndarray:
    data = (project_root() / SOURCE).read_bytes()
    info = dds.describe(data)
    parsed = dds.parse(data)
    level = parsed.levels[0]
    raw = data[level.offset : level.offset + level.size]
    return bc3.decode(raw, info.width, info.height)


def pixels() -> np.ndarray:
    rgba = source_rgba()
    mask = rgba[:, :, 3] > CUTOFF
    ys, xs = np.where(mask)
    top = max(0, int(ys.min()) - PAD)
    left = max(0, int(xs.min()) - PAD)
    bottom = min(rgba.shape[0] - 1, int(ys.max()) + PAD)
    right = min(rgba.shape[1] - 1, int(xs.max()) + PAD)
    crop = rgba[top : bottom + 1, left : right + 1]
    height, width = crop.shape[:2]
    side = max(height, width)
    square = np.zeros((side, side, 4), dtype=np.uint8)
    oy, ox = (side - height) // 2, (side - width) // 2
    square[oy : oy + height, ox : ox + width] = crop
    return resize_rgba(square, SIZE, SIZE, "hero arrow")


def texture() -> bytes:
    return dds.build(SIZE, SIZE, [bc3.encode(pixels())])


def apply(map_dir: Path) -> None:
    target = map_dir / TEXTURE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(texture())


def check(map_dir: Path) -> list[str]:
    target = map_dir / TEXTURE
    if not target.is_file():
        return [f"hero arrow: missing {TEXTURE}"]
    if target.read_bytes() != texture():
        return [f"hero arrow: {TEXTURE} is not the texture of scripts/mapgen/hero_arrow.py"]
    return []
