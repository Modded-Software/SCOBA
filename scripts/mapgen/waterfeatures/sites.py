"""Where a water feature goes: a pool of a site water type with pipe mouths over it."""

from __future__ import annotations

import math
import re
from collections.abc import Callable

from . import config
from .models import Frozen, Models, Point, turned

Rect = tuple[float, float, float, float]
UNIT_RE = re.compile(r"<ObjectUnit\b[^>]*>")
POSITION_PARTS = 3  # "x,y,z"


class BadUnit(ValueError):
    def __init__(self, head: str, why: str) -> None:
        super().__init__(f"{why}: {head}")


class Mouth(Frozen):
    """The outer end of one pipe, in the world."""

    x: float
    y: float
    lip_z: float  # the water leaves here
    top_z: float
    dx: float  # outward, unit length
    dy: float
    radius: float
    length: float

    @property
    def at(self) -> Point:
        return (self.x, self.y)

    @property
    def out(self) -> Point:
        return (self.dx, self.dy)


class Site(Frozen):
    rect: Rect
    water: str
    mouths: tuple[Mouth, ...]
    shift: Point = (0.0, 0.0)  # where the water leaves, against the measured mouths


def toward_big(mouths: tuple[Mouth, ...]) -> Point:
    """SITE_SHIFT along the row of mouths, from the smallest pipe toward the biggest.

    Operator, 2026-11-20, from the game: both features stood 2 to 3 cells
    off their pipes, each on the side of its smaller pipe.
    """
    small = min(mouths, key=lambda m: m.radius)
    big = max(mouths, key=lambda m: m.radius)
    span = math.hypot(big.x - small.x, big.y - small.y)
    if span == 0.0:
        return (0.0, 0.0)
    return ((big.x - small.x) / span * config.SITE_SHIFT, (big.y - small.y) / span * config.SITE_SHIFT)


def _attr(head: str, name: str) -> str | None:
    m = re.search(rf'\b{name}="([^"]*)"', head)
    return m.group(1) if m else None


def pipe_mouths(
    objects: str, models: Models, ground_at: Callable[[float, float], float], unit_scale: dict[str, float] | None = None
) -> list[Mouth]:
    """Every pipe mouth of the placed pipe units.

    unit_scale: factor per unit type a later build step still applies to the
    placed Scale (mapgen.spore_scale).
    """
    out: list[Mouth] = []
    for match in UNIT_RE.finditer(objects):
        head = match.group(0)
        unit_type = _attr(head, "UnitType")
        ident = None if unit_type is None else config.PIPE_UNITS.get(unit_type)
        pipe = None if ident is None else models.pipes.get(ident)
        if unit_type is None or pipe is None:
            continue
        position = _attr(head, "Position")
        if position is None or len(position.split(",")) != POSITION_PARTS:
            raise BadUnit(head, "a pipe unit without an x,y,z Position")
        x, y, _z = (float(v) for v in position.split(","))
        # The editor leaves out a Rotation of 0 and a Scale of 1.
        rotation_text = _attr(head, "Rotation")
        rotation = 0.0 if rotation_text is None else float(rotation_text)
        scale_text = _attr(head, "Scale")
        placed = 1.0 if scale_text is None else float(scale_text.split(",")[0])
        later = 1.0 if unit_scale is None or unit_type not in unit_scale else unit_scale[unit_type]
        scale = pipe.model_scale * placed * later
        base = ground_at(x, y)
        for tube in pipe.tubes:
            mx, my = turned((tube.mouth[0] * scale, tube.mouth[1] * scale), rotation)
            dx, dy = turned(tube.dir, rotation)
            out.append(
                Mouth(
                    x=x + mx,
                    y=y + my,
                    lip_z=base + tube.lip_z * scale,
                    top_z=base + tube.top_z * scale,
                    dx=dx,
                    dy=dy,
                    radius=tube.radius * scale,
                    length=tube.length * scale,
                )
            )
    return out


def rect_distance(p: Point, rect: Rect) -> float:
    x0, y0, x1, y1 = rect
    return math.hypot(max(x0 - p[0], 0.0, p[0] - x1), max(y0 - p[1], 0.0, p[1] - y1))


def find(rects: list[tuple[str, Rect]], mouths: list[Mouth]) -> list[Site]:
    """One site per rectangle of a site water type that a pipe mouth reaches."""
    sites: list[Site] = []
    for water, rect in rects:
        if water not in config.SITE_WATER:
            continue
        near = tuple(m for m in mouths if rect_distance(m.at, rect) <= config.MOUTH_REACH)
        if near:
            sites.append(Site(rect=rect, water=water, mouths=near, shift=toward_big(near)))
    return sites


def levels(sites: list[Site]) -> dict[str, float]:
    """Water height per site water type: DROP below its lowest pipe lip."""
    out: dict[str, float] = {}
    for site in sites:
        low = min(m.lip_z for m in site.mouths) - config.DROP
        out[site.water] = min(out.get(site.water, low), low)
    return out
