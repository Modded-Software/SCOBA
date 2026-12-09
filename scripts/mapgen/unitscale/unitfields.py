"""The unit fields of the unit profiles (R-USC-43 to 47).

Flying height, sight and armor scale with the unit's factor. Speed scales
with it in the air only (twice); a ground unit keeps its stock speed, the
largest twice it (R-USC-43, config.speed_factor).
The turn rates (TurningRate, StationaryTurningRate) are divided by it, on
the ground and in the air (R-USC-50). The walk animation is left to the engine (R-USC-44): it plays the walk clip at
speed / (WalkAnimMoveSpeed x actor Scale x model scale), so a model scaled
with its speed keeps its stock pace and its feet on the ground. The tool
writes no WalkAnimMoveSpeed: until 2026-12-08 it wrote stock x speed, the
engine applied the scale again, and every scaled unit walked at stock pace
/ its factor (crushtest/20261208-174406).
Deaths are slowed by the unit's own factor, rounded up (R-USC-46); the
unit's DeathTime is stretched to match. The tool is the only owner of the
death speed: the plan fails on a hand On UnitDeath time scale on a scaled
unit actor (`hand_death`).
"""

from __future__ import annotations

import re

from skillsheet.stack import Stack

from .config import Rule
from .entries import Field
from .links import chain_children
from .values import at_least, field, num

# Unit field -> the Rule factor that scales it.
UNIT_FACTORS = (
    ("Speed", "speed"),
    ("TurningRate", "turn"),
    ("StationaryTurningRate", "turn"),
    ("Height", "height"),
    ("Sight", "sight"),
    ("LifeArmor", "armor"),
)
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


def death_time(stack: Stack, unit: str, death: int) -> list[Field]:
    stock = stack.first(unit, DEATH_TIME)
    if death == 1 or not stock or float(stock) <= 0:
        return []
    return [field(DEATH_TIME, num(float(stock) * death), stock, f"death /{death}")]
