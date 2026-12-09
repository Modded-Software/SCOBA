"""The walk pace of every scaled unit, before and after the unit scale tool (R-USC-44).

By the engine's law (pace.py) a unit keeps its walk pace when its speed and
its size change by the same factor. An air unit does. A ground unit keeps
its stock speed (R-USC-43), so its legs step slower: stock pace / its
size, feet on the ground.
This lists, for every unit of the plan whose actor has a walk pace, how the
tool changed speed, size and so the pace: the stock data and the map's own
source against the built map.

usage: make unit-pace
"""

from __future__ import annotations

from pathlib import Path
from typing import NamedTuple

import workpaths
from project_root import project_root
from records import Frozen
from skillsheet.stack import Stack, load

from . import config
from .entries import Plan
from .pace import Pace, read
from .select import is_air

SAME = 0.01  # a pace within 1 % of the old one is the same pace


class Change(Frozen):
    """What the tool did to one unit's walk."""

    unit: str
    air: bool  # the unit flies: its speed scales by the factor; a ground unit's does not (config.speed_factor)
    speed: float  # speed after / before
    size: float  # actor scale x model scale, after / before
    walk: float  # WalkAnimMoveSpeed after / before: 1 when the tool leaves it

    @property
    def pace(self) -> float:
        """Walk clip rate after / before: 1 keeps the pace."""
        return self.speed / (self.size * self.walk)

    @property
    def kept(self) -> bool:
        return abs(self.pace - 1.0) <= SAME


class Data(NamedTuple):
    """One side of the comparison: the catalogs the pace is read from."""

    actors: Stack
    models: Stack
    units: Stack


def side(stock: Path, map_dir: Path) -> Data:
    actors, models = load(stock, map_dir, "actor"), load(stock, map_dir, "model")
    return Data(actors=actors, models=models, units=load(stock, map_dir, "unit"))


def _size(pace: Pace) -> float:
    return pace.actor_scale * pace.model_scale


def change(before: Data, after: Data, unit: str) -> Change | None:
    """None: the unit's actor has no walk pace, or the unit has no speed."""
    old, new = read(before.actors, before.models, unit), read(after.actors, after.models, unit)
    was, now = before.units.first(unit, "Speed"), after.units.first(unit, "Speed")
    if old is None or new is None or not was or not now or not float(was):
        return None
    return Change(
        unit=unit,
        air=is_air(after.units, unit),
        speed=float(now) / float(was),
        size=_size(new) / _size(old),
        walk=new.walk_speed / old.walk_speed,
    )


def changes(before: Data, after: Data, units: tuple[str, ...]) -> list[Change]:
    found = (change(before, after, unit) for unit in sorted(units))
    return [c for c in found if c is not None]


def built_changes() -> list[Change]:
    """Every unit of the plan: the map's source against the built map."""
    stock = workpaths.path("SC2RES") / "extract"
    plan = Plan.model_validate_json(config.PLAN.read_text(encoding="utf-8"))
    before = side(stock, project_root() / "src" / "SCOBA.SC2Map")
    return changes(before, side(stock, workpaths.path("SC2_BUILT_MAP")), plan.units)


def line(c: Change) -> str:
    mark = "kept" if c.kept else "slower" if c.pace < 1 else "FASTER"
    factors = f"speed x{c.speed:<7.4g} size x{c.size:<7.4g} walk value x{c.walk:<7.4g}"
    return f"{c.unit:<22} {'air' if c.air else 'ground':<6} {factors} pace x{c.pace:<7.4g} {mark}"


def main() -> int:
    found = built_changes()
    for c in found:
        print(line(c))
    off = [c.unit for c in found if not c.kept]
    print(f"{len(found)} units with a walk pace; pace changed: {len(off)} {off}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
