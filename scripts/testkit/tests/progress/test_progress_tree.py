"""Host tests for the progression profile: the `tree` group's checks, and the data they read."""

from __future__ import annotations

import re
import unittest

from project_root import project_root
from testkit.bank import BankSection, BankValue
from testkit.checks import Checks
from testkit.profiles.progress import progress_tree as tree
from testkit.profiles.progress import spec as progress
from testkit.tests.textmatch import must_search

MAP = project_root() / "src" / "SCOBA.SC2Map"
HARNESS = project_root() / "scripts" / "testkit" / "galaxy" / "progress" / "progress_tree.galaxy"
SKILLS = MAP / "scripts" / "app" / "systems" / "progress" / "skills.galaxy"
CORE = MAP / "scripts" / "app" / "core" / "skills.galaxy"
BUTTONS = MAP / "Base.SC2Data" / "GameData" / "ButtonData.xml"
BEHAVIORS = MAP / "Base.SC2Data" / "GameData" / "BehaviorData.xml"
STRINGS = MAP / "enUS.SC2Data" / "LocalizedData" / "GameStrings.txt"
HOTKEYS = MAP / "enUS.SC2Data" / "LocalizedData" / "GameHotkeys.txt"
UNITS = MAP / "Base.SC2Data" / "GameData" / "UnitData.xml"


def order_section(**changes: BankValue) -> BankSection:
    out: BankSection = {f"off{row}": name for row, name in enumerate(tree.OFFENSIVE)}
    out.update({f"{key}Abil": name for key, name in tree.ABILS.items()})
    out.update({f"{key}Icon": icon for key, icon in tree.ICONS.items()})
    out.update({f"{key}Card": icon for key, icon in tree.ICONS.items()})
    out.update(berserkName=tree.BERSERK_NAME_KEY, implFirst=0, mindFirst=0, made=5, order="2 6 10 14 18", tree2=5)
    out.update(t0FrenzyOpen=True, t0FrenzyGray=False, t0FrenzyButton=True)
    out.update(t0ImplOpen=False, t0ImplGray=True, t0ImplButton=False, t0ImplAbil=False)
    for t in ("endFrenzy", "endIrr", "endMind", "endStorm", "endImpl"):
        out.update({f"{t}Learned": True, f"{t}Abil": True, f"{t}Gray": False})
    for hero in tree.HEROES:
        for row, col in enumerate(tree.OFFENSIVE_COLUMNS):
            out.update({f"{hero}{row}Found": 1, f"{hero}{row}Row": "2", f"{hero}{row}Col": str(col)})
    for row, key in enumerate(tree.OFFENSIVE_KEYS):
        out.update({f"hk{row}": key, f"hkKey{row}": f"Button/Hotkey/{row}"})
    out.update(changes)
    return out


def berserk_section(**changes: BankValue) -> BankSection:
    out: BankSection = {
        "made": 5,
        "heroAbil": True,
        "castIssued": True,
        "energy0": 100000,
        "energy1": 45400,
        "buff1": 1,
        "buff2": 0,
        "left1000": 13500,
        "buffEnd1": 1,
        "buffEnd2": 0,
        "t1StartLife1000": 400000,
        "t1EndLife1000": 337000,
        "t2StartLife1000": 400000,
        "t2EndLife1000": 364000,
        "hit1Count": 7,
        "hit1First1000": 9000,
        "hit1Sum1000": 63000,
        "hit2Count": 6,
        "hit2First1000": 6000,
        "hit2Sum1000": 36000,
    }
    out.update(changes)
    return out


def run(order: BankSection | None = None, berserk: BankSection | None = None) -> int:
    order_changes: BankSection = {} if order is None else order
    berserk_changes: BankSection = {} if berserk is None else berserk
    checks = Checks({tree.S_ORDER: order_section(**order_changes), tree.S_BERSERK: berserk_section(**berserk_changes)})
    tree.check_tree(checks)
    return checks.failures


class TreeChecks(unittest.TestCase):
    def test_pass(self) -> None:
        self.assertEqual(run(), 0)

    def test_missing_fails(self) -> None:
        checks = Checks({})
        tree.check_tree(checks)
        self.assertGreater(checks.failures, 0)

    def test_old_order_fails(self) -> None:
        self.assertEqual(run(order={"off0": "MindBlast"}), 1)
        self.assertEqual(run(order={"off4": "HydraliskFrenzy"}), 1)

    def test_row_skipped_fails(self) -> None:
        self.assertEqual(run(order={"implFirst": 1}), 1)
        self.assertEqual(run(order={"mindFirst": 1}), 1)

    def test_closed_not_gray_fails(self) -> None:
        self.assertEqual(run(order={"t0ImplGray": False}), 1)

    def test_old_icon_fails(self) -> None:
        old = "Assets\\Textures\\btn-ability-protoss-shieldbattery-color.dds"
        self.assertEqual(run(order={"guardianIcon": old}), 1)
        self.assertEqual(run(order={"stunCard": old}), 1)

    def test_old_irradiate_icon_fails(self) -> None:
        self.assertEqual(run(order={"irradiateIcon": "Assets\\Textures\\btn-unit-terran-shredderirradiate.dds"}), 1)

    def test_old_slot_fails(self) -> None:
        # Mind Blast back in slot 1 beside Frenzy: its column and the distinct check.
        self.assertEqual(run(order={"t2Col": "0"}), 2)
        self.assertEqual(run(order={"k1Found": 0}), 1)

    def test_old_key_fails(self) -> None:
        # Mind Blast keeps Q: Frenzy's key twice.
        self.assertEqual(run(order={"hk2": "Q"}), 2)

    def test_no_gain_fails(self) -> None:
        self.assertEqual(run(berserk={"hit1First1000": 6000, "hit1Sum1000": 42000}), 2)

    def test_double_gain_fails(self) -> None:
        self.assertEqual(run(berserk={"hit1First1000": 12000}), 1)

    def test_one_more_shot_passes(self) -> None:
        # The case of run 20261202-155925: 7 buffed shots against 6 plain ones.
        self.assertEqual(run(berserk={"hit1Count": 7, "hit2Count": 6}), 0)

    def test_too_few_hits_fails(self) -> None:
        self.assertEqual(run(berserk={"hit2Count": 2, "hit2Sum1000": 12000}), 1)

    def test_no_life_lost_fails(self) -> None:
        self.assertEqual(run(berserk={"t2EndLife1000": 400000}), 1)

    def test_wrapped_life_fails(self) -> None:
        self.assertGreater(run(berserk={"t2StartLife1000": -151694}), 0)

    def test_buff_on_twin_fails(self) -> None:
        self.assertEqual(run(berserk={"buff2": 1}), 1)

    def test_endless_buff_fails(self) -> None:
        self.assertEqual(run(berserk={"left1000": 0}), 1)

    def test_no_cost_fails(self) -> None:
        self.assertEqual(run(berserk={"energy1": 100000}), 1)


class TreeData(unittest.TestCase):
    def test_registered(self) -> None:
        self.assertIn("tree", progress.GROUPS)
        self.assertIs(progress.CHECKS["tree"], tree.check_tree)
        self.assertIn(HARNESS, progress.HARNESS_FILES)

    def test_offensive_rows_in_the_table(self) -> None:
        rows = re.findall(r'gf_AddAbilitiesButton\("(\w+)"', SKILLS.read_text(encoding="utf-8"))
        self.assertEqual(tuple(rows[i] for i in tree.OFFENSIVE_SLOTS), tree.OFFENSIVE)
        self.assertEqual(len(rows), 24)

    def test_icons_on_panel_and_card(self) -> None:
        core = CORE.read_text(encoding="utf-8")
        buttons = BUTTONS.read_text(encoding="utf-8")
        for key, icon in tree.ICONS.items():
            galaxy = icon.replace("\\", "\\\\")
            self.assertIn(f'c_SKILL_ICON_{key.upper()} = "{galaxy}";', core)
        for key in tree.CARD_OVERRIDES:
            block = must_search(rf'<CButton id="{tree.ABILS[key]}">(.*?)</CButton>', buttons, re.DOTALL).group(1)
            self.assertIn(f'<Icon value="{tree.ICONS[key]}"/>', block)
        self.assertNotIn('<CButton id="Irradiate">', buttons)
        self.assertIn("c_SKILL_ICON_IRRADIATE, c_SKILL_ICON_IRRADIATE", SKILLS.read_text(encoding="utf-8"))

    def test_offensive_slots_and_keys(self) -> None:
        units = UNITS.read_text(encoding="utf-8")
        keys = dict(line.split("=", 1) for line in HOTKEYS.read_text(encoding="utf-8").splitlines() if "=" in line)
        faces = ("HydraliskFrenzy", "Irradiate", "MindBlast", "PsiStorm", "Implosion")
        for hero in ("Kerrigan", "Tosh"):
            block = must_search(rf'<CUnit id="{hero}">(.*?)</CUnit>', units, re.DOTALL).group(1)
            for abil, col in zip(tree.OFFENSIVE, tree.OFFENSIVE_COLUMNS, strict=True):
                found = re.findall(rf'AbilCmd="{abil},Execute" Row="(\d)" Column="(\d)"', block)
                self.assertEqual(found, [(str(tree.CARD_ROW), str(col))], f"{hero} {abil}")
        for face, key in zip(faces, tree.OFFENSIVE_KEYS, strict=True):
            self.assertEqual(keys[f"Button/Hotkey/{face}"], key)

    def test_berserk_name_and_buff(self) -> None:
        strings = STRINGS.read_text(encoding="utf-8").splitlines()
        self.assertIn("Button/Name/Frenzy=Berserk", strings)
        self.assertIn("Param/Value/6DFD3775=Berserk Ability", strings)
        self.assertFalse([line for line in strings if line.startswith("Param/Value/6DFD3775=Frenzy")])
        block = must_search(
            r'<CBehaviorBuff id="Frenzy">(.*?)</CBehaviorBuff>', BEHAVIORS.read_text(encoding="utf-8"), re.DOTALL
        )
        fractions = re.findall(r'<DamageDealtFraction index="(\w+)" value="([\d.]+)"/>', block.group(1))
        self.assertEqual(dict(fractions), {"Spell": "0.5", "Melee": "0.5", "Ranged": "0.5", "Splash": "0.5"})
        self.assertIn(f'<Duration value="{int(tree.BUFF_SECONDS)}"/>', block.group(1))

    def test_target_life_matches(self) -> None:
        life = float(must_search(r"c_PGT_LIFE = ([\d.]+);", HARNESS.read_text(encoding="utf-8")).group(1))
        self.assertEqual(life, tree.TARGET_LIFE)


if __name__ == "__main__":
    unittest.main()
