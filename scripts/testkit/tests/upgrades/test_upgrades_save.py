"""Host tests for the upgrades profile, group `save`: its checks pass on the
rows a correct game banks and fail on each fault (R-UPG-14, 15, 76)."""

from __future__ import annotations

import unittest

from testkit.profiles.upgrades import upgrades_save as save
from testkit.profiles.upgrades.upgrades_base import (COMMANDER, HERO_ROWS, OTHER_BODY, ROW_AMMO, ROW_ARMOR,
                                                     ROW_DOUBLE_JUMP, TAB_ARMY, ranks_word)
from testkit.tests.upgrades.checkrun import SectionCase, failed, run, state, tagged

KEYS = "level xp points commander " + " ".join(save.RANK_KEYS) + " "


def file(ranks: str, writes: int = 1, other: int = 0, army: int = 0, commander: str = COMMANDER,
         keys: str = KEYS) -> dict:
    """One gf_UgsFile row."""
    return {"FileThere": True, "FileCommander": commander, "FileRanks": ranks, "FileKeys": keys, "Writes": writes,
            "SaveOther": other, "ArmyRank": army}


def ranks_rows() -> dict:
    saved = ranks_word(save.SAVED)
    edited = {ROW_DOUBLE_JUMP: 1, ROW_AMMO: HERO_ROWS[ROW_AMMO][1]}
    return tagged(
        {
            "saved": {**state(save.SAVED, level=save.SAVED_LEVEL), **file(saved, army=1)},
            "cleared": state(),
            "back": {"Loaded": True, **state(save.SAVED, level=save.SAVED_LEVEL), **file(saved)},
            "edited": {"Loaded": True, **state(edited, level=save.SAVED_LEVEL), **file("10-30990000")},
            "noKeys": {"Loaded": True, **state(level=save.SAVED_LEVEL),
                       **file("-" * len(HERO_ROWS), commander="", keys="level xp points ")},
            "other": {"Loaded": True, **state(level=save.SAVED_LEVEL),
                      **file("----4----", other=1, commander=OTHER_BODY, keys="level xp points upg4 commander ")},
        },
        armyRow=len(HERO_ROWS), armyRowTab=TAB_ARMY, wrote=True,
    )


def buy_rows() -> dict:
    one = ranks_word({ROW_AMMO: 1})
    return tagged(
        {
            "t0": file(ranks_word({}), writes=5),
            "hero": file(one, writes=6),
            "army": file(one, writes=6, army=1),
        },
        heroBought=True, armyBought=True,
    )


class SaveRanksTests(SectionCase):
    section = "save_ranks"

    def check(self, checks):
        save.check_save_ranks(checks)

    def rows(self):
        return ranks_rows()

    def test_correct_rows_pass(self):
        self.passes(40)

    def test_ranks_not_written_fail(self):
        self.assertEqual(self.fails(savedFileRanks=ranks_word({})), ["savedFileRanks"])

    def test_an_army_rank_key_in_the_save_fails(self):
        # Negative (R-UPG-76).
        self.assertEqual(self.fails(savedFileKeys=KEYS + "upg9 "), ["saved rank keys"])

    def test_ranks_not_back_fail(self):
        self.assertIn("backRanks", self.fails(backRanks=ranks_word({})))

    def test_ranks_back_without_the_engine_fail(self):
        self.assertEqual(self.fails(backTechArmor=0), ["backTechArmor"])

    def test_an_army_rank_back_fails(self):
        self.assertEqual(self.fails(backArmyRank=1), ["backArmyRank"])

    def test_a_rank_above_the_rows_ranks_fails(self):
        over = ranks_word({ROW_DOUBLE_JUMP: 1}).replace("0", "9", 1)
        self.assertIn("editedRanks", self.fails(editedRanks=over))

    def test_a_rank_below_zero_fails(self):
        self.assertIn("editedTechArmor", self.fails(editedTechArmor=-3))

    def test_an_old_save_that_does_not_load_fails(self):
        self.assertEqual(self.fails(noKeysLoaded=False), ["noKeysLoaded"])
        self.assertEqual(self.fails(noKeysLevel=1), ["noKeysLevel"])

    def test_an_old_save_counted_as_another_commanders_fails(self):
        got = self.fails(noKeysSaveOther=1)
        self.assertIn("noKeysSaveOther", got)

    def test_the_ranks_of_another_commander_fail(self):
        self.assertIn("otherRanks", self.fails(otherRanks=ranks_word({ROW_AMMO: 4})))
        self.assertEqual(self.fails(otherSaveOther=0), ["otherSaveOther"])

    def test_the_other_save_with_no_rank_proves_nothing(self):
        self.assertEqual(self.fails(otherFileRanks="-" * len(HERO_ROWS)), ["the other save holds a rank"])


class SaveBuyTests(SectionCase):
    section = "save_buy"

    def check(self, checks):
        save.check_save_buy(checks)

    def rows(self):
        return buy_rows()

    def test_correct_rows_pass(self):
        self.passes(10)

    def test_a_hero_buy_not_written_fails(self):
        got = self.fails(heroWrites=5, heroFileRanks=ranks_word({}))
        self.assertIn("heroWrites", got)
        self.assertIn("heroFileRanks", got)

    def test_an_army_buy_written_fails(self):
        self.assertEqual(self.fails(armyWrites=7), ["armyWrites"])

    def test_an_army_buy_that_did_not_happen_proves_nothing(self):
        self.assertEqual(self.fails(armyArmyRank=0), ["armyArmyRank"])

    def test_an_army_key_in_the_save_fails(self):
        self.assertEqual(self.fails(armyFileKeys=KEYS + "upgArmy0 "), ["army rank keys"])


class SaveGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self):
        data = {"save_ranks": ranks_rows(), "save_buy": buy_rows()}
        checks = run(save.check_save, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row["section"] for row in checks.results}, set(data))

    def test_saved_ranks_use_the_armor_row(self):
        # The scenario edits the armor and the ammunition key: both must be saved ranks.
        self.assertGreater(save.SAVED[ROW_ARMOR], 0)
        self.assertGreater(save.SAVED[ROW_AMMO], 0)


if __name__ == "__main__":
    unittest.main()
