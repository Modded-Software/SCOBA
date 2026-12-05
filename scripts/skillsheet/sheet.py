"""The data sheet of the 24 hero skills (REQ-PROGRESSION 3.9, SPEC-PROGRESSION 11).

Reads the stock data stack the map depends on (Void Story), then the built
map's own catalogs, and follows each skill from its ability through its
effects to its behaviors. Writes a markdown and a JSON sheet to
$SC2_WORK/skills/. The engine's own values for cost, cooldown and range are
checked in game (progress group `balance`); this sheet is the map of where
each number lives. The catalog stack itself is read by skillsheet.stack.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

import workpaths
from skillsheet.stack import SheetError, Stack, load

SKILLS_GALAXY = Path("scripts") / "app" / "systems" / "progress" / "skills.galaxy"
SKILL_RE = re.compile(r'gf_AddAbilitiesButton\("([A-Za-z0-9_]+)"')
TREES = ("support", "defense", "offense", "specialist")
HEROES = ("ToshSCOBA", "KerriganSCOBA")
# The units a skill meets most on the map: creeps, base defenders, bosses.
TARGETS = (
    "Zergling",
    "Marine",
    "Hydralisk",
    "Roach",
    "Firebat",
    "Marauder",
    "Queen",
    "Mutalisk",
    "Wraith",
    "Ultralisk",
    "Thor",
    "Battlecruiser",
    "SpineCrawler",
    "PhotonCannon",
    "Bunker",
    "Brutalisk",
    "Leviathan",
)
# Children that name a further effect in their `value`.
EFFECT_VALUE_TAGS = {
    "Effect",
    "EffectArray",
    "ImpactEffect",
    "LaunchEffect",
    "InitialEffect",
    "PeriodicEffectArray",
    "PeriodicEffect",
    "FinalEffect",
    "ExpireEffect",
    "SpawnEffect",
    "CaseDefault",
    "RefreshEffect",
    "CreepEffect",
    "LeechEffect",
}
# Children that name a further effect in their `Effect` attribute.
EFFECT_ATTR_TAGS = {"AreaArray", "CaseArray", "EffectArray"}
# Both, in a fixed order: a set of strings iterates in a per-process order.
EFFECT_TAGS = tuple(sorted(EFFECT_VALUE_TAGS | EFFECT_ATTR_TAGS))
# A behavior's fields that name an effect.
BEHAVIOR_EFFECT_TAGS = ("InitialEffect", "PeriodicEffect", "FinalEffect", "ExpireEffect", "RefreshEffect")
SKILL_COUNT = 24
MAX_DEPTH = 8
MAX_MODS = 8
# The shared chain row fields; the markdown chain line prints them itself.
CHAIN_HEAD = frozenset({"depth", "kind", "ident", "cls"})


def _absent(value: object) -> bool:
    """A row value the catalog does not have: left out of the JSON."""
    return value is None or value == []


class Row(BaseModel):
    """One row of the sheet. Catalog values stay text, as the XML holds them.

    A value the catalog lacks is None (an empty list for a list) and is left
    out of the JSON. `id` and `class` keep their JSON names through aliases;
    `class` is a Python keyword. Each row declares its own fields, in the
    order the JSON sheet lists them.
    """

    model_config = ConfigDict(extra="forbid", validate_by_name=True, validate_by_alias=True)

    def dump(self) -> dict[str, JsonValue]:
        """The row as the JSON sheet writes it: aliases, absent values left out."""
        return self.model_dump(mode="json", by_alias=True)


class EffectRow(Row):
    depth: int
    kind: Literal["effect"] = "effect"
    ident: str = Field(alias="id")
    cls: str = Field(alias="class")
    radius: list[str] = Field(default_factory=list, exclude_if=_absent)
    amount: str | None = Field(default=None, exclude_if=_absent)
    periods: str | None = Field(default=None, exclude_if=_absent)
    expire: str | None = Field(default=None, exclude_if=_absent)
    filters: str | None = Field(default=None, exclude_if=_absent)
    validator: str | None = Field(default=None, exclude_if=_absent)
    period: list[str] = Field(default_factory=list, exclude_if=_absent)
    vitals: list[str] = Field(default_factory=list, exclude_if=_absent)
    behavior: str | None = Field(default=None, exclude_if=_absent)


class BehaviorRow(Row):
    depth: int
    kind: Literal["behavior"] = "behavior"
    ident: str = Field(alias="id")
    cls: str = Field(alias="class")
    duration: str | None = Field(default=None, exclude_if=_absent)
    period: str | None = Field(default=None, exclude_if=_absent)
    stacks: str | None = Field(default=None, exclude_if=_absent)
    mods: list[str] = Field(default_factory=list, exclude_if=_absent)


ChainRow = Annotated[EffectRow | BehaviorRow, Field(discriminator="kind")]


class SkillRow(Row):
    """One ability: its own values, its place in the tree, its effect chain."""

    ident: str = Field(alias="id")
    cls: str = Field(alias="class")
    energy: str | None = Field(default=None, exclude_if=_absent)
    cooldown: str | None = Field(default=None, exclude_if=_absent)
    range: str | None = Field(default=None, exclude_if=_absent)
    filters: str | None = Field(default=None, exclude_if=_absent)
    autocast: str | None = Field(default=None, exclude_if=_absent)
    face: str | None = Field(default=None, exclude_if=_absent)
    effects: list[str] = Field(default_factory=list)
    behaviors: list[str] = Field(default_factory=list)
    slot: int = -1
    row: int = 0
    tree: str = "extra"
    chain: list[ChainRow] = Field(default_factory=list)


class HeroValues(BaseModel):
    """A hero's vitals; None where the data has no value (JSON null)."""

    model_config = ConfigDict(extra="forbid")

    lifeMax: str | None
    energyMax: str | None
    energyStart: str | None
    energyRegen: str | None


class TargetValues(BaseModel):
    """A common target's vitals; None where the data has no value (JSON null)."""

    model_config = ConfigDict(extra="forbid")

    lifeMax: str | None
    shieldsMax: str | None
    armor: str | None


class Sheet(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skills: list[SkillRow]
    heroes: dict[str, HeroValues]
    targets: dict[str, TargetValues]

    def dump(self) -> dict[str, JsonValue]:
        """The sheet as sheet.json holds it."""
        return self.model_dump(mode="json", by_alias=True)


class SkillCount(SheetError, ValueError):
    def __init__(self, count: int) -> None:
        super().__init__(f"{SKILLS_GALAXY}: {count} skills, want {SKILL_COUNT}")


class UnknownSkill(SheetError, KeyError):
    def __init__(self, slot: int, ident: str) -> None:
        super().__init__(f"skill {slot} {ident}: no such ability in the data stack")


def skill_ids(source_map: Path) -> list[str]:
    text = (source_map / SKILLS_GALAXY).read_text(encoding="utf-8")
    ids: list[str] = SKILL_RE.findall(text)
    if len(ids) != SKILL_COUNT:
        raise SkillCount(len(ids))
    return ids


def leaves(el: ET.Element, prefix: str = "") -> list[str]:
    """`tag[index]=value` for every leaf below el."""
    out: list[str] = []
    for child in el:
        if not isinstance(child.tag, str):
            continue
        name = prefix + child.tag + (f"[{child.get('index')}]" if child.get("index") else "")
        if child.get("value") is not None:
            out.append(f"{name}={child.get('value')}")
        out.extend(leaves(child, name + "."))
    return out


def _attrs(els: list[ET.Element], attr: str) -> list[str]:
    """The `attr` of each element that has it, in order."""
    return [value for value in (el.get(attr) for el in els) if value]


class ChainWalk:
    """One skill's effect chain: effects and behaviors, each once, to MAX_DEPTH."""

    def __init__(self, effects: Stack, behaviors: Stack) -> None:
        self.effects = effects
        self.behaviors = behaviors
        self.seen: set[str] = set()
        self.rows: list[ChainRow] = []

    def effect(self, ident: str, depth: int) -> None:
        effects = self.effects
        if depth > MAX_DEPTH or ident in self.seen or ident not in effects.entries:
            return
        self.seen.add(ident)
        behavior = effects.first(ident, "Behavior") or None
        self.rows.append(
            EffectRow(
                depth=depth,
                ident=ident,
                cls=effects.cls(ident),
                radius=_attrs(effects.children(ident, "AreaArray"), "Radius"),
                amount=effects.first(ident, "Amount"),
                periods=effects.first(ident, "PeriodCount"),
                expire=effects.first(ident, "ExpireDelay"),
                filters=effects.first(ident, "SearchFilters"),
                validator=effects.first(ident, "ValidatorArray"),
                period=_attrs(effects.children(ident, "PeriodicPeriodArray"), "value"),
                vitals=[
                    f"{v.get('index')}:{v.get('Change')}"
                    for v in effects.children(ident, "VitalArray")
                    if v.get("Change")
                ],
                behavior=behavior,
            )
        )
        if behavior:
            self.behavior(behavior, depth + 1)
        for nxt in next_effects(effects, ident):
            self.effect(nxt, depth + 1)

    def behavior(self, ident: str, depth: int) -> None:
        behaviors = self.behaviors
        key = "behavior:" + ident
        if depth > MAX_DEPTH or key in self.seen or ident not in behaviors.entries:
            return
        self.seen.add(key)
        mods: list[str] = []
        for el in behaviors.chain(ident):
            for mod in el.findall("Modification"):
                for leaf in leaves(mod):
                    if leaf.split("=")[0] not in {m.split("=")[0] for m in mods}:
                        mods.append(leaf)
        self.rows.append(
            BehaviorRow(
                depth=depth,
                ident=ident,
                cls=behaviors.cls(ident),
                duration=behaviors.first(ident, "Duration"),
                period=behaviors.first(ident, "Period"),
                stacks=behaviors.first(ident, "MaxStackCount"),
                mods=mods[:MAX_MODS],
            )
        )
        for tag in BEHAVIOR_EFFECT_TAGS:
            value = behaviors.first(ident, tag)
            if value:
                self.effect(value, depth + 1)


def next_effects(effects: Stack, ident: str) -> list[str]:
    out: list[str] = []
    for tag in EFFECT_TAGS:
        for child in effects.children(ident, tag):
            for named in (child.get("value"), child.get("Effect")):
                value = named.replace("##id##", ident) if named else None
                if value and value not in out:
                    out.append(value)
    return out


def abil_info(abils: Stack, ident: str, slot: int = -1) -> SkillRow:
    """The ability's own values. Slot -1 is an extra ability, outside the tree."""
    in_tree = slot >= 0
    return SkillRow(
        ident=ident,
        cls=abils.cls(ident),
        energy=abils.first(ident, "Cost/Vital[@index='Energy']"),
        cooldown=abils.first(ident, "Cost/Cooldown", "TimeUse"),
        range=abils.first(ident, "Range"),
        filters=abils.first(ident, "TargetFilters"),
        autocast=abils.first(ident, "AutoCastFilters"),
        face=abils.first(ident, "CmdButtonArray", "DefaultButtonFace"),
        effects=[v.replace("##id##", ident) for v in _attrs(abils.children(ident, "Effect"), "value")],
        behaviors=[v.replace("##id##", ident) for v in _attrs(abils.children(ident, "BehaviorArray"), "value")],
        slot=slot,
        row=slot // 4 + 1 if in_tree else 0,
        tree=TREES[slot % 4] if in_tree else "extra",
    )


def build(stock_dir: Path, built_map: Path, source_map: Path, extra: tuple[str, ...] = ()) -> Sheet:
    abils = load(stock_dir, built_map, "abil")
    effects = load(stock_dir, built_map, "effect")
    behaviors = load(stock_dir, built_map, "behavior")
    units = load(stock_dir, built_map, "unit")
    skills: list[SkillRow] = []
    # Extra abilities (candidates, not in the tree) come last, slot -1.
    listed = list(enumerate(skill_ids(source_map))) + [(-1, e) for e in extra]
    for slot, ident in listed:
        if ident not in abils.entries:
            raise UnknownSkill(slot, ident)
        row = abil_info(abils, ident, slot)
        walk = ChainWalk(effects, behaviors)
        for eff in row.effects:
            walk.effect(eff, 1)
        for beh in row.behaviors:
            walk.behavior(beh, 1)
        row.chain = walk.rows
        skills.append(row)
    heroes = {
        hero: HeroValues(
            lifeMax=units.first(hero, "LifeMax"),
            energyMax=units.first(hero, "EnergyMax"),
            energyStart=units.first(hero, "EnergyStart"),
            energyRegen=units.first(hero, "EnergyRegenRate"),
        )
        for hero in HEROES
    }
    targets = {
        unit: TargetValues(
            lifeMax=units.first(unit, "LifeMax"),
            shieldsMax=units.first(unit, "ShieldsMax"),
            armor=units.first(unit, "LifeArmor"),
        )
        for unit in TARGETS
    }
    return Sheet(skills=skills, heroes=heroes, targets=targets)


def _cell(value: str | None) -> str:
    return "" if value is None else value


def markdown(sheet: Sheet) -> str:
    lines = [
        "# Skill data sheet",
        "",
        "| Slot | Row | Tree | Ability | Class | Energy | Cooldown | Range | Filters |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    lines.extend(
        f"| {s.slot} | {s.row} | {s.tree} | {s.ident} | {s.cls} | {_cell(s.energy)} | "
        f"{_cell(s.cooldown)} | {_cell(s.range)} | {_cell(s.filters)} |"
        for s in sheet.skills
    )
    lines += ["", "## Chains", ""]
    for s in sheet.skills:
        lines.append(f"### {s.slot} {s.ident}")
        for c in s.chain:
            rest = c.model_dump(mode="json", by_alias=True, exclude=set(CHAIN_HEAD))
            lines.append(f"{'  ' * (c.depth - 1)}- {c.kind} {c.ident} ({c.cls}) {json.dumps(rest)}")
        lines.append("")
    lines += ["## Heroes", ""]
    for hero, hero_values in sheet.heroes.items():
        lines.append(f"- {hero}: {json.dumps(hero_values.model_dump(mode='json'))}")
    lines += ["", "## Targets", ""]
    for unit, unit_values in sheet.targets.items():
        lines.append(f"- {unit}: {json.dumps(unit_values.model_dump(mode='json'))}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--print", action="store_true", help="also print the markdown sheet")
    parser.add_argument("--abil", action="append", default=[], help="an extra ability to list (repeatable)")
    args = parser.parse_args(argv)
    stock_dir = workpaths.path("SC2RES") / "extract"
    out = workpaths.path("SC2_WORK") / "skills"
    out.mkdir(parents=True, exist_ok=True)
    built = workpaths.path("SC2_BUILT_MAP")
    sheet = build(stock_dir, built, built, tuple(args.abil))
    (out / "sheet.json").write_text(json.dumps(sheet.dump(), indent=1), encoding="utf-8")
    text = markdown(sheet)
    (out / "sheet.md").write_text(text, encoding="utf-8")
    print(f"wrote {out / 'sheet.md'} and sheet.json: {len(sheet.skills)} skills")
    if args.print:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
