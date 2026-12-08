"""The render ground of a map: one model for every step, check and test (SPEC-BUILD 7).

Ground z per t3HeightMap vertex is (r0 + r1) * quantizeScale + offset. The
offset is not in the map files. It is fitted once, to the editor-placed
trees of the doubled source map: the editor put them on the ground
(`fit_offset`). The build fits it at the end of the terrain layer and hands
the value on; a reader of the built map gets the same value from
`mapbuild.terrain.ground_offset`. No step changes it, so no step needs to
know what another step did to the trees.
"""

from __future__ import annotations

import re
import struct
from pathlib import Path

import numpy as np

HMAP_HEADER = 32  # bytes before the t3HeightMap records
# A placed tree that calibrates the ground. Border trees (flora/border.py) are
# placed from this calibration; they never feed it.
CALIBRATION_TREE = re.compile(
    r'<ObjectDoodad\b[^>]*\bPosition="([^"]+)"[^>]*\bScale="([^",]+)[^>]*'
    r'\bType="ZerusTree(?!ScobaBorder)[^"]*"[^>]*>'
)


class NotHeightMap(ValueError):
    def __init__(self, path: Path) -> None:
        super().__init__(f"{path} is not HMAP")


class NoQuantizeScale(ValueError):
    def __init__(self, path: Path) -> None:
        super().__init__(f"{path} has no quantizeScale")


class NoCalibrationTree(ValueError):
    def __init__(self) -> None:
        super().__init__("no placed ZerusTree to calibrate ground height")


def raw_vertices(map_dir: Path) -> np.ndarray:
    """r0 + r1 per vertex, [y, x]."""
    path = Path(map_dir) / "t3HeightMap"
    data = path.read_bytes()
    magic, _version, sx, sy = struct.unpack_from("<4sIII", data, 0)
    if magic != b"HMAP":
        raise NotHeightMap(path)
    records = np.frombuffer(data, dtype="<u2", offset=HMAP_HEADER, count=sx * sy * 3).reshape(sy, sx, 3)
    vertices: np.ndarray = records[..., 0].astype(float) + records[..., 1].astype(float)
    return vertices


def quantize_scale(map_dir: Path) -> float:
    path = Path(map_dir) / "t3Terrain.xml"
    match = re.search(r'quantizeScale="([^"]+)"', path.read_text(encoding="utf-8"))
    if match is None:
        raise NoQuantizeScale(path)
    return float(match.group(1))


def bilinear(grid: np.ndarray, x: float, y: float) -> float:
    h, w = grid.shape
    x = min(max(x, 0.0), w - 1.001)
    y = min(max(y, 0.0), h - 1.001)
    x0, y0 = int(x), int(y)
    fx, fy = x - x0, y - y0
    top = grid[y0, x0] * (1 - fx) + grid[y0, x0 + 1] * fx
    bottom = grid[y0 + 1, x0] * (1 - fx) + grid[y0 + 1, x0 + 1] * fx
    return float(top * (1 - fy) + bottom * fy)


def fit_offset(raw: np.ndarray, scale: float, objects: str) -> float:
    """Median of the editor trees' z minus the raw ground under them."""
    rests = []
    for match in CALIBRATION_TREE.finditer(objects):
        x, y, z = (float(v) for v in match.group(1).split(","))
        rests.append(z - bilinear(raw, x, y) * scale)
    if not rests:
        raise NoCalibrationTree
    return float(np.median(rests))


def calibrate(map_dir: Path) -> float:
    """The offset of a map whose trees are still where the editor put them."""
    raw = raw_vertices(map_dir)
    return fit_offset(raw, quantize_scale(map_dir), (Path(map_dir) / "Objects").read_text(encoding="utf-8"))


def vertex_z(map_dir: Path, offset: float) -> np.ndarray:
    """Absolute render ground z per heightmap vertex, [y, x]. Vertex (x, y) is world (x, y)."""
    return raw_vertices(map_dir) * quantize_scale(map_dir) + offset
