"""Placed objects of a built map: trees with their blockers, units, keep-out areas.

Runs after footprints.build, so each tree's actor names its generated Shape.
The Shape is placed the way the fprot probe found: turned by the quarter
turns the engine applies, at the position rounded to 0.5.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from mapgen.footprints.catalog import attr, catalog_bodies, shape_of
from mapgen.footprints.slices import engine_quarter_turns
from records import Arrays, Frozen

from . import config
from .grid import disk_cells

FINE = 2  # tree blocker grid: cells per unit
SHOWN = 120  # characters of a placed object a message quotes
NEUTRAL = "0"  # the player of a placed object that names none

type Point = tuple[float, float]


class Tree(Frozen):
    ident: str
    x: float
    y: float
    scale: float
    polygon: tuple[Point, ...]  # world space

    @property
    def radius(self) -> float:
        return max(math.hypot(px - self.x, py - self.y) for px, py in self.polygon)


class Unit(Frozen):
    ident: str
    kind: str
    player: str
    x: float
    y: float


class Region(Frozen):
    name: str
    x: float
    y: float
    radius: float


class Scene(Arrays):
    trees: list[Tree]
    units: list[Unit]
    keepout: np.ndarray  # bool cells: no flora, no hazards
    tree_block: np.ndarray  # bool, FINE cells per unit: tree Shapes grown by TREE_MARGIN
    next_id: int
    regions: dict[str, Region]


class NoAttribute(ValueError):
    def __init__(self, name: str, block: str) -> None:
        super().__init__(f"placed object has no {name}: {block[:SHOWN]}")


class NoTreeFootprint(ValueError):
    def __init__(self, ident: str) -> None:
        super().__init__(f"tree {ident} has no generated footprint; run footprints.build first")


class NoRegion(ValueError):
    def __init__(self, path: Path, name: str) -> None:
        super().__init__(f"{path} has no region {name!r}")


def need(block: str, name: str) -> str:
    """An attribute every placed object of this kind has."""
    value = attr(block, name)
    if value is None:
        raise NoAttribute(name, block)
    return value


def regions_of(text: str) -> dict[str, Region]:
    """Circle regions of a Regions file, by name. A region of another shape has no centre and is left out."""
    out: dict[str, Region] = {}
    for match in re.finditer(r"<region\b[^>]*>(.*?)</region>", text, re.DOTALL):
        body = match.group(1)
        name = re.search(r'<name value="([^"]*)"/>', body)
        centre = re.search(r'<center value="([^"]+)"/>', body)
        radius = re.search(r'<radius value="([^"]+)"/>', body)
        if name and centre and radius:
            x, y = (float(v) for v in centre.group(1).split(","))
            out[name.group(1)] = Region(name=name.group(1), x=x, y=y, radius=float(radius.group(1)))
    return out


def _position(block: str) -> Point:
    x, y = (float(v) for v in need(block, "Position").split(",")[:2])
    return x, y


def _turned(vx: float, vy: float, turns: int) -> Point:
    for _ in range(turns):
        vx, vy = -vy, vx
    return vx, vy


def place_shape(shape: Sequence[Point], x: float, y: float, rotation: float) -> tuple[Point, ...]:
    turns = engine_quarter_turns(rotation)
    px, py = math.floor(x * 2 + 0.5) / 2, math.floor(y * 2 + 0.5) / 2
    out = []
    for vx, vy in shape:
        tx, ty = _turned(vx, vy, turns)
        out.append((px + tx, py + ty))
    return tuple(out)


def _inside(poly: tuple[tuple[float, float], ...], xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    hit = np.zeros(xs.shape, dtype=bool)
    for i in range(len(poly)):
        x1, y1 = poly[i - 1]
        x2, y2 = poly[i]
        if y1 == y2:
            continue
        straddle = (y1 > ys) != (y2 > ys)
        cross = x1 + (ys - y1) * (x2 - x1) / (y2 - y1)
        hit ^= straddle & (xs < cross)
    return hit


def trees_of(map_dir: Path, objects: str) -> list[Tree]:
    data = map_dir / "Base.SC2Data" / "GameData"
    footprints = catalog_bodies(data / "FootprintData.xml", "CFootprint")
    actors = catalog_bodies(data / "ActorData.xml", "CActorDoodad")
    trees = []
    for match in re.finditer(r'<ObjectDoodad\b[^>]*\bType="(ZerusTree[^"]*)"[^>]*>', objects):
        block = match.group(0)
        if match.group(1) == "ZerusTreeScobaBorder":
            continue  # border trees (flora/border.py): off the playable area, no footprint
        ident = need(block, "Id")
        body = actors.get(match.group(1))
        fp = None if body is None else re.search(r'<Footprint value="([^"]+)"/>', body)
        if fp is None or fp.group(1) not in footprints:
            raise NoTreeFootprint(ident)
        x, y = _position(block)
        # The editor leaves out a Scale of 1 and a Rotation of 0.
        scale_text = attr(block, "Scale")
        scale = 1.0 if scale_text is None else float(scale_text.split(",")[0])
        rotation_text = attr(block, "Rotation")
        rotation = 0.0 if rotation_text is None else float(rotation_text)
        polygon = place_shape(shape_of(footprints[fp.group(1)]), x, y, rotation)
        trees.append(Tree(ident=ident, x=x, y=y, scale=scale, polygon=polygon))
    return trees


def units_of(objects: str) -> list[Unit]:
    units = []
    for match in re.finditer(r"<ObjectUnit\b[^>]*>", objects):
        block = match.group(0)
        x, y = _position(block)
        # The editor leaves out the Player of a neutral (player 0) object, such as a resource pile.
        player = attr(block, "Player")
        units.append(
            Unit(
                ident=need(block, "Id"),
                kind=need(block, "UnitType"),
                player=NEUTRAL if player is None else player,
                x=x,
                y=y,
            )
        )
    return units


def keep_radius(unit: Unit) -> float:
    if unit.player == "1" or unit.kind in config.HERO_UNITS:
        return config.KEEP_HERO
    if unit.kind in config.STRUCTURE_UNITS:
        return config.KEEP_STRUCTURE
    return config.KEEP_UNIT


def tree_grid(trees: list[Tree], n: int) -> np.ndarray:
    grid = np.zeros((n * FINE, n * FINE), dtype=bool)
    m = config.TREE_MARGIN
    for tree in trees:
        xs = [p[0] for p in tree.polygon]
        ys = [p[1] for p in tree.polygon]
        x0, x1 = max(0, int((min(xs) - m) * FINE)), min(n * FINE, math.ceil((max(xs) + m) * FINE))
        y0, y1 = max(0, int((min(ys) - m) * FINE)), min(n * FINE, math.ceil((max(ys) + m) * FINE))
        if x0 >= x1 or y0 >= y1:
            continue
        gy, gx = np.mgrid[y0:y1, x0:x1]
        cx, cy = (gx + 0.5) / FINE, (gy + 0.5) / FINE
        hit = _inside(tree.polygon, cx, cy)
        # Grow by the margin: any sub-cell centre within m of a vertex-sampled edge.
        for i in range(len(tree.polygon)):
            ax, ay = tree.polygon[i - 1]
            bx, by = tree.polygon[i]
            dx, dy = bx - ax, by - ay
            t = np.clip(((cx - ax) * dx + (cy - ay) * dy) / max(dx * dx + dy * dy, 1e-9), 0.0, 1.0)
            hit |= np.hypot(cx - (ax + t * dx), cy - (ay + t * dy)) < m
        grid[y0:y1, x0:x1] |= hit
    return grid


def site_halls(map_dir: Path) -> list[Point]:
    """Hall points of the resource lines (scripts/mapgen/resources report), if any."""
    path = Path(map_dir) / config.SITE_REPORT
    if not path.exists():
        return []
    out: list[Point] = []
    for row in path.read_text(encoding="utf-8").splitlines():
        if row.startswith("line "):
            x, y = row.split()[-1].split(",")
            out.append((float(x), float(y)))
    return out


def load(map_dir: Path, n: int = config.MAP_CELLS) -> Scene:
    map_dir = Path(map_dir)
    objects = (map_dir / "Objects").read_text(encoding="utf-8")
    trees = trees_of(map_dir, objects)
    units = units_of(objects)
    regions = regions_of((map_dir / "Regions").read_text(encoding="utf-8"))
    keepout = np.zeros((n, n), dtype=bool)
    for unit in units:
        rows, cols = disk_cells(unit.x, unit.y, keep_radius(unit), keepout.shape)
        keepout[rows, cols] = True
    for name in config.SPAWN_REGIONS:
        if name not in regions:
            raise NoRegion(map_dir / "Regions", name)
        r = regions[name]
        rows, cols = disk_cells(r.x, r.y, r.radius + config.KEEP_SPAWN, keepout.shape)
        keepout[rows, cols] = True
    for x, y in site_halls(map_dir):
        rows, cols = disk_cells(x, y, config.KEEP_HALL, keepout.shape)
        keepout[rows, cols] = True
    ids = [int(v) for v in re.findall(r'\bId="(\d+)"', objects)]
    return Scene(
        trees=trees,
        units=units,
        keepout=keepout,
        tree_block=tree_grid(trees, n),
        next_id=max(ids, default=0) + 1,
        regions=regions,
    )
