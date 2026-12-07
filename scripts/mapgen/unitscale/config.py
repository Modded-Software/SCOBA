"""Profiles: the factors per unit type (R-USC-1)."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import JsonValue

from project_root import project_root
from records import Frozen

PROFILES = project_root() / "scripts" / "data" / "unit_scale.json"
PLAN = project_root() / "scripts" / "data" / "unit_scale_plan.json"
REPORT = "unit_scale_report.txt"
MARKER = ".unit_scale"
FOOTPRINT_PREFIX = "FootprintScobaX"
DEATH_DIR = ("Assets", "UnitScale")
AXES = 3

type Vec3 = tuple[float, float, float]


class ConfigError(ValueError):
    """The profile file is not as the tool needs it."""


class BadFactor(ConfigError):
    def __init__(self, unit: str, name: str, value: object) -> None:
        super().__init__(f"{unit}: factor {name} must be positive, got {value!r}")


class BadVisual(ConfigError):
    def __init__(self, unit: str, value: object) -> None:
        super().__init__(f"{unit}: visual must be one number or three, got {value!r}")


class UnknownKey(ConfigError):
    def __init__(self, unit: str, keys: list[str]) -> None:
        super().__init__(f"{unit}: unknown keys {keys}")


class NoProfile(ConfigError):
    def __init__(self, name: str) -> None:
        super().__init__(f"active profile {name} is not defined")


class TwoProfiles(ConfigError):
    def __init__(self, unit: str) -> None:
        super().__init__(f"{unit} is in two active profiles")


class WholeDeath(ConfigError):
    def __init__(self, unit: str, value: float) -> None:
        super().__init__(f"{unit}: death slowdown must be a whole number (m3 stretch), got {value}")


class Rule(Frozen):
    """The factors of one unit type, and how its footprint is made."""

    profile: str
    visual: Vec3
    footprint: float
    cost: float
    life: float
    energy: float
    weapon: float
    anim: float
    death: int
    # Declared base values that stand in for the stock value of a field
    # (operator decisions on the map's own numbers), field -> value.
    base: tuple[tuple[str, str], ...] = ()
    # True: no solid footprint; the legs are measured (R-USC-20).
    legs: bool = False
    # Set: another build step owns the footprint and the radii; this names it.
    footprint_owner: str = ""
    # Set: the map owns the placement footprint; this names why.
    placement_owner: str = ""


SCALARS = ("footprint", "cost", "life", "energy", "weapon", "anim", "death")
FLAGS = ("legs", "footprint_owner", "placement_owner", "base")
# Fields a profile may give a base value for.
BASE_FIELDS = ("LifeStart", "LifeMax", "EnergyStart", "EnergyMax", "Food")


class BadBase(ConfigError):
    def __init__(self, unit: str, value: object) -> None:
        super().__init__(f"{unit}: base must map {list(BASE_FIELDS)} to numbers, got {value!r}")


def _base(unit: str, value: object) -> tuple[tuple[str, str], ...]:
    if value is None:
        return ()
    if not isinstance(value, dict) or any(
        k not in BASE_FIELDS or not isinstance(v, int | float) for k, v in value.items()
    ):
        raise BadBase(unit, value)
    return tuple(sorted((str(k), f"{v:g}") for k, v in value.items()))


def _visual(unit: str, value: object) -> Vec3:
    if isinstance(value, int | float):
        return (float(value), float(value), float(value))
    if isinstance(value, list) and len(value) == AXES and all(isinstance(v, int | float) for v in value):
        return (float(value[0]), float(value[1]), float(value[2]))
    raise BadVisual(unit, value)


def _positive(unit: str, name: str, value: object) -> float:
    if not isinstance(value, int | float) or value <= 0:
        raise BadFactor(unit, name, value)
    return float(value)


def make_rule(profile: str, unit: str, base: dict[str, JsonValue], own: dict[str, JsonValue]) -> Rule:
    unknown = sorted(set(own) - {"visual", *SCALARS, *FLAGS})
    if unknown:
        raise UnknownKey(unit, unknown)
    merged = {**base, **own}
    values = {name: _positive(unit, name, merged.get(name)) for name in SCALARS}
    visual = _visual(unit, merged.get("visual"))
    if any(v <= 0 for v in visual):
        raise BadFactor(unit, "visual", visual)
    if values["death"] != int(values["death"]):
        raise WholeDeath(unit, values["death"])
    return Rule(
        profile=profile,
        visual=visual,
        footprint=values["footprint"],
        cost=values["cost"],
        life=values["life"],
        energy=values["energy"],
        weapon=values["weapon"],
        anim=values["anim"],
        death=int(values["death"]),
        legs=bool(own.get("legs", False)),
        footprint_owner=str(own.get("footprint_owner", "")),
        placement_owner=str(own.get("placement_owner", "")),
        base=_base(unit, own.get("base")),
    )


class BadShape(ConfigError):
    def __init__(self, where: str, need: str) -> None:
        super().__init__(f"{where} needs {need}")


def rules(data: dict[str, JsonValue]) -> dict[str, Rule]:
    """Unit type -> its rule, over every active profile."""
    profiles = data.get("profiles")
    active = data.get("active")
    if not isinstance(profiles, dict) or not isinstance(active, list):
        raise BadShape(PROFILES.name, "'active' (list) and 'profiles' (object)")
    out: dict[str, Rule] = {}
    for name in active:
        body = profiles.get(name) if isinstance(name, str) else None
        if not isinstance(body, dict):
            raise NoProfile(str(name))
        base = body.get("factors")
        units = body.get("units")
        if not isinstance(base, dict) or not isinstance(units, dict):
            raise BadShape(str(name), "'factors' and 'units' objects")
        for unit, own in sorted(units.items()):
            if unit in out:
                raise TwoProfiles(unit)
            if not isinstance(own, dict):
                raise BadShape(str(unit), "an object")
            out[unit] = make_rule(str(name), unit, base, own)
    return out


def load(path: Path | None = None) -> dict[str, Rule]:
    text = (PROFILES if path is None else path).read_text(encoding="utf-8")
    return rules(json.loads(text))
