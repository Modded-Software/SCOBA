"""Make the plan: rules and links to the values the build writes.

Every value is the stock value times its factor (R-USC-2, R-USC-12). The
stock value is read from the data stack with the map's own catalogs; the
map holds no value for a field the tool owns (R-USC-10, apply.py checks).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from pathlib import PureWindowsPath

from . import config
from .config import Rule, Vec3
from .entries import Death, Entry, Field, Plan, Skip
from .footprint import scale_footprint, scaled_id, whole
from .links import Data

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


def num(value: float) -> str:
    """A data number: whole values without a point, others to six places."""
    if value == int(value):
        return str(int(value))
    return f"{value:.6f}".rstrip("0").rstrip(".")


def vec(text: str | None) -> Vec3:
    if not text:
        return (1.0, 1.0, 1.0)
    parts = [float(p) for p in text.split(",")]
    return (parts[0], parts[0], parts[0]) if len(parts) == 1 else (parts[0], parts[1], parts[2])


def vec_text(v: Vec3) -> str:
    return ",".join(f"{x:.6f}" for x in v)


def field(tag: str, value: str, stock: str = "", why: str = "", index: str | None = None) -> Field:
    attrs = ((("index", index),) if index is not None else ()) + (("value", value),)
    return Field(tag=tag, attrs=attrs, stock=stock, why=why)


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


class Planner:
    def __init__(self, data: Data, rules: dict[str, Rule], locate: Locate) -> None:
        self.data = data
        self.locate = locate
        self.rules, self.skipped = expand_units(data, rules)
        self.entries: dict[tuple[str, str], tuple[str, str, list[Field]]] = {}
        self.footprints: dict[str, str] = {}
        # Slow death files by target path: one copy per model file.
        self.deaths: dict[str, Death] = {}

    def add(self, catalog: str, cls: str, ident: str, fields: list[Field], parent: str = "") -> None:
        if not fields:
            return
        _, _, have = self.entries.setdefault((catalog, ident), (cls, parent, []))
        have.extend(f for f in fields if f not in have)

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
        if rule.footprint_owner:
            self.skip(f"unit {unit} footprint and radii", rule.footprint_owner)
            return out
        for tag in RADII + ADDON:
            stock = stack.first(unit, tag)
            if stock and float(stock):
                out.append(field(tag, num(float(stock) * rule.footprint), stock, f"footprint x{num(rule.footprint)}"))
        out.extend(self.footprint_fields(unit, rule))
        return out

    def footprint_fields(self, unit: str, rule: Rule) -> list[Field]:
        out: list[Field] = []
        for tag in FOOTPRINTS:
            stock = self.data.unit.first(unit, tag)
            if not stock:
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
            if others:
                self.skip(f"weapon {weapon}", f"shared with {sorted(others)}")
                continue
            cls = self.data.weapon.cls(weapon)
            fields = [
                field(tag, num(float(stock) * rule.weapon), stock, f"weapon x{num(rule.weapon)}")
                for tag in RANGES
                if (stock := self.data.weapon.first(weapon, tag)) and float(stock)
            ]
            self.add("weapon", cls, weapon, fields)
            effects = self.data.weapon_effects(weapon)
            shared = self.data.effect_users(set(effects), set(self.own_weapons()))
            for effect in effects:
                if effect in shared:
                    self.skip(f"effect {effect}", f"shared with weapons {sorted(shared[effect])}")
                    continue
                self.add("effect", self.data.effect.cls(effect), effect, self.effect_fields(effect, rule))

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
            self.add("actor", self.data.actor.cls(actor), actor, self.scale_fields(actor, rule, timed=True))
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
            self.models(actor, rule, own)

    def scale_fields(self, actor: str, rule: Rule, timed: bool) -> list[Field]:
        stock = self.data.actor.first(actor, "Scale")
        base = vec(stock)
        value = (base[0] * rule.visual[0], base[1] * rule.visual[1], base[2] * rule.visual[2])
        out = [Field(tag="Scale", attrs=(("value", vec_text(value)),), stock=stock or "1", why="visual")]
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
        for index, model in self.data.death_array(actor):
            slow = self.slow_copy(model, rule)
            if slow is not None:
                attrs = (("index", index), ("ModelLink", slow))
                self.add("actor", cls, actor, [Field(tag="DeathArray", attrs=attrs, stock=model, why=why)])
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
        low = self.data.low_model(model)
        if low is not None and low != model and (low_copy := self.slow_copy(low, rule)) is not None:
            fields.append(field("LowQualityModel", low_copy, low, why))
        self.add("model", "CModel", copy, fields, parent=model)
        return copy

    # The plan ------------------------------------------------------------

    def plan(self, profiles_text: str) -> Plan:
        for unit, rule in sorted(self.rules.items()):
            self.add("unit", self.data.unit.cls(unit), unit, self.unit_fields(unit, rule))
            self.weapons(unit, rule)
        self.actors()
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


def make_plan(data: Data, rules: dict[str, Rule], locate: Locate, profiles_text: str) -> Plan:
    return Planner(data, rules, locate).plan(profiles_text)
