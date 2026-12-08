"""Terrain of a map as cell grids: ground height, slope, relief, pathing, water.

Ground height comes from the one ground model, `terrain.ground`, with the
offset the caller hands in. Water is every t3Water rectangle cell whose
ground is below its water's height (map WaterData, else 0).
"""

from __future__ import annotations

import re
import struct
from pathlib import Path

import numpy as np

from records import Arrays
from terrain.ground import bilinear, vertex_z

from . import config

WATR_HEADER = 32  # bytes before the t3Water records
WATR_RECORD = 56  # bytes of one t3Water record
WATR_NAME = 8  # bytes of a t3Water record's name
WATR_RECT = 40  # offset of a t3Water record's rectangle


class Terrain(Arrays):
    height: np.ndarray  # cell centre ground z
    slope: np.ndarray  # height change per unit
    downhill: np.ndarray  # angle (radians) of steepest descent
    relief: np.ndarray  # max - min height within RELIEF_RADIUS
    pathable: np.ndarray  # bool, t3CellFlags
    depth: np.ndarray  # water surface - ground; <= 0 dry
    water_level: float
    pool: np.ndarray | None = None  # bool: drawn water of a POOL_WATER rectangle (water features)

    @property
    def wet(self) -> np.ndarray:
        wet: np.ndarray = self.depth > 0
        return wet


class NotWaterFile(ValueError):
    def __init__(self, path: Path, amount: int) -> None:
        super().__init__(f"{path} is not a WATR file of {amount} records")


def ground_z(t: Terrain, x: float, y: float) -> float:
    """Ground height at a world point: bilinear over cell centres."""
    return bilinear(t.height, x - 0.5, y - 0.5)


def water_levels(map_dir: Path) -> dict[str, float]:
    path = map_dir / "Base.SC2Data" / "GameData" / "WaterData.xml"
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    levels: dict[str, float] = {}
    for match in re.finditer(r'<CWater id="([^"]+)">(.*?)</CWater>', text, re.DOTALL):
        # The editor writes the State height as a child element or, since
        # 2026-11-20, as an attribute: <State index="0" Height="7.15" .../>.
        height = re.search(r'<Height value="([^"]+)"/>', match.group(2)) or re.search(
            r'<State\b[^>]*\bHeight="([^"]+)"', match.group(2)
        )
        if height:
            levels[match.group(1)] = float(height.group(1))
    return levels


def water_rects(map_dir: Path) -> list[tuple[str, tuple[float, float, float, float]]]:
    data = (map_dir / "t3Water").read_bytes()
    magic, _version, amount = struct.unpack_from("<4sII", data, 0)
    if magic != b"WATR" or len(data) != WATR_HEADER + amount * WATR_RECORD:
        raise NotWaterFile(map_dir / "t3Water", amount)
    rects: list[tuple[str, tuple[float, float, float, float]]] = []
    for i in range(amount):
        off = WATR_HEADER + i * WATR_RECORD
        name = data[off : off + WATR_NAME].split(b"\0", 1)[0].decode("ascii")
        x0, y0, x1, y1 = struct.unpack_from("<4f", data, off + WATR_RECT)
        rects.append((name, (x0, y0, x1, y1)))
    return rects


def load(map_dir: Path, offset: float) -> Terrain:
    """`offset`: the ground offset (terrain.ground), from the build context or mapbuild.terrain.ground_offset."""
    map_dir = Path(map_dir)
    vertices = vertex_z(map_dir, offset)
    height = (vertices[:-1, :-1] + vertices[1:, :-1] + vertices[:-1, 1:] + vertices[1:, 1:]) / 4
    n = height.shape[0]
    gy, gx = np.gradient(height)
    slope = np.hypot(gx, gy)
    downhill = np.arctan2(-gy, -gx)
    r = config.RELIEF_RADIUS
    padded_hi = np.pad(height, r, mode="edge")
    hi = np.full_like(height, -np.inf)
    lo = np.full_like(height, np.inf)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            window = padded_hi[r + dy : r + dy + n, r + dx : r + dx + n]
            hi = np.maximum(hi, window)
            lo = np.minimum(lo, window)
    flags = (map_dir / "t3CellFlags").read_bytes()
    pathable = np.frombuffer(flags, dtype=np.uint8, offset=32, count=n * n).reshape(n, n) != 0
    levels = water_levels(map_dir)
    surface = np.full_like(height, -np.inf)
    pool = np.zeros(height.shape, dtype=bool)
    level = 0.0
    for name, (x0, y0, x1, y1) in water_rects(map_dir):
        level = levels.get(name, 0.0)
        sl = (
            slice(max(0, int(y0)), min(n, int(np.ceil(y1)))),
            slice(max(0, int(x0)), min(n, int(np.ceil(x1)))),
        )
        surface[sl] = np.maximum(surface[sl], level)
        if name in config.POOL_WATER and name in levels:
            # The water height is in doodad space, GROUND_LIFT over this ground
            # (mapgen/waterfeatures): the drawn water is where the ground is below it.
            pool[sl] |= height[sl] < level - config.GROUND_LIFT
    depth = np.where(np.isfinite(surface), surface - height, -np.inf)
    return Terrain(
        height=height,
        slope=slope,
        downhill=downhill,
        relief=hi - lo,
        pathable=pathable,
        depth=depth,
        water_level=level,
        pool=pool,
    )
