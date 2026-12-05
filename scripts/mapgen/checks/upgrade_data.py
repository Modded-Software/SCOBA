"""Build check: the game data of the hero upgrades against the map script
(REQ-UPGRADES 3.3 to 3.7, SPEC-UPGRADES 8).

The script states the rows and the numbers; the data holds the engine
upgrades, the grenade effects and the Guardian Angel Medivac. This check
fails when the two disagree. Returns its faults as texts.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from .report import catalog, entry, read

APP = Path("scripts") / "app"
CORE = APP / "core" / "upgrades.galaxy"
TABLE = APP / "systems" / "upgrades" / "table.galaxy"
GRENADE = APP / "systems" / "upgrades" / "grenade.galaxy"
ANGEL = APP / "systems" / "upgrades" / "angel.galaxy"
CARD_UI = APP / "ui" / "upgrades_card.galaxy"

# A unit holds at most 32 abilities (SPEC-POINT-AND-CLICK F16). Tosh and
# Kerrigan hold 32: no hero upgrade adds one (R-UPG-17).
ABILITY_LIMIT = 32
# The stock hero and the abilities the game's own entry lists (liberty
# campaign unitdata.xml). The map's entry sets some by index and appends.
STOCK_ABILITIES = {"Tosh": 7, "Kerrigan": 6}
HERO_BODIES = ("ToshSCOBA", "KerriganSCOBA")
OWN_PREFIX = "SCOBAUpg"

# The 24 skills, in panel order (systems/progress/skills.galaxy). Each
# costs energy in the map's own AbilData.xml (R-PROG-80); a level of
# SCOBAUpgEnergy takes c_UPG_PERCENT_STEP percent of it off (R-UPG-21).
SKILLS = APP / "systems" / "progress" / "skills.galaxy"
SKILL_RE = re.compile(r'gf_AddAbilitiesButton\("([A-Za-z0-9_]+)"')
SKILL_COUNT = 24

# The grenade types: (name in the data ids, constant of the engine upgrade).
GRENADES = (("Stun", "c_UPG_TECH_STUN"), ("Blast", "c_UPG_TECH_BLAST"), ("Burn", "c_UPG_TECH_BURN"))
# No friendly fire (R-UPG-40): no search finds these.
NEVER_HIT = ("Self", "Player", "Ally", "Neutral")
BURN_SECONDS = 5.0  # R-UPG-39
ANGEL_ABILITIES = ("stop", "move", "MedivacHeal")

TECH_ROW_RE = re.compile(r'gf_UpgRowTechLevels\(gf_UpgHeroRow\("([^"]+)", "[^"]*", (\d+), \d+\), (c_UPG_TECH_\w+)\);')
SAME = 1e-6


def constant(text: str, name: str) -> str | None:
    """The value of `const <type> name = value;`, without quotes."""
    match = re.search(rf"const \w+ {name} = ([^;]+);", text)
    return None if match is None else match.group(1).strip().strip('"')


def required(text: str, name: str, problems: list[str]) -> str | None:
    """constant(), with a missing constant recorded as a problem."""
    value = constant(text, name)
    if value is None:
        problems.append(f"upgrade data: the script lacks the constant {name}")
    return value


def number(text: str, name: str, problems: list[str]) -> float:
    value = constant(text, name)
    if value is None:
        problems.append(f"upgrade data: the script lacks the constant {name}")
        return 0.0
    return float(value)


def differs(a: float, b: float) -> bool:
    return abs(a - b) > SAME


def child_value(node: ET.Element | None, tag: str) -> str | None:
    child = None if node is None else node.find(tag)
    return None if child is None else child.get("value")


def energy_costs(map_dir: Path, abils: ET.Element) -> tuple[dict[str, float], list[str]]:
    """Skill ability -> its energy cost in the map's AbilData.xml (Cost index 0)."""
    problems: list[str] = []
    skills = SKILL_RE.findall(read(map_dir / SKILLS))
    if len(skills) != SKILL_COUNT:
        problems.append(f"upgrade data: {SKILLS} names {len(skills)} skills, want {SKILL_COUNT}")
    costs: dict[str, float] = {}
    for abil in skills:
        value = None
        for candidate in abils:
            if candidate.get("id") != abil:
                continue
            for cost in candidate.findall("Cost"):
                vital = cost.find("Vital[@index='Energy']")
                # A Cost without index is Cost[0].
                if cost.get("index", "0") == "0" and vital is not None:
                    value = vital.get("value")
        if value is None:
            problems.append(f"upgrade data: the skill {abil} has no energy cost in AbilData.xml (R-PROG-80)")
            continue
        costs[abil] = float(value)
    return costs, problems


def effects_of(upgrade: ET.Element) -> dict[str, tuple[str, float]]:
    """Reference -> (operation, value) of one engine upgrade.

    The engine reads an EffectArray without Operation as Add and without
    Value as 0; one without Reference changes nothing and shows as "".
    """
    return {
        e.get("Reference", ""): (e.get("Operation", "Add"), float(e.get("Value", "0")))
        for e in upgrade.findall("EffectArray")
    }


def ability_count(unit: ET.Element | None, stock: int) -> int:
    """How many abilities the unit holds in the game: the stock list, as
    far as the map's indexed entries reach, plus the entries appended."""
    entries = [] if unit is None else unit.findall("AbilArray")
    indexed = [int(e.get("index", "0")) + 1 for e in entries if e.get("index") is not None]
    return max([stock, *indexed]) + len(entries) - len(indexed)


def check_ability_lists(units: ET.Element, drop_ability: str) -> list[str]:
    """No hero upgrade adds an ability to a hero body (R-UPG-17)."""
    problems = []
    for unit_id, stock in STOCK_ABILITIES.items():
        unit = entry(units, "CUnit", unit_id)
        links = [] if unit is None else [e.get("Link") for e in unit.findall("AbilArray")]
        count = ability_count(unit, stock)
        if count > ABILITY_LIMIT:
            problems.append(f"upgrade data: {unit_id} holds {count} abilities, the engine takes {ABILITY_LIMIT}")
        if drop_ability in links:
            problems.append(f"upgrade data: {unit_id} lists {drop_ability}; it is the Medivac's alone")
    for unit_id in HERO_BODIES:
        unit = entry(units, "CUnit", unit_id)
        if unit is not None and unit.findall("AbilArray"):
            problems.append(f"upgrade data: {unit_id} adds abilities to the full list of its parent")
    return problems


def tech_rows(map_dir: Path) -> tuple[dict[str, int], list[str]]:
    """Engine upgrade id -> ranks, for each hero row with one."""
    problems = []
    core = read(map_dir / CORE)
    rows = {}
    for name, ranks, const in TECH_ROW_RE.findall(read(map_dir / TABLE)):
        tech = constant(core, const)
        if tech is None:
            problems.append(f"upgrade data: the row {name} names {const}, which core/upgrades lacks")
            continue
        rows[tech] = int(ranks)
    if not rows:
        problems.append("upgrade data: gf_UpgTableHero names no engine upgrade")
    return rows, problems


def check_engine_upgrades(upgrades: ET.Element, rows: dict[str, int], commander: str | None) -> list[str]:
    """One engine upgrade per row that has one: as many levels as ranks,
    for the commander body only (R-UPG-13)."""
    problems = []
    for tech, ranks in rows.items():
        upgrade = entry(upgrades, "CUpgrade", tech)
        if upgrade is None:
            problems.append(f"upgrade data: UpgradeData.xml lacks {tech}")
            continue
        if child_value(upgrade, "MaxLevel") != str(ranks):
            problems.append(
                f"upgrade data: {tech} has MaxLevel {child_value(upgrade, 'MaxLevel')}, its row has {ranks} ranks"
            )
        affected = [e.get("value") for e in upgrade.findall("AffectedUnitArray")]
        if affected != [commander]:
            problems.append(f"upgrade data: {tech} affects {affected}, the commander is {commander}")
        if not upgrade.findall("EffectArray"):
            problems.append(f"upgrade data: {tech} changes no field")
    for upgrade in upgrades.iter("CUpgrade"):
        tech = upgrade.get("id", "")
        if tech.startswith(OWN_PREFIX) and tech not in rows:
            problems.append(f"upgrade data: {tech} is the upgrade of no hero row")
    return problems


def armor_problems(map_dir: Path, upgrades: ET.Element, units: ET.Element, armor_id: str, step: float) -> list[str]:
    """Damage Reduction (R-UPG-20): the buff scales the defender's damage; the commander carries it."""
    problems = []
    armor = entry(upgrades, "CUpgrade", armor_id)
    reference = f"Behavior,{armor_id},DamageResponse.ModifyFraction"
    if armor is not None and effects_of(armor) != {reference: ("Subtract", step)}:
        problems.append(f"upgrade data: {armor_id} must take {step} off {reference} and nothing else")
    buff = entry(catalog(map_dir, "BehaviorData.xml"), "CBehaviorBuff", armor_id)
    response = None if buff is None else buff.find("DamageResponse")
    fraction = None if response is None else response.get("ModifyFraction")
    if response is None or response.get("Location") != "Defender" or fraction is None or differs(float(fraction), 1.0):
        problems.append(f"upgrade data: the buff {armor_id} must scale the damage of the defender by 1 at level 0")
    for unit_id, carries in zip(HERO_BODIES, (True, False), strict=True):
        unit = entry(units, "CUnit", unit_id)
        links = [] if unit is None else [e.get("Link") for e in unit.findall("BehaviorArray")]
        if (armor_id in links) != carries:
            problems.append(f"upgrade data: {unit_id} {'lacks' if carries else 'carries'} the buff {armor_id}")
    return problems


def energy_problems(map_dir: Path, upgrades: ET.Element, energy_id: str, step: float) -> list[str]:
    """Energy cost (R-UPG-21): a level takes the step off every skill's energy cost, and nothing else."""
    energy = entry(upgrades, "CUpgrade", energy_id)
    costs, problems = energy_costs(map_dir, catalog(map_dir, "AbilData.xml"))
    want = {f"Abil,{abil},Cost[0].Vital[Energy]": ("Subtract", cost * step) for abil, cost in costs.items()}
    have = {} if energy is None else effects_of(energy)
    for reference in sorted(set(want) | set(have)):
        if reference not in have:
            problems.append(f"upgrade data: {energy_id} lacks {reference}")
        elif reference not in want:
            problems.append(f"upgrade data: {energy_id} changes {reference}, which is no skill's energy cost")
        elif have[reference][0] != "Subtract" or differs(have[reference][1], want[reference][1]):
            problems.append(f"upgrade data: {energy_id} {reference} is {have[reference]}, want {want[reference]}")
    return problems


def check_passives(map_dir: Path, upgrades: ET.Element, units: ET.Element) -> list[str]:
    """Damage Reduction, energy cost and Ammunition (R-UPG-20 to 22)."""
    problems: list[str] = []
    core = read(map_dir / CORE)
    step = number(read(map_dir / CARD_UI), "c_UPG_PERCENT_STEP", problems) / 100.0
    armor_id = required(core, "c_UPG_TECH_ARMOR", problems)
    if armor_id is not None:
        problems += armor_problems(map_dir, upgrades, units, armor_id, step)
    energy_id = required(core, "c_UPG_TECH_ENERGY", problems)
    if energy_id is not None:
        problems += energy_problems(map_dir, upgrades, energy_id, step)
    ammo_id = required(core, "c_UPG_TECH_AMMO", problems)
    ammo = None if ammo_id is None else entry(upgrades, "CUpgrade", ammo_id)
    if ammo is not None and effects_of(ammo) != {"Effect,ToshU,Amount": ("Add", 1.0)}:
        problems.append(f"upgrade data: {ammo_id} must add 1 to Effect,ToshU,Amount and nothing else")
    return problems


def search_problems(
    effects: ET.Element, search_id: str, hit_id: str, radius: float, never: tuple[str, ...]
) -> list[str]:
    problems = []
    search = entry(effects, "CEffectEnumArea", search_id)
    if search is None:
        return [f"upgrade data: EffectData.xml lacks {search_id}"]
    areas = search.findall("AreaArray")
    area_radius = areas[0].get("Radius") if len(areas) == 1 else None
    if area_radius is None or areas[0].get("Effect") != hit_id or differs(float(area_radius), radius):
        problems.append(f"upgrade data: {search_id} must have one area of radius {radius} that runs {hit_id}")
    filters = child_value(search, "SearchFilters")
    if filters is None:
        return [*problems, f"upgrade data: {search_id} has no SearchFilters"]
    excluded = filters.split(";")[-1].split(",")
    problems.extend(f"upgrade data: {search_id} does not exclude {word}" for word in never if word not in excluded)
    return problems


def damage_problems(effects: ET.Element, damage_id: str, amount: float) -> list[str]:
    damage = entry(effects, "CEffectDamage", damage_id)
    if damage is None:
        return [f"upgrade data: EffectData.xml lacks {damage_id}"]
    problems = []
    have = child_value(damage, "Amount")
    if have is None or differs(float(have), amount):
        problems.append(
            f"upgrade data: {damage_id} Amount is {child_value(damage, 'Amount')}, the script's level 0 is {amount}"
        )
    if child_value(damage, "ArmorReduction") != "0":
        problems.append(f"upgrade data: {damage_id} must take no armor off")
    return problems


def step_problems(upgrades: ET.Element, tech: str, steps: dict[str, float]) -> list[str]:
    upgrade = entry(upgrades, "CUpgrade", tech)
    if upgrade is None:
        return []  # check_engine_upgrades names it
    have = effects_of(upgrade)
    want = {reference: ("Add", value) for reference, value in steps.items()}
    if set(have) != set(want) or any(have[r][0] != "Add" or differs(have[r][1], want[r][1]) for r in want):
        return [f"upgrade data: {tech} must add {steps} a level, it has {have}"]
    return []


def burn_period(effects: ET.Element, problems: list[str]) -> float:
    """Seconds between two burn hits. After a reported problem, 1.0: the burn damage is then checked a second."""
    field = entry(effects, "CEffectCreatePersistent", "SCOBAGrenadeBurnField")
    period_text = child_value(field, "PeriodicPeriodArray")
    count_text = child_value(field, "PeriodCount")
    period = 1.0
    if period_text is None or count_text is None:
        problems.append("upgrade data: SCOBAGrenadeBurnField lacks PeriodicPeriodArray or PeriodCount")
    else:
        burns = float(period_text) * float(count_text)
        if float(period_text) <= 0.0 or differs(burns, BURN_SECONDS):
            problems.append(f"upgrade data: SCOBAGrenadeBurnField burns {burns} s, want {BURN_SECONDS}")
        else:
            period = float(period_text)
    if child_value(field, "PeriodicEffectArray") != "SCOBAGrenadeBurnSearch":
        problems.append("upgrade data: SCOBAGrenadeBurnField must run SCOBAGrenadeBurnSearch each period")
    return period


def check_grenades(map_dir: Path, upgrades: ET.Element, units: ET.Element) -> list[str]:
    """The data holds level 0 of each grenade type and a level adds the
    script's step (R-UPG-36 to 40, SPEC-UPGRADES 8.6)."""
    problems: list[str] = []
    core = read(map_dir / CORE)
    script = read(map_dir / GRENADE)
    effects = catalog(map_dir, "EffectData.xml")
    radius = number(script, "c_GRENADE_RADIUS_0", problems)
    radius_step = number(script, "c_GRENADE_RADIUS_STEP", problems)
    period = burn_period(effects, problems)
    # (hit effect, impact of the launch, field of the strength, level 0, step)
    kinds = {
        "Stun": (
            "SCOBAGrenadeStunApply",
            "SCOBAGrenadeStunSearch",
            "Behavior,SCOBAGrenadeStun,Duration",
            number(script, "c_GRENADE_STUN_0", problems),
            number(script, "c_GRENADE_STUN_STEP", problems),
        ),
        "Blast": (
            "SCOBAGrenadeBlastDamage",
            "SCOBAGrenadeBlastSearch",
            "Effect,SCOBAGrenadeBlastDamage,Amount",
            number(script, "c_GRENADE_BLAST_0", problems),
            number(script, "c_GRENADE_BLAST_STEP", problems),
        ),
        # The script counts burn damage a second; the data hits each period.
        "Burn": (
            "SCOBAGrenadeBurnDamage",
            "SCOBAGrenadeBurnField",
            "Effect,SCOBAGrenadeBurnDamage,Amount",
            number(script, "c_GRENADE_BURN_0", problems) * period,
            number(script, "c_GRENADE_BURN_STEP", problems) * period,
        ),
    }
    for kind, const in GRENADES:
        hit_id, impact_id, strength, level0, step = kinds[kind]
        search_id = f"SCOBAGrenade{kind}Search"
        launch_id = f"SCOBAGrenade{kind}Launch"
        if f'"{launch_id}"' not in script:
            problems.append(f"upgrade data: the script throws no {launch_id}")
        launch = entry(effects, "CEffectLaunchMissile", launch_id)
        if launch is None or child_value(launch, "ImpactEffect") != impact_id:
            problems.append(f"upgrade data: {launch_id} must end in {impact_id}")
        ammo_id = child_value(launch, "AmmoUnit")
        ammo = None if ammo_id is None else entry(units, "CUnit", ammo_id)
        mover = child_value(ammo, "Mover")
        if mover is None or entry(catalog(map_dir, "MoverData.xml"), "CMoverMissile", mover) is None:
            problems.append(f"upgrade data: {launch_id} has no missile unit with a mover of the map")
        never = NEVER_HIT + (("Structure",) if kind == "Stun" else ())
        problems += search_problems(effects, search_id, hit_id, radius, never)
        if kind == "Stun":
            buff = entry(catalog(map_dir, "BehaviorData.xml"), "CBehaviorBuff", "SCOBAGrenadeStun")
            duration = child_value(buff, "Duration")
            if duration is None or differs(float(duration), level0):
                problems.append(f"upgrade data: SCOBAGrenadeStun lasts {duration}, the script's level 0 is {level0}")
            if child_value(entry(effects, "CEffectApplyBehavior", hit_id), "Behavior") != "SCOBAGrenadeStun":
                problems.append(f"upgrade data: {hit_id} must apply SCOBAGrenadeStun")
        else:
            problems += damage_problems(effects, hit_id, level0)
        tech = required(core, const, problems)
        if tech is not None:
            problems += step_problems(
                upgrades, tech, {f"Effect,{search_id},AreaArray[0].Radius": radius_step, strength: step}
            )
    return problems


def check_angel(map_dir: Path, units: ET.Element) -> list[str]:
    """The Guardian Angel Medivac and its "drop hero" ability (R-UPG-60
    to 64): a unit of its own, and the ability is on no other unit."""
    problems: list[str] = []
    script = read(map_dir / ANGEL)
    unit_id = required(script, "c_ANGEL_UNIT", problems)
    ability = required(script, "c_ANGEL_ABIL", problems)
    if unit_id is None or ability is None:
        return problems
    unit = entry(units, "CUnit", unit_id)
    if unit is None:
        return [f"upgrade data: UnitData.xml lacks the unit {unit_id!r} of c_ANGEL_UNIT"]
    if unit.get("parent") is not None:
        problems.append(f"upgrade data: {unit_id} must have no parent: a child takes the parent's whole ability list")
    links = [e.get("Link") for e in unit.findall("AbilArray")]
    if links != [*ANGEL_ABILITIES, ability]:
        problems.append(f"upgrade data: {unit_id} lists {links}, want {[*ANGEL_ABILITIES, ability]}")
    if not any(b.get("AbilCmd") == f"{ability},Execute" for b in unit.iter("LayoutButtons")):
        problems.append(f"upgrade data: {unit_id} has no card button for {ability}")
    problems.extend(
        f"upgrade data: {other.get('id')} lists {ability}; it is the Medivac's alone"
        for other in units.iter("CUnit")
        if other is not unit and ability in [e.get("Link") for e in other.findall("AbilArray")]
    )
    if entry(catalog(map_dir, "AbilData.xml"), "CAbilEffectInstant", ability) is None:
        problems.append(f"upgrade data: AbilData.xml lacks the instant ability {ability}")
    if entry(catalog(map_dir, "ButtonData.xml"), "CButton", ability) is None:
        problems.append(f"upgrade data: ButtonData.xml lacks the button {ability}")
    actor = entry(catalog(map_dir, "ActorData.xml"), "CActorUnit", unit_id)
    if actor is None or actor.get("unitName") != unit_id:
        problems.append(f"upgrade data: ActorData.xml lacks the unit actor of {unit_id}")
    return problems


def check(map_dir: Path) -> list[str]:
    for rel in (CORE, TABLE, GRENADE, ANGEL, CARD_UI):
        if not (map_dir / rel).is_file():
            return [f"upgrade data: missing {rel}"]
    upgrades = catalog(map_dir, "UpgradeData.xml")
    units = catalog(map_dir, "UnitData.xml")
    rows, problems = tech_rows(map_dir)
    problems += check_engine_upgrades(upgrades, rows, constant(read(map_dir / CORE), "c_UPG_COMMANDER"))
    problems += check_passives(map_dir, upgrades, units)
    problems += check_grenades(map_dir, upgrades, units)
    problems += check_angel(map_dir, units)
    problems += check_ability_lists(units, constant(read(map_dir / ANGEL), "c_ANGEL_ABIL") or "")
    return problems
