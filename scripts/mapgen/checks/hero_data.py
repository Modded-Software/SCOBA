"""Build check: the game data of the hero controls.

The toggle abilities, their behaviors and buttons, the hero units that carry
them, the command card faces, the hero weapons with their auto twins and
ranges, and no fixed button clock (the script mirrors the weapon cooldown).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from .aim_shot import PRESS_COST, REMOVED_CLOCKS, TOSH_PERIOD, check_aim_shot_data
from .report import GAMEDATA, catalog, entry, fail, ids_of, read

CUSTOM_ABILITIES = ["SCOBAAutoAttackToggle", "SCOBARightClickToggle", "SCOBATPSToggle", "SCOBAAutoAttackStatus"]
ABILITY_TAGS = ("CAbilBehavior", "CAbilEffectInstant", "CAbilEffectTarget")

CUSTOM_BEHAVIORS = ["SCOBAAttackSingle", "SCOBARightClickStandBehavior", "SCOBATPSBehavior", "SCOBAStandRoot"]

CUSTOM_BUTTONS = [
    "SCOBAAutoAttackOn",
    "SCOBAAutoAttackOff",
    "SCOBARightClickMove",
    "SCOBARightClickStand",
    "SCOBAControlPNC",
    "SCOBAControlTPS",
    "SCOBAAutoAttackStatus",
]

# (unit actor, unit, model) of each hero body with the split animation.
GAMEPLAY_ACTORS = (
    ("ToshSCOBAUnit", "ToshSCOBA", "ToshSCOBA"),
    ("KerriganSCOBAUnit", "KerriganSCOBA", "KerriganSCOBA"),
)

# The stock units carry the toggle abilities; the hero units are their children.
STOCK_HEROES = ("Kerrigan", "Tosh")
HERO_PARENTS = (("ToshSCOBA", "Tosh"), ("KerriganSCOBA", "Kerrigan"))
TOGGLE_BEHAVIORS = ("SCOBAAttackSingle", "SCOBARightClickStandBehavior")

# The card layout face overrides the ability face. Each toggle face must
# name the state the hero is in while that command is shown.
CARD_FACES = {
    "SCOBARightClickToggle,On": "SCOBARightClickMove",
    "SCOBARightClickToggle,Off": "SCOBARightClickStand",
}

HERO_WEAPONS = ("Tosh", "RazorTalons", "QueenOfBladesPsiBlast")
# Ranged hero weapons: twice the stock in-game range, less the +2 of
# UnitDirectControl. The auto twins inherit.
HERO_RANGES = (("Tosh", "12"), ("QueenOfBladesPsiBlast", "10"), ("RazorTalons", None))
# The Attack & Cooldown buttons, the hero's and the squad member's copy. Their
# ring is the unit's real weapon cooldown, set by the script
# (systems/attack_clock.galaxy, operator 2026-12-10).
BUTTON_ABILITIES = ("SCOBAAutoAttackStatus", "SCOBASquadAttackStatus")
# The targeted hero skills (systems/progress/skills.galaxy): each casts in any facing.
TARGETED_SKILLS = (
    "ArtanisVortex",
    "BlindingCloud",
    "ForceField",
    "Frenzy",
    "heal",
    "HeroNuclearStrike",
    "Implosion",
    "InvulnerabilityShield",
    "Irradiate",
    "KarassPsiStorm",
    "MindBlast",
    "NanoRepair",
    "SpectreShield",
    "StunningBlast",
    "TemporalField",
    "ZeratulBlink",
    "ZHybridGravitonPrison",
)


def check_custom_entries(abilities: ET.Element, behaviors: ET.Element, buttons: ET.Element) -> None:
    have: set[str] = set()
    for tag in ABILITY_TAGS:
        have |= ids_of(abilities, tag)
    for ability in CUSTOM_ABILITIES:
        if ability not in have:
            fail(f"missing ability: {ability}")
    have = ids_of(behaviors, "CBehaviorBuff")
    for behavior in CUSTOM_BEHAVIORS:
        if behavior not in have:
            fail(f"missing behavior: {behavior}")
    have = ids_of(buttons, "CButton")
    for button in CUSTOM_BUTTONS:
        if button not in have:
            fail(f"missing button: {button}")


def check_stand_root(behaviors: ET.Element) -> None:
    """Chase `stand` roots the hero by a flag, not by a speed of 0."""
    stand_root = entry(behaviors, "CBehaviorBuff", "SCOBAStandRoot")
    if stand_root is None:
        fail("missing behavior: SCOBAStandRoot")
    modification = stand_root.find("Modification")
    if modification is None:
        fail("SCOBAStandRoot missing Modification")
    suppress = modification.find("ModifyFlags[@index='SuppressMoving']")
    if suppress is None or suppress.get("value") != "1":
        fail("SCOBAStandRoot missing SuppressMoving")
    if modification.find("MoveSpeedMultiplier") is not None:
        fail("SCOBAStandRoot must not use MoveSpeedMultiplier")


def hero_unit(units: ET.Element, unit_id: str) -> ET.Element:
    unit = entry(units, "CUnit", unit_id)
    if unit is None:
        fail(f"missing unit: {unit_id}")
    return unit


def check_hero_units(units: ET.Element) -> None:
    for unit_id in STOCK_HEROES:
        links = [element.get("Link") for element in hero_unit(units, unit_id).findall("AbilArray")]
        for ability in CUSTOM_ABILITIES:
            if ability not in links:
                fail(f"{unit_id} missing AbilArray link: {ability}")
    for unit_id, parent_id in HERO_PARENTS:
        unit = hero_unit(units, unit_id)
        if unit.get("parent") != parent_id:
            fail(f"{unit_id} parent must be {parent_id}")
        # A toggle behavior on the unit leaves its button out of step.
        for element in unit.findall("BehaviorArray"):
            if element.get("Link") in TOGGLE_BEHAVIORS:
                fail(f"{unit_id} must not carry a toggle behavior: {element.get('Link')}")


def check_card_layout(units: ET.Element) -> None:
    seen = 0
    for button in units.iter("LayoutButtons"):
        want = CARD_FACES.get(button.get("AbilCmd", ""))
        if want is None:
            continue
        seen += 1
        if button.get("Face") != want:
            fail(f"card layout face for {button.get('AbilCmd')} must be {want}")
    if seen < len(CARD_FACES) * 2:
        fail("card layout missing toggle buttons")
    # The control mode toggle is a HUD button next to the minimap, not a card button.
    # Attack auto/single is the Weapon Attack button's autocast: no card button.
    for button in units.iter("LayoutButtons"):
        for abil in ("SCOBATPSToggle", "SCOBAAutoAttackToggle"):
            if button.get("AbilCmd", "").startswith(abil + ","):
                fail(f"{abil} must not be on the command card")


def check_attack_autocast(abilities: ET.Element) -> None:
    """The Weapon Attack button autocasts (Attack auto) and never casts itself."""
    status = entry(abilities, "CAbilEffectTarget", "SCOBAAutoAttackStatus")
    if status is None:
        fail("missing ability: SCOBAAutoAttackStatus")
    flag = status.find("Flags[@index='AutoCast']")
    if flag is None or flag.get("value") != "1":
        fail("SCOBAAutoAttackStatus must allow autocast")
    filters = status.find("AutoCastFilters")
    if filters is None or "Enemy" not in filters.get("value", "").split(";")[-1]:
        fail("SCOBAAutoAttackStatus autocast must exclude every target")


def single_behavior_text(behavior_text: str) -> str:
    """The text of the Attack `single` buff: it names the weapons it disables."""
    start = behavior_text.find('<CBehaviorBuff id="SCOBAAttackSingle">')
    if start < 0:
        fail("missing behavior: SCOBAAttackSingle")
    return behavior_text[start : behavior_text.find("</CBehaviorBuff>", start)]


def check_auto_twin(weapons: ET.Element, weapon_id: str, single_behavior: str) -> None:
    """The auto twin fires outside attack orders. `single` disables it."""
    auto_id = f"{weapon_id}Auto"
    auto = weapons.find(f"CWeaponLegacy[@id='{auto_id}']")
    if auto is None or auto.get("parent") != weapon_id:
        fail(f"missing auto weapon: {auto_id}")
    allowed = auto.find("AllowedMovement")
    if allowed is None or allowed.get("value") != "Moving":
        fail(f"{auto_id} must allow moving fire")
    arc = auto.find("Arc")
    if arc is None or arc.get("value") != "360":
        fail(f"{auto_id} must fire at any facing")
    options = {o.get("index"): o.get("value") for o in auto.findall("Options")}
    if options.get("OnlyFireWhileInAttackOrder") != "0":
        fail(f"{auto_id} must fire outside attack orders")
    if options.get("OnlyFireAtAttackOrderTarget") != "0":
        fail(f"{auto_id} must fire outside attack-order targets")
    if f'<WeaponDisableArray value="{auto_id}"/>' not in single_behavior:
        fail(f"SCOBAAttackSingle must disable weapon: {auto_id}")


def check_hero_weapons(weapons: ET.Element, behavior_text: str) -> None:
    single_behavior = single_behavior_text(behavior_text)
    for weapon_id in HERO_WEAPONS:
        # The stock weapon is order-bound and serves Attack `single`.
        weapon = weapons.find(f"CWeaponLegacy[@id='{weapon_id}']")
        if weapon is None:
            fail(f"missing weapon override: {weapon_id}")
        if weapon.findall("Options") or weapon.find("AllowedMovement") is not None:
            fail(f"{weapon_id} must keep the stock order-bound options")
        check_auto_twin(weapons, weapon_id, single_behavior)
    for weapon_id, hero_range in HERO_RANGES:
        own, twin = (weapons.find(f"CWeaponLegacy[@id='{w}']/Range") for w in (weapon_id, f"{weapon_id}Auto"))
        if (None if own is None else own.get("value")) != hero_range or twin is not None:
            fail(f"{weapon_id} range must be {hero_range} and its auto twin must inherit it")


def effect_set(effects: ET.Element, set_id: str) -> list[str | None]:
    return [e.get("value") for e in effects.findall(f"CEffectSet[@id='{set_id}']/EffectArray")]


def check_attack_clock(effects: ET.Element, weapons: ET.Element) -> None:
    """No fixed button clock in data (operator 2026-12-10): the script
    mirrors the real weapon cooldown (systems/attack_clock.galaxy)."""
    for effect_id in REMOVED_CLOCKS:
        if effects.find(f"*[@id='{effect_id}']") is not None:
            fail(f"{effect_id} must be gone: the button ring is the weapon's cooldown")
    tosh_effect = weapons.find("CWeaponLegacy[@id='Tosh']/Effect")
    if tosh_effect is None or tosh_effect.get("value") != "SCOBAToshShot":
        fail("Tosh weapon must fire SCOBAToshShot")
    if effect_set(effects, "SCOBAToshShot") != ["ToshU"]:
        fail("SCOBAToshShot must run ToshU only")
    tosh_time = weapons.find("CWeaponLegacy[@id='Tosh']/Cost/Cooldown")
    if tosh_time is None or tosh_time.get("TimeUse") != TOSH_PERIOD:
        fail(f"Tosh weapon cooldown must be {TOSH_PERIOD}")
    if effects.find("CEffectCreatePersistent[@id='RazorTalonsPersistent']/InitialEffect") is not None:
        fail("RazorTalonsPersistent must start no button clock")
    psi_effect = weapons.find("CWeaponLegacy[@id='QueenOfBladesPsiBlast']/Effect")
    if psi_effect is None or psi_effect.get("value") != "SCOBAPsiBlastShot":
        fail("QueenOfBladesPsiBlast must fire SCOBAPsiBlastShot")
    if effect_set(effects, "SCOBAPsiBlastShot") != ["PsiBlastLaunchMissile"]:
        fail("SCOBAPsiBlastShot must run PsiBlastLaunchMissile only")


def check_button_press_cost(abilities: ET.Element) -> None:
    """A press of the Attack & Cooldown button costs one game loop only: its
    ring is the weapon's cooldown. 0 left the command out of its cooldown
    state (run combat/20261210-080507)."""
    for abil in BUTTON_ABILITIES:
        cooldown = abilities.find(f"CAbilEffectTarget[@id='{abil}']/Cost/Cooldown")
        if cooldown is None or cooldown.get("Link") != f"Abil/{abil}" or cooldown.get("TimeUse") != PRESS_COST:
            fail(f"{abil} press must cost one loop only (TimeUse {PRESS_COST} on Abil/{abil})")


def check_skill_arcs(abilities: ET.Element) -> None:
    """Every targeted hero skill casts in any facing (Arc 360). The no-turn
    buff blocks the turn; a facing cast hung and held the WASD move behind it
    (operator 2026-12-10, move log)."""
    for abil in TARGETED_SKILLS:
        arc = abilities.find(f"CAbilEffectTarget[@id='{abil}']/Arc")
        if arc is None or arc.get("value") != "360":
            fail(f"{abil} must cast in any facing (Arc 360)")


def check_hero_data(map_dir: Path) -> None:
    behaviors = catalog(map_dir, "BehaviorData.xml")
    check_custom_entries(catalog(map_dir, "AbilData.xml"), behaviors, catalog(map_dir, "ButtonData.xml"))
    # Control mode icons: checked by validate_assets.check_control_icons.
    check_stand_root(behaviors)
    check_aim_shot_data(map_dir)
    units = catalog(map_dir, "UnitData.xml")
    check_hero_units(units)
    check_card_layout(units)
    check_attack_autocast(catalog(map_dir, "AbilData.xml"))
    weapons = catalog(map_dir, "WeaponData.xml")
    check_hero_weapons(weapons, read(map_dir / GAMEDATA / "BehaviorData.xml"))
    check_attack_clock(catalog(map_dir, "EffectData.xml"), weapons)
    check_button_press_cost(catalog(map_dir, "AbilData.xml"))
    check_skill_arcs(catalog(map_dir, "AbilData.xml"))
