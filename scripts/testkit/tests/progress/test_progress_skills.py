"""Host tests for the progression profile: the `skills` group's checks and the map code they stand on."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from testkit.checks import Checks
from testkit.galaxy_source import body as _body
from testkit.galaxy_source import constant as _constant
from testkit.galaxy_source import read as _read
from testkit.profiles.progress import progress_skills as skills
from testkit.profiles.progress import spec as progress

ROOT = Path(__file__).resolve().parents[4]
APP = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app"
HARNESS = ROOT / "scripts" / "testkit" / "galaxy" / "progress" / "progress_skills.galaxy"
OPEN, CLOSED, LEARNED = skills.OPEN, skills.CLOSED, skills.LEARNED
PICKED_A = {"Picks": 1, "KeyColumn": 2, "On": 1, "Order": "1", "Tree1": 1, "A": LEARNED, "Other": CLOSED,
            "B": OPEN, "Next": OPEN}
PICKED_OTHER = {"Picks": 1, "KeyColumn": 2, "On": 1, "Order": "2", "Tree2": 1, "Other": LEARNED, "A": CLOSED,
                "B": OPEN, "Next": OPEN}


def seat(t: str, player: int, **changes) -> dict:
    """One gf_PgkRow. With no change: a seat as in a first game, with no point."""
    row = {key: 0 for key in skills.COUNTS}
    row.update({"KeyColumn": 1, "Order": "", "A": OPEN, "Other": OPEN, "B": CLOSED, "Next": CLOSED, "Ult": CLOSED,
                "UltOther": CLOSED})
    row.update(changes)
    k = f"{t}P{player}"
    out = {}
    for key, value in row.items():
        if key in skills.PLACES:
            out.update({f"{k}{key}{flag}": got for flag, got in zip(skills.FLAGS, value)})
        else:
            out[f"{k}{key}"] = value
    return out


def unit(t: str, on: tuple[str, ...] = (), hero_type: str = skills.HERO, has: tuple[str, ...] = skills.UNIT_SKILLS) -> dict:
    """One gf_PgkUnitRow."""
    out = {f"{t}Type": hero_type, f"{t}On": len(on)}
    for key in skills.UNIT_SKILLS:
        out[f"{t}{key}Has"] = key in has
        out[f"{t}{key}Abil"] = key in on
    return out


def build(*parts: dict, **changes) -> dict:
    section: dict = {}
    for part in parts:
        section.update(part)
    section.update(changes)
    return section


def seats_section(**changes) -> dict:
    return build({"hero2Valid": True, "p1A": True, "p2Other": True, "p1B": True, "p2Next": True},
                 unit("hero1"), unit("hero2"), seat("t0", 1, Points=2), seat("t0", 2, Points=2),
                 seat("a", 1, Points=1, **PICKED_A), seat("a", 2, Points=2),
                 seat("other", 1, Points=1, **PICKED_A), seat("other", 2, Points=1, **PICKED_OTHER),
                 seat("end", 1, Picks=2, KeyColumn=3, On=2, Order="1 5", Tree1=2, A=LEARNED, B=LEARNED,
                      Other=CLOSED),
                 seat("end", 2, Picks=2, KeyColumn=3, On=2, Order="2 4", Tree0=1, Tree2=1, Other=LEARNED,
                      Next=LEARNED, A=CLOSED), **changes)


def unit_section(**changes) -> dict:
    return build({"hero2Valid": True, "p1Made": 2, "p2Made": 2, "switched": True, "back": True, "returned": True,
                  "returns0": 0, "returns1": 1},
                 unit("fresh", skills.UNIT_SKILLS), unit("one", ("A", "B")), unit("two", ("Other", "Next")),
                 unit("nobody"), unit("noSeat"), unit("kerrigan", ("A", "B"), skills.BODY, ("A", "B")),
                 unit("tosh", ("A", "B")), unit("before", ("Other", "Next")), unit("returned", ("Other", "Next")),
                 unit("bound", ("Other", "Next")), **changes)


def refuse_section(**changes) -> dict:
    return build({"hero2Valid": True, "skills": 24, "a": True, "noPoint": False},
                 {key: False for key in skills.REFUSED},
                 seat("t0", 1, Points=3), seat("t0", 2, Points=1), seat("a", 1, Points=2, **PICKED_A),
                 seat("refused", 1, Points=2, Refused=6, **PICKED_A),
                 seat("noPoint", 1, Points=0, Refused=7, **PICKED_A), seat("end", 2, Points=1), **changes)


def ult_section(**changes) -> dict:
    tree = {"Picks": 5, "KeyColumn": 6, "On": 5, "Order": "1 5 9 13 17", "Tree1": 5, "A": LEARNED, "B": LEARNED,
            "Other": CLOSED}
    spread = {"Points": 1, "Picks": 5, "KeyColumn": 6, "On": 5, "Order": "0 5 10 15 16", "Tree0": 2, "Tree1": 1,
              "Tree2": 1, "Tree3": 1, "A": CLOSED, "B": LEARNED, "Other": CLOSED}
    return build({"treeMade": 5, "ultOther": False, "ult": True, "spreadMade": 5, "spreadUlts": 0, "edgeMade": 5,
                  "edgeUlt": False},
                 seat("tree", 1, Points=1, Ult=OPEN, **tree),
                 seat("ult", 1, Refused=1, Ult=LEARNED, **{**tree, "Picks": 6, "KeyColumn": 7, "On": 6,
                                                         "Order": "1 5 9 13 17 21", "Tree1": 6}),
                 seat("spread", 1, **spread), seat("spreadEnd", 1, Refused=4, **spread),
                 seat("edge", 1, Points=1, Picks=5, KeyColumn=6, On=5, Order="1 5 8 12 17", Tree0=2, Tree1=3,
                      A=LEARNED, B=LEARNED, Other=CLOSED), **changes)


class Scenario(unittest.TestCase):
    section = ""

    def check(self, checks) -> None:
        raise NotImplementedError

    def failures(self, data: dict) -> int:
        checks = Checks({self.section: data})
        self.check(checks)
        return checks.failures


class SkillsSeatsCheckTests(Scenario):
    section = "skills_seats"
    check = staticmethod(skills.check_skills_seats)

    def test_good_run_passes(self):
        self.assertEqual(self.failures(seats_section()), 0)

    def test_pick_that_is_on_the_other_seats_hero_fails(self):
        self.assertGreater(self.failures(seats_section(aP2AAbil=True, aP2On=1)), 0)

    def test_pick_that_is_learned_by_the_other_seat_fails(self):
        self.assertGreater(self.failures(seats_section(aP2ALearned=True)), 0)

    def test_pick_that_closes_the_other_seats_row_fails(self):
        # Before the skills were per player: one table, so seat 2 could not pick in that row.
        section = seats_section(**seat("a", 2, Points=2, A=CLOSED, Other=CLOSED, B=OPEN, Next=OPEN))
        self.assertGreater(self.failures(section), 0)

    def test_pick_that_hides_the_other_seats_button_fails(self):
        self.assertGreater(self.failures(seats_section(aP2OtherButton=False)), 0)

    def test_pick_that_takes_the_other_seats_point_fails(self):
        self.assertGreater(self.failures(seats_section(aP2Points=1)), 0)

    def test_pick_counted_in_the_other_seats_tree_fails(self):
        self.assertGreater(self.failures(seats_section(otherP1Tree2=1)), 0)

    def test_second_seat_that_cannot_pick_fails(self):
        section = seats_section(p2Other=False, **seat("other", 2, Points=2, Refused=1))
        self.assertGreater(self.failures(section), 0)

    def test_learned_skill_that_is_not_on_the_hero_fails(self):
        self.assertGreater(self.failures(seats_section(aP1AAbil=False, aP1On=0)), 0)

    def test_learned_skill_with_its_button_still_shown_fails(self):
        self.assertGreater(self.failures(seats_section(aP1AButton=True)), 0)

    def test_open_skill_with_no_button_fails(self):
        self.assertGreater(self.failures(seats_section(aP1BButton=False)), 0)

    def test_seat_with_a_skill_of_the_other_at_the_end_fails(self):
        self.assertGreater(self.failures(seats_section(endP2AAbil=True, endP2On=3)), 0)

    def test_hero_that_starts_with_a_skill_fails(self):
        self.assertGreater(self.failures(seats_section(**unit("hero2", ("A",)))), 0)

    def test_hero_type_without_the_skill_in_its_data_fails(self):
        # The scenario could not measure the ability.
        self.assertGreater(self.failures(seats_section(hero1AHas=False)), 0)

    def test_no_second_hero_fails(self):
        self.assertGreater(self.failures(seats_section(hero2Valid=False)), 0)

    def test_missing_rows_fail(self):
        self.assertGreater(self.failures({}), 0)


class SkillsUnitCheckTests(Scenario):
    section = "skills_unit"
    check = staticmethod(skills.check_skills_unit)

    def test_good_run_passes(self):
        self.assertEqual(self.failures(unit_section()), 0)

    def test_fresh_unit_is_raw_only(self):
        self.assertEqual(self.failures(unit_section(**unit("fresh"))), 0)

    def test_unit_that_keeps_the_last_seats_skill_fails(self):
        self.assertGreater(self.failures(unit_section(**unit("two", ("A", "Other", "Next")))), 0)

    def test_unit_without_its_seats_skills_fails(self):
        self.assertGreater(self.failures(unit_section(**unit("one"))), 0)

    def test_unit_of_nobody_with_a_skill_fails(self):
        self.assertGreater(self.failures(unit_section(**unit("nobody", ("A",)))), 0)

    def test_no_seat_that_leaves_the_skills_on_fails(self):
        self.assertGreater(self.failures(unit_section(**unit("noSeat", ("A", "B")))), 0)

    def test_skill_outside_the_four_that_is_on_fails(self):
        self.assertGreater(self.failures(unit_section(oneOn=3)), 0)

    def test_body_whose_data_lacks_a_skill_passes(self):
        section = unit_section(**unit("kerrigan", ("A",), skills.BODY, ("A",)))
        self.assertEqual(self.failures(section), 0)

    def test_body_with_no_skill_fails(self):
        self.assertGreater(self.failures(unit_section(**unit("kerrigan", (), skills.BODY, ("A", "B")))), 0)

    def test_body_whose_data_has_none_of_the_skills_fails(self):
        # The switch measured nothing.
        self.assertGreater(self.failures(unit_section(**unit("kerrigan", (), skills.BODY, ()))), 0)

    def test_body_with_a_skill_of_seat_two_fails(self):
        section = unit_section(**unit("kerrigan", ("A", "B", "Other"), skills.BODY))
        self.assertGreater(self.failures(section), 0)

    def test_switch_that_did_not_happen_fails(self):
        self.assertGreater(self.failures(unit_section(switched=False)), 0)
        self.assertGreater(self.failures(unit_section(**unit("kerrigan", ("A", "B")))), 0)

    def test_returned_hero_with_no_skill_fails(self):
        self.assertGreater(self.failures(unit_section(**unit("returned"))), 0)

    def test_returned_hero_with_seat_ones_skills_fails(self):
        self.assertGreater(self.failures(unit_section(**unit("returned", ("A", "B")))), 0)

    def test_bind_that_drops_the_skills_fails(self):
        self.assertGreater(self.failures(unit_section(**unit("bound"))), 0)

    def test_return_that_made_no_fresh_unit_fails(self):
        self.assertGreater(self.failures(unit_section(returned=False)), 0)
        self.assertGreater(self.failures(unit_section(returns1=0)), 0)

    def test_picks_that_were_not_made_fail(self):
        self.assertGreater(self.failures(unit_section(p2Made=1)), 0)

    def test_missing_rows_fail(self):
        self.assertGreater(self.failures({}), 0)


class SkillsRefuseCheckTests(Scenario):
    section = "skills_refuse"
    check = staticmethod(skills.check_skills_refuse)

    def test_good_run_passes(self):
        self.assertEqual(self.failures(refuse_section()), 0)

    def test_each_pick_that_must_be_refused_and_is_made_fails(self):
        for key in skills.REFUSED:
            self.assertGreater(self.failures(refuse_section(**{key: True})), 0, key)

    def test_refused_pick_that_takes_a_point_fails(self):
        self.assertGreater(self.failures(refuse_section(refusedP1Points=1)), 0)

    def test_refused_pick_that_is_learned_fails(self):
        self.assertGreater(self.failures(refuse_section(refusedP1OtherLearned=True)), 0)

    def test_refused_pick_that_is_on_the_hero_fails(self):
        self.assertGreater(self.failures(refuse_section(refusedP1UltAbil=True, refusedP1On=2)), 0)

    def test_refused_pick_in_the_pick_order_fails(self):
        self.assertGreater(self.failures(refuse_section(refusedP1Order="1 2")), 0)

    def test_refusal_that_is_not_counted_fails(self):
        self.assertGreater(self.failures(refuse_section(refusedP1Refused=5)), 0)

    def test_pick_of_no_seat_counted_for_the_seat_fails(self):
        self.assertGreater(self.failures(refuse_section(refusedP1Refused=8)), 0)

    def test_pick_with_no_point_fails(self):
        section = refuse_section(noPoint=True, noPointP1Points=-1, noPointP1Picks=2)
        self.assertGreater(self.failures(section), 0)

    def test_first_pick_that_was_not_made_fails(self):
        self.assertGreater(self.failures(refuse_section(a=False)), 0)

    def test_seat_two_that_lost_its_point_fails(self):
        self.assertGreater(self.failures(refuse_section(endP2Points=0)), 0)

    def test_refusal_counted_for_seat_two_fails(self):
        self.assertGreater(self.failures(refuse_section(endP2Refused=1)), 0)

    def test_other_table_size_fails(self):
        self.assertGreater(self.failures(refuse_section(skills=23)), 0)

    def test_missing_rows_fail(self):
        self.assertGreater(self.failures({}), 0)


class SkillsUltCheckTests(Scenario):
    section = "skills_ult"
    check = staticmethod(skills.check_skills_ult)

    def test_good_run_passes(self):
        self.assertEqual(self.failures(ult_section()), 0)

    def test_ultimate_that_is_not_open_with_five_skills_fails(self):
        self.assertGreater(self.failures(ult_section(ult=False, treeP1UltOpen=False, treeP1UltButton=False)), 0)

    def test_ultimate_of_a_tree_with_no_skill_that_is_open_fails(self):
        self.assertGreater(self.failures(ult_section(treeP1UltOtherOpen=True, treeP1UltOtherButton=True)), 0)

    def test_ultimate_of_a_tree_with_no_skill_that_is_picked_fails(self):
        self.assertGreater(self.failures(ult_section(ultOther=True)), 0)

    def test_learned_ultimate_that_is_not_on_the_hero_fails(self):
        self.assertGreater(self.failures(ult_section(ultP1UltAbil=False, ultP1On=5)), 0)

    def test_ultimate_open_with_no_tree_of_three_fails(self):
        section = ult_section(spreadP1UltOpen=True, spreadP1UltButton=True, spreadEndP1UltOpen=True,
                              spreadEndP1UltButton=True)
        self.assertGreater(self.failures(section), 0)

    def test_ultimate_picked_with_no_tree_of_three_fails(self):
        self.assertGreater(self.failures(ult_section(spreadUlts=1)), 0)

    def test_spread_that_has_a_tree_of_three_fails(self):
        # The negative did not measure a spread.
        self.assertGreater(self.failures(ult_section(spreadP1Tree0=3, spreadEndP1Tree0=3)), 0)

    def test_refused_ultimate_that_takes_the_point_fails(self):
        self.assertGreater(self.failures(ult_section(spreadEndP1Points=0)), 0)

    def test_edge_ultimate_open_and_picked_passes(self):
        # O-PROG-28 decided the other way: still one rule for the panel and the pick.
        section = ult_section(edgeUlt=True, edgeP1UltOpen=True, edgeP1UltButton=True)
        self.assertEqual(self.failures(section), 0)

    def test_edge_ultimate_open_and_not_picked_fails(self):
        self.assertGreater(self.failures(ult_section(edgeP1UltOpen=True, edgeP1UltButton=True)), 0)

    def test_edge_ultimate_picked_while_closed_fails(self):
        self.assertGreater(self.failures(ult_section(edgeUlt=True)), 0)

    def test_edge_that_was_not_measured_fails(self):
        self.assertGreater(self.failures(ult_section(edgeP1Tree1=2)), 0)
        self.assertGreater(self.failures(ult_section(edgeP1Points=0)), 0)

    def test_missing_rows_fail(self):
        self.assertGreater(self.failures({}), 0)


class SkillsGroupTests(unittest.TestCase):
    def test_group_is_registered(self):
        self.assertIn("skills", progress.GROUPS)
        self.assertIs(progress.CHECKS["skills"], skills.check_skills)
        self.assertIn(HARNESS, progress.HARNESS_FILES)

    def test_group_runs_all_four_scenarios(self):
        data = {"skills_seats": seats_section(), "skills_unit": unit_section(), "skills_refuse": refuse_section(),
                "skills_ult": ult_section()}
        checks = Checks(data)
        skills.check_skills(checks)
        self.assertEqual(checks.failures, 0)
        for name in data:
            broken = Checks({key: value for key, value in data.items() if key != name})
            skills.check_skills(broken)
            self.assertGreater(broken.failures, 0, name)


def _table() -> list[str]:
    """The abilities of the skill table, in panel order."""
    body = _body(_read(APP / "systems" / "progress" / "skills.galaxy"), "void gf_InitializeAbilitiesButtons ()")
    return re.findall(r'gf_AddAbilitiesButton\("(\w+)"', body)


def _app_files() -> list[Path]:
    return sorted(APP.rglob("*.galaxy"))


class SkillsSourceTests(unittest.TestCase):
    """The values the checks hold are the map's, and the map has one table, one pick and one unit path."""

    def test_constants_are_the_maps(self):
        core = _read(APP / "core" / "skills.galaxy")
        self.assertEqual(int(_constant(core, "int", "c_SKILL_TREES")), skills.TREES)
        self.assertEqual(int(_constant(core, "int", "c_SKILL_ULT_NEED")), skills.ULT_NEED)
        self.assertEqual(len(_table()), skills.SKILLS)
        self.assertEqual(_constant(_read(APP / "core" / "roster.galaxy"), "string", "c_ROSTER_TERRAN_HERO"), skills.HERO)

    def test_harness_places_are_the_checks(self):
        text = _read(HARNESS)
        names = {"A": "c_PGK_A", "B": "c_PGK_B", "Other": "c_PGK_OTHER", "Next": "c_PGK_NEXT", "Ult": "c_PGK_ULT",
                 "UltOther": "c_PGK_ULT_OTHER"}
        for key, name in names.items():
            self.assertEqual(int(_constant(text, "int", name)), skills.PLACES[key], key)

    def test_places_are_what_the_scenarios_say(self):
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

    def test_harness_pick_lists_are_the_checks(self):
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

    def test_table_is_stated_once(self):
        # R-PROG-62. Negative: no other map file adds a skill or writes what a player learned.
        for path in _app_files():
            if path == APP / "systems" / "progress" / "skills.galaxy":
                continue
            text = _read(path)
            self.assertNotIn("gf_AddAbilitiesButton(", text, path.name)
            self.assertIsNone(re.search(r"gv_skill(Learned|Open)\[[^;]*\]\s*=[^=]", text), path.name)

    def test_click_and_load_use_the_one_pick(self):
        panel = _read(APP / "ui" / "abilities_dialog_update.galaxy")
        self.assertIn("gf_AbilityLearn(lv_localPlayer, lv_iButton)",
                      _body(panel, "bool gt_AbilitiesSelectionDialogCallback_Func ("))
        self.assertIn("gf_AbilityLearn(", _body(_read(APP / "systems" / "progress" / "hero_save.galaxy"), "bool gf_HeroSaveLoad ("))

    def test_unit_paths_use_the_one_apply(self):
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
