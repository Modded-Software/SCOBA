"""The measured models (scripts/data/water_models.json) and placement geometry.

Axes (hitvolumes/ray.py, footprints/slices.py; checked in game there): a
placed object is drawn as Rz(Rotation) x scale x model. A model's front is
its -y. A unit without a Rotation is drawn as authored.
"""

from __future__ import annotations

import json
import math
from itertools import pairwise
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from project_root import project_root

DATA = project_root() / "scripts" / "data" / "water_models.json"
MIN_POLYGON = 3  # corners of the smallest polygon with an area

Point = tuple[float, float]
Vec3 = tuple[float, float, float]


class Frozen(BaseModel):
    """A value of the water feature plan: compared and hashed by its fields, never changed in place."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Fall(Frozen):
    """One water doodad model, model space."""

    kind: str
    variation: int
    lo: Vec3
    hi: Vec3
    base_z: float  # the water surface the model was made for
    splashes: tuple[Point, ...]  # where its streams land

    @property
    def height(self) -> float:
        """Water surface to the top of the model."""
        return self.hi[2] - self.base_z

    @property
    def width(self) -> float:
        return self.hi[0] - self.lo[0]

    @property
    def depth(self) -> float:
        return self.hi[1] - self.lo[1]

    @property
    def centre(self) -> Point:
        return ((self.lo[0] + self.hi[0]) / 2, (self.lo[1] + self.hi[1]) / 2)


class Tube(Frozen):
    """One pipe of a unit model, model space."""

    mouth: Point
    lip_z: float
    top_z: float
    dir: Point
    radius: float
    length: float


class Pipe(Frozen):
    model_scale: float
    tubes: tuple[Tube, ...]


class Rock(Frozen):
    """One rock doodad model, model space."""

    kind: str
    variation: int
    lo: Vec3
    hi: Vec3

    @property
    def radius(self) -> float:
        """Farthest reach from the origin on the ground plane."""
        return max(abs(self.lo[0]), abs(self.lo[1]), abs(self.hi[0]), abs(self.hi[1]))


class Models(Frozen):
    falls: dict[str, dict[int, Fall]]
    pipes: dict[str, Pipe]
    rocks: dict[str, dict[int, Rock]] = Field(default_factory=dict)


class FallRow(Frozen):
    """One fall variation in water_models.json."""

    min: Vec3
    max: Vec3
    base_z: float
    splashes: tuple[Point, ...]


class TubeRow(Frozen):
    """One pipe of a unit in water_models.json."""

    mouth: Point
    lip_z: float
    top_z: float
    dir: Point
    radius: float
    length: float


class PipeRow(Frozen):
    model_scale: float
    tubes: tuple[TubeRow, ...]


class RockRow(Frozen):
    min: Vec3
    max: Vec3


FallRows = dict[str, dict[int, FallRow]]  # per doodad type, per variation (a JSON string key in the file)


class FallsFile(Frozen):
    """rim_models.json: falls only."""

    falls: FallRows


class ModelsFile(Frozen):
    """water_models.json: what measure.py wrote."""

    falls: FallRows
    pipes: dict[str, PipeRow]
    rocks: dict[str, dict[int, RockRow]] = Field(default_factory=dict)


def dumped(data: BaseModel) -> str:
    """The committed form of a models file: indent 1, sorted keys, a final newline."""
    return json.dumps(data.model_dump(mode="json"), indent=1, sort_keys=True) + "\n"


def write_json(path: Path, data: BaseModel) -> None:
    path.write_text(dumped(data), encoding="utf-8")


def falls_of(rows: FallRows) -> dict[str, dict[int, Fall]]:
    return {
        kind: {
            v: Fall(kind=kind, variation=v, lo=f.min, hi=f.max, base_z=f.base_z, splashes=f.splashes)
            for v, f in variations.items()
        }
        for kind, variations in rows.items()
    }


def load(path: Path = DATA) -> Models:
    data = ModelsFile.model_validate_json(Path(path).read_text(encoding="utf-8"))
    falls = falls_of(data.falls)
    pipes = {
        name: Pipe(
            model_scale=p.model_scale,
            tubes=tuple(
                Tube(mouth=t.mouth, lip_z=t.lip_z, top_z=t.top_z, dir=t.dir, radius=t.radius, length=t.length)
                for t in p.tubes
            ),
        )
        for name, p in data.pipes.items()
    }
    rocks = {
        kind: {v: Rock(kind=kind, variation=v, lo=r.min, hi=r.max) for v, r in variations.items()}
        for kind, variations in data.rocks.items()
    }
    return Models(falls=falls, pipes=pipes, rocks=rocks)


def turned(p: Point, rotation: float) -> Point:
    """A model-plane vector in the world: Rz(rotation)."""
    c, s = math.cos(rotation), math.sin(rotation)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


def rotation_facing(direction: Point) -> float:
    """Rotation that points a model's front (-y) along a world direction."""
    return math.atan2(direction[0], -direction[1]) % math.tau


def to_world(p: Point, x: float, y: float, rotation: float, scale: float) -> Point:
    """A model-plane point of a placed doodad, in the world."""
    tx, ty = turned((p[0] * scale, p[1] * scale), rotation)
    return (x + tx, y + ty)


def footprint(fall: Fall, x: float, y: float, rotation: float, scale: float) -> list[Point]:
    """World corners of the model's bounds on the ground plane, counter-clockwise."""
    corners = ((fall.lo[0], fall.lo[1]), (fall.hi[0], fall.lo[1]), (fall.hi[0], fall.hi[1]), (fall.lo[0], fall.hi[1]))
    return [to_world(c, x, y, rotation, scale) for c in corners]


def _ring(polygon: list[Point]) -> list[tuple[Point, Point]]:
    """Each edge of a closed polygon: (corner, next corner), the last back to the first."""
    return list(pairwise([*polygon, *polygon[:1]]))


def area(polygon: list[Point]) -> float:
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in _ring(polygon))) / 2


def _side(a: Point, b: Point, p: Point) -> float:
    """Which side of the edge a -> b a point is on: >= 0 inside (left)."""
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def _crossing(a: Point, b: Point, p: Point, q: Point) -> Point:
    """Where the segment p -> q crosses the line through a -> b."""
    sp, sq = _side(a, b, p), _side(a, b, q)
    t = sp / (sp - sq)
    return (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))


def clip(subject: list[Point], clipper: list[Point]) -> list[Point]:
    """Intersection of two convex counter-clockwise polygons (Sutherland-Hodgman)."""
    out = list(subject)
    for a, b in _ring(clipper):
        if not out:
            break
        points, out = out, []
        for prev, cur in zip([*points[-1:], *points[:-1]], points, strict=True):
            if _side(a, b, cur) >= 0:
                if _side(a, b, prev) < 0:
                    out.append(_crossing(a, b, prev, cur))
                out.append(cur)
            elif _side(a, b, prev) >= 0:
                out.append(_crossing(a, b, prev, cur))
    return out


def overlap_share(a: list[Point], b: list[Point]) -> float:
    """Shared area of two footprints as a share of the smaller one."""
    shared = clip(a, b)
    if len(shared) < MIN_POLYGON:
        return 0.0
    return area(shared) / min(area(a), area(b))


def segment_distance(p: Point, a: Point, b: Point) -> float:
    """Distance from a point to a segment."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    span = dx * dx + dy * dy
    t = 0.0 if span == 0 else min(1.0, max(0.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / span))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))
