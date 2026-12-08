"""Profiles: the factors per unit type (R-USC-1)."""

from __future__ import annotations

import json
import math
from pathlib import Path

from pydantic import JsonValue

from project_root import project_root
from records import Frozen
from skillsheet.stack import Stack

from .select import Select, ladder_units, roster

PROFILES = project_root() / "scripts" / "data" / "unit_scale.json"
PLAN = project_root() / "scripts" / "data" / "unit_scale_plan.json"
REPORT = "unit_scale_report.txt"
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
    # Unit factors (R-USC-43); 1 for the buildings.
    speed: float = 1.0
    height: float = 1.0
    sight: float = 1.0
    armor: float = 1.0
    # Walk animation pace kept: WalkAnimMoveSpeed x speed (R-USC-44).
    walk: bool = False
    # Ability damage and range, upgrade bonuses, projectile visuals (R-USC-45).
    abilities: float = 1.0
    upgrades: float = 1.0
    missiles: float = 1.0
    # Death never faster than the map's hand death slowdown (R-USC-46).
    death_floor: bool = False
    # Declared floors: a hand value the rule must not go below, field ->
    # value (R-USC-47, operator 2026-12-07: the larger wins).
    floors: tuple[tuple[str, str], ...] = ()
    # Entries shared with a map unit that may still be scaled, "kind id"
    # (weapon GlaiveWurm) -> why the other user never shows it (R-USC-48).
    shared_ok: tuple[tuple[str, str], ...] = ()

    def factor(self, name: str) -> float:
        """The numeric factor `name` (a field of this rule) by an explicit table."""
        table = {
            "footprint": self.footprint,
            "cost": self.cost,
            "life": self.life,
            "energy": self.energy,
            "weapon": self.weapon,
            "anim": self.anim,
            "death": float(self.death),
            "speed": self.speed,
            "height": self.height,
            "sight": self.sight,
            "armor": self.armor,
            "abilities": self.abilities,
            "upgrades": self.upgrades,
            "missiles": self.missiles,
        }
        if name not in table:
            raise UnknownFactor(name)
        return table[name]


class UnknownFactor(KeyError):
    def __init__(self, name: str) -> None:
        super().__init__(f"no numeric factor {name} in a unit scale rule")


SCALARS = ("footprint", "cost", "life", "energy", "weapon", "anim", "death")
FLAGS = ("legs", "footprint_owner", "placement_owner", "base")
# Fields a unit profile may declare a floor for: unit and actor fields, and
# Death, the death slowdown (the former hand On UnitDeath time scale, R-USC-46).
FLOOR_FIELDS = (
    "Scale",
    "Height",
    "Radius",
    "InnerRadius",
    "SeparationRadius",
    "Speed",
    "WalkAnimMoveSpeed",
    "Death",
)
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


class NeedsData(ConfigError):
    def __init__(self, profile: str) -> None:
        super().__init__(f"profile {profile} selects its units from the data: pass the unit stack")


SELECT_KEYS = ("factor", "floor", "footprint_owner", "placement_owner")


def select_of(name: str, value: JsonValue) -> Select:
    if not isinstance(value, dict):
        raise BadShape(name, "'select' as an object")
    races = value.get("races")
    ladder, air = value.get("ladder"), value.get("air")
    if not isinstance(races, dict) or not isinstance(ladder, str) or not isinstance(air, int | float):
        raise BadShape(name, "select 'ladder' (stock folder), 'races' (object) and 'air' (number)")
    return Select(ladder=ladder, races=tuple(sorted((str(k), str(v)) for k, v in races.items())), air=float(air))


def _floors(unit: str, value: object) -> tuple[tuple[str, str], ...]:
    if value is None:
        return ()
    if not isinstance(value, dict) or any(k not in FLOOR_FIELDS for k in value):
        raise BadShape(unit, f"'floor' mapping {list(FLOOR_FIELDS)} to values")
    out = []
    for k, v in value.items():
        parts = v if isinstance(v, list) else [v]
        if not parts or not all(isinstance(p, int | float) for p in parts):
            raise BadShape(unit, f"floor {k} as a number or a list of numbers")
        out.append((str(k), ",".join(f"{float(p):g}" for p in parts)))
    return tuple(sorted(out))


def unit_rule(
    profile: str, unit: str, f: float, own: dict[str, JsonValue], shared: tuple[tuple[str, str], ...] = ()
) -> Rule:
    """Every factor is the unit's own factor f; animations stay stock (R-USC-43, 44)."""
    unknown = sorted(set(own) - set(SELECT_KEYS))
    if unknown:
        raise UnknownKey(unit, unknown)
    return Rule(
        profile=profile,
        visual=(f, f, f),
        footprint=f,
        cost=f,
        life=f,
        energy=f,
        weapon=f,
        anim=1.0,
        death=max(1, math.ceil(f)),
        speed=f,
        height=f,
        sight=f,
        armor=f,
        walk=True,
        abilities=f,
        upgrades=f,
        missiles=f,
        death_floor=True,
        floors=_floors(unit, own.get("floor")),
        shared_ok=shared,
        footprint_owner=str(own.get("footprint_owner", "")),
        placement_owner=str(own.get("placement_owner", "")),
    )


def select_rules(name: str, body: dict[str, JsonValue], stack: Stack | None, stock_dir: Path | None) -> dict[str, Rule]:
    """The roster of the data (select.roster) with the profile's own factors on top."""
    if stack is None or stock_dir is None:
        raise NeedsData(name)
    units = body.get("units", {})
    if not isinstance(units, dict):
        raise BadShape(name, "'units' as an object")
    sel = select_of(name, body.get("select"))
    found = roster(stack, sel, ladder_units(stock_dir, sel))
    own: dict[str, dict[str, JsonValue]] = {}
    for unit, value in units.items():
        if not isinstance(value, dict):
            raise BadShape(str(unit), "an object")
        own[unit] = value
        if "factor" in value:
            found[unit] = _positive(unit, "factor", value["factor"])
    # A factor of 1 changes nothing: the unit and its hand values stay as they are.
    shared_body = body.get("shared", {})
    if not isinstance(shared_body, dict) or not all(isinstance(v, str) for v in shared_body.values()):
        raise BadShape(name, "'shared' mapping entry ids to reasons")
    shared = tuple(sorted((str(k), str(v)) for k, v in shared_body.items()))
    return {unit: unit_rule(name, unit, f, own.get(unit, {}), shared) for unit, f in sorted(found.items()) if f != 1}


def rules(data: dict[str, JsonValue], stack: Stack | None = None, stock_dir: Path | None = None) -> dict[str, Rule]:
    """Unit type -> its rule, over every active profile. stack and stock_dir:
    the unit stack and the stock folder, needed by a profile that selects its
    units from the data."""
    profiles = data.get("profiles")
    active = data.get("active")
    if not isinstance(profiles, dict) or not isinstance(active, list):
        raise BadShape(PROFILES.name, "'active' (list) and 'profiles' (object)")
    out: dict[str, Rule] = {}
    for name in active:
        body = profiles.get(name) if isinstance(name, str) else None
        if not isinstance(body, dict):
            raise NoProfile(str(name))
        found = select_rules(str(name), body, stack, stock_dir) if "select" in body else explicit_rules(str(name), body)
        for unit, rule in found.items():
            if unit in out:
                raise TwoProfiles(unit)
            out[unit] = rule
    return out


def explicit_rules(name: str, body: dict[str, JsonValue]) -> dict[str, Rule]:
    base = body.get("factors")
    units = body.get("units")
    if not isinstance(base, dict) or not isinstance(units, dict):
        raise BadShape(name, "'factors' and 'units' objects")
    out: dict[str, Rule] = {}
    for unit, own in sorted(units.items()):
        if not isinstance(own, dict):
            raise BadShape(str(unit), "an object")
        out[unit] = make_rule(name, unit, base, own)
    return out


def load(path: Path | None = None, stack: Stack | None = None, stock_dir: Path | None = None) -> dict[str, Rule]:
    text = (PROFILES if path is None else path).read_text(encoding="utf-8")
    return rules(json.loads(text), stack, stock_dir)
