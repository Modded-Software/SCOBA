"""Make the plan: rules and links to the values the build writes.

Every value is the stock value times its factor (R-USC-2, R-USC-12). The
stock value is read from the data stack with the map's own catalogs; the
map holds no value for a field the tool owns (R-USC-10, apply.py checks).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from functools import cached_property
from pathlib import PureWindowsPath

from records import replaced

from . import config
from .config import Rule
from .deathcopy import death_actor_users, event_fields, live_size, no_actor_scale, own_size_actor, size_fields
from .entries import Death, Entry, Field, Plan, Skip
from .footprint import scale_footprint, scaled_id, whole
from .links import Data
from .reach import blockers, map_children, pin_fields, ranges, upgrade_fields
from .unitfields import death_time, extra_fields, hand_death
from .values import at_least, field, num, vec, vec_at_least, vec_text

__all__ = ["field", "make_plan", "num", "vec", "vec_text"]

LIFE = ("LifeStart", "LifeMax", "EnergyStart", "EnergyMax")
RADII = ("Radius", "InnerRadius", "SeparationRadius", "MinimapRadius")
ADDON = ("AddOnOffsetX", "AddOnOffsetY")
FOOTPRINTS = ("Footprint", "PlacementFootprint")
RANGES = ("Range", "MinScanRange")
TIME_SCALE = "AnimSetTimeScaleGlobal"
CREATION = "ActorCreation"

# Resolves a model file of the data to its storage entry; None: not found.
type Locate = Callable[[str], str | None]


class PlanError(ValueError):
    """The rules and the data do not give one plan."""


class NoActor(PlanError):
    def __init__(self, unit: str) -> None:
        super().__init__(f"{unit}: no unit actor in the data stack")


class NoUnit(PlanError):
    def __init__(self, unit: str) -> None:
        super().__init__(f"{unit}: no such unit in the data stack")


class SplitActor(PlanError):
    def __init__(self, actor: str, units: list[str]) -> None:
        super().__init__(f"actor {actor} serves {units} with different visual or animation factors")


class HandDeath(PlanError):
    def __init__(self, actor: str) -> None:
        super().__init__(
            f"actor {actor}: a hand On UnitDeath time scale stacks on the slow death copy; "
            "remove it; the tool alone slows the death, by the unit's factor (R-USC-46)"
        )


def expand_units(data: Data, rules: dict[str, Rule]) -> tuple[dict[str, Rule], list[Skip]]:
    """Listed units, then their morph forms (they take the rule of the unit
    they come from), and report what the units build without a rule."""
    out = dict(rules)
    products: dict[str, set[str]] = {}
    todo = sorted(rules)
    while todo:
        unit = todo.pop(0)
        if unit not in data.unit.entries:
            raise NoUnit(unit)
        for form in data.morph_targets(unit):
            if form not in out:
                out[form] = out[unit]
                todo.append(form)
        for product in data.build_products(unit):
            products.setdefault(product, set()).add(unit)
    skipped = [
        Skip(what=f"unit {product}", reason=f"built by {sorted(builders)}; not in a profile")
        for product, builders in sorted(products.items())
        if product not in out
    ]
    return out, skipped


def kept_key(unit: str, keep: str) -> tuple[str, str, str]:
    """A keep entry as (catalog, id, tag): "Tag" is the unit's own field."""
    parts = keep.split()
    if len(parts) == 1:
        return ("unit", unit, parts[0])
    return (parts[0], parts[1], parts[2])


class Planner:
    def __init__(
        self, data: Data, rules: dict[str, Rule], locate: Locate, ladder: frozenset[str] = frozenset()
    ) -> None:
        self.data = data
        self.locate = locate
        self.ladder = ladder
        self.rules, self.skipped = expand_units(data, rules)
        self.entries: dict[tuple[str, str], tuple[str, str, list[Field]]] = {}
        self.footprints: dict[str, str] = {}
        # Slow death files by target path: one copy per model file.
        self.deaths: dict[str, Death] = {}
        # The rule that scaled each entry; an entry two rules of different
        # factors reach is left (R-USC-48).
        self.owners: dict[tuple[str, str], Rule] = {}
        self.conflicts: dict[tuple[str, str], str] = {}
        # (catalog, id, tag) the map's hand value keeps (Rule.keep).
        self.kept = {kept_key(unit, k) for unit, rule in self.rules.items() for k in rule.keep}

    def add(self, catalog: str, cls: str, ident: str, fields: list[Field], parent: str = "") -> None:
        held = [f for f in fields if (catalog, ident, f.tag) in self.kept]
        for f in held:
            self.skip(f"{catalog} {ident} {f.tag}", "kept: the map's hand value (unit_patches.toml keep)")
        fields = [f for f in fields if f not in held]
        if not fields:
            return
        _, _, have = self.entries.setdefault((catalog, ident), (cls, parent, []))
        have.extend(f for f in fields if f not in have)

    def own(self, catalog: str, ident: str, rule: Rule, unit: str) -> bool:
        """Claim an entry for a rule; False when another factor holds it."""
        key = (catalog, ident)
        held = self.owners.setdefault(key, rule)
        if held.weapon != rule.weapon or held.abilities != rule.abilities:
            self.conflicts[key] = f"reached with two factors ({num(held.weapon)}, {num(rule.weapon)}; last {unit})"
            return False
        return True

    def shared(self, what: str, ident: str, users: set[str], rule: Rule) -> bool:
        """True when a shared entry may be scaled in place (reach.py)."""
        ok = dict(rule.shared_ok).get(f"{what} {ident}")
        # The building profile keeps its strict rule: any other user blocks.
        blocking = blockers(self.data, self.ladder, users, ok) if rule.walk else set(users)
        if blocking:
            self.skip(f"{what} {ident}", f"shared with {sorted(blocking)}")
            return False
        if users and ok:
            self.skip(f"{what} {ident} (scaled)", f"also used by {sorted(users)}: {ok}")
        elif users:
            self.skip(f"{what} {ident} (scaled)", f"also changes for units the map never shows: {sorted(users)}")
        return True

    def skip(self, what: str, reason: str) -> None:
        item = Skip(what=what, reason=reason)
        if item not in self.skipped:
            self.skipped.append(item)

    # Units ---------------------------------------------------------------

    def unit_fields(self, unit: str, rule: Rule) -> list[Field]:
        stack = self.data.unit
        base = dict(rule.base)
        out: list[Field] = []
        for tag in LIFE:
            factor, kind = (rule.life, "life") if tag.startswith("Life") else (rule.energy, "energy")
            stock = base.get(tag) or stack.first(unit, tag)
            if stock and float(stock):
                out.append(field(tag, num(float(stock) * factor), stock, f"{kind} x{num(factor)}"))
        for child in stack.children(unit, "CostResource"):
            index, stock = child.get("index"), child.get("value")
            if index and stock and float(stock):
                why = f"cost x{num(rule.cost)}"
                out.append(field("CostResource", str(round(float(stock) * rule.cost)), stock, why, index))
        food = base.get("Food") or stack.first(unit, "Food")
        if food and float(food):
            why = f"supply x{num(rule.cost)}" + (" (declared base)" if "Food" in base else "")
            out.append(field("Food", num(float(food) * rule.cost), food, why))
        out.extend(extra_fields(stack, unit, rule))
        if rule.footprint_owner:
            self.skip(f"unit {unit} footprint and radii", rule.footprint_owner)
            return out
        for tag in RADII + ADDON:
            stock = stack.first(unit, tag)
            if stock and float(stock):
                value, note = at_least(float(stock) * rule.footprint, rule, tag)
                out.append(field(tag, num(value), stock, f"footprint x{num(rule.footprint)}{note}"))
        out.extend(self.footprint_fields(unit, rule))
        return out

    def footprint_fields(self, unit: str, rule: Rule) -> list[Field]:
        out: list[Field] = []
        for tag in FOOTPRINTS:
            stock = self.data.unit.first(unit, tag)
            if not stock:
                continue
            if rule.walk:
                self.skip(f"unit {unit} {tag}", "unit footprint (building block under a sieged or burrowed unit) kept")
                continue
            if rule.legs and tag == "Footprint":
                self.skip(f"unit {unit} Footprint", "legs: the footprint step measures the scaled model (R-USC-20)")
                continue
            if rule.placement_owner and tag == "PlacementFootprint":
                self.skip(f"unit {unit} PlacementFootprint", rule.placement_owner)
                continue
            factor = whole(rule.footprint)
            new = scaled_id(stock, factor)
            if new not in self.footprints:
                entry = self.data.footprint.entries.get(stock)
                if not entry:
                    self.skip(f"footprint {stock}", "not in the data stack")
                    continue
                ident, xml = scale_footprint(entry[-1], factor)
                self.footprints[ident] = xml
            out.append(field(tag, new, stock, f"footprint x{factor}"))
        return out

    # Weapons -------------------------------------------------------------

    def weapons(self, unit: str, rule: Rule) -> None:
        for weapon in self.data.weapons(unit):
            others = self.data.weapon_users.get(weapon, set()) - set(self.rules)
            if not self.shared("weapon", weapon, others, rule) or not self.own("weapon", weapon, rule, unit):
                continue
            cls = self.data.weapon.cls(weapon)
            fields = [
                field(tag, num(float(stock) * rule.weapon), stock, f"weapon x{num(rule.weapon)}")
                for tag in RANGES
                if (stock := self.data.weapon.first(weapon, tag)) and float(stock)
            ]
            self.add("weapon", cls, weapon, fields)
            self.effects(self.data.weapon_effects(weapon), unit, rule)

    def effects(self, effects: list[str], unit: str, rule: Rule) -> None:
        """Damage and area of an effect chain, and its missiles' look."""
        shared = self.data.effect_users(set(effects), set(self.own_weapons))
        for effect in effects:
            sharing = shared.get(effect, set())
            if rule.walk:
                users = {u for w in sharing for u in self.data.weapon_users.get(w, set())} - set(self.rules)
            else:
                users = sharing
            if not self.shared("effect", effect, users, rule) or not self.own("effect", effect, rule, unit):
                continue
            self.add("effect", self.data.effect.cls(effect), effect, self.effect_fields(effect, rule))
            self.missile(effect, effects, unit, rule)

    def missile(self, effect: str, chain: list[str], unit: str, rule: Rule) -> None:
        ammo = self.data.ammo_unit(effect)
        if ammo is None or rule.missiles == 1:
            return
        others = self.data.ammo_users.get(ammo, set()) - set(chain)
        actor = self.data.unit_actor(ammo)
        if others or actor is None:
            self.skip(f"missile {ammo}", f"also fired by {sorted(others)}" if others else "no missile actor")
            return
        if self.own("actor", actor, rule, unit):
            look = replaced(rule, visual=(rule.missiles,) * 3)
            self.add("actor", self.data.actor.cls(actor), actor, self.scale_fields(actor, look, timed=False))

    # Abilities, upgrades, map children (reach.py) -------------------------

    def abilities(self, unit: str, rule: Rule) -> None:
        if rule.abilities == 1:
            return
        look = replaced(rule, weapon=rule.abilities)
        for abil in self.data.abils(unit):
            others = self.data.abil_users.get(abil, set()) - set(self.rules)
            if not self.shared("ability", abil, others, rule) or not self.own("abil", abil, look, unit):
                continue
            self.add("abil", self.data.abil.cls(abil), abil, ranges(self.data.abil, abil, rule.abilities))
            self.effects(self.data.abil_effects(abil), unit, look)

    def upgrades(self) -> None:
        owners = {key: rule for key, rule in self.owners.items() if rule.upgrades != 1 and key not in self.conflicts}
        owners.update({("unit", u): r for u, r in self.rules.items() if r.upgrades != 1})
        if not owners:
            return
        for upgrade in sorted(self.data.upgrade.entries):
            fields = upgrade_fields(self.data.upgrade, upgrade, owners)
            self.add("upgrade", self.data.upgrade.cls(upgrade), upgrade, fields)

    def pins(self) -> None:
        """A map unit that inherits from a scaled unit keeps the stock values."""
        children = map_children(self.data.unit, set(self.rules), self.data.map_units)
        for child, parent in sorted(children.items()):
            _, _, fields = self.entries.get(("unit", parent), ("", "", []))
            self.add("unit", self.data.unit.cls(child), child, pin_fields(self.data.unit, child, fields))

    def drop_conflicts(self) -> None:
        for key, reason in sorted(self.conflicts.items()):
            self.entries.pop(key, None)
            self.skip(f"{key[0]} {key[1]}", reason)

    @cached_property
    def own_weapons(self) -> list[str]:
        return sorted({w for unit in self.rules for w in self.data.weapons(unit)})

    def effect_fields(self, effect: str, rule: Rule) -> list[Field]:
        stack = self.data.effect
        why = f"weapon x{num(rule.weapon)}"
        out: list[Field] = []
        if stack.cls(effect).startswith("CEffectDamage"):
            amount = stack.first(effect, "Amount")
            if amount and float(amount):
                out.append(field("Amount", num(float(amount) * rule.weapon), amount, why))
            for child in stack.children(effect, "AttributeBonus"):
                index, stock = child.get("index"), child.get("value")
                if index and stock and float(stock):
                    out.append(field("AttributeBonus", num(float(stock) * rule.weapon), stock, why, index))
        for position, child in enumerate(stack.children(effect, "AreaArray")):
            radius = child.get("Radius")
            if radius and float(radius):
                index = child.get("index") or str(position)
                attrs = (("index", index), ("Radius", num(float(radius) * rule.weapon)))
                out.append(Field(tag="AreaArray", attrs=attrs, stock=radius, why=why))
        return out

    # Actors and models --------------------------------------------------

    def actors(self) -> None:
        by_actor: dict[str, list[str]] = {}
        for unit in sorted(self.rules):
            actor = self.data.unit_actor(unit)
            if actor is None:
                raise NoActor(unit)
            by_actor.setdefault(actor, []).append(unit)
        own = set(by_actor)
        for actor, units in sorted(by_actor.items()):
            keys = {(self.rules[u].visual, self.rules[u].anim, self.rules[u].death) for u in units}
            if len(keys) > 1:
                raise SplitActor(actor, units)
            rule = self.rules[units[0]]
            if rule.owns_death and hand_death(self.data.actor, actor) > 1:
                raise HandDeath(actor)
            fields = self.scale_fields(actor, rule, timed=True, floor=True)
            self.add("actor", self.data.actor.cls(actor), actor, fields)
            if rule.owns_death:
                for unit in units:
                    self.add("unit", self.data.unit.cls(unit), unit, death_time(self.data.unit, unit, rule.death))
            self.created(actor, units, rule, own)
            self.models(actor, rule, own)

    def created(self, actor: str, units: list[str], rule: Rule, own: set[str]) -> None:
        """The actors the unit actor creates, and the units' splats."""
        for created in self.data.created_actors(actor):
            others = self.data.creators.get(created, set()) - own
            if others:
                self.skip(f"actor {created}", f"also created by {sorted(others)}")
                continue
            timed = self.data.actor.cls(created).startswith("CActorModel")
            self.add("actor", self.data.actor.cls(created), created, self.scale_fields(created, rule, timed=timed))
        for unit in units:
            for splat in self.data.splats(unit):
                self.add("actor", self.data.actor.cls(splat), splat, self.scale_fields(splat, rule, timed=False))

    def scale_fields(self, actor: str, rule: Rule, timed: bool, floor: bool = False) -> list[Field]:
        stock = self.data.actor.first(actor, "Scale")
        base = vec(stock)
        value = (base[0] * rule.visual[0], base[1] * rule.visual[1], base[2] * rule.visual[2])
        why = "visual"
        if floor:
            value, note = vec_at_least(value, rule, "Scale")
            why += note
        out = [Field(tag="Scale", attrs=(("value", vec_text(value)),), stock=stock or "1", why=why)]
        if timed and rule.anim != 1:
            send = f"{TIME_SCALE} {1 / rule.anim:.6f}"
            why = f"animations /{num(rule.anim)}"
            out.append(Field(tag="On", attrs=(("Terms", CREATION), ("Send", send)), why=why))
        return out

    def models(self, actor: str, rule: Rule, own: set[str]) -> None:
        """Placement ghost and death models: per-unit copies, linked by the
        actor (the stock entries are shared with units outside the set)."""
        cls = self.data.actor.cls(actor)
        for model in self.data.placement_models(actor):
            copy = self.placement_copy(model, rule)
            self.add("actor", cls, actor, [field("PlacementModel", copy, model, "visual (placement ghost copy)")])
        if rule.death == 1:
            return
        why = f"death /{rule.death}"
        if ("actor", actor, "DeathArray") in self.kept:
            self.skip(f"actor {actor} DeathArray", "kept: the map's hand death (unit_patches.toml keep)")
            return
        for index, model in self.data.death_array(actor):
            slow = self.slow_copy(model, rule)
            if slow is not None:
                attrs = (("index", index), ("ModelLink", slow))
                self.add("actor", cls, actor, [Field(tag="DeathArray", attrs=attrs, stock=model, why=why)])
                self.death_size(actor, slow, rule, own)
        # DeathCustoms has no index: the stock entry is slowed in place when
        # only scaled units show it.
        users = self.data.model_users
        for model in self.data.death_customs(actor):
            others = users.get(model, set()) - own
            if others:
                self.skip(f"model {model}", f"custom death model shared with {sorted(others)}")
                continue
            target = self.slow_file(model, rule)
            if target is not None:
                line = Field(tag="Model", attrs=(("value", target),), stock=model, why=why, replace=True)
                self.add("model", self.data.model.cls(model), model, [line])

    def placement_copy(self, model: str, rule: Rule) -> str:
        copy = f"{model}Scaled"
        stock = self.data.model.first(model, "ScaleMax")
        base = vec(stock)
        value = vec_text((base[0] * rule.visual[0], base[1] * rule.visual[1], base[2] * rule.visual[2]))
        fields = [
            Field(tag=t, attrs=(("value", value),), stock=stock or "1", why="visual") for t in ("ScaleMin", "ScaleMax")
        ]
        known = self.entries.get(("model", copy))
        if known is not None and known[2] != fields:
            raise SplitActor(copy, ["placement scales differ"])
        self.add("model", "CModel", copy, fields, parent=model)
        return copy

    def slow_file(self, model: str, rule: Rule) -> str | None:
        """The slow copy's file for the model's file; None when it has none."""
        source = self.data.model_file(model)
        if source is None:
            self.skip(f"model {model}", "no model file")
            return None
        entry = self.locate(source)
        if entry is None:
            self.skip(f"model {model}", f"{source} is not in the game storage")
            return None
        name = PureWindowsPath(source).stem
        target = "\\".join((*config.DEATH_DIR, f"{name}Slow{rule.death}.m3"))
        if target not in self.deaths:
            self.deaths[target] = Death(model=model, source=source, entry=entry, target=target, stretch=rule.death)
        return target

    def slow_copy(self, model: str, rule: Rule) -> str | None:
        """A copy of a death model that shows the slow file, with a slow low-quality copy."""
        copy = f"{model}Slow{rule.death}"
        if ("model", copy) in self.entries:
            return copy
        target = self.slow_file(model, rule)
        if target is None:
            return None
        why = f"death /{rule.death} (slow copy)"
        fields = [field("Model", target, self.data.model_file(model) or "", why)]
        fields += event_fields(self.data.model, model, rule.death)
        low = self.data.low_model(model)
        if low is not None and low != model and (low_copy := self.slow_copy(low, rule)) is not None:
            fields.append(field("LowQualityModel", low_copy, low, why))
        self.add("model", "CModel", copy, fields, parent=model)
        return copy

    @cached_property
    def death_users(self) -> dict[str, set[str]]:
        return death_actor_users(self.data)

    def death_size(self, actor: str, copy: str, rule: Rule, own: set[str]) -> None:
        """A death actor that sizes the wreck by the model alone: the copy
        gets the live look's size and the actor no actor scale (deathcopy)."""
        death = own_size_actor(self.data, actor)
        size = live_size(self.data, actor, rule)
        if death is None or size is None:
            return
        others = self.death_users.get(death, set()) - own
        if others:
            self.skip(f"actor {death}", f"death actor shared with {sorted(others)}; the wreck keeps the actor scale")
            return
        self.add("actor", self.data.actor.cls(death), death, [no_actor_scale()])
        self.add("model", "CModel", copy, size_fields(size, self.data.model.first(copy, "ScaleMax")))

    # The plan ------------------------------------------------------------

    def plan(self, profiles_text: str) -> Plan:
        for unit, rule in sorted(self.rules.items()):
            self.add("unit", self.data.unit.cls(unit), unit, self.unit_fields(unit, rule))
            self.weapons(unit, rule)
            self.abilities(unit, rule)
        self.drop_conflicts()
        self.actors()
        self.pins()
        self.upgrades()
        entries = tuple(
            Entry(catalog=catalog, cls=cls, id=ident, fields=tuple(fields), parent=parent)
            for (catalog, ident), (cls, parent, fields) in sorted(self.entries.items())
        )
        return Plan(
            profiles_sha=sha(profiles_text),
            units=tuple(sorted(self.rules)),
            legs=tuple(sorted(u for u, r in self.rules.items() if r.legs)),
            entries=entries,
            footprints=tuple(sorted(self.footprints.items())),
            deaths=tuple(sorted(self.deaths.values(), key=lambda d: d.target)),
            skipped=tuple(sorted(self.skipped, key=lambda s: s.what)),
        )


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def make_plan(
    data: Data, rules: dict[str, Rule], locate: Locate, profiles_text: str, ladder: frozenset[str] = frozenset()
) -> Plan:
    return Planner(data, rules, locate, ladder).plan(profiles_text)
