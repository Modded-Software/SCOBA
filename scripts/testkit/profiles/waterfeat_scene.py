"""waterfeat profile: the scene read from the built map, its sample points and orbits.

Used by profiles/waterfeat.py, which holds the map spec, the host hook and the checks.
"""

from __future__ import annotations

import math
import re
import struct
import tempfile
from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict

import workpaths
from flora import config as flora_config
from flora import terrain as terrain_mod
from mapbuild import reports
from mapbuild import terrain as terrain_layer
from mapgen.rimfalls import config as rim_config
from mapgen.waterfeatures import carve, config
from mapgen.waterfeatures import ground as ground_mod
from mapgen.waterfeatures import models as models_mod
from mapgen.waterfeatures import sites as site_finder
from mapgen.waterfeatures.sites import Site
from project_root import project_root
from terrain import ground
from terrain.ground import bilinear

ROOT = project_root()


def built_path() -> Path:
    return workpaths.path("SC2_BUILT_MAP")


SRC = ROOT / "src" / "SCOBA.SC2Map"


def work_path() -> Path:
    return workpaths.path("SC2_TESTKIT") / "waterfeat"


def points_galaxy_path() -> Path:
    return work_path() / "waterfeat_points.galaxy"


SAMPLES = 24  # per class and site
CELLS = 80
FAR = 8
MOVED = 0.25  # a vertex the step moved at least this far
VERTEX_TOL = 0.05  # engine against built ground on a vertex (ground run 20261119-153624: 0.002)
SPOT_TOL = 0.25  # the same under a unit, off the vertices
START_GAP = (3.0, 14.0)  # the walk starts this far from the pool
TREE_REACH = 0.6  # x scale, plus 1: a tree's trunk and roots
UNIT_REACH = 4.0
AUTHORED_FACING = 270.0
# Orbit views (operator 2026-11-20): 15 s per site, 5 screenshots 3 s apart.
ORBIT_SECONDS = 15.0  # real time
ORBIT_TURN = 180.0  # degrees over the orbit: slow, 12 degrees per second
ORBIT_DIST = 28.0
ORBIT_PITCH = 35.0
ORBIT_HEIGHT = 2.0  # camera target above the ground
SHOTS = 5
SHOT_GAP_S = 3.0
HOST_DEADLINE_S = 100.0
HMAP_HEADER = 32  # bytes before the t3HeightMap samples
PAINT_HEADER = 4  # bytes before the cell paint
FLAT_SPAN = 1.0  # open ground: corner heights of a cell within this range
POOL_DEPTH = 0.05  # a pool vertex: at least this far under the water level
RING_WIDTH = 4  # vertices of the far ring beyond the shore reach
Point = tuple[float, float]


class Scene(BaseModel):
    """The water feature scene of the built map, as the host reads it."""

    model_config = ConfigDict(extra="forbid", frozen=True, arbitrary_types_allowed=True)

    vz: np.ndarray  # built ground per vertex, [y, x]
    before: np.ndarray  # the ground before the water feature step
    painted: np.ndarray  # cells [y, x] painted no pathing by the build
    open: np.ndarray  # cells [y, x] the host takes as walkable dry ground
    levels: dict[str, float]  # water level per type, ground space
    sites: list[Site]
    pipes: list[tuple[str, float, float]]  # placed pipe units
    prior: np.ndarray | None = None  # pathing paint [y, x] of the map before the build steps; 0 = none
    things: tuple[tuple[float, float, float], ...] = ()  # (x, y, reach) of trees and units


class Samples(BaseModel):
    """The sample points of one site."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    pool: list[Point]  # wet vertices
    dry: list[Point]  # moved vertices over the water, at the pool
    far: list[Point]  # vertices beside the site the step left alone
    cells: list[Point]  # centres of painted pool cells
    stand: Point
    start: Point  # the walk: from open ground
    end: Point  # to the middle of the pool


class SceneError(ValueError):
    """The built map does not give the scene the profile needs."""


class NotHeightMap(SceneError):
    def __init__(self, path: Path) -> None:
        super().__init__(f"{path} is not an HMAP")


class NotCellPaint(SceneError):
    def __init__(self, path: Path) -> None:
        super().__init__(f"{path} is not one byte per cell")


class NoAttribute(SceneError):
    def __init__(self, name: str, head: str) -> None:
        super().__init__(f"no {name} attribute in {head}")


class NoSite(SceneError):
    def __init__(self) -> None:
        super().__init__("waterfeat: the built map has no water feature site")


class NoPool(SceneError):
    def __init__(self, index: int) -> None:
        super().__init__(f"waterfeat: site {index} has no pool or no moved shore")


class NoWalkStart(SceneError):
    def __init__(self, index: int) -> None:
        super().__init__(f"waterfeat: no open ground {START_GAP[0]}..{START_GAP[1]} from the pool of site {index}")


def _raw(path: Path) -> np.ndarray:
    data = path.read_bytes()
    magic, _version, sx, sy = struct.unpack_from("<4sIII", data, 0)
    if magic != b"HMAP":
        raise NotHeightMap(path)
    samples = np.frombuffer(data, dtype="<u2", offset=HMAP_HEADER, count=sx * sy * 3)
    return samples.reshape(sy, sx, 3)[..., 0].astype(float)


def _paint(path: Path) -> np.ndarray:
    data = path.read_bytes()
    n = math.isqrt(len(data) - PAINT_HEADER)
    if n * n != len(data) - PAINT_HEADER:
        raise NotCellPaint(path)
    return np.frombuffer(data, dtype=np.uint8, offset=PAINT_HEADER).reshape(n, n)


def _attr(head: str, pattern: str) -> str:
    """The first group of a required attribute pattern in an object head."""
    found = re.search(pattern, head)
    if found is None:
        raise NoAttribute(pattern, head)
    return found.group(1)


def _position(head: str) -> Point:
    x, y, _z = (float(v) for v in _attr(head, r'\bPosition="([^"]*)"').split(","))
    return x, y


def _things(objects: str) -> list[tuple[float, float, float]]:
    """(x, y, reach) of what stands on the ground: trees, units."""
    out: list[tuple[float, float, float]] = []
    for match in re.finditer(r"<Object(Doodad|Unit)\b[^>]*>", objects):
        head = match.group(0)
        x, y = _position(head)
        if match.group(1) == "Unit":
            out.append((x, y, UNIT_REACH))
            continue
        kind = re.search(r'\bType="([^"]*)"', head)
        if kind and kind.group(1).startswith("ZerusTree"):
            # Scale is optional in Objects: the editor leaves out the default 1.
            scale = re.search(r'\bScale="([^",]+)', head)
            out.append((x, y, 1.0 + TREE_REACH * float(scale.group(1) if scale else 1.0)))
    return out


def _pipes(objects: str) -> list[tuple[str, float, float]]:
    pipes: list[tuple[str, float, float]] = []
    for match in re.finditer(r"<ObjectUnit\b[^>]*>", objects):
        kind = re.search(r'\bUnitType="([^"]*)"', match.group(0))
        if kind and kind.group(1) in config.PIPE_UNITS:
            pipes.append((kind.group(1), *_position(match.group(0))))
    return pipes


def _before(src: Path) -> tuple[np.ndarray, np.ndarray]:
    """The doubled height map and pathing paint as the terrain layer made them, before the water features.

    Written to a folder of this call alone: parallel test workers call it at once.
    """
    root = workpaths.path("SC2_TMP")
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="waterfeat-", dir=root) as tmp:
        work = Path(tmp)
        terrain_layer.expand_heightmap(src / "t3HeightMap", work / "t3HeightMap")
        terrain_layer.expand_cell_attributes(src / "CellAttribute_Pnp", work / "CellAttribute_Pnp")
        return _raw(work / "t3HeightMap"), _paint(work / "CellAttribute_Pnp")


def scene(built: Path | None = None, src: Path = SRC) -> Scene:
    built = built or built_path()
    before_height, prior = _before(src)
    offset = terrain_layer.ground_offset(src)
    vz = ground.vertex_z(built, offset)
    before = vz - (_raw(built / "t3HeightMap") - before_height) * ground.quantize_scale(built)
    paint = _paint(built / "CellAttribute_Pnp")
    painted = (paint == ground_mod.NO_PATH) & (prior != ground_mod.NO_PATH)
    objects = (built / "Objects").read_text(encoding="utf-8")
    models = models_mod.load()
    mouths = site_finder.pipe_mouths(objects, models, lambda x, y: bilinear(vz, x, y))
    sites = site_finder.find(terrain_mod.water_rects(built), mouths)
    if not sites:
        raise NoSite
    levels = {name: height - flora_config.GROUND_LIFT for name, height in terrain_mod.water_levels(built).items()}
    t = terrain_mod.load(built, offset)
    n = t.height.shape[0]
    corners = np.stack([vz[:-1, :-1], vz[1:, :-1], vz[:-1, 1:], vz[1:, 1:]])
    wet = t.depth - flora_config.GROUND_LIFT > 0
    is_open = t.pathable & (paint != ground_mod.NO_PATH) & ~wet & (np.ptp(corners, axis=0) < FLAT_SPAN)
    ys, xs = np.mgrid[0:n, 0:n]
    things = tuple(_things(objects))
    for x, y, reach in things:
        is_open &= np.hypot(xs + 0.5 - x, ys + 0.5 - y) > reach
    return Scene(
        vz=vz,
        before=before,
        painted=painted,
        open=is_open,
        levels=levels,
        sites=sites,
        pipes=_pipes(objects),
        prior=prior,
        things=things,
    )


def thin(points: list[Point], amount: int) -> list[Point]:
    """At most `amount` of the points, evenly over the list."""
    if len(points) <= amount:
        return points
    return [points[int(k * len(points) / amount)] for k in range(amount)]


def _vertices(mask: np.ndarray) -> list[Point]:
    ys, xs = np.nonzero(mask)
    return [(float(x), float(y)) for y, x in zip(ys, xs, strict=True)]


def samples(sc: Scene, index: int) -> Samples:
    site = sc.sites[index]
    level = sc.levels[site.water]
    delta = sc.vz - sc.before
    moved = np.abs(delta) >= MOVED
    rect = carve.inside(sc.vz.shape, site.rect, -1.0)  # strictly inside: where the pool is
    pool = rect & (sc.vz < level - POOL_DEPTH)
    # Dry is what the plan calls dry: not below the level. A vertex 0.01 under
    # water is a shallow pool edge, not shore (run 20261120-125100 had two).
    shore = carve.inside(sc.vz.shape, site.rect, config.SHORE_MARGIN) & ~(rect & (sc.vz < level))
    reach = config.SHORE_MARGIN + config.BLEND_PASSES + 2
    ring = carve.inside(sc.vz.shape, site.rect, reach + RING_WIDTH) & ~carve.inside(sc.vz.shape, site.rect, reach)
    if not pool.any() or not (shore & moved).any():
        raise NoPool(index)
    deep = pool & (sc.vz < level - config.NO_PATH_DEPTH)
    cells = sc.painted & deep[:-1, :-1] & deep[1:, :-1] & deep[:-1, 1:] & deep[1:, 1:]
    cys, cxs = np.nonzero(cells)
    pys, pxs = np.nonzero(pool)
    middle = (float(pxs.mean()), float(pys.mean()))
    # The Marine stands on the vertex the step moved most.
    my, mx = np.unravel_index(np.argmax(np.where(shore | pool, np.abs(delta), 0.0)), delta.shape)
    start = _walk_start(sc, pxs, pys, middle)
    if start is None:
        raise NoWalkStart(index)
    return Samples(
        pool=thin(_vertices(pool), SAMPLES),
        dry=thin(_vertices(shore & moved), SAMPLES),
        far=thin(_vertices(ring & (delta == 0.0)), FAR),
        cells=thin([(x + 0.5, y + 0.5) for y, x in zip(cys, cxs, strict=True)], CELLS),
        stand=(float(mx), float(my)),
        start=start,
        end=middle,
    )


def _walk_start(sc: Scene, pxs: np.ndarray, pys: np.ndarray, middle: Point) -> Point | None:
    """The walk starts on open ground near the pool, with open ground toward it: the nearest such cell."""
    n = sc.painted.shape[0]
    best: tuple[float, Point] | None = None
    for y in range(n):
        for x in range(n):
            if not sc.open[y, x]:
                continue
            p = (x + 0.5, y + 0.5)
            gap = float(np.hypot(pxs - p[0], pys - p[1]).min())
            if not START_GAP[0] <= gap <= START_GAP[1]:
                continue
            away = math.dist(p, middle)
            step = ((middle[0] - p[0]) / away, (middle[1] - p[1]) / away)
            ahead = [(int(p[0] + step[0] * k), int(p[1] + step[1] * k)) for k in (1, 2)]
            clear = all(0 <= ax < n and 0 <= ay < n and sc.open[ay, ax] for ax, ay in ahead)
            if clear and (best is None or away < best[0]):
                best = (away, p)
    return None if best is None else best[1]


def orbit(sc: Scene, index: int) -> tuple[Point, float]:
    """(target, first yaw) of a site's orbit. The camera yaw is the way it looks.

    The middle screenshot looks against the flow: at the pipe mouths, from
    the pool side. The others are spread evenly to both flanks."""
    site = sc.sites[index]
    flow = (sum(m.dx for m in site.mouths), sum(m.dy for m in site.mouths))
    look = math.degrees(math.atan2(-flow[1], -flow[0]))
    rate = ORBIT_TURN / ORBIT_SECONDS
    return samples(sc, index).end, (look - rate * (SHOTS - 1) * SHOT_GAP_S / 2) % 360.0


class Rim(BaseModel):
    """One rim fall group of the built map (REQ-RIM-FALLS)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    basin: Point  # the vertex nearest the basin centre
    rocks: list[Point]


def rim_groups(built: Path | None = None) -> list[Rim]:
    """The groups the build reports beside the map: what it wrote."""
    built = built or built_path()
    report = reports.path(built, rim_config.REPORT)
    if not report.is_file():
        return []
    groups: list[tuple[Point, list[Point]]] = []
    for line in report.read_text(encoding="utf-8").splitlines():
        basin = re.match(r"group \d+: .* basin ([-\d.]+),([-\d.]+) ", line)
        rock = re.match(rf"  rock {rim_config.ROCK} v\d+: at ([-\d.]+),([-\d.]+),", line)
        if basin:
            groups.append(((float(round(float(basin.group(1)))), float(round(float(basin.group(2))))), []))
        elif rock and groups:
            groups[-1][1].append((float(rock.group(1)), float(rock.group(2))))
    return [Rim(basin=basin, rocks=rocks) for basin, rocks in groups]
