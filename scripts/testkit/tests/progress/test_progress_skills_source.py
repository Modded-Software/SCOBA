"""Host tests for the progression profile: the map code the `skills` group's checks stand on."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from testkit.galaxy_source import body as _body
from testkit.galaxy_source import constant as _constant
from testkit.galaxy_source import read as _read
from testkit.profiles.progress import progress_skills as skills

ROOT = Path(__file__).resolve().parents[4]
APP = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app"
HARNESS = ROOT / "scripts" / "testkit" / "galaxy" / "progress" / "progress_skills.galaxy"


def _table() -> list[str]:
    """The abilities of the skill table, in panel order."""
    body = _body(_read(APP / "systems" / "progress" / "skills.galaxy"), "void gf_InitializeAbilitiesButtons ()")
    return re.findall(r'gf_AddAbilitiesButton\("(\w+)"', body)


def _app_files() -> list[Path]:
    return sorted(APP.rglob("*.galaxy"))


class SkillsSourceTests(unittest.TestCase):
    """The values the checks hold are the map's, and the map has one table, one pick and one unit path."""

    def test_constants_are_the_maps(self) -> None:
        core = _read(APP / "core" / "skills.galaxy")
        self.assertEqual(int(_constant(core, "int", "c_SKILL_TREES")), skills.TREES)
        self.assertEqual(int(_constant(core, "int", "c_SKILL_ULT_NEED")), skills.ULT_NEED)
        self.assertEqual(len(_table()), skills.SKILLS)
        self.assertEqual(
            _constant(_read(APP / "core" / "roster.galaxy"), "string", "c_ROSTER_TERRAN_HERO"), skills.HERO
        )

    def test_harness_places_are_the_checks(self) -> None:
        text = _read(HARNESS)
        names = {
            "A": "c_PGK_A",
            "B": "c_PGK_B",
            "Other": "c_PGK_OTHER",
            "Next": "c_PGK_NEXT",
            "Ult": "c_PGK_ULT",
            "UltOther": "c_PGK_ULT_OTHER",
        }
        for key, name in names.items():
            self.assertEqual(int(_constant(text, "int", name)), skills.PLACES[key], key)

    def test_places_are_what_the_scenarios_say(self) -> None:
        row = {key: place // skills.TREES for key, place in skills.PLACES.items()}
        tree = {key: place % skills.TREES for key, place in skills.PLACES.items()}
        ult_row = int(_constant(_read(APP / "core" / "skills.galaxy"), "int", "c_SKILL_ULT_ROW"))
        # A and Other: one row, two trees. B and Next: the next row.
        self.assertEqual((row["A"], row["Other"], row["B"], row["Next"]), (0, 0, 1, 1))
        self.assertNotEqual(tree["A"], tree["Other"])
        self.assertEqual((row["Ult"], row["UltOther"]), (ult_row, ult_row))
        self.assertEqual(tree["Ult"], tree["A"])
        self.assertNotEqual(tree["UltOther"], tree["A"])
        self.assertEqual(len(set(_table())), skills.SKILLS)

    def test_harness_pick_lists_are_the_checks(self) -> None:
        text = _read(HARNESS)
        ult = _body(text, "void gf_PgkUlt ()")
        lists = re.findall(r'gf_PgkPicks\(1, "([\d ]+)"\)', ult)
        self.assertEqual(lists, ["1 5 9 13 17", "0 5 10 15 16", "20 21 22 23", "1 5 8 12 17"])
        trees = [[int(word) % skills.TREES for word in picks.split()] for picks in lists]
        rows = [[int(word) // skills.TREES for word in picks.split()] for picks in lists]
        for index in (0, 1, 3):
            self.assertEqual(rows[index], [0, 1, 2, 3, 4])
        self.assertEqual(set(trees[0]), {skills.PLACES["A"] % skills.TREES})
        # The spread: no tree with three, before and after the fifth pick.
        self.assertLess(max(trees[1].count(tree) for tree in range(skills.TREES)), skills.ULT_NEED)
        # The edge: three with the fifth pick, two before it.
        self.assertEqual(trees[3].count(1), skills.ULT_NEED)
        self.assertEqual(trees[3][:4].count(1), skills.ULT_NEED - 1)
        # Each has a point left for the ultimate: no refusal is for a lack of points.
        self.assertEqual(ult.count("gv_availableAbilityPoints[1] = 6;"), 3)

    def test_table_is_stated_once(self) -> None:
        # R-PROG-62. Negative: no other map file adds a skill or writes what a player learned.
        for path in _app_files():
            if path == APP / "systems" / "progress" / "skills.galaxy":
                continue
            text = _read(path)
            self.assertNotIn("gf_AddAbilitiesButton(", text, path.name)
            self.assertIsNone(re.search(r"gv_skill(Learned|Open)\[[^;]*\]\s*=[^=]", text), path.name)

    def test_click_and_load_use_the_one_pick(self) -> None:
        panel = _read(APP / "ui" / "abilities_dialog_update.galaxy")
        self.assertIn(
            "gf_AbilityLearn(lv_localPlayer, lv_iButton)",
            _body(panel, "bool gt_AbilitiesSelectionDialogCallback_Func ("),
        )
        self.assertIn(
            "gf_AbilityLearn(",
            _body(_read(APP / "systems" / "progress" / "hero_save.galaxy"), "bool gf_HeroSaveLoad ("),
        )

    def test_unit_paths_use_the_one_apply(self) -> None:
        back = _read(APP / "systems" / "hero_return.galaxy")
        self.assertIn("gf_SkillsApply(c_SKILL_NO_PLAYER, lp_hero);", _body(back, "void gf_HeroAbilitiesDefault ("))
        self.assertIn("gf_SkillsApply(lp_player, lv_new);", _body(back, "unit gf_HeroReturn ("))
        switch = _read(APP / "systems" / "hero_switch.galaxy")
        self.assertIn("gf_SkillsApply(lp_player, lp_hero);", _body(switch, "void gf_HeroBindPlayer ("))
        # Negative: a skill's ability is turned on or off in one function only.
        table = set(_table())
        for path in _app_files():
            for name in re.findall(r'UnitAbility(?:Enable|Show)\(\w+, "(\w+)"', _read(path)):
                self.assertNotIn(name, table, path.name)


if __name__ == "__main__":
    unittest.main()
