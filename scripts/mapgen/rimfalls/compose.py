"""The doodads of one rim group: rock waterfalls, normal waterfalls, basin rocks.

    wall | rock waterfall(s) | normal waterfall(s) in front | basin with rocks

Every piece faces the wall's downhill normal (site.dir), with a small turn
of chance. Chance also picks the counts, variations, sizes and offsets. A
group draws from its own sequence, keyed on the seed and the site's
position: a change at one site never changes another group.
"""

from __future__ import annotations

import math
import random

import numpy as np
from pydantic import BaseModel, ConfigDict

from mapgen.waterfeatures.compose import Placement, RockPlacement
from mapgen.waterfeatures.models import Frozen, Models, Point, rotation_facing, to_world
from terrain.ground import bilinear

from . import carve, config
from .sites import Site

SECOND_FALL = 0.75  # the second rock waterfall's width against the first


class Group(Frozen):
    """One rim group: its site, basin and doodads."""

    site: Site
    basin: Point
    edge: float  # level of the basin edge
    surface: float  # the water surface the fall models stand on
    falls: tuple[Placement, ...]  # rock waterfalls first, then the normal ones
    rocks: tuple[RockPlacement, ...]


def group_rng(site: Site) -> random.Random:
    return random.Random(f"{config.SEED}:{site.x:.0f}:{site.y:.0f}")


def facing(site: Site, rng: random.Random) -> float:
    return (rotation_facing(site.dir) + rng.uniform(-config.TURN_JITTER, config.TURN_JITTER)) % math.tau


def landings(models: Models, p: Placement) -> list[Point]:
    """World points where the streams of a placed fall land."""
    return [to_world(s, p.x, p.y, p.rotation, p.flat) for s in models.falls[p.kind][p.variation].splashes]


def embed_back(ground: np.ndarray, start: Point, d: Point, level: float) -> float:
    """How far uphill of `start` a rock waterfall stands to be embedded in the wall.

    Operator, 2026-11-20: "these need to be embedded in the terrain, they
    are floating in front of it". The first point uphill where the cut
    ground reaches `level`; EMBED_REACH at most, and inside the map.
    """
    n = ground.shape[0] - 1
    back = config.ROCK_FALL_BACK * config.BASIN_RADIUS
    while back < config.EMBED_REACH:
        x, y = start[0] - d[0] * back, start[1] - d[1] * back
        nx, ny = x - d[0] * config.EMBED_STEP, y - d[1] * config.EMBED_STEP
        if bilinear(ground, x, y) >= level or not (1.0 <= nx <= n - 1.0 and 1.0 <= ny <= n - 1.0):
            break
        back += config.EMBED_STEP
    return back


def embedded(ground: np.ndarray, models: Models, p: Placement, surface: float) -> float:
    """Share of a placed rock waterfall's height over the water that the ground at its origin covers."""
    shape = models.falls[p.kind][p.variation]
    return (bilinear(ground, p.x, p.y) - surface) / ((shape.hi[2] - shape.base_z) * p.scale)


class Basin(BaseModel):
    """What a group is placed from (a model: it holds the cut ground and the group's random generator)."""

    model_config = ConfigDict(extra="forbid", frozen=True, arbitrary_types_allowed=True)

    index: int
    site: Site
    ground: np.ndarray  # the cut ground
    centre: Point
    surface: float
    models: Models
    rng: random.Random

    @property
    def side(self) -> Point:
        return (-self.site.dir[1], self.site.dir[0])


def _rock_falls(b: Basin) -> list[Placement]:
    """Rock waterfalls: the first in the notch behind the basin, a second beside it."""
    rng, d, side = b.rng, b.site.dir, b.side
    bx, by = b.centre
    variations = sorted(b.models.falls[config.ROCK_FALL])
    rng.shuffle(variations)
    count = rng.randint(*config.ROCK_FALLS)
    first_side = rng.choice((-1.0, 1.0))
    falls: list[Placement] = []
    for k in range(count):
        shape = b.models.falls[config.ROCK_FALL][variations[k]]
        flat = rng.uniform(*config.ROCK_FALL_SCALE) * (1.0 if k == 0 else SECOND_FALL)
        tall = flat * rng.uniform(*config.ROCK_FALL_TALL)
        across = 0.0 if k == 0 else first_side * rng.uniform(*config.ROCK_FALL_SIDE)
        share = rng.uniform(*config.EMBED)
        back = embed_back(
            b.ground,
            (bx + side[0] * across, by + side[1] * across),
            d,
            b.surface + share * (shape.hi[2] - shape.base_z) * tall,
        )
        falls.append(
            Placement(
                kind=config.ROCK_FALL,
                variation=variations[k],
                x=bx - d[0] * back + side[0] * across,
                y=by - d[1] * back + side[1] * across,
                z=b.surface - shape.base_z * tall,
                rotation=facing(b.site, rng),
                scale=tall,
                site=b.index,
                mouth=0,
                wide=flat / tall,
            )
        )
    return falls


def _front_falls(b: Basin, back: Placement) -> list[Placement]:
    """Normal waterfalls, layered in front of the first rock waterfall."""
    rng, d, side = b.rng, b.site.dir, b.side
    behind = b.models.falls[config.ROCK_FALL][back.variation]
    rise = (behind.hi[2] - behind.base_z) * back.scale
    shape = b.models.falls[config.FALL][0]
    falls: list[Placement] = []
    for _ in range(rng.randint(*config.FALLS)):
        tall = rng.uniform(*config.FALL_REACH) * rise / shape.height
        flat = rng.uniform(*config.FALL_WIDE)
        across = rng.uniform(-config.FALL_SIDE, config.FALL_SIDE)
        along = rng.uniform(*config.FALL_AHEAD)
        falls.append(
            Placement(
                kind=config.FALL,
                variation=0,
                x=back.x + d[0] * along + side[0] * across,
                y=back.y + d[1] * along + side[1] * across,
                z=b.surface - shape.base_z * tall,
                rotation=facing(b.site, rng),
                scale=tall,
                site=b.index,
                mouth=0,
                wide=flat / tall,
            )
        )
    return falls


def _basin_rocks(b: Basin, falls: list[Placement]) -> list[RockPlacement]:
    """Rocks on the basin floor, clear of where the rock waterfalls' streams land."""
    rng = b.rng
    bx, by = b.centre
    wet = [q for p in falls if p.kind == config.ROCK_FALL for q in landings(b.models, p)]
    kinds = sorted(b.models.rocks[config.ROCK_SOURCE])
    rng.shuffle(kinds)
    rocks: list[RockPlacement] = []
    want = min(rng.randint(*config.ROCKS), len(kinds))
    for _ in range(config.ROCK_TRIES):
        if len(rocks) >= want:
            break
        r = config.ROCK_SPREAD * config.BASIN_RADIUS * math.sqrt(rng.random())
        a = rng.uniform(0.0, math.tau)
        x, y = bx + r * math.cos(a), by + r * math.sin(a)
        scale = rng.uniform(*config.ROCK_SCALE)
        turn = rng.uniform(0.0, math.tau)
        if any(math.hypot(x - q[0], y - q[1]) < config.ROCK_FALL_CLEAR for q in wet):
            continue
        if any(math.hypot(x - o.x, y - o.y) < config.ROCK_SPACING for o in rocks):
            continue
        rocks.append(
            RockPlacement(
                kind=config.ROCK,
                variation=kinds[len(rocks)],
                x=x,
                y=y,
                z=bilinear(b.ground, x, y) - config.ROCK_SINK,
                rotation=turn,
                scale=scale,
                site=b.index,
            )
        )
    return rocks


def make(index: int, site: Site, ground: np.ndarray, edge: float, models: Models) -> Group:
    """The group of one site, on the cut ground."""
    b = Basin(
        index=index,
        site=site,
        ground=ground,
        centre=carve.basin_centre(site),
        surface=edge - config.BASIN_DEPTH * config.SURFACE,
        models=models,
        rng=group_rng(site),
    )
    falls = _rock_falls(b)
    falls += _front_falls(b, falls[0])
    rocks = _basin_rocks(b, falls)
    return Group(site=site, basin=b.centre, edge=edge, surface=b.surface, falls=tuple(falls), rocks=tuple(rocks))
