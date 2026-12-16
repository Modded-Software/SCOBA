"""Backgrounds of the key glyphs (ui/keycap; REQ-RADIAL-MENU R-RAD-11).

One row of BACKGROUNDS per background: a keyboard key now; other key
shapes or gamepad buttons are more rows. Each texture is named
`Ico/ScobaKey*.dds`, the build step's write list (mapbuild/layers). Each
source in `assets/ui/` is
scaled to its size by a box filter weighted by alpha (no dark fringe),
encoded DXT5 and written into the built map. The script draws a label
over it (gf_KeycapCreate). `check` holds the built map to each one.

Source of `keycap`: `assets/ui/keycap-bg.png` (operator 2026-12-15, a
grey bevelled key, 256 x 256 RGBA), drawn at 32 x 32 with a 16 high label.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image
from pydantic import BaseModel, ConfigDict

from hdtex.core import bc3, dds
from mapgen.texels import box_shrink
from project_root import project_root


class Background(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str  # what the messages call it
    source: Path  # from the repository root
    texture: Path  # in the map
    size: int  # texels a side

    @property
    def asset(self) -> str:
        """The path the script uses."""
        return str(self.texture).replace("/", "\\")


BACKGROUNDS = (
    Background(
        name="keycap",
        source=Path("assets") / "ui" / "keycap-bg.png",
        texture=Path("Ico") / "ScobaKeycap.dds",
        size=32,
    ),
)


def source(bg: Background) -> np.ndarray:
    """(H, W, 4) uint8 RGBA of the source image."""
    with Image.open(project_root() / bg.source) as image:
        return np.asarray(image.convert("RGBA"), dtype=np.uint8)


def pixels(bg: Background, rgba: np.ndarray | None = None) -> np.ndarray:
    """(size, size, 4) RGBA: box filter, colour weighted by alpha."""
    return box_shrink(source(bg) if rgba is None else rgba, bg.size, bg.name)


def texture(bg: Background) -> bytes:
    return dds.build(bg.size, bg.size, [bc3.encode(pixels(bg))])


def apply(map_dir: Path) -> None:
    for bg in BACKGROUNDS:
        path = map_dir / bg.texture
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(texture(bg))


def check(map_dir: Path) -> list[str]:
    errors = []
    for bg in BACKGROUNDS:
        path = map_dir / bg.texture
        if not path.is_file():
            errors.append(f"key caps: missing {bg.texture}")
        elif path.read_bytes() != texture(bg):
            errors.append(f"key caps: {bg.texture} is not the {bg.name} texture of scripts/mapgen/key_caps.py")
    return errors
