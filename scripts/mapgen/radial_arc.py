"""The arc textures of the radial menu (REQ-RADIAL-MENU R-RAD-7, R-RAD-12).

One texture per arc count N in COUNTS: one ring sector of 360 / N
degrees, centred on the top of a square texture: white, the shape in the
alpha, a soft edge of EDGE texels. The script (ui/radial_view) shows N
copies of the N texture, each turned by its index times the sector, and
tints each one; the highlighted arc gets the bright tint. The radii are
shares of the half side: the dialog draws the texture at c_RADIAL_SIZE,
so the ring is INNER x 420 to OUTER x 420 UI units there.

`apply` writes them into the built map; `check` holds the built map to them.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

from hdtex.core import bc3, dds

COUNTS = range(2, 9)  # core/radial_menu: c_RADIAL_MIN_ARCS to c_RADIAL_MAX_ARCS
SIZE = 512  # texels a side
INNER = 0.42  # inner radius, share of the half side
OUTER = 0.98  # outer radius, share of the half side
GAP = 1.5  # degrees left clear on each side of the sector
EDGE = 1.5  # texels of the soft edge
WHITE = 255


def texture_path(arcs: int) -> Path:
    """The map path of the N-arc texture (ui/radial_view gf_RadialArcImage)."""
    return Path("Ico") / f"ScobaRadialArc{arcs}.dds"


def half_angle(arcs: int) -> float:
    """Degrees each side of the top that the sector covers."""
    return 180.0 / arcs - GAP


def _ramp(distance: np.ndarray) -> np.ndarray:
    """1 inside the shape, 0 outside, linear over EDGE texels at the border.
    `distance`: texels inside the border (negative outside)."""
    out: np.ndarray = np.clip(distance / EDGE + 0.5, 0.0, 1.0)
    return out


def pixels(arcs: int) -> np.ndarray:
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
    angular = np.radians(half_angle(arcs) - off_top) * r
    alpha = _ramp(radial) * _ramp(angular)
    image = np.full((SIZE, SIZE, 4), WHITE, dtype=np.uint8)
    image[..., 3] = np.rint(255.0 * alpha).astype(np.uint8)
    return image


@lru_cache(maxsize=len(COUNTS))
def texture(arcs: int) -> bytes:
    return dds.build(SIZE, SIZE, [bc3.encode(pixels(arcs))])


def apply(map_dir: Path) -> None:
    for arcs in COUNTS:
        target = map_dir / texture_path(arcs)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(texture(arcs))


def check(map_dir: Path) -> list[str]:
    errors: list[str] = []
    for arcs in COUNTS:
        path = texture_path(arcs)
        target = map_dir / path
        if not target.is_file():
            errors.append(f"radial arc: missing {path}")
        elif target.read_bytes() != texture(arcs):
            errors.append(f"radial arc: {path} is not the texture of scripts/mapgen/radial_arc.py")
    return errors
