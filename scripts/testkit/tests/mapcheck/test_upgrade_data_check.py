"""Host tests for the hero upgrade data build check
(mapgen/checks/upgrade_data; REQ-UPGRADES 3.3 to 3.7)."""

from __future__ import annotations

import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from mapgen.checks import upgrade_data as check
from mapgen.checks.report import GAMEDATA, catalog, entry

ROOT = Path(__file__).resolve().parents[4]
SRC_MAP = ROOT / "src" / "SCOBA.SC2Map"
DATA_FILES = (
    "UpgradeData.xml",
    "UnitData.xml",
    "EffectData.xml",
    "BehaviorData.xml",
    "MoverData.xml",
    "AbilData.xml",
    "ButtonData.xml",
    "ActorData.xml",
)
SCRIPT_FILES = (check.CORE, check.TABLE, check.GRENADE, check.ANGEL, check.CARD_UI, check.SKILLS)


def _copy(tmp: str) -> Path:
    """The files the check reads, as the map holds them."""
    root = Path(tmp) / "map"
    for rel in [GAMEDATA / name for name in DATA_FILES] + list(SCRIPT_FILES):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SRC_MAP / rel, root / rel)
    return root


class EditCount(AssertionError):
    def __init__(self, name: str, old: str, count: int) -> None:
        super().__init__(f"{name}: '{old}' is there {count} times, want 1")


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise EditCount(path.name, old, text.count(old))
    path.write_text(text.replace(old, new), encoding="utf-8")


class UpgradeDataTest(unittest.TestCase):
    def problems(self, rel: Path, old: str, new: str) -> list[str]:
        """The faults of the map with one edit."""
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            _edit(root / rel, old, new)
            return check.check(root)

    def data(self, name: str, old: str, new: str) -> list[str]:
        return self.problems(GAMEDATA / name, old, new)

    def fails(self, problems: list[str], *words: str) -> None:
        self.assertTrue(any(all(word in p for word in words) for p in problems), f"no fault with {words}: {problems}")

    def test_source_map_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(check.check(_copy(tmp)), [])

    def test_missing_script_file_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            (root / check.GRENADE).unlink()
            self.assertEqual(check.check(root), [f"upgrade data: missing {check.GRENADE}"])

    def test_constant(self) -> None:
        text = 'const string c_A = "Tosh";\nconst fixed c_B = 1.75;      // note\nconst int c_AB = 3;\n'
        self.assertEqual(check.constant(text, "c_A"), "Tosh")
        self.assertEqual(check.constant(text, "c_B"), "1.75")
        # Negative: a longer name is not that constant, a missing one is none.
        self.assertEqual(check.constant(text, "c_AB"), "3")
        self.assertIsNone(check.constant(text, "c_C"))

    def test_energy_costs_by_row(self) -> None:
        # R-PROG-80: every skill costs energy, by row; an ultimate 75.
        costs, problems = check.energy_costs(SRC_MAP, catalog(SRC_MAP, "AbilData.xml"))
        self.assertEqual(problems, [])
        self.assertEqual(len(costs), 24)
        skills = check.SKILL_RE.findall((SRC_MAP / check.SKILLS).read_text(encoding="utf-8"))
        by_row = (15, 25, 35, 45, 55, 75)
        for slot, abil in enumerate(skills):
            self.assertEqual(costs[abil], by_row[slot // 4], abil)

    def test_skill_without_energy_cost_fails(self) -> None:
        # Negative: a skill with no Cost index 0 energy in the map data.
        problems = self.data(
            "AbilData.xml",
            '<Vital index="Energy" value="35"/>\n            <Cooldown Link="Abil/SpectreShield"',
            '<Cooldown Link="Abil/SpectreShield"',
        )
        self.fails(problems, "SpectreShield", "no energy cost")

    # Engine upgrades against the rows.
    def test_max_level_differs_from_the_ranks(self) -> None:
        self.fails(
            self.problems(check.TABLE, 'combatshield-color.dds", 7, 5)', 'combatshield-color.dds", 6, 5)'),
            "SCOBAUpgArmor",
            "MaxLevel 7",
            "6 ranks",
        )

    def test_upgrade_missing_in_the_data(self) -> None:
        self.fails(
            self.data("UpgradeData.xml", '<CUpgrade id="SCOBAUpgAmmo">', '<CUpgrade id="SCOBAUpgAmmoX">'),
            "lacks SCOBAUpgAmmo",
        )

    def test_upgrade_of_no_row(self) -> None:
        self.fails(
            self.data("UpgradeData.xml", '<CUpgrade id="SCOBAUpgAmmo">', '<CUpgrade id="SCOBAUpgAmmoX">'),
            "SCOBAUpgAmmoX",
            "no hero row",
        )

    def test_upgrade_for_another_body(self) -> None:
        problems = self.data(
            "UpgradeData.xml",
            '<MaxLevel value="21"/>\n        <AffectedUnitArray value="ToshSCOBA"/>\n'
            '        <EffectArray Reference="Effect,ToshU',
            '<MaxLevel value="21"/>\n        <AffectedUnitArray value="KerriganSCOBA"/>\n'
            '        <EffectArray Reference="Effect,ToshU',
        )
        self.fails(problems, "SCOBAUpgAmmo", "KerriganSCOBA", "commander")

    def test_ammunition_left_at_seven_levels(self) -> None:
        # Operator 2026-12-09: Ammunition has 21 ranks; the data at 7 fails.
        self.fails(
            self.data("UpgradeData.xml", '<MaxLevel value="21"/>', '<MaxLevel value="7"/>'),
            "SCOBAUpgAmmo",
            "MaxLevel 7",
            "21 ranks",
        )

    def test_row_names_an_unknown_constant(self) -> None:
        self.fails(
            self.problems(check.TABLE, "c_UPG_TECH_AMMO);", "c_UPG_TECH_NONE);"), "Ammunition", "c_UPG_TECH_NONE"
        )

    # Passives.
    def test_armor_step_differs_from_the_row_text(self) -> None:
        self.fails(
            self.data("UpgradeData.xml", 'ModifyFraction" Value="0.05"', 'ModifyFraction" Value="0.1"'),
            "SCOBAUpgArmor",
            "0.05",
        )

    def test_armor_buff_not_neutral_at_level_0(self) -> None:
        self.fails(
            self.data(
                "BehaviorData.xml", 'Location="Defender" ModifyFraction="1"', 'Location="Defender" ModifyFraction="0.9"'
            ),
            "buff SCOBAUpgArmor",
        )

    def test_armor_buff_not_on_tosh(self) -> None:
        self.fails(self.data("UnitData.xml", '<BehaviorArray Link="SCOBAUpgArmor"/>', ""), "ToshSCOBA lacks the buff")

    def test_energy_entry_wrong_value(self) -> None:
        self.fails(
            self.data(
                "UpgradeData.xml",
                'Abil,VoodooShield,Cost[0].Vital[Energy]" Value="0.75"',
                'Abil,VoodooShield,Cost[0].Vital[Energy]" Value="3"',
            ),
            "VoodooShield",
            "want",
        )

    def test_energy_entry_missing(self) -> None:
        self.fails(
            self.data("UpgradeData.xml", "Abil,BansheeCloak,Cost[0]", "Abil,BansheeCloakX,Cost[0]"),
            "lacks Abil,BansheeCloak,",
        )

    def test_energy_entry_unknown(self) -> None:
        self.fails(
            self.data("UpgradeData.xml", "Abil,BansheeCloak,Cost[0]", "Abil,BansheeCloakX,Cost[0]"),
            "BansheeCloakX",
            "no skill's energy cost",
        )

    def test_ammo_step(self) -> None:
        self.fails(
            self.data("UpgradeData.xml", 'Effect,ToshU,Amount" Value="1"', 'Effect,ToshU,Amount" Value="2"'),
            "SCOBAUpgAmmo",
            "add 1",
        )

    # Grenades.
    def test_radius_differs_from_the_script(self) -> None:
        self.fails(
            self.problems(check.GRENADE, "c_GRENADE_RADIUS_0 = 1.75;", "c_GRENADE_RADIUS_0 = 2.0;"),
            "SCOBAGrenadeStunSearch",
            "radius 2.0",
        )

    def test_radius_step_differs(self) -> None:
        self.fails(
            self.problems(check.GRENADE, "c_GRENADE_RADIUS_STEP = 0.25;", "c_GRENADE_RADIUS_STEP = 0.5;"),
            "SCOBAUpgGrenadeBlast",
            "a level",
        )

    def test_stun_time_differs(self) -> None:
        self.fails(
            self.data(
                "BehaviorData.xml",
                '<Duration value="0.5"/>\n        <Modification>\n            <StateFlags index="Stun"',
                '<Duration value="1"/>\n        <Modification>\n            <StateFlags index="Stun"',
            ),
            "SCOBAGrenadeStun lasts 1",
        )

    def test_blast_amount_differs(self) -> None:
        self.fails(
            self.problems(check.GRENADE, "c_GRENADE_BLAST_0 = 10;", "c_GRENADE_BLAST_0 = 20;"),
            "SCOBAGrenadeBlastDamage Amount is 10",
        )

    def test_burn_is_counted_a_second(self) -> None:
        # 2 a second in the script is 1 a half second in the data.
        self.fails(
            self.problems(check.GRENADE, "c_GRENADE_BURN_0 = 2;", "c_GRENADE_BURN_0 = 4;"),
            "SCOBAGrenadeBurnDamage Amount is 1",
            "2.0",
        )

    def test_burn_step_differs(self) -> None:
        self.fails(
            self.data(
                "UpgradeData.xml",
                'Effect,SCOBAGrenadeBurnDamage,Amount" Value="1"',
                'Effect,SCOBAGrenadeBurnDamage,Amount" Value="2"',
            ),
            "SCOBAUpgGrenadeBurn",
            "a level",
        )

    def test_burn_time(self) -> None:
        self.fails(
            self.data(
                "EffectData.xml",
                '<PeriodCount value="10"/>\n        <PeriodicPeriodArray value="0.5"/>\n'
                '        <PeriodicEffectArray value="SCOBAGrenadeBurnSearch"/>',
                '<PeriodCount value="8"/>\n        <PeriodicPeriodArray value="0.5"/>\n'
                '        <PeriodicEffectArray value="SCOBAGrenadeBurnSearch"/>',
            ),
            "burns 4.0 s",
        )

    def test_friendly_fire(self) -> None:
        for word in ("Player", "Ally", "Neutral", "Self"):
            old = (
                '<SearchFilters value="-;Self,Player,Ally,Neutral,Missile,Destructible,Stasis,Dead,Hidden,'
                'Invulnerable"/>\n        <AreaArray Radius="1.75" Effect="SCOBAGrenadeBlastDamage"/>'
            )
            self.fails(
                self.data("EffectData.xml", old, old.replace(word + ",", "")),
                "SCOBAGrenadeBlastSearch",
                f"exclude {word}",
            )

    def test_stun_on_a_structure(self) -> None:
        self.fails(
            self.data("EffectData.xml", "Ally,Neutral,Structure,Missile", "Ally,Neutral,Missile"),
            "SCOBAGrenadeStunSearch",
            "Structure",
        )

    def test_armor_taken_off_the_damage(self) -> None:
        self.fails(
            self.data(
                "EffectData.xml",
                '<Amount value="10"/>\n        <ArmorReduction value="0"/>',
                '<Amount value="10"/>\n        <ArmorReduction value="1"/>',
            ),
            "SCOBAGrenadeBlastDamage",
            "no armor",
        )

    def test_launch_the_script_does_not_throw(self) -> None:
        self.fails(
            self.problems(check.GRENADE, 'return "SCOBAGrenadeBurnLaunch";', 'return "SCOBAGrenadeBurn";'),
            "throws no SCOBAGrenadeBurnLaunch",
        )

    def test_launch_with_no_mover(self) -> None:
        self.fails(
            self.data("MoverData.xml", '<CMoverMissile id="SCOBAGrenade">', '<CMoverMissile id="SCOBAGrenadeX">'),
            "SCOBAGrenadeStunLaunch",
            "mover",
        )

    # Guardian Angel and the full ability lists.
    def test_medivac_as_a_child(self) -> None:
        self.fails(
            self.data(
                "UnitData.xml", '<CUnit id="SCOBAAngelMedivac">', '<CUnit id="SCOBAAngelMedivac" parent="Medivac">'
            ),
            "SCOBAAngelMedivac",
            "no parent",
        )

    def test_medivac_can_load(self) -> None:
        self.fails(
            self.data(
                "UnitData.xml",
                '<AbilArray Link="SCOBAAngelDrop"/>',
                '<AbilArray Link="MedivacTransport"/>\n        <AbilArray Link="SCOBAAngelDrop"/>',
            ),
            "SCOBAAngelMedivac lists",
            "MedivacTransport",
        )

    def test_medivac_missing(self) -> None:
        self.fails(
            self.problems(check.ANGEL, 'c_ANGEL_UNIT = "SCOBAAngelMedivac";', 'c_ANGEL_UNIT = "SCOBAAngel";'),
            "lacks the unit 'SCOBAAngel'",
        )

    def test_drop_ability_missing(self) -> None:
        self.fails(
            self.data(
                "AbilData.xml", '<CAbilEffectInstant id="SCOBAAngelDrop">', '<CAbilEffectInstant id="SCOBAAngelDropX">'
            ),
            "AbilData.xml lacks",
            "SCOBAAngelDrop",
        )

    def test_drop_ability_on_a_hero(self) -> None:
        problems = self.data(
            "UnitData.xml",
            '<CUnit id="ToshSCOBA" parent="Tosh">',
            '<CUnit id="ToshSCOBA" parent="Tosh">\n        <AbilArray Link="SCOBAAngelDrop"/>',
        )
        self.fails(problems, "ToshSCOBA lists SCOBAAngelDrop")
        self.fails(problems, "ToshSCOBA adds abilities")

    def test_one_more_ability_on_the_stock_hero(self) -> None:
        problems = self.data(
            "UnitData.xml", '<CUnit id="Tosh">', '<CUnit id="Tosh">\n        <AbilArray Link="Extra"/>'
        )
        self.fails(problems, "Tosh holds 33 abilities")

    def test_an_indexed_entry_takes_a_stock_place(self) -> None:
        # Negative: an entry with an index replaces, it does not add.
        hero_rows = (
            '<AbilArray index="3" Link="heal"/>\n'
            '        <AbilArray index="4" Link="GuardianShield"/>\n'
            '        <AbilArray index="5" Link="InvulnerabilityShield"/>\n'
            '        <AbilArray index="6" Link="NanoRepair"/>'
        )
        problems = self.data("UnitData.xml", hero_rows, '<AbilArray index="2" Link="attack"/>\n        ' + hero_rows)
        self.assertEqual(problems, [])

    def test_the_hero_lists_as_the_game_holds_them(self) -> None:
        # The fact R-UPG-17 stands on: both heroes are at the engine's
        # limit. Kerrigan has MindBlast in place of PoisonNova (operator
        # 2026-12-02; no PoisonNova since 2026-11-22).
        units = catalog(SRC_MAP, "UnitData.xml")
        counts = {
            unit_id: check.ability_count(entry(units, "CUnit", unit_id), stock)
            for unit_id, stock in check.STOCK_ABILITIES.items()
        }
        self.assertEqual(counts, {"Tosh": check.ABILITY_LIMIT, "Kerrigan": check.ABILITY_LIMIT})

    def test_one_more_ability_on_kerrigan(self) -> None:
        # Negative: Kerrigan has no free place left.
        problems = self.data(
            "UnitData.xml", '<CUnit id="Kerrigan">', '<CUnit id="Kerrigan">\n        <AbilArray Link="Extra"/>'
        )
        self.fails(problems, "Kerrigan holds 33 abilities")

    def test_ability_count(self) -> None:
        unit = ET.fromstring('<CUnit><AbilArray index="1" Link="a"/><AbilArray Link="b"/><AbilArray Link="c"/></CUnit>')
        self.assertEqual(check.ability_count(unit, 3), 5)
        # An index past the stock list makes the list longer.
        self.assertEqual(check.ability_count(unit, 1), 4)
        self.assertEqual(check.ability_count(None, 3), 3)


if __name__ == "__main__":
    unittest.main()
