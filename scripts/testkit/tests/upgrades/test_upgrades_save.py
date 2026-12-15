"""Host tests for the upgrades profile, group `save`: its checks pass on the
rows a correct game banks and fail on each fault (R-UPG-14, 15, 76)."""

from __future__ import annotations

import unittest

from records import Frozen
from testkit.bank import BankSection
from testkit.checks import Checks
from testkit.profiles.upgrades import upgrades_save as save
from testkit.profiles.upgrades.upgrades_base import (
    COMMANDER,
    HERO_ROWS,
    OTHER_BODY,
    ROW_AMMO,
    ROW_ARMOR,
    ROW_DOUBLE_JUMP,
    TAB_ARMY,
    ranks_word,
)
from testkit.tests.upgrades.checkrun import SectionCase, State, failed, run, tagged

KEYS = "level xp points commander " + " ".join(save.RANK_KEYS) + " "
NO_KEYS = "-.-.-.-.-.-.-.-.-"  # gf_UgsFile of a file with no rank key


class File(Frozen):
    """One gf_UgsFile row."""

    ranks: str
    writes: int = 1
    other: int = 0
    army: int = 0
    commander: str = COMMANDER
    keys: str = KEYS

    def row(self) -> BankSection:
        return {
            "FileThere": True,
            "FileCommander": self.commander,
            "FileRanks": self.ranks,
            "FileKeys": self.keys,
            "Writes": self.writes,
            "SaveOther": self.other,
            "ArmyRank": self.army,
        }


def ranks_rows() -> BankSection:
    saved = ranks_word(save.SAVED)
    edited = {ROW_DOUBLE_JUMP: 1, ROW_AMMO: HERO_ROWS[ROW_AMMO][1]}
    at_saved = State(ranks=save.SAVED, level=save.SAVED_LEVEL).row()
    at_level = State(level=save.SAVED_LEVEL).row()
    return tagged(
        {
            "saved": {**at_saved, **File(ranks=saved, army=1).row()},
            "cleared": State().row(),
            "back": {"Loaded": True, **at_saved, **File(ranks=saved).row()},
            "edited": {
                "Loaded": True,
                **State(ranks=edited, level=save.SAVED_LEVEL).row(),
                **File(ranks="1.0.-3.0.99.0.0.0.0").row(),
            },
            "noKeys": {
                "Loaded": True,
                **at_level,
                **File(ranks=NO_KEYS, commander="", keys="level xp points ").row(),
            },
            "other": {
                "Loaded": True,
                **at_level,
                **File(
                    ranks="-.-.-.-.4.-.-.-.-", other=1, commander=OTHER_BODY, keys="level xp points upg4 commander "
                ).row(),
            },
        },
        armyRow=len(HERO_ROWS),
        armyRowTab=TAB_ARMY,
        wrote=True,
    )


def buy_rows() -> BankSection:
    one = ranks_word({ROW_AMMO: 1})
    return tagged(
        {
            "t0": File(ranks=ranks_word({}), writes=5).row(),
            "hero": File(ranks=one, writes=6).row(),
            "army": File(ranks=one, writes=6, army=1).row(),
        },
        heroBought=True,
        armyBought=True,
    )


class SaveRanksTests(SectionCase):
    section = "save_ranks"

    def check(self, checks: Checks) -> None:
        save.check_save_ranks(checks)

    def rows(self) -> BankSection:
        return ranks_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(40)

    def test_ranks_not_written_fail(self) -> None:
        self.assertEqual(self.fails(savedFileRanks=ranks_word({})), ["savedFileRanks"])

    def test_an_army_rank_key_in_the_save_fails(self) -> None:
        # Negative (R-UPG-76).
        self.assertEqual(self.fails(savedFileKeys=KEYS + "upg9 "), ["saved rank keys"])

    def test_ranks_not_back_fail(self) -> None:
        self.assertIn("backRanks", self.fails(backRanks=ranks_word({})))

    def test_ranks_back_without_the_engine_fail(self) -> None:
        self.assertEqual(self.fails(backTechArmor=0), ["backTechArmor"])

    def test_an_army_rank_back_fails(self) -> None:
        self.assertEqual(self.fails(backArmyRank=1), ["backArmyRank"])

    def test_a_rank_above_the_rows_ranks_fails(self) -> None:
        over = ranks_word({ROW_DOUBLE_JUMP: 1}).replace("0", "9", 1)
        self.assertIn("editedRanks", self.fails(editedRanks=over))

    def test_a_rank_below_zero_fails(self) -> None:
        self.assertIn("editedTechArmor", self.fails(editedTechArmor=-3))

    def test_a_legacy_save_that_does_not_load_fails(self) -> None:
        self.assertEqual(self.fails(noKeysLoaded=False), ["noKeysLoaded"])
        self.assertEqual(self.fails(noKeysLevel=1), ["noKeysLevel"])

    def test_a_legacy_save_counted_as_another_commanders_fails(self) -> None:
        got = self.fails(noKeysSaveOther=1)
        self.assertIn("noKeysSaveOther", got)

    def test_the_ranks_of_another_commander_fail(self) -> None:
        self.assertIn("otherRanks", self.fails(otherRanks=ranks_word({ROW_AMMO: 4})))
        self.assertEqual(self.fails(otherSaveOther=0), ["otherSaveOther"])

    def test_the_other_save_with_no_rank_proves_nothing(self) -> None:
        self.assertEqual(self.fails(otherFileRanks=NO_KEYS), ["otherFileRanks"])

    def test_a_two_digit_rank_is_one_word(self) -> None:
        # The edited file: 99 is one word, not 9 and 9.
        self.assertIn("editedFileRanks", self.fails(editedFileRanks="10-30990000"))
        # A rank above the row's 21 ranks loads as 21.
        self.assertIn("editedRanks", self.fails(editedRanks=ranks_word({ROW_DOUBLE_JUMP: 1, ROW_AMMO: 7})))


class SaveBuyTests(SectionCase):
    section = "save_buy"

    def check(self, checks: Checks) -> None:
        save.check_save_buy(checks)

    def rows(self) -> BankSection:
        return buy_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(10)

    def test_a_hero_buy_not_written_fails(self) -> None:
        got = self.fails(heroWrites=5, heroFileRanks=ranks_word({}))
        self.assertIn("heroWrites", got)
        self.assertIn("heroFileRanks", got)

    def test_an_army_buy_written_fails(self) -> None:
        self.assertEqual(self.fails(armyWrites=7), ["armyWrites"])

    def test_an_army_buy_that_did_not_happen_proves_nothing(self) -> None:
        self.assertEqual(self.fails(armyArmyRank=0), ["armyArmyRank"])

    def test_an_army_key_in_the_save_fails(self) -> None:
        self.assertEqual(self.fails(armyFileKeys=KEYS + "upgArmy0 "), ["army rank keys"])


class SaveGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self) -> None:
        data = {"save_ranks": ranks_rows(), "save_buy": buy_rows()}
        checks = run(save.check_save, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row.section for row in checks.results}, set(data))

    def test_saved_ranks_use_the_armor_row(self) -> None:
        # The scenario edits the armor and the ammunition key: both must be saved ranks.
        self.assertGreater(save.SAVED[ROW_ARMOR], 0)
        self.assertGreater(save.SAVED[ROW_AMMO], 0)


if __name__ == "__main__":
    unittest.main()
