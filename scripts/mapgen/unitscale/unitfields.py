"""The unit fields of the unit profiles (R-USC-43 to 47).

Speed, flying height, sight and armor scale with the unit's factor. The
walk animation keeps its stock pace: the actor's WalkAnimMoveSpeed scales
with the speed, so the longer stride covers the faster ground (R-USC-44).
Deaths are slowed by the factor and never less than the declared Death floor
(R-USC-46); the unit's DeathTime is stretched to match. A hand On UnitDeath
time scale on the unit actor stacks on the slow death copy (Roach 8 x 8), so
the plan fails on one (`hand_death`).
"""

from __future__ import annotations

import math
import re

from skillsheet.stack import Stack

from .config import Rule
from .entries import Field
from .links import chain_children
from .values import at_least, field, floor_of, num

# Unit field -> the Rule factor that scales it.
UNIT_FACTORS = (("Speed", "speed"), ("Height", "height"), ("Sight", "sight"), ("LifeArmor", "armor"))
WALK = "WalkAnimMoveSpeed"
DEATH_TIME = "DeathTime"
DEATH_SCALE = re.compile(r"^\s*AnimSetTimeScaleGlobal\s+([0-9.]+)\s*$")


def extra_fields(stack: Stack, unit: str, rule: Rule) -> list[Field]:
    out: list[Field] = []
    for tag, name in UNIT_FACTORS:
        factor = rule.factor(name)
        stock = stack.first(unit, tag)
        if factor == 1 or not stock or not float(stock):
            continue
        value, note = at_least(float(stock) * factor, rule, tag)
        out.append(field(tag, num(value), stock, f"{name} x{num(factor)}{note}"))
    return out


def hand_death(actors: Stack, actor: str) -> int:
    """The map's hand death slowdown of a unit actor: 1 / its On UnitDeath time scale."""
    slowest = 1
    for on in chain_children(actors, actor, "On"):
        terms = on.get("Terms") or ""
        match = DEATH_SCALE.match(on.get("Send") or "")
        if terms.strip().startswith("UnitDeath") and match and float(match.group(1)) > 0:
            slowest = max(slowest, round(1 / float(match.group(1))))
    return slowest


def death_of(actors: Stack, actor: str, rule: Rule) -> int:
    """The death slowdown: the rule's, raised to the declared Death floor (R-USC-46)."""
    if not rule.death_floor:
        return rule.death
    floor = floor_of(rule, "Death")
    return max(rule.death, math.ceil(floor[0])) if floor else rule.death


def death_time(stack: Stack, unit: str, death: int) -> list[Field]:
    stock = stack.first(unit, DEATH_TIME)
    if death == 1 or not stock or float(stock) <= 0:
        return []
    return [field(DEATH_TIME, num(float(stock) * death), stock, f"death /{death}")]


def walk_field(actors: Stack, actor: str, rule: Rule) -> list[Field]:
    if not rule.walk or rule.speed == 1:
        return []
    stock = actors.first(actor, WALK)
    if not stock or not float(stock):
        return []
    value, note = at_least(float(stock) * rule.speed, rule, WALK)
    return [field(WALK, num(value), stock, f"walk pace kept: x{num(rule.speed)}{note}")]
