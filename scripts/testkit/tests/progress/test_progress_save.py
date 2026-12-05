"""Host tests for the hero save checks of the progression profile (REQ-PROGRESSION 3.6)."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest import mock

from testkit.bank import BankSection, BankValue
from testkit.checks import Checks
from testkit.profiles.progress import progress_save
from testkit.profiles.progress import spec as progress
from testkit.profiles.registry import PROFILE_BANKS

ROOT = Path(__file__).resolve().parents[4]
HARNESS = ROOT / "scripts" / "testkit" / "galaxy" / "progress" / "progress_save.galaxy"
SPEED_DATA = 3000


def state_row(t: str, **changes: BankValue) -> BankSection:
    """One gf_PgsRow of a player as in a first game; `changes` are keys without the row name."""
    row: BankSection = {
        "Level": 1,
        "Xp": 0,
        "StatPoints": 0,
        "SkillPoints": 0,
        "L0": 0,
        "L1": 0,
        "L2": 0,
        "L3": 0,
        "L4": 0,
        "L5": 0,
        "Skills": "",
        "Tree": 0,
        "KeyColumn": 1,
        "Writes": 0,
        "Loads": 0,
        "SkillsBack": 0,
        "Dirty": False,
        "Ready": True,
        "LifeMax1000": 100000,
        "Life1000": 100000,
        "Speed1000": SPEED_DATA,
        "SpeedData1000": SPEED_DATA,
        "ALearned": False,
        "AAbil": False,
        "BLearned": False,
        "BAbil": False,
        "OtherLearned": False,
        "OtherAbil": False,
        "UltLearned": False,
        "UltAbil": False,
    }
    row.update(changes)
    return {f"{t}{key}": value for key, value in row.items()}


def file_row(t: str, **changes: BankValue) -> BankSection:
    """One gf_PgsFileRow: what the save bank holds."""
    row: BankSection = {
        "There": True,
        "Version": 1,
        "Level": 1,
        "Xp": 0,
        "StatPoints": 0,
        "SkillPoints": 0,
        "L0": 0,
        "L4": 0,
        "Skills": "",
    }
    row.update(changes)
    return {f"{t}File{key}": value for key, value in row.items()}


SPENT: BankSection = {"L0": 3, "L4": 2, "LifeMax1000": 103000, "Life1000": 103000, "Speed1000": 3060}
WITH_A: BankSection = {"Skills": "1", "Tree": 1, "KeyColumn": 2, "ALearned": True, "AAbil": True}
WITH_AB: BankSection = {
    "Skills": "1 5",
    "Tree": 2,
    "KeyColumn": 3,
    "ALearned": True,
    "AAbil": True,
    "BLearned": True,
    "BAbil": True,
}


def write_section(**changes: BankValue) -> BankSection:
    """The save_write scenario of a good run (gf_PgsWrite)."""
    section: BankSection = {"learnA": True}
    section.update(state_row("t0"))
    section.update(state_row("spent", **SPENT, Writes=5))
    section.update(state_row("learned", **SPENT, **WITH_A, SkillPoints=1, Writes=6))
    section.update(file_row("learned", L0=3, L4=2, SkillPoints=1, Skills="1"))
    section.update(state_row("xp", **SPENT, **WITH_A, SkillPoints=1, Writes=6, Xp=5, Dirty=True))
    section.update(file_row("xp", L0=3, L4=2, SkillPoints=1, Skills="1"))
    section.update(state_row("period", **SPENT, **WITH_A, SkillPoints=1, Writes=7, Xp=5))
    section.update(file_row("period", L0=3, L4=2, SkillPoints=1, Skills="1", Xp=5))
    section.update(state_row("level", **SPENT, **WITH_A, SkillPoints=1, Writes=8, Xp=5, Level=2, StatPoints=9))
    section.update(file_row("level", L0=3, L4=2, SkillPoints=1, Skills="1", Xp=5, Level=2, StatPoints=9))
    section.update(changes)
    return section


SAVED: BankSection = {"Level": 7, "Xp": 123, "StatPoints": 4, "SkillPoints": 1}
SAVED_FILE: BankSection = {"Level": 7, "Xp": 123, "StatPoints": 4, "SkillPoints": 1, "L0": 3, "L4": 2, "Skills": "1 5"}


def load_section(**changes: BankValue) -> BankSection:
    """The save_load scenario of a good run (gf_PgsLoad)."""
    section: BankSection = {"wrote": True, "loaded": True}
    section.update(state_row("saved", **SPENT, **WITH_AB, **SAVED, Writes=8))
    section.update(file_row("saved", **SAVED_FILE))
    section.update(state_row("cleared", Life1000=40000, Writes=8, Ready=False))
    section.update(state_row("back", **SPENT, **WITH_AB, **SAVED, Writes=8, Loads=1))
    section.update(file_row("back", **SAVED_FILE))
    section.update(changes)
    return section


def refuse_section(**changes: BankValue) -> BankSection:
    """The save_refuse scenario of a good run (gf_PgsRefuse)."""
    section: BankSection = {
        "offWrote": False,
        "offLoaded": False,
        "earlyWrote": False,
        "versionLoaded": False,
        "noneLoaded": False,
        "firstWrote": True,
        "seat2Wrote": False,
        "seat2Loaded": False,
        "seat2Writes": 0,
    }
    held: BankSection = {"Level": 7, "L0": 3, "Skills": "1"}
    for t in ("t0", "off", "early", "version", "none"):
        section.update(state_row(t, Writes=5, Loads=1, Ready=t != "early"))
    for t in ("t0", "off", "early"):
        section.update(file_row(t, **held))
    section.update(file_row("none", There=False, Version=0))
    section.update(file_row("first"))
    section.update(changes)
    return section


def bad_section(**changes: BankValue) -> BankSection:
    """The save_bad scenario of a good run (gf_PgsBad)."""
    section: BankSection = {"loaded": True}
    section.update(file_row("edited", Level=-3, Xp=-5, L0=-2, Skills="1 x 99 1 20 5"))
    section.update(state_row("back", **WITH_AB, SkillPoints=4, SkillsBack=4, Loads=2))
    section.update(changes)
    return section


class _Case(unittest.TestCase):
    section = ""
    check = staticmethod(lambda checks: None)

    def failures(self, data: BankSection) -> int:
        checks = Checks({self.section: data})
        type(self).check(checks)
        return checks.failures


class SaveWriteCheckTests(_Case):
    section = "save_write"
    check = staticmethod(progress_save.check_save_write)

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(write_section()), 0)

    def test_spent_point_not_written_fails(self) -> None:
        changes = {f"{t}Writes": n for t, n in (("spent", 4), ("learned", 5), ("xp", 5), ("period", 6), ("level", 7))}
        self.assertGreater(self.failures(write_section(**changes)), 0)

    def test_skill_not_written_fails(self) -> None:
        self.assertGreater(self.failures(write_section(learnedWrites=5, xpWrites=5)), 0)

    def test_skill_that_was_not_learned_fails(self) -> None:
        self.assertGreater(self.failures(write_section(learnA=False)), 0)

    def test_xp_written_at_once_fails(self) -> None:
        # Negative: a write per XP award would be a file write per kill.
        self.assertGreater(self.failures(write_section(xpWrites=7, xpFileXp=5, xpDirty=False)), 0)

    def test_xp_never_written_fails(self) -> None:
        self.assertGreater(self.failures(write_section(periodWrites=6, periodFileXp=0, periodDirty=True)), 0)

    def test_level_not_written_at_once_fails(self) -> None:
        self.assertGreater(self.failures(write_section(levelWrites=7, levelFileLevel=1, levelFileStatPoints=0)), 0)

    def test_file_with_other_values_fails(self) -> None:
        for change in (
            {"learnedFileL0": 0},
            {"learnedFileSkills": ""},
            {"learnedFileVersion": 2},
            {"learnedFileThere": False},
            {"levelFileXp": 305},
        ):
            self.assertGreater(self.failures(write_section(**change)), 0, change)

    def test_stray_xp_in_the_wait_passes(self) -> None:
        # A far kill by a unit of the player: 24 XP and one more write (O-PROG-10).
        stray = {
            "periodXp": 29,
            "periodFileXp": 29,
            "periodWrites": 8,
            "levelXp": 29,
            "levelFileXp": 29,
            "levelWrites": 9,
        }
        self.assertEqual(self.failures(write_section(**stray)), 0)
        # The stray XP came after the periodic write: it is not in the file yet.
        late = {"periodXp": 29, "periodDirty": True, "levelXp": 29, "levelFileXp": 29}
        self.assertEqual(self.failures(write_section(**late)), 0)

    def test_file_with_xp_the_player_does_not_have_fails(self) -> None:
        self.assertGreater(self.failures(write_section(periodFileXp=29)), 0)

    def test_level_that_keeps_its_xp_fails(self) -> None:
        self.assertGreater(self.failures(write_section(levelXp=305, levelFileXp=305)), 0)

    def test_level_that_gives_no_points_fails(self) -> None:
        self.assertGreater(self.failures(write_section(levelStatPoints=0, levelFileStatPoints=0)), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


class SaveLoadCheckTests(_Case):
    section = "save_load"
    check = staticmethod(progress_save.check_save_load)

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(load_section()), 0)

    def test_each_state_value_that_does_not_come_back_fails(self) -> None:
        first = state_row("back")
        for key in ("Level", "Xp", "StatPoints", "SkillPoints", "L0", "L4", "Skills"):
            change = {f"back{key}": first[f"back{key}"]}
            self.assertGreater(self.failures(load_section(**change)), 0, key)

    def test_stats_not_on_the_hero_fail(self) -> None:
        # The script state is back and the unit has its data values.
        self.assertGreater(self.failures(load_section(backLifeMax1000=100000, backLife1000=100000)), 0)
        self.assertGreater(self.failures(load_section(backSpeed1000=SPEED_DATA)), 0)

    def test_life_not_filled_fails(self) -> None:
        self.assertGreater(self.failures(load_section(backLife1000=40000)), 0)

    def test_skill_flag_without_its_ability_fails(self) -> None:
        self.assertGreater(self.failures(load_section(backAAbil=False)), 0)
        self.assertGreater(self.failures(load_section(backBAbil=False)), 0)

    def test_skill_that_was_not_saved_fails(self) -> None:
        self.assertGreater(self.failures(load_section(backOtherLearned=True, backOtherAbil=True)), 0)
        self.assertGreater(self.failures(load_section(backUltLearned=True)), 0)

    def test_pick_that_did_not_come_back_fails(self) -> None:
        self.assertGreater(self.failures(load_section(backSkillsBack=1, backSkillPoints=2, backSkills="1")), 0)

    def test_clear_that_did_not_take_fails(self) -> None:
        # The load proves nothing over a player that kept its state.
        self.assertGreater(self.failures(load_section(clearedLevel=7)), 0)
        self.assertGreater(self.failures(load_section(clearedALearned=True, clearedAAbil=True)), 0)

    def test_load_that_writes_fails(self) -> None:
        self.assertGreater(self.failures(load_section(backWrites=9)), 0)

    def test_no_load_fails(self) -> None:
        self.assertGreater(self.failures(load_section(loaded=False)), 0)
        self.assertGreater(self.failures(load_section(backLoads=0)), 0)

    def test_no_write_fails(self) -> None:
        self.assertGreater(self.failures(load_section(wrote=False)), 0)

    def test_load_that_leaves_the_seat_without_writes_fails(self) -> None:
        # Not marked as looked for: nothing of the game after would be saved.
        self.assertGreater(self.failures(load_section(backReady=False)), 0)

    def test_load_over_a_seat_already_looked_for_fails(self) -> None:
        # The scenario must start as a map start does.
        self.assertGreater(self.failures(load_section(clearedReady=True)), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


class SaveRefuseCheckTests(_Case):
    section = "save_refuse"
    check = staticmethod(progress_save.check_save_refuse)

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(refuse_section()), 0)

    def test_each_refused_step_that_reports_success_fails(self) -> None:
        for flag in ("offWrote", "offLoaded", "earlyWrote", "versionLoaded", "noneLoaded", "seat2Wrote", "seat2Loaded"):
            self.assertGreater(self.failures(refuse_section(**{flag: True})), 0, flag)

    def test_write_before_the_save_was_looked_for_fails(self) -> None:
        # It would put a first game over the save.
        self.assertGreater(self.failures(refuse_section(earlyWrites=6, earlyFileLevel=1, earlyFileL0=0)), 0)
        self.assertGreater(self.failures(refuse_section(earlyFileSkills="")), 0)

    def test_early_row_taken_with_the_save_looked_for_fails(self) -> None:
        self.assertGreater(self.failures(refuse_section(earlyReady=True)), 0)

    def test_first_game_that_is_never_written_fails(self) -> None:
        self.assertGreater(self.failures(refuse_section(noneReady=False)), 0)
        self.assertGreater(self.failures(refuse_section(firstWrote=False)), 0)
        self.assertGreater(self.failures(refuse_section(firstFileThere=False)), 0)

    def test_save_off_that_reads_fails(self) -> None:
        self.assertGreater(self.failures(refuse_section(offLevel=7, offL0=3, offLoads=2)), 0)

    def test_save_off_that_writes_over_the_file_fails(self) -> None:
        self.assertGreater(self.failures(refuse_section(offWrites=6, offFileLevel=1, offFileL0=0)), 0)

    def test_other_version_that_is_read_fails(self) -> None:
        self.assertGreater(self.failures(refuse_section(versionLevel=7)), 0)
        self.assertGreater(self.failures(refuse_section(versionALearned=True, versionAAbil=True)), 0)

    def test_no_file_that_changes_the_player_fails(self) -> None:
        self.assertGreater(self.failures(refuse_section(noneLifeMax1000=103000)), 0)

    def test_file_that_was_not_removed_fails(self) -> None:
        self.assertGreater(self.failures(refuse_section(noneFileThere=True)), 0)

    def test_no_file_at_the_start_fails(self) -> None:
        # Nothing to refuse: the scenario would pass on an empty bank.
        self.assertGreater(self.failures(refuse_section(t0FileThere=False, t0FileLevel=0)), 0)

    def test_seat_without_a_person_that_writes_fails(self) -> None:
        self.assertGreater(self.failures(refuse_section(seat2Writes=1)), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


class SaveBadCheckTests(_Case):
    section = "save_bad"
    check = staticmethod(progress_save.check_save_bad)

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(bad_section()), 0)

    def test_low_values_taken_as_they_are_fail(self) -> None:
        for change in ({"backLevel": -3}, {"backXp": -5}, {"backL0": -2}, {"backLifeMax1000": 98000}):
            self.assertGreater(self.failures(bad_section(**change)), 0, change)

    def test_bad_word_that_takes_its_point_fails(self) -> None:
        self.assertGreater(self.failures(bad_section(backSkillPoints=0)), 0)

    def test_ultimate_from_the_file_fails(self) -> None:
        self.assertGreater(self.failures(bad_section(backUltLearned=True, backUltAbil=True, backSkillsBack=3)), 0)

    def test_good_words_dropped_with_the_bad_ones_fail(self) -> None:
        self.assertGreater(self.failures(bad_section(backSkills="1", backBLearned=False, backBAbil=False)), 0)

    def test_edit_that_did_not_take_fails(self) -> None:
        self.assertGreater(self.failures(bad_section(editedFileSkills="")), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


class SaveGroupTests(unittest.TestCase):
    def test_group_is_registered(self) -> None:
        self.assertIn("save", progress.GROUPS)
        self.assertIs(progress.CHECKS["save"], progress_save.check_save)

    def test_group_runs_all_four_scenarios(self) -> None:
        data = {
            "save_write": write_section(),
            "save_load": load_section(),
            "save_refuse": refuse_section(),
            "save_bad": bad_section(),
        }
        checks = Checks(data)
        progress_save.check_save(checks)
        self.assertEqual(checks.failures, 0)
        for name in data:
            broken = Checks({key: value for key, value in data.items() if key != name})
            progress_save.check_save(broken)
            self.assertGreater(broken.failures, 0, name)

    def test_harness_is_in_the_map_spec(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "save"}):
            spec = progress.map_spec()
        self.assertIn(HARNESS, spec.galaxy_files)
        self.assertIn("scripts/test/progress/progress_save", spec.galaxy_includes)
        # The runner calls gf_PgSave with no declaration: the group is included before it.
        self.assertLess(
            spec.galaxy_includes.index("scripts/test/progress/progress_save"),
            spec.galaxy_includes.index("scripts/test/progress/progress"),
        )

    def test_harness_never_names_the_played_save(self) -> None:
        text = HARNESS.read_text(encoding="utf-8")
        self.assertNotIn('"SCOBAHERO"', text)
        self.assertIn(f'const string c_PGS_BANK = "{PROFILE_BANKS["progress"][1]}";', text)
        # Its last step turns the save off again.
        tail = text[text.index("void gf_PgSave ()") :]
        self.assertLess(tail.index("gf_PgsBad();"), tail.index("gf_PgsOn(false);"))

    def test_harness_values_match_the_checks(self) -> None:
        text = HARNESS.read_text(encoding="utf-8")
        self.assertIn("gf_AwardExperience(1, 300);", text)
        self.assertEqual(progress_save.LEVEL_ONE_XP, 300)
        self.assertIn('"skills", "1 x 99 1 20 5"', text)


if __name__ == "__main__":
    unittest.main()
