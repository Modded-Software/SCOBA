"""Profiles: the factors per unit type (R-USC-1)."""

from __future__ import annotations

import json
import math
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

from pydantic import JsonValue

from mapgen import unitpatch
from mapgen.unitpatch import Patch
from project_root import project_root
from records import Frozen
from skillsheet.stack import Stack

from .select import Select, is_air, ladder_units, roster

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
    # Unit factors (R-USC-43); 1 for the buildings. speed: the factor for an
    # air unit, 1 for a ground unit (speed_factor). turn: 1 / the factor
    # (turn_factor, R-USC-50): TurningRate and StationaryTurningRate.
    speed: float = 1.0
    turn: float = 1.0
    height: float = 1.0
    sight: float = 1.0
    armor: float = 1.0
    # True: a ladder unit (it moves). Its walk pace is the engine's; the tool
    # writes no WalkAnimMoveSpeed (R-USC-44).
    walk: bool = False
    # Ability damage and range, upgrade bonuses, projectile visuals (R-USC-45).
    abilities: float = 1.0
    upgrades: float = 1.0
    missiles: float = 1.0
    # The tool alone slows the death: by the unit's own factor, with the
    # DeathTime stretched to match; no hand On UnitDeath time scale (R-USC-46).
    owns_death: bool = False
    # Declared floors: a hand value the rule must not go below, field ->
    # value (R-USC-47, operator 2026-12-07: the larger wins).
    floors: tuple[tuple[str, str], ...] = ()
    # Entries shared with a map unit that may still be scaled, "kind id"
    # (weapon GlaiveWurm) -> why the other user never shows it (R-USC-48).
    shared_ok: tuple[tuple[str, str], ...] = ()
    # The map's hand values that stay final (unit_patches.toml `keep`,
    # operator 2026-12-09): a unit field tag ("LifeMax"), or "kind id tag"
    # ("weapon BrakkClaws Range"). The plan writes none of them.
    keep: tuple[str, ...] = ()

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
            "turn": self.turn,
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
# Fields a unit profile may declare a floor for: unit and actor fields. The
# death slowdown has no floor; it is the unit's own factor (R-USC-46). The
# walk pace has none either: the engine owns it (R-USC-44).
FLOOR_FIELDS = (
    "Scale",
    "Height",
    "Radius",
    "InnerRadius",
    "SeparationRadius",
    "Speed",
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


SELECT_KEYS = ("factor", "visual", "floor", "footprint_owner", "placement_owner", "keep", "base", "death")
KEEP_PARTS = (1, 3)  # "Tag" of the unit, or "kind id tag"


def _death(unit: str, value: object, f: float) -> int:
    """The death slowdown: a declared whole number (a patch, operator choice),
    else the unit's factor rounded up (R-USC-46)."""
    if value is None:
        return max(1, math.ceil(f))
    if isinstance(value, bool) or not isinstance(value, int | float) or value < 1:
        raise BadShape(unit, "'death' as a whole number of at least 1")
    if value != int(value):
        raise WholeDeath(unit, float(value))
    return int(value)


def _keep(unit: str, value: object) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(v, str) and len(v.split()) in KEEP_PARTS for v in value):
        raise BadShape(unit, "'keep' as a list of 'Tag' or 'kind id tag' strings")
    return tuple(sorted(str(v) for v in value))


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


# A ground unit keeps its stock speed (operator 2026-12-08, third rule of
# the day: at the full factor and then at its square root the ground units
# were still too fast). Operator 2026-12-09: the largest ground units (the
# large footfall size: factor = stock supply >= LARGE_FROM; Thor, Ultralisk)
# were too slow: twice stock. Air units: the factor, then twice that.
GROUND_SPEED = 1.0
LARGE_FROM = 6.0  # also footfall/roster.py: the large footfall size
LARGE_GROUND_SPEED = 2.0
AIR_SPEED_BOOST = 2.0


def speed_factor(f: float, air: bool) -> float:
    """The speed factor of a unit with factor f (R-USC-43)."""
    if air:
        return f * AIR_SPEED_BOOST
    return LARGE_GROUND_SPEED if f >= LARGE_FROM else GROUND_SPEED


def turn_factor(f: float) -> float:
    """The turn rate factor of a unit with factor f, ground or air: a unit
    scaled by f turns f times slower (R-USC-50, operator 2026-12-08)."""
    return 1.0 / f


class UnitFactor(NamedTuple):
    """A ladder unit's factor, and whether the unit flies."""

    value: float
    air: bool


def unit_rule(
    profile: str,
    unit: str,
    factor: UnitFactor,
    own: dict[str, JsonValue],
    shared: tuple[tuple[str, str], ...] = (),
) -> Rule:
    """Every factor is the unit's own factor, but a ground unit's speed
    (speed_factor) and the turn rate (turn_factor); animations stay stock
    (R-USC-43, 44, 50).

    `own["visual"]`: the size of the unit's look alone (actor scale, the
    actors it creates, its splats and placement ghost), in place of the
    factor (R-USC-42: the Viking). Every other factor stays the unit's.
    `own["keep"]`: the map's hand values that stay; `own["base"]`: declared
    base values in place of stock; `own["death"]`: a declared whole death
    slowdown in place of ceil(factor) (the Goliath: 2). A factor of 1 (a
    look alone, the Predator) leaves the death to the map.
    """
    unknown = sorted(set(own) - set(SELECT_KEYS))
    if unknown:
        raise UnknownKey(unit, unknown)
    f = factor.value
    visual = _visual(unit, own["visual"]) if "visual" in own else (f, f, f)
    if any(v <= 0 for v in visual):
        raise BadFactor(unit, "visual", visual)
    return Rule(
        profile=profile,
        visual=visual,
        footprint=f,
        cost=f,
        life=f,
        energy=f,
        weapon=f,
        anim=1.0,
        death=_death(unit, own.get("death"), f),
        speed=speed_factor(f, factor.air),
        turn=turn_factor(f),
        height=f,
        sight=f,
        armor=f,
        walk=True,
        abilities=f,
        upgrades=f,
        missiles=f,
        owns_death=f != 1,
        floors=_floors(unit, own.get("floor")),
        shared_ok=shared,
        footprint_owner=str(own.get("footprint_owner", "")),
        placement_owner=str(own.get("placement_owner", "")),
        keep=_keep(unit, own.get("keep")),
        base=_base(unit, own.get("base")),
    )


def patched(own: dict[str, dict[str, JsonValue]], units: Iterable[str], patches: dict[str, Patch]) -> None:
    """Each of `units` with a scale patch (unit_patches.toml) gets its keys on top of its own."""
    for unit in units:
        keys = patches[unit].scale if unit in patches else {}
        if keys:
            own[unit] = {**own.get(unit, {}), **keys}


def select_rules(
    name: str, body: dict[str, JsonValue], stack: Stack | None, stock_dir: Path | None, patches: dict[str, Patch]
) -> dict[str, Rule]:
    """The roster of the data (select.roster) with the profile's own factors, then the patches, on top."""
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
    patched(own, sorted(set(found) | set(own)), patches)
    for unit, value in own.items():
        if "factor" in value:
            found[unit] = _positive(unit, "factor", value["factor"])
    # A factor of 1 changes nothing: the unit and its hand values stay as they are.
    shared_body = body.get("shared", {})
    if not isinstance(shared_body, dict) or not all(isinstance(v, str) for v in shared_body.values()):
        raise BadShape(name, "'shared' mapping entry ids to reasons")
    shared = tuple(sorted((str(k), str(v)) for k, v in shared_body.items()))
    return {
        unit: unit_rule(name, unit, UnitFactor(f, is_air(stack, unit)), own.get(unit, {}), shared)
        for unit, f in sorted(found.items())
        if f != 1
    }


class PatchUnused(SystemExit):
    def __init__(self, units: list[str]) -> None:
        super().__init__(
            f"unit_patches.toml: scale patches for units no active profile scales and no factor adds: {units}"
        )


PATCH_PROFILE = "unit_patches"


def patch_rules(stack: Stack | None, patches: dict[str, Patch], taken: set[str]) -> dict[str, Rule]:
    """A scale patch with a factor adds a unit no profile takes (operator
    2026-12-09: the map's hand-scaled walkers get the whole rule)."""
    adds = {u: p for u, p in patches.items() if "factor" in p.scale and u not in taken}
    if adds and stack is None:
        raise NeedsData(PATCH_PROFILE)
    out: dict[str, Rule] = {}
    for unit, patch in sorted(adds.items()):
        keys = dict(patch.scale)
        f = _positive(unit, "factor", keys.pop("factor"))
        air = is_air(stack, unit) if stack is not None else False
        out[unit] = unit_rule(PATCH_PROFILE, unit, UnitFactor(f, air), keys)
    return out


def rules(
    data: dict[str, JsonValue],
    stack: Stack | None = None,
    stock_dir: Path | None = None,
    patches: dict[str, Patch] | None = None,
) -> dict[str, Rule]:
    """Unit type -> its rule, over every active profile. stack and stock_dir:
    the unit stack and the stock folder, needed by a profile that selects its
    units from the data. patches: unit_patches.toml (None: read it)."""
    found_patches = unitpatch.read() if patches is None else patches
    profiles = data.get("profiles")
    active = data.get("active")
    if not isinstance(profiles, dict) or not isinstance(active, list):
        raise BadShape(PROFILES.name, "'active' (list) and 'profiles' (object)")
    out: dict[str, Rule] = {}
    for name in active:
        body = profiles.get(name) if isinstance(name, str) else None
        if not isinstance(body, dict):
            raise NoProfile(str(name))
        if "select" in body:
            found = select_rules(str(name), body, stack, stock_dir, found_patches)
        else:
            found = explicit_rules(str(name), body, found_patches)
        for unit, rule in found.items():
            if unit in out:
                raise TwoProfiles(unit)
            out[unit] = rule
    out.update(patch_rules(stack, found_patches, set(out)))
    # Negative: a scale patch that reaches no rule is a mistake (a typo, a unit no profile takes).
    unused = sorted(u for u, p in found_patches.items() if p.scale and u not in out)
    if unused:
        raise PatchUnused(unused)
    return out


def explicit_rules(name: str, body: dict[str, JsonValue], patches: dict[str, Patch]) -> dict[str, Rule]:
    base = body.get("factors")
    units = body.get("units")
    if not isinstance(base, dict) or not isinstance(units, dict):
        raise BadShape(name, "'factors' and 'units' objects")
    own: dict[str, dict[str, JsonValue]] = {}
    for unit, value in units.items():
        if not isinstance(value, dict):
            raise BadShape(str(unit), "an object")
        own[unit] = value
    patched(own, list(own), patches)
    return {unit: make_rule(name, unit, base, own[unit]) for unit in sorted(own)}


def load(
    path: Path | None = None,
    stack: Stack | None = None,
    stock_dir: Path | None = None,
    patches: dict[str, Patch] | None = None,
) -> dict[str, Rule]:
    text = (PROFILES if path is None else path).read_text(encoding="utf-8")
    return rules(json.loads(text), stack, stock_dir, patches)
