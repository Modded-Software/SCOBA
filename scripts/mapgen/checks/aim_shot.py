"""Aim-shot checks for scripts/mapbuild/validate.py."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from hitvolumes.camera_heights import check_map as check_camera_heights
from hitvolumes.galaxy import check_map as check_hit_volumes

from .report import fail, read

GAMEDATA = Path("Base.SC2Data") / "GameData"
SYSTEMS = Path("scripts") / "app" / "systems"

ATTACK_COOLDOWN_LINK = "SCOBA/Attack"
STATUS_ABILITY = "SCOBAAutoAttackStatus"
HERO_WEAPONS = ("Tosh", "RazorTalons", "QueenOfBladesPsiBlast")
FRIENDLY_FIRE_BEHAVIOR = "SCOBAFriendlyFireBlock"
# Product script counts (operator 2026-11-23): the aim shot and the talons
# swing each create one unit effect and start the attack cooldown once; the
# handler registers the three hero weapon effects and the air shot.
EFFECT_STARTS = 2
COOLDOWN_STARTS = 2
HANDLED_EFFECTS = 4

HERO_UNITS = ("ToshSCOBA", "KerriganSCOBA")
# Operator 2026-11-23: Psi Blast is Kerrigan's ranged attack; the talons
# swing on F. Her stock slot 1 is the Psi Blast auto twin; the talons auto
# twin is appended and the engine uses it only with Attack auto. Slot 0 is
# the stock QueenOfBladesPsiBlast.
KERRIGAN_WEAPON_SLOTS = [("1", "QueenOfBladesPsiBlastAuto"), (None, "RazorTalonsAuto")]
# The F swing: the stock talons hits on each enemy in a front arc the
# script picks (operator 2026-11-23; an engine arc ignored her facing).
SWING = "SCOBATalonsSwingHit"
SWING_DAMAGE = "RazorTalonsDamage"
SWING_PERIODS = ["0", "0.3"]
SWING_COUNT = "2"  # the swing's PeriodCount: two hits
SWING_SCRIPT = (
    'const string c_SCOBA_EFFECT_TALONS_SWING = "SCOBATalonsSwingHit";',
    "const fixed c_SCOBA_TALONS_ARC = 90.0;",
    "const fixed c_SCOBA_TALONS_REACH = 1.0;",
)
# The swing is on the TPS left mouse down without aim (operator 2026-11-23).
SWING_PRESS = "    gf_TpsLeftClick(lp_player);\n    gf_TalonsSwing(lp_player);\n}"
# Operator 2026-11-22: the missile's impact effect gets the target unit
# (R-TPS-64), and Kerrigan has no Poison Nova (R-TPS-65).
PSI_BLAST_LAUNCH = "PsiBlastLaunchMissile"
KERRIGAN_UNITS = ("Kerrigan", "KerriganSCOBA")
KERRIGAN_REMOVED_ABILITY = "PoisonNova"

# The Tosh shot that ends in the air (R-TPS-62).
AIR_EFFECT = "SCOBAToshAirU"
AIR_SHOT = "SCOBAToshAirShot"
AIR_ACTOR = "SCOBAToshAirAttack"
# Tosh's weapon period and cooldown: 0.15 s (operator 2026-11-27: 0.1 was
# too fast; 0.25 from 2026-11-16).
TOSH_PERIOD = "0.15"
# The fixed button clocks are gone (operator 2026-12-10): the script mirrors
# the real weapon cooldown (systems/attack_clock.galaxy).
REMOVED_CLOCKS = ("SCOBAAttackCooldown10", "SCOBAAttackCooldown01")
# Tosh's shot damage, Amount and Random of ToshU: 1 plus 0..3, so 1 to 4 a
# hit (R-PROG-40, operator 2026-11-30; 8 and 4 before).
TOSH_DAMAGE = ("1", "3")

# The aim shot runs the hero weapon's effect (R-TPS-1, R-TPS-3). The aim-shot
# abilities, their effects, and their actors are gone and must stay gone.
REMOVED_AIM_SHOT_IDS = (
    "SCOBAAimShot",
    "SCOBAToshShotPoint",
    "SCOBATalonsShot",
    "SCOBAPsiBlastLaunchPoint",
    "SCOBAToshPointAttack",
    "SCOBAPsiBlastPointAttack",
)

# The one place the script may set the button ring: the engine's remaining
# weapon time, read, never a weapon value copied (operator 2026-12-10).
ATTACK_CLOCK_FILE = "attack_clock.galaxy"
ATTACK_CLOCK_NATIVE = "UnitAbilityAddCooldown"
# The button press cost: one game loop. 0 left the command out of its
# cooldown state while the ring ran (run combat/20261210-080507).
PRESS_COST = "0.0625"

REMOVED_SHOOTER_NAMES = (
    "SCOBAAimShooter",
    "SCOBAAimShotDummy",
    "gf_AimShooter",
    "gf_AimShotProxy",
    "gv_aimShooter",
    "gv_aimShotPending",
    "gv_aimShotProxy",
    "gf_WeaponReady",
    "gf_CombatCooldownStart",
    "gf_CombatCooldownClear",
    "UnitWeaponSetPeriodRemaining",
    "UnitAbilityAddCooldown",
    "UnitAbilityReset",
    "libNtve_gf_UnitAbilityRemoveCooldown",
    "TriggerAddEventUnitStartedAttack2",
)


def check_link(cooldown: ET.Element | None, owner: str) -> ET.Element:
    if cooldown is None:
        fail(f"{owner} missing Cost/Cooldown")
    if cooldown.get("Location") != "Unit" or cooldown.get("Link") != ATTACK_COOLDOWN_LINK:
        fail(f"{owner} cooldown must use the unit attack link")
    return cooldown


def check_kerrigan_weapons(gamedata: Path, weapons: dict[str, ET.Element]) -> None:
    """Psi Blast at any distance, the talons twin for Attack auto."""
    unit = ET.parse(gamedata / "UnitData.xml").getroot().find("CUnit[@id='KerriganSCOBA']")
    if unit is None:
        fail("missing unit: KerriganSCOBA")
    slots = [(slot.get("index"), slot.get("Link")) for slot in unit.findall("WeaponArray")]
    if slots != KERRIGAN_WEAPON_SLOTS:
        fail(f"KerriganSCOBA weapon slots must be {KERRIGAN_WEAPON_SLOTS}, got {slots}")
    minimum = weapons["QueenOfBladesPsiBlast"].find("MinimumRange")
    value = None if minimum is None else minimum.get("value")
    if value is None or float(value) != 0.0:
        fail("QueenOfBladesPsiBlast must have MinimumRange 0: Kerrigan fires it at any distance")
    if weapons["QueenOfBladesPsiBlastAuto"].find("MinimumRange") is not None:
        fail("QueenOfBladesPsiBlastAuto must inherit the minimum range")


def check_kerrigan_talons(map_dir: Path) -> None:
    """The TPS left mouse down without aim swings the talons: the stock hits on each enemy in a 90 degree arc
    within 1 of her edge, with the button clock. F is not the Order key, and
    the stock RazorTalons is removed."""
    _check_swing_effect(map_dir)
    _check_swing_script(map_dir)
    _check_weapon_clocks(map_dir)


def _check_swing_effect(map_dir: Path) -> None:
    """The swing effect: the talons damage twice on the target unit."""
    effects = ET.parse(map_dir / GAMEDATA / "EffectData.xml").getroot()
    swing = effects.find(f"CEffectCreatePersistent[@id='{SWING}']")
    if swing is None:
        fail(f"missing effect: {SWING}")
    where = swing.find("WhichLocation")
    periodic = [element.get("value") for element in swing.findall("PeriodicEffectArray")]
    periods = [element.get("value") for element in swing.findall("PeriodicPeriodArray")]
    count = swing.find("PeriodCount")
    if where is None or where.get("Value") != "TargetUnit":
        fail(f"{SWING} must hit the target unit")
    if periodic != [SWING_DAMAGE] or periods != SWING_PERIODS or count is None or count.get("value") != SWING_COUNT:
        fail(f"{SWING} must run {SWING_DAMAGE} twice at {SWING_PERIODS}, got {periodic} {periods}")


def _check_swing_script(map_dir: Path) -> None:
    """The swing constants, the left mouse down press, no F key."""
    constants = read(map_dir / "scripts" / "app" / "core" / "constants.galaxy")
    for line in SWING_SCRIPT:
        if line not in constants:
            fail(f"constants.galaxy must hold {line}")
    if "c_keyF" in read(map_dir / SYSTEMS / "input.galaxy"):
        fail("input.galaxy must not bind F: Order is Ctrl+E (operator 2026-11-23)")
    targeting = read(map_dir / SYSTEMS / "targeting.galaxy")
    if SWING_PRESS not in targeting or targeting.count("gf_TpsLeftPress(lv_player);") != 1:
        fail("the TPS left mouse down must target and swing at once (gf_TpsLeftPress)")
    if "c_keyF" in read(map_dir / SYSTEMS / "combat_attack.galaxy") or "gf_TpsLeftClick(lv_player);" in targeting:
        fail("no F swing, and no TPS left click on release (operator 2026-11-23)")
    if "UnitWeaponRemove(lp_hero, c_SCOBA_WEAPON_TALONS);" not in read(map_dir / SYSTEMS / "hero_return.galaxy"):
        fail("gf_HeroWeaponsSet must remove the stock RazorTalons from Kerrigan")


def _check_weapon_clocks(map_dir: Path) -> None:
    """RazorTalons: period and cooldown 1 s (operator 2026-11-23). Tosh: 0.15 s."""
    weapons = ET.parse(map_dir / GAMEDATA / "WeaponData.xml").getroot()
    for weapon_id, time in (("RazorTalons", "1"), ("Tosh", TOSH_PERIOD)):
        weapon = weapons.find(f"CWeaponLegacy[@id='{weapon_id}']")
        period = None if weapon is None else weapon.find("Period")
        cost = None if weapon is None else weapon.find("Cost/Cooldown")
        if period is None or period.get("value") != time or cost is None or cost.get("TimeUse") != time:
            fail(f"{weapon_id} must have Period {time} and cooldown TimeUse {time}")


def check_kerrigan_psi_blast(gamedata: Path) -> None:
    """Psi Blast hurts the unit it reaches; no Poison Nova on Kerrigan."""
    effects = ET.parse(gamedata / "EffectData.xml").getroot()
    # The missile effect is stock: the map may override none of these.
    # LaunchEffect: an effect on the caster inside the missile tree drew
    # the missile at the shooter (operator 2026-11-22).
    for launch in effects.findall(f"CEffectLaunchMissile[@id='{PSI_BLAST_LAUNCH}']"):
        for field in ("ImpactLocation", "LaunchLocation", "LaunchOffset", "LaunchEffect"):
            if launch.find(field) is not None:
                fail(f"{PSI_BLAST_LAUNCH} must keep the stock {field}")
    units = ET.parse(gamedata / "UnitData.xml").getroot()
    for unit_id in KERRIGAN_UNITS:
        unit = units.find(f"CUnit[@id='{unit_id}']")
        if unit is None:
            fail(f"missing unit: {unit_id}")
        links = [element.get("Link") for element in unit.findall("AbilArray")]
        commands = [element.get("AbilCmd", "").split(",")[0] for element in unit.iter("LayoutButtons")]
        if KERRIGAN_REMOVED_ABILITY in links or KERRIGAN_REMOVED_ABILITY in commands:
            fail(f"{unit_id} must not carry {KERRIGAN_REMOVED_ABILITY}: ability or button found")


def check_aim_shot_data(map_dir: Path) -> None:
    gamedata = map_dir / GAMEDATA
    abilities = {
        ability.get("id"): ability
        for ability in ET.parse(gamedata / "AbilData.xml").getroot().iter("CAbilEffectTarget")
    }
    status = abilities.get(STATUS_ABILITY)
    if status is None:
        fail(f"{STATUS_ABILITY} must be CAbilEffectTarget")
    # The button shows its own ability cooldown. The script sets it to the
    # real weapon cooldown (systems/attack_clock); a press costs no time.
    button = status.find("Cost/Cooldown")
    if button is None:
        fail(f"{STATUS_ABILITY} missing Cost/Cooldown")
    if button.get("Location") != "Ability" or button.get("Link") != f"Abil/{STATUS_ABILITY}":
        fail(f"{STATUS_ABILITY} cooldown must be its own ability cooldown")
    if button.get("TimeUse") != PRESS_COST:
        fail(f"{STATUS_ABILITY} cooldown TimeUse must be {PRESS_COST}: one loop; the ring is the weapon's cooldown")

    weapons = {
        wid: weapon
        for weapon in ET.parse(gamedata / "WeaponData.xml").getroot().iter("CWeaponLegacy")
        if (wid := weapon.get("id")) is not None
    }
    for weapon_id in HERO_WEAPONS:
        weapon = weapons.get(weapon_id)
        if weapon is None:
            fail(f"missing weapon override: {weapon_id}")
        check_link(weapon.find("Cost/Cooldown"), weapon_id)
    check_kerrigan_weapons(gamedata, weapons)
    check_kerrigan_psi_blast(gamedata)
    check_kerrigan_talons(map_dir)

    for name in ("AbilData.xml", "EffectData.xml", "ActorData.xml", "UnitData.xml"):
        text = read(gamedata / name)
        for removed in REMOVED_AIM_SHOT_IDS:
            if removed in text:
                fail(f"{name} still has the removed aim-shot data: {removed}")
    check_air_shot_data(gamedata)
    check_tosh_damage(gamedata)


def check_tosh_damage(gamedata: Path) -> None:
    """R-PROG-40: 1 plus a random 0..3, so 1 to 4 a hit."""
    effects = ET.parse(gamedata / "EffectData.xml").getroot()
    found = tuple(
        None if node is None else node.get("value")
        for node in (effects.find(f"CEffectDamage[@id='ToshU']/{field}") for field in ("Amount", "Random"))
    )
    if found != TOSH_DAMAGE:
        fail(f"ToshU damage must be Amount {TOSH_DAMAGE[0]} and Random {TOSH_DAMAGE[1]}, got {found}")


def check_air_shot_data(gamedata: Path) -> None:
    """A shot that ends in the air launches like the weapon and has no hit."""
    effects = ET.parse(gamedata / "EffectData.xml").getroot()
    air = effects.find(f"CEffectDamage[@id='{AIR_EFFECT}']")
    if air is None or air.get("parent") != "ToshU":
        fail(f"{AIR_EFFECT} must be a CEffectDamage child of ToshU")
    amount = air.find("Amount")
    if amount is None or amount.get("value") != "0":
        fail(f"{AIR_EFFECT} must deal no damage")
    shot = effects.find(f"CEffectSet[@id='{AIR_SHOT}']")
    if shot is None:
        fail(f"missing effect set: {AIR_SHOT}")
    parts = [element.get("value") for element in shot.findall("EffectArray")]
    if parts != [AIR_EFFECT]:
        fail(f"{AIR_SHOT} must run {AIR_EFFECT} only, no button clock, got {parts}")
    actors = ET.parse(gamedata / "ActorData.xml").getroot()
    actor = actors.find(f"CActorAction[@id='{AIR_ACTOR}']")
    if actor is None or actor.get("parent") != "GenericAttack" or actor.get("effectAttack") != AIR_EFFECT:
        fail(f"{AIR_ACTOR} must be a GenericAttack on {AIR_EFFECT}")
    launch = actor.find("LaunchAssets")
    if launch is None or launch.get("Model") != "ToshAttackLaunch" or launch.get("Sound") != "":
        fail(f"{AIR_ACTOR} must launch with the Tosh attack model and no launch sound (the script plays the shot)")
    impact = actor.find("ImpactMap[@index='None']")
    if impact is None or impact.get("Model") != "" or impact.get("Sound") != "":
        fail(f"{AIR_ACTOR} must have no impact model and no impact sound")
    # The M4A1 foley is the script's, at each shot, so bullet time can pick a
    # slowed copy (operator 2026-12-16): no launch sound on either shot.
    ground = actors.find("CActorAction[@id='ToshAttack']")
    if ground is None:
        fail("missing ToshAttack override")
    glaunch = None if ground is None else ground.find("LaunchAssets")
    if glaunch is None or glaunch.get("Sound") != "":
        fail("ToshAttack must have no launch sound (the script plays the M4A1 foley)")


class Texts(BaseModel):
    """The script and data texts the aim-shot script checks read."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    map_dir: Path
    combined: str
    aim: str
    handler: str
    unit: str
    actor: str
    app: str
    swing: str

    @classmethod
    def load(cls, map_dir: Path, combined: str) -> Texts:
        # Product scripts only: a test map also carries its harness.
        app = "\n".join(read(path) for path in sorted((map_dir / "scripts" / "app").rglob("*.galaxy")))
        return cls(
            map_dir=map_dir,
            combined=combined,
            aim=read(map_dir / SYSTEMS / "aim_shooting.galaxy"),
            handler=read(map_dir / SYSTEMS / "combat_cooldown.galaxy"),
            unit=read(map_dir / GAMEDATA / "UnitData.xml"),
            actor=read(map_dir / GAMEDATA / "ActorData.xml"),
            app=app,
            swing=read(map_dir / SYSTEMS / "combat_attack.galaxy"),
        )


def check_aim_shot_script(map_dir: Path, combined: str) -> None:
    t = Texts.load(map_dir, combined)
    _check_removed_shooter(t)
    _check_shot_effect(t)
    _check_shot_cooldown(t)
    _check_camera_input(t)
    _check_friendly_fire(t)
    _check_effect_handler(t)
    _check_pick(t)


def _without_attack_clock(t: Texts) -> str:
    """The combined script less systems/attack_clock.galaxy, the one module
    that may set the button ring (operator 2026-12-10, R-TPS-1 amended). It
    calls UnitAbilityAddCooldown exactly once."""
    path = t.map_dir / SYSTEMS / ATTACK_CLOCK_FILE
    if not path.exists():
        fail(f"{ATTACK_CLOCK_FILE} must exist: it sets the button ring")
    clock = path.read_text(encoding="utf-8")
    if clock.count(ATTACK_CLOCK_NATIVE) != 1:
        fail(f"{ATTACK_CLOCK_FILE} must call {ATTACK_CLOCK_NATIVE} exactly once")
    if clock not in t.combined:
        fail(f"{ATTACK_CLOCK_FILE} must be in the combined script as is")
    return t.combined.replace(clock, "")


def _check_removed_shooter(t: Texts) -> None:
    rest = _without_attack_clock(t)
    for name in REMOVED_SHOOTER_NAMES + REMOVED_AIM_SHOT_IDS:
        script = rest if name == ATTACK_CLOCK_NATIVE else t.combined
        if name in script or name in t.unit or name in t.actor:
            fail(f"removed shooter design name still present: {name}")
    if (t.map_dir / SYSTEMS / "aim_shooter.galaxy").exists():
        fail("aim_shooter.galaxy must not exist")


def _check_shot_effect(t: Texts) -> None:
    """The aim shot runs the weapon's effect once and holds no order, so it
    cannot stop a walking hero (R-TPS-61)."""
    if t.aim.count("UnitCreateEffectUnit(") != 1 or "UnitCreateEffectUnit(lv_hero, lv_effect, lp_target);" not in t.aim:
        fail("the aim shot must run the weapon effect once, in aim_shooting.galaxy (gf_AimShotFire)")
    _check_press_and_ring(t)
    # Two: the aim shot and the talons swing hit (operator 2026-11-23).
    if (
        t.app.count("UnitCreateEffectUnit(") != EFFECT_STARTS
        or "UnitCreateEffectUnit(lv_hero, c_SCOBA_EFFECT_TALONS_SWING, lv_u);" not in t.swing
    ):
        fail("only the aim shot and the talons swing hit may create a unit effect")
    if "UnitIssueOrder(" in t.aim or "gf_AttackOrder(" in t.aim:
        fail("aim shooting must not issue an order")
    if 'CatalogFieldValueGet(c_gameCatalogWeapon, lp_weapon, "Effect", lp_player)' not in t.aim:
        fail("the aim shot effect must be read from the weapon data")
    if "c_TPS_PROXY_AIR_HEIGHT" not in t.aim or "c_SCOBA_SHOT_TOSH_AIR" not in t.aim:
        fail("a shot at the proxy in the air must run the air effect")
    for name in (Path("strafe.galaxy"), Path("combat") / "combat_fsm.galaxy"):
        if "gv_tpsShotKind" in read(t.map_dir / SYSTEMS / name):
            fail(f"{name} must not hold the hero for a pending aim shot")
    if "gf_AnimAttackStart" in t.aim or "gf_AnimAimAttackStart" in t.aim:
        fail("an aim press must not start the attack animation")
    if "gf_UnitTargetSet" in t.aim:
        fail("an aim click must not set the UI target")


def _check_press_and_ring(t: Texts) -> None:
    """A driven member's press fires by the aim shot path (R-SQUAD-9,
    operator 2026-12-10): an attack order was refused on a driven member.
    The ring starts at attack start, not at the shot's impact: set at
    impact it showed 37 of Tosh's 150 ms."""
    if "if (gf_AimShotPressAt(lv_player, lv_target)) {" not in t.swing:
        fail("a driven member's button press must fire by gf_AimShotPressAt")
    if "gf_AttackClockShot" in t.handler:
        fail("the shot effect handler must not set the button ring")


def _check_shot_cooldown(t: Texts) -> None:
    """Two starts of the attack cooldown: the aim shot and the F talons swing
    (operator 2026-11-23), each once, each with the weapon's own time."""
    if t.aim.count("UnitAddCooldown(") != 1 or '"Cost.Cooldown.TimeUse"' not in t.aim:
        fail("the aim shot must start the attack cooldown once, with the weapon's own cooldown time")
    if t.swing.count("UnitAddCooldown(") != 1 or 'c_SCOBA_WEAPON_TALONS, "Cost.Cooldown.TimeUse"' not in t.swing:
        fail("the talons swing must start the attack cooldown once, with the talons cooldown time")
    if t.app.count("UnitAddCooldown(") != COOLDOWN_STARTS:
        fail("only the aim shot and the talons swing may start the attack cooldown")


def _check_camera_input(t: Texts) -> None:
    if "CameraLockInput(" in t.app:
        fail("the engine camera input must not be locked")
    if "gv_mOUSEMIDDLE[lp_player] = !gv_mOUSEMIDDLE[lp_player];" not in t.combined:
        fail("a TPS middle click must toggle the free-cursor state")
    # With mouse look off, a middle drag is the engine drag scroll. Its
    # scales are zero, so it cannot move the camera (R-TPS-37).
    camera = ET.parse(t.map_dir / GAMEDATA / "CameraData.xml").getroot().find("CCamera[@id='Dflt']")
    if camera is None:
        fail("missing camera: CCamera Dflt")
    for field in ("ForwardScale", "StrafeScale"):
        for mode in ("Normal", "Follow"):
            scale = camera.find(f"{field}[@index='{mode}']")
            value = None if scale is None else scale.get("value")
            if value is None or float(value) != 0.0:
                fail(f"camera {field} {mode} must be 0: the engine drag scroll must not move the camera")


def _check_friendly_fire(t: Texts) -> None:
    behaviors = ET.parse(t.map_dir / GAMEDATA / "BehaviorData.xml").getroot()
    response = behaviors.find(f"CBehaviorBuff[@id='{FRIENDLY_FIRE_BEHAVIOR}']/DamageResponse")
    if response is None:
        fail(f"missing {FRIENDLY_FIRE_BEHAVIOR} damage response")
    wanted = {"Chance": "1", "Location": "Attacker", "ModifyFraction": "0", "TargetFilters": "-;Neutral,Enemy"}
    for key, value in wanted.items():
        if response.get(key) != value:
            fail(f"{FRIENDLY_FIRE_BEHAVIOR} DamageResponse {key} must be {value}")
    units = {unit.get("id"): unit for unit in ET.fromstring(t.unit).iter("CUnit")}
    for unit_id in HERO_UNITS:
        links = [element.get("Link") for element in units[unit_id].findall("BehaviorArray")]
        if FRIENDLY_FIRE_BEHAVIOR not in links:
            fail(f"{unit_id} missing BehaviorArray link: {FRIENDLY_FIRE_BEHAVIOR}")


def _check_effect_handler(t: Texts) -> None:
    # Shot text comes from the fired weapon effect, never from the press.
    if t.combined.count("gf_UiFloaterShow(lp_player, lv_kind);") != 1 or "gf_TpsShotFired(lv_player" not in t.handler:
        fail("shot text must be created once, from the weapon effect event")
    if "gt_CombatAttackEffect_Func" not in t.handler or "gf_AnimAttackStart" not in t.handler:
        fail("effect handler must start the attack animation")
    if "EventPlayerEffectUsedUnit(c_effectUnitCaster)" not in t.handler:
        fail("effect handler must read the effect caster")
    if t.combined.count("TriggerAddEventPlayerEffectUsed(gt_CombatAttackEffect") != HANDLED_EFFECTS:
        fail("effect handler must register the three hero weapon effects and the air shot")


def _check_pick(t: Texts) -> None:
    # The TPS pick uses the generated hit volumes, without a margin (R-TPS-84).
    for problem in check_hit_volumes(t.map_dir):
        fail(problem)
    # The camera heights come from the same JSON (R-TPS-90).
    for problem in check_camera_heights(t.map_dir):
        fail(problem)
    if "c_unitPropRadius" in t.aim or "c_SCOBA_CLICK_MARGIN" in t.aim:
        fail("the TPS pick must use the hit volumes, not the unit radius and a margin")
    if "gf_HvRayUnit(" not in t.aim:
        fail("the TPS pick must test the ray against the hit volumes")
