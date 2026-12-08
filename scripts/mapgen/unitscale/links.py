"""Linked entries of a unit type (R-USC-9), read from the data stack.

The stack is the stock data, then the map's own catalogs (skillsheet.stack).
Every link is found by field kind, not by a list of names: morph forms from
the unit's morph abilities, add-ons from its build abilities, the actor and
what it creates, the placement and death models, the weapons and their
effect chains.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from functools import cached_property
from pathlib import Path

from hdtex.sc2.packaged import own_catalog
from hitvolumes.resolve import MAP_CATALOGS, Catalog, stock_paths
from hitvolumes.resolve import expand as resolve_expand
from skillsheet.stack import Stack, load

# Model entries with their token values (##Race##, ##Prefix##).
type ModelFiles = Catalog

KEYS = ("unit", "actor", "model", "weapon", "effect", "footprint", "abil", "upgrade")
UNIT_ID = re.compile(r'<CUnit\b[^>]*?\bid="([^"]+)"')
CREATE_RE = re.compile(r"^\s*Create\s+([A-Za-z0-9_#]+)\s*$")
BIRTH_RE = re.compile(r"\s*UnitBirth\.([A-Za-z0-9_]+)\s*(?:;|$)")
TOKEN_RE = re.compile(r"##([A-Za-z]+)##")
# Actor classes a scale reaches: models and splats.
SCALED_ACTORS = ("CActorModel", "CActorSplat")
TIMED_ACTORS = ("CActorModel",)
# Effect fields whose value names another effect.
EFFECT_TAGS = ("EffectArray", "PeriodicEffectArray", "CaseDefault")


def expand(text: str, values: dict[str, str]) -> str:
    return TOKEN_RE.sub(lambda m: values.get(m.group(1), m.group(0)), text)


def chain_children(stack: Stack, ident: str, tag: str) -> list[ET.Element]:
    """Every child with this tag along the parent chain, nearest entry first.

    For lists without an index (On, DeathCustoms), where every entry adds."""
    return [child for el in stack.chain(ident) for child in el.findall(tag)]


def chain_links(stack: Stack, ident: str, tag: str) -> list[str]:
    """Every Link of a list field along the chain, less the removed ones.

    A superset of what the engine uses: an indexed item that replaces a
    plain one leaves both here. Scaling an unused link changes nothing."""
    out: list[str] = []
    removed: set[str] = set()
    for child in chain_children(stack, ident, tag):
        index = child.get("index")
        if child.get("removed") == "1" and index is not None:
            removed.add(index)
            continue
        link = child.get("Link")
        if link and (index is None or index not in removed) and link not in out:
            out.append(link)
    return out


class Data:
    """The stacks of every catalog the tool reads."""

    def __init__(
        self, stacks: dict[str, Stack], files: ModelFiles | None = None, map_units: frozenset[str] = frozenset()
    ) -> None:
        self.unit = stacks["unit"]
        self.actor = stacks["actor"]
        self.model = stacks["model"]
        self.weapon = stacks["weapon"]
        self.effect = stacks["effect"]
        self.footprint = stacks["footprint"]
        self.abil = stacks["abil"]
        self.upgrade = stacks.get("upgrade") or Stack([], "CUpgrade")
        self.files = files
        # Unit ids the map's own UnitData.xml has an entry for.
        self.map_units = map_units

    @classmethod
    def read(cls, stock_dir: Path, map_dir: Path | None) -> Data:
        own = None if map_dir is None else own_catalog(map_dir, MAP_CATALOGS["model"])
        files = Catalog(stock_paths(stock_dir, "model"), ("CModel",), own)
        units = None if map_dir is None else own_catalog(map_dir, MAP_CATALOGS["unit"])
        map_units = frozenset(UNIT_ID.findall(units or ""))
        return cls({key: load(stock_dir, map_dir, key) for key in KEYS}, files, map_units)

    # Units ---------------------------------------------------------------

    def abils(self, unit: str) -> list[str]:
        return chain_links(self.unit, unit, "AbilArray")

    def _abil_units(self, abil: str) -> list[str]:
        values = {"unit": self.abil.attr(abil, "unit") or "", "id": abil}
        found = [expand(u, values) for child in self.abil.children(abil, "InfoArray") if (u := child.get("Unit"))]
        target = self.abil.attr(abil, "unit")
        if target:
            found.append(target)
        return sorted({u for u in found if u and "##" not in u and u in self.unit.entries})

    def morph_targets(self, unit: str) -> list[str]:
        morphs = [abil for abil in self.abils(unit) if self.abil.cls(abil).startswith("CAbilMorph")]
        return sorted({t for abil in morphs for t in self._abil_units(abil)} - {unit})

    def build_products(self, unit: str) -> list[str]:
        """What the unit's own build abilities make (add-ons)."""
        return sorted(
            {t for abil in self.abils(unit) if self.abil.cls(abil) == "CAbilBuild" for t in self._abil_units(abil)}
        )

    def weapons(self, unit: str) -> list[str]:
        return chain_links(self.unit, unit, "WeaponArray")

    # Actors --------------------------------------------------------------

    @cached_property
    def _actor_index(self) -> tuple[dict[str, list[str]], dict[str, str]]:
        """unitName -> actors that list it; unit -> the actor its birth creates."""
        named: dict[str, list[str]] = {}
        born: dict[str, str] = {}
        for ident, els in self.actor.entries.items():
            for el in els:
                for name in (el.get("unitName") or "").split(","):
                    if name and ident not in named.setdefault(name, []):
                        named[name].append(ident)
            if not self.actor.cls(ident).startswith("CActorUnit"):
                continue
            # The events come from the parents too, with this actor's tokens
            # (TerranBuildingFlyer: UnitBirth.##unitName##Flying).
            values = self.tokens(ident)
            for on in chain_children(self.actor, ident, "On"):
                match = BIRTH_RE.match(expand(on.get("Terms") or "", values))
                if match and (on.get("Send") or "").strip() == "Create":
                    born.setdefault(match.group(1), ident)
        return named, born

    def unit_actor(self, unit: str) -> str | None:
        """As hitvolumes.resolve: the actor named like the unit, one listing
        it in unitName, or one that the unit's birth creates."""
        named, born = self._actor_index
        if unit in self.actor.entries and self.actor.cls(unit) in ("CActorUnit", "CActorMissile"):
            return unit
        units = [a for a in named.get(unit, []) if self.actor.cls(a) in ("CActorUnit", "CActorMissile")]
        return units[0] if units else born.get(unit)

    def splats(self, unit: str) -> list[str]:
        named, _ = self._actor_index
        return [a for a in named.get(unit, []) if self.actor.cls(a).startswith("CActorSplat")]

    def unit_name(self, actor: str) -> str:
        names = self.actor.attr(actor, "unitName")
        return names.split(",")[0] if names else actor

    def tokens(self, actor: str) -> dict[str, str]:
        return {"unitName": self.unit_name(actor), "id": actor}

    def created_actors(self, actor: str) -> list[str]:
        """Model and splat actors the actor creates (construction, overlays).

        Placement ghosts of both kinds stay out: they show the placement
        model, which gets the scale (placement_models)."""
        values = self.tokens(actor)
        out: list[str] = []
        for on in chain_children(self.actor, actor, "On"):
            match = CREATE_RE.match(on.get("Send") or "")
            if match is None:
                continue
            target = expand(match.group(1), values)
            if target in self.actor.entries and self.actor.cls(target).startswith(SCALED_ACTORS) and target not in out:
                out.append(target)
        return out

    def placement_models(self, actor: str) -> list[str]:
        value = self.actor.first(actor, "PlacementModel")
        if not value:
            return []
        model = expand(value, self.tokens(actor))
        return [model] if model in self.model.entries else []

    def death_array(self, actor: str) -> list[tuple[str, str]]:
        """(death type, model) of the indexed DeathArray."""
        values = self.tokens(actor)
        out = []
        for child in self.actor.children(actor, "DeathArray"):
            index, link = child.get("index"), child.get("ModelLink")
            if index and link and (model := expand(link, values)) in self.model.entries:
                out.append((index, model))
        return out

    def death_customs(self, actor: str) -> list[str]:
        values = self.tokens(actor)
        links = [c.get("ModelLink") for c in chain_children(self.actor, actor, "DeathCustoms")]
        found = [expand(link, values) for link in links if link]
        return [m for i, m in enumerate(found) if m in self.model.entries and m not in found[:i]]

    def low_model(self, model: str) -> str | None:
        low = self.model.first(model, "LowQualityModel")
        return low if low and low in self.model.entries else None

    def death_models(self, actor: str) -> list[str]:
        """Death and wreck models: DeathArray, DeathCustoms, and their low-quality models."""
        out: list[str] = []
        todo = [m for _, m in self.death_array(actor)] + self.death_customs(actor)
        while todo:
            model = todo.pop(0)
            if model not in out:
                out.append(model)
                if (low := self.low_model(model)) is not None:
                    todo.append(low)
        return out

    @cached_property
    def model_users(self) -> dict[str, set[str]]:
        """Model -> every actor that shows it as a death or placement model."""
        users: dict[str, set[str]] = {}
        for actor in self.actor.entries:
            if not self.actor.cls(actor).startswith("CActorUnit"):
                continue
            for model in self.death_models(actor) + self.placement_models(actor):
                users.setdefault(model, set()).add(actor)
        return users

    @cached_property
    def creators(self) -> dict[str, set[str]]:
        """Created actor -> every unit actor that creates it."""
        out: dict[str, set[str]] = {}
        for actor in self.actor.entries:
            if self.actor.cls(actor).startswith("CActorUnit"):
                for target in self.created_actors(actor):
                    out.setdefault(target, set()).add(actor)
        return out

    def model_file(self, model: str) -> str | None:
        """The model file with its tokens filled (##Prefix##, ##Race##)."""
        if self.files is not None and model in self.files.entries:
            path = self.files.field(model, "Model")
            return None if path is None else resolve_expand(path, self.files.tokens(model))
        path = self.model.first(model, "Model")
        return None if path is None else expand(path, {"id": model})

    # Weapons and effects ------------------------------------------------

    def weapon_effects(self, weapon: str) -> list[str]:
        start = [v for tag in ("Effect", "DisplayEffect") if (v := self.weapon.first(weapon, tag))]
        return self.effect_chain(start)

    def _effect_refs(self, effect: str) -> list[str]:
        out: list[str] = []
        for el in self.effect.chain(effect):
            for node in el.iter():
                tagged = str(node.tag).endswith(("Effect", *EFFECT_TAGS))
                for name, value in node.attrib.items():
                    named = name.endswith("Effect") or (name == "value" and tagged)
                    if named and value:
                        out.append(value.replace("##id##", effect))
        return out

    def effect_chain(self, start: list[str]) -> list[str]:
        seen: list[str] = []
        todo = list(start)
        while todo:
            effect = todo.pop(0)
            if effect in seen or effect not in self.effect.entries:
                continue
            seen.append(effect)
            todo.extend(self._effect_refs(effect))
        return seen

    @cached_property
    def weapon_users(self) -> dict[str, set[str]]:
        out: dict[str, set[str]] = {}
        for unit in self.unit.entries:
            for weapon in self.weapons(unit):
                out.setdefault(weapon, set()).add(unit)
        return out

    # Abilities and missiles (R-USC-45) ----------------------------------

    def abil_effects(self, abil: str) -> list[str]:
        """The effect chain an ability starts: its Effect fields."""
        start = [v for child in self.abil.children(abil, "Effect") if (v := child.get("value"))]
        return self.effect_chain([v.replace("##id##", abil) for v in start])

    @cached_property
    def abil_users(self) -> dict[str, set[str]]:
        out: dict[str, set[str]] = {}
        for unit in self.unit.entries:
            for abil in self.abils(unit):
                out.setdefault(abil, set()).add(unit)
        return out

    def ammo_unit(self, effect: str) -> str | None:
        """The missile unit a launch effect fires, or None."""
        if not self.effect.cls(effect).startswith("CEffectLaunchMissile"):
            return None
        ammo = self.effect.first(effect, "AmmoUnit")
        return ammo if ammo and ammo in self.unit.entries else None

    @cached_property
    def ammo_users(self) -> dict[str, set[str]]:
        """Missile unit -> every launch effect that fires it."""
        out: dict[str, set[str]] = {}
        for effect in self.effect.entries:
            if (ammo := self.ammo_unit(effect)) is not None:
                out.setdefault(ammo, set()).add(effect)
        return out

    def effect_users(self, effects: set[str], skip: set[str]) -> dict[str, set[str]]:
        """Effect -> the weapons outside `skip` whose chains reach it."""
        out: dict[str, set[str]] = {}
        for weapon in self.weapon.entries:
            if weapon in skip:
                continue
            for effect in self.weapon_effects(weapon):
                if effect in effects:
                    out.setdefault(effect, set()).add(weapon)
        return out
