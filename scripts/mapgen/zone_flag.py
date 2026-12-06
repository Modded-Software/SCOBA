"""The zone flag of the minimap markers (REQ-ZONES R-ZONE-10).

Source: `assets/ui/zone-flag.png` (operator 2026-12-02, a blank flag: white
cloth, dark pole, 256 x 256 RGBA). The build scales it to SIZE by a box
filter weighted by alpha (no dark fringe), encodes it DXT5 and writes it
into the built map. The script tints it per viewer (ui/zones_minimap): the
white cloth takes the tint, the pole stays dark. `check` holds the built
map to it.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from hdtex.core import bc3, dds
from mapgen.texels import box_shrink
from project_root import project_root

SOURCE = Path("assets") / "ui" / "zone-flag.png"
TEXTURE = Path("Ico") / "ScobaZoneFlag.dds"
ASSET = "Ico\\ScobaZoneFlag.dds"  # the name the script uses
SIZE = 64  # texels a side


def source() -> np.ndarray:
    """(H, W, 4) uint8 RGBA of the source image."""
    with Image.open(project_root() / SOURCE) as image:
        return np.asarray(image.convert("RGBA"), dtype=np.uint8)


def pixels(rgba: np.ndarray | None = None) -> np.ndarray:
    """(SIZE, SIZE, 4) RGBA: box filter, colour weighted by alpha."""
    return box_shrink(source() if rgba is None else rgba, SIZE, "zone flag")


def texture() -> bytes:
    return dds.build(SIZE, SIZE, [bc3.encode(pixels())])


def apply(map_dir: Path) -> None:
    path = map_dir / TEXTURE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(texture())


def check(map_dir: Path) -> list[str]:
    path = map_dir / TEXTURE
    if not path.is_file():
        return [f"zone flag: missing {TEXTURE}"]
    if path.read_bytes() != texture():
        return [f"zone flag: {TEXTURE} is not the texture of scripts/mapgen/zone_flag.py"]
    return []
