"""The arc texture of the radial menu (REQ-RADIAL-MENU R-RAD-7).

One ring sector of 360 / ARCS degrees, centred on the top of a square
texture: white, the shape in the alpha, a soft edge of EDGE texels. The
script (ui/radial_menu) shows ARCS copies, each turned by its index times
the sector, and tints each one; the highlighted arc gets the bright tint.
The radii are shares of the half side: the dialog draws the texture at
c_RADIAL_SIZE, so the ring is INNER x 380 to OUTER x 380 UI units there.

`apply` writes it into the built map; `check` holds the built map to it.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

from hdtex.core import bc3, dds

ARCS = 6  # ui/radial_menu: c_RADIAL_ARCS
SIZE = 512  # texels a side
INNER = 0.42  # inner radius, share of the half side
OUTER = 0.98  # outer radius, share of the half side
GAP = 1.5  # degrees left clear on each side of the sector
EDGE = 1.5  # texels of the soft edge
WHITE = 255
TEXTURE = Path("Ico") / "ScobaRadialArc.dds"
ASSET = "Ico\\ScobaRadialArc.dds"


def half_angle() -> float:
    """Degrees each side of the top that the sector covers."""
    return 180.0 / ARCS - GAP


def _ramp(distance: np.ndarray) -> np.ndarray:
    """1 inside the shape, 0 outside, linear over EDGE texels at the border.
    `distance`: texels inside the border (negative outside)."""
    out: np.ndarray = np.clip(distance / EDGE + 0.5, 0.0, 1.0)
    return out


def pixels() -> np.ndarray:
    """(SIZE, SIZE, 4) uint8 RGBA: white, the sector in the alpha."""
    centre = (SIZE - 1) / 2.0
    y, x = np.mgrid[0:SIZE, 0:SIZE].astype(np.float64)
    dx = x - centre
    dy = centre - y
    r = np.hypot(dx, dy)
    half = centre + 0.5
    radial = np.minimum(r - INNER * half, OUTER * half - r)
    off_top = np.abs(np.degrees(np.arctan2(dx, dy)))
    # The angular border in texels at this radius.
    angular = np.radians(half_angle() - off_top) * r
    alpha = _ramp(radial) * _ramp(angular)
    image = np.full((SIZE, SIZE, 4), WHITE, dtype=np.uint8)
    image[..., 3] = np.rint(255.0 * alpha).astype(np.uint8)
    return image


@lru_cache(maxsize=1)
def texture() -> bytes:
    return dds.build(SIZE, SIZE, [bc3.encode(pixels())])


def apply(map_dir: Path) -> None:
    target = map_dir / TEXTURE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(texture())


def check(map_dir: Path) -> list[str]:
    target = map_dir / TEXTURE
    if not target.is_file():
        return [f"radial arc: missing {TEXTURE}"]
    if target.read_bytes() != texture():
        return [f"radial arc: {TEXTURE} is not the texture of scripts/mapgen/radial_arc.py"]
    return []
