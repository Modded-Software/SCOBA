"""Fit trees and placed units around the resource lines (R-BASE-31).

A tree within its clearance (TREE_CLEAR + TREE_SCALE_CLEAR x scale) of a
line's keep-out moves to the nearest free spot on rings around it; a placed
unit within UNIT_CLEAR moves alone the same way. Fixed order (Objects
order, ring, angle): the same map gives the same result.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterator, Sequence

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from flora import terrain as terrain_mod
from flora.grid import distance_to
from records import Arrays, Frozen

from . import config

TREE = re.compile(r'<ObjectDoodad\b[^>]*\bPosition="([^"]+)"[^>]*\bType="ZerusTree(?!ScobaBorder)[^"]*"[^>]*>')
UNIT = re.compile(r'<ObjectUnit\b[^>]*\bPosition="([^"]+)"[^>]*>')
ID = re.compile(r'\bId="(\d+)"')
SCALE = re.compile(r'\bScale="([^",]+)')
RESOURCE = re.compile(r'UnitType="(?:MineralField|VespeneGeyser)"')
XYZ = 3  # coordinates of a placed object's Position

type Point = tuple[float, float]
# A placed object's tag match and its position.
type Placed = tuple[re.Match[str], tuple[float, float, float]]
# A text edit: start, end, new text.
type Edit = tuple[int, int, str]


class Moved(Frozen):
    kind: str  # "tree" or "unit"
    ident: str
    old: Point
    new: Point


class Ground(Arrays):
    """Where a moved object may stand: away from the keep-out and on good cells."""

    dist: np.ndarray  # distance to the keep-out
    good: np.ndarray  # cells a moved object may stand on


class NotPosition3d(ValueError):
    def __init__(self, pos: str) -> None:
        super().__init__(f"placed object Position {pos!r} is not x,y,z")


class NoId(ValueError):
    def __init__(self, tag: str) -> None:
        super().__init__(f"placed object has no Id: {tag}")


def _xyz(pos: str) -> tuple[float, float, float]:
    v = [float(s) for s in pos.split(",")]
    if len(v) != XYZ:
        raise NotPosition3d(pos)
    return v[0], v[1], v[2]


def _ident(tag: str) -> str:
    m = ID.search(tag)
    if m is None:
        raise NoId(tag)
    return m.group(1)


def tree_clear(tag: str) -> float:
    m = SCALE.search(tag)
    # The editor leaves out a Scale of 1.
    return config.TREE_CLEAR + config.TREE_SCALE_CLEAR * (float(m.group(1)) if m else 1.0)


def spots(x: float, y: float) -> Iterator[Point]:
    yield x, y
    for r in range(1, config.FIT_RINGS + 1):
        for a in range(config.FIT_ANGLES):
            t = 2 * math.pi * a / config.FIT_ANGLES
            yield x + r * math.cos(t), y + r * math.sin(t)


def _far(p: Point, others: Sequence[Point], gap: float) -> bool:
    return all(math.dist(p, o) >= gap for o in others)


def _free(ground: Ground, p: Point, clear: float) -> bool:
    n = ground.dist.shape[0]
    cx, cy = math.floor(p[0]), math.floor(p[1])
    return 0 <= cx < n and 0 <= cy < n and bool(ground.good[cy, cx]) and ground.dist[cy, cx] > clear


def _outside(dist: np.ndarray, x: float, y: float, clear: float) -> bool:
    """Off the map counts as outside: only the keep-out decides a move."""
    n = dist.shape[0]
    cx, cy = math.floor(x), math.floor(y)
    return not (0 <= cx < n and 0 <= cy < n) or bool(dist[cy, cx] > clear)


def _move(ground: Ground, at: Point, clear: float, others: Sequence[Point], gap: float) -> Point | None:
    """The first free spot round `at`, rounded as it is written; None when there is none."""
    for p in spots(*at):
        if _free(ground, p, clear) and _far(p, others, gap):
            return round(p[0], 2), round(p[1], 2)
    return None


class Fitted(BaseModel):
    """The edits, moves and problems of one fit, gathered in Objects order."""

    model_config = ConfigDict(extra="forbid")

    edits: list[Edit] = Field(default_factory=list)
    moved: list[Moved] = Field(default_factory=list)
    problems: list[str] = Field(default_factory=list)


def _fit_trees(
    trees: Sequence[Placed], ground: Ground, terrain: terrain_mod.Terrain, tree_at: list[Point], out: Fitted
) -> None:
    for i, (m, (x, y, z)) in enumerate(trees):
        clear = tree_clear(m.group(0))
        if _outside(ground.dist, x, y, clear):
            continue
        new = _move(ground, (x, y), clear, tree_at[:i] + tree_at[i + 1 :], config.TREE_GAP)
        if new is None:
            out.problems.append(f"tree {_ident(m.group(0))} at ({x:.1f},{y:.1f}): no free spot")
            continue
        nz = z + terrain_mod.ground_z(terrain, *new) - terrain_mod.ground_z(terrain, x, y)
        tree_at[i] = new
        out.edits.append((m.start(1), m.end(1), f"{new[0]:g},{new[1]:g},{nz:.4f}"))
        out.moved.append(Moved(kind="tree", ident=_ident(m.group(0)), old=(x, y), new=new))


def _fit_units(units: Sequence[Placed], ground: Ground, tree_at: Sequence[Point], out: Fitted) -> None:
    unit_at = [(u[0], u[1]) for _m, u in units]
    for i, (m, (x, y, z)) in enumerate(units):
        if _outside(ground.dist, x, y, config.UNIT_CLEAR):
            continue
        others = [*unit_at[:i], *unit_at[i + 1 :], *tree_at]
        new = _move(ground, (x, y), config.UNIT_CLEAR, others, config.UNIT_GAP)
        if new is None:
            out.problems.append(f"unit {_ident(m.group(0))} at ({x:.1f},{y:.1f}): no free spot")
            continue
        unit_at[i] = new
        out.edits.append((m.start(1), m.end(1), f"{new[0]:g},{new[1]:g},{z:g}"))
        out.moved.append(Moved(kind="unit", ident=_ident(m.group(0)), old=(x, y), new=new))


def fit(
    objects: str, keep: np.ndarray, good: np.ndarray, terrain: terrain_mod.Terrain
) -> tuple[str, list[Moved], list[str]]:
    """Objects with the trees and units moved out of the keep-out."""
    ground = Ground(dist=distance_to(keep), good=good)
    trees = [(m, _xyz(m.group(1))) for m in TREE.finditer(objects)]
    units = [(m, _xyz(m.group(1))) for m in UNIT.finditer(objects) if not RESOURCE.search(m.group(0))]
    tree_at = [(t[0], t[1]) for _m, t in trees]
    out = Fitted()
    _fit_trees(trees, ground, terrain, tree_at, out)
    _fit_units(units, ground, tree_at, out)
    for start, end, text in sorted(out.edits, reverse=True):
        objects = objects[:start] + text + objects[end:]
    return objects, out.moved, out.problems


def inside(objects: str, keep: np.ndarray) -> list[str]:
    """Trees and units still within their clearance of the keep-out (validator)."""
    dist = distance_to(keep)
    out = []
    for kind, pattern in (("tree", TREE), ("unit", UNIT)):
        for m in pattern.finditer(objects):
            if RESOURCE.search(m.group(0)):
                continue
            clear = tree_clear(m.group(0)) if kind == "tree" else config.UNIT_CLEAR
            x, y, _z = _xyz(m.group(1))
            if not _outside(dist, x, y, clear):
                out.append(f"{kind} {_ident(m.group(0))} at ({x:.1f},{y:.1f}) in a line keep-out")
    return out
