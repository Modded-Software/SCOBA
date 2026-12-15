"""The minimap panel border (operator 2026-12-14).

Source: `assets/ui/minimap-border-source.dds`, the stock SC2 dialog frame
(`ui_frame_default_terran.dds`, the `@@UI/TriggerDialogFrameBackground`
asset, 300 x 496 uncompressed RGBA). It is a filled dialog frame: the metal
outline and its accent lights are opaque (alpha 255), while the whole interior
backing -- the centre fill and the inner part of every corner and edge cell --
is a semi-transparent dark green (alpha 207-208). The minimap is 50 %
transparent to the scene (R-UI-14), so that backing would show through. The
build clears the alpha of the fill band to 0 across the whole texture, keeping
the metal outline, then encodes it DXT5 to Ico/ScobaMinimapBorder.dds. Only the
frame draws; the middle is empty. `check` holds the built map to it.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from hdtex.core import bc3, dds
from project_root import project_root

SOURCE = Path("assets") / "ui" / "minimap-border-source.dds"
TEXTURE = Path("Ico") / "ScobaMinimapBorder.dds"
ASSET = "Ico\\ScobaMinimapBorder.dds"  # the name the layout uses
# The interior backing's alpha band. The metal is 255 and the clear margin 0;
# only the dark-green fill sits in this band (verified: no metal colour in it).
FILL_ALPHA_MIN, FILL_ALPHA_MAX = 190, 220


class WrongSourceFormat(ValueError):
    def __init__(self, fmt: str) -> None:
        super().__init__(f"minimap border: source is {fmt}, expected RGBA32")


class NoFillBand(ValueError):
    def __init__(self) -> None:
        super().__init__("minimap border: no interior fill band found; wrong source")


def source_rgba() -> np.ndarray:
    """(H, W, 4) uint8 RGBA of the stock frame, an uncompressed RGBA32 DDS."""
    data = (project_root() / SOURCE).read_bytes()
    info = dds.describe(data)
    if info.format != "RGBA32":
        raise WrongSourceFormat(info.format)
    raw = data[dds.DATA_OFFSET : dds.DATA_OFFSET + info.width * info.height * 4]
    return np.frombuffer(raw, dtype=np.uint8).reshape(info.height, info.width, 4).copy()


def fill_mask(rgba: np.ndarray) -> np.ndarray:
    """(H, W) bool: the semi-transparent interior backing, not the metal."""
    alpha = rgba[:, :, 3]
    return (alpha >= FILL_ALPHA_MIN) & (alpha <= FILL_ALPHA_MAX)


def pixels() -> np.ndarray:
    """The stock frame with its whole interior backing made fully transparent."""
    rgba = source_rgba()
    fill = fill_mask(rgba)
    if not fill.any():
        raise NoFillBand()
    rgba[fill, 3] = 0
    return rgba


def texture() -> bytes:
    rgba = pixels()
    height, width = rgba.shape[:2]
    return dds.build(width, height, [bc3.encode(rgba)])


def apply(map_dir: Path) -> None:
    target = map_dir / TEXTURE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(texture())


def check(map_dir: Path) -> list[str]:
    target = map_dir / TEXTURE
    if not target.is_file():
        return [f"minimap border: missing {TEXTURE}"]
    if target.read_bytes() != texture():
        return [f"minimap border: {TEXTURE} is not the texture of scripts/mapgen/minimap_border.py"]
    return []
