"""The unit roster by data, and each unit's factor (R-USC-40 to 42).

A unit is in the roster when the data says so: the ladder balance mod
(`Select.ladder`, voidmulti) has an entry for it, its `Race` is selected and
it has the attribute the race asks for (Terran: Mechanical), it is no
structure, and it costs supply. `Mob` cannot pick the ladder roster: the
campaign units declare `Mob` Multiplayer too (HotSHunter, PrimalRoach). The
factor is the supply the unit costs; an air unit's is that times the air
multiplier (operator 2026-12-07). Units that cost no supply (Overlord, MULE,
Larva, Broodling) stay out unless the profile names a factor for them.
"""

from __future__ import annotations

import re
from pathlib import Path

from records import Frozen
from skillsheet.stack import Stack

UNIT_ID = re.compile(r'<CUnit\b[^>]*?\bid="([^"]+)"')


class Select(Frozen):
    """Which units a profile takes from the data."""

    # Stock folder of the ladder balance mod, as in hitvolumes.resolve.STACK.
    ladder: str
    # Race -> the attribute a unit of that race must have ("" = any).
    races: tuple[tuple[str, str], ...]
    air: float


class NoLadderData(FileNotFoundError):
    def __init__(self, path: Path) -> None:
        super().__init__(f'ladder unit data missing: {path} (make game-res ARGS="extract ...")')


def ladder_units(stock_dir: Path, select: Select) -> frozenset[str]:
    """Every unit id the ladder balance mod has an entry for."""
    path = stock_dir / Path(*select.ladder.split("/")) / "base.sc2data" / "gamedata" / "unitdata.xml"
    if not path.is_file():
        raise NoLadderData(path)
    return frozenset(UNIT_ID.findall(path.read_text(encoding="utf-8")))


def flag(stack: Stack, unit: str, tag: str, index: str) -> bool:
    return any(c.get("index") == index and c.get("value") == "1" for c in stack.children(unit, tag))


def is_air(stack: Stack, unit: str) -> bool:
    return flag(stack, unit, "PlaneArray", "Air")


def supply_cost(stack: Stack, unit: str) -> float:
    """The supply the unit costs; 0 for one that costs none or gives supply."""
    food = stack.first(unit, "Food")
    value = float(food) if food else 0.0
    return -value if value < 0 else 0.0


def selected(stack: Stack, unit: str, select: Select, ladder: frozenset[str]) -> bool:
    races = dict(select.races)
    race = stack.first(unit, "Race")
    if unit not in ladder or race not in races or unit not in stack.entries:
        return False
    if flag(stack, unit, "Attributes", "Structure"):
        return False
    need = races[race]
    return not need or flag(stack, unit, "Attributes", need)


def factor(stack: Stack, unit: str, select: Select) -> float:
    cost = supply_cost(stack, unit)
    return cost * select.air if is_air(stack, unit) else cost


def roster(stack: Stack, select: Select, ladder: frozenset[str]) -> dict[str, float]:
    """Unit -> factor, for every selected unit that costs supply."""
    out: dict[str, float] = {}
    for unit in sorted(ladder):
        if selected(stack, unit, select, ladder) and (f := factor(stack, unit, select)) > 0:
            out[unit] = f
    return out


def candidates(stack: Stack, select: Select, ladder: frozenset[str]) -> list[tuple[str, float, bool]]:
    """Every selected unit with its factor and air flag, costs supply or not (the dry report)."""
    return [
        (unit, factor(stack, unit, select), is_air(stack, unit))
        for unit in sorted(ladder)
        if selected(stack, unit, select, ladder)
    ]
