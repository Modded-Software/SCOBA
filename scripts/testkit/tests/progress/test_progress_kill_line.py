"""Host tests for the progression profile: the `killline` group's checks and the map code they stand on."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from testkit.bank import BankSection, BankValue
from testkit.checks import Checks
from testkit.galaxy_source import body as _body
from testkit.galaxy_source import constant as _constant
from testkit.galaxy_source import read as _read
from testkit.profiles.progress import progress_kill_line as kill_line
from testkit.profiles.progress import spec as progress

ROOT = Path(__file__).resolve().parents[4]
APP = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app"
HARNESS = ROOT / "scripts" / "testkit" / "galaxy" / "progress" / "progress_kill_line.galaxy"
TOSH = "Spectre_What"
KERRIGAN = "Kerrigan_What"


# One gf_PgKlRow of a seat that said nothing: its counters, its last line, the times in hundredths.
QUIET: BankSection = {"lines": 0, "skips": 0, "mute": 0, "last": "", "at": -100, "now": 5000, "bounties": 0}
# The row's names -> the keys the harness banks them under.
KEYS = {
    "lines": "Lines",
    "skips": "Skips",
    "mute": "Mute",
    "last": "Last",
    "at": "At100",
    "now": "Now100",
    "bounties": "Bounties",
}


def row(t: str, player: int, **changes: BankValue) -> BankSection:
    """One gf_PgKlRow of a seat; `changes` override QUIET by its names."""
    unknown = set(changes) - set(QUIET)
    assert not unknown, unknown
    values = {**QUIET, **changes}
    return {f"{t}P{player}{KEYS[name]}": value for name, value in values.items()}


def hero(k: str, hero_type: str = "ToshSCOBA", sound: str = TOSH, valid: bool = True) -> BankSection:
    """One gf_PgKlHeroRow."""
    return {f"{k}Type": hero_type, f"{k}Sound": sound, f"{k}SoundValid": valid}


def build(*parts: BankSection, **changes: BankValue) -> BankSection:
    section: BankSection = {}
    for part in parts:
        section.update(part)
    section.update(changes)
    return section


def hero_section(**changes: BankValue) -> BankSection:
    return build(
        {"gap1000": 1500, "dead": True},
        hero("hero"),
        row("t0", 1),
        row("t1", 1, lines=1, last=TOSH, at=4975),
        **changes,
    )


def gap_section(**changes: BankValue) -> BankSection:
    return build(
        {"firstDead": True, "insideDead": True, "pastDead": True},
        row("first", 1, lines=1, last=TOSH, at=5000, now=5025),
        row("inside", 1, lines=1, skips=1, last=TOSH, at=5000, now=5100),
        row("past", 1, lines=2, skips=1, last=TOSH, at=5350, now=5375),
        **changes,
    )


def wave_section(**changes: BankValue) -> BankSection:
    return build(
        {"chipAlive": True, "dead": True, "killSeen": True, "strays": 0, "killKillerOwner": 1, "killKillerHero": 0},
        row("t1", 1),
        **changes,
    )


def seats_section(**changes: BankValue) -> BankSection:
    return build(
        {"hero2Valid": True, "chipAlive": True, "chipLife1000": 20000, "assistDead": True, "ownDead": True},
        hero("p1"),
        hero("p2", "KerriganSCOBA", KERRIGAN),
        row("assist", 1, lines=1, last=TOSH, at=5000),
        row("assist", 2),
        row("own", 1, lines=1, last=TOSH, at=5000),
        row("own", 2, lines=1, last=KERRIGAN, at=5030),
        **changes,
    )


def unit_section(**changes: BankValue) -> BankSection:
    return build(
        {
            "heroEnemy": 1,
            "heroAlly": 0,
            "heroOwn": 0,
            "marineEnemy": 0,
            "noneEnemy": 0,
            "seat0Said": False,
            "seat7Said": False,
            "noHeroSaid": False,
            "noSetSaid": False,
            "badSound": kill_line.NO_SOUND,
            "badValid": False,
            "badSaid": False,
            "sets": 2,
            "marineSound": "",
            "heroSaid": True,
        },
        hero("hero"),
        row("none", 1),
        row("noSet", 1, mute=1),
        row("bad", 1, mute=2),
        row("hero", 1, lines=1, mute=2, last=TOSH, at=5000),
        **changes,
    )


class Scenario(unittest.TestCase):
    section = ""

    def check(self, checks: Checks) -> None:
        raise NotImplementedError

    def failures(self, data: BankSection) -> int:
        checks = Checks({self.section: data})
        self.check(checks)
        return checks.failures


class KillLineHeroCheckTests(Scenario):
    section = "kill_line_hero"
    check = staticmethod(kill_line.check_kill_line_hero)

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(hero_section()), 0)

    def test_kill_with_no_line_fails(self) -> None:
        self.assertGreater(self.failures(hero_section(**row("t1", 1))), 0)

    def test_sound_the_game_lacks_fails(self) -> None:
        # O-PROG-24: the table names a sound that is not in the map's data. The kill is counted mute.
        section = hero_section(heroSoundValid=False, **row("t1", 1, mute=1))
        self.assertGreater(self.failures(section), 0)

    def test_line_of_another_hero_fails(self) -> None:
        self.assertGreater(self.failures(hero_section(t1P1Last="Viking_What")), 0)

    def test_hero_type_with_no_line_set_fails(self) -> None:
        self.assertGreater(self.failures(hero_section(heroType="Marine", heroSound="")), 0)

    def test_table_sound_that_is_not_the_requirements_fails(self) -> None:
        self.assertGreater(self.failures(hero_section(heroSound="Viking_What", t1P1Last="Viking_What")), 0)

    def test_victim_that_lived_fails(self) -> None:
        self.assertGreater(self.failures(hero_section(dead=False)), 0)

    def test_two_lines_for_one_kill_fail(self) -> None:
        self.assertGreater(self.failures(hero_section(t1P1Lines=2)), 0)

    def test_line_before_the_kill_fails(self) -> None:
        self.assertGreater(self.failures(hero_section(t0P1Lines=1, t1P1Lines=2)), 0)

    def test_line_that_did_not_start_at_the_kill_fails(self) -> None:
        self.assertGreater(self.failures(hero_section(t1P1At100=1000)), 0)

    def test_victim_that_paid_a_bounty_fails(self) -> None:
        # The scenario must show a line without a bounty.
        self.assertGreater(self.failures(hero_section(t1P1Bounties=1)), 0)

    def test_other_gap_in_the_map_fails(self) -> None:
        self.assertGreater(self.failures(hero_section(gap1000=0)), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


class KillLineGapCheckTests(Scenario):
    section = "kill_line_gap"
    check = staticmethod(kill_line.check_kill_line_gap)

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(gap_section()), 0)

    def test_line_inside_the_gap_fails(self) -> None:
        section = gap_section(
            **row("inside", 1, lines=2, last=TOSH, at=5075, now=5100),
            **row("past", 1, lines=3, last=TOSH, at=5350, now=5375),
        )
        self.assertGreater(self.failures(section), 0)

    def test_no_line_past_the_gap_fails(self) -> None:
        section = gap_section(**row("past", 1, lines=1, skips=2, last=TOSH, at=5000, now=5375))
        self.assertGreater(self.failures(section), 0)

    def test_second_kill_that_was_not_inside_the_gap_fails(self) -> None:
        # The scenario did not measure the gap: the kill came too late.
        self.assertGreater(self.failures(gap_section(insideP1Now100=5200)), 0)

    def test_skipped_kill_that_moves_the_line_time_fails(self) -> None:
        self.assertGreater(self.failures(gap_section(insideP1At100=5075)), 0)

    def test_third_line_inside_the_gap_fails(self) -> None:
        self.assertGreater(self.failures(gap_section(pastP1At100=5100)), 0)

    def test_kill_that_did_not_happen_fails(self) -> None:
        self.assertGreater(self.failures(gap_section(insideDead=False)), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


class KillLineWaveCheckTests(Scenario):
    section = "kill_line_wave"
    check = staticmethod(kill_line.check_kill_line_wave)

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(wave_section()), 0)

    def test_line_for_the_marines_kill_fails(self) -> None:
        self.assertGreater(self.failures(wave_section(**row("t1", 1, lines=1, last=TOSH, at=4975))), 0)

    def test_kill_that_was_the_heros_fails(self) -> None:
        # The scenario did not measure a wave kill.
        self.assertGreater(self.failures(wave_section(killKillerHero=1)), 0)

    def test_victim_that_lived_fails(self) -> None:
        self.assertGreater(self.failures(wave_section(dead=False, killSeen=False)), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


class KillLineSeatsCheckTests(Scenario):
    section = "kill_line_seats"
    check = staticmethod(kill_line.check_kill_line_seats)

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(seats_section()), 0)

    def test_two_seats_with_one_hero_type_pass(self) -> None:
        section = seats_section(**hero("p2"), **row("own", 2, lines=1, last=TOSH, at=5030))
        self.assertEqual(self.failures(section), 0)

    def test_line_for_the_assist_fails(self) -> None:
        section = seats_section(**row("assist", 2, lines=1, last=KERRIGAN, at=5000))
        self.assertGreater(self.failures(section), 0)

    def test_no_line_for_the_killing_seat_fails(self) -> None:
        self.assertGreater(self.failures(seats_section(**row("assist", 1), **row("own", 1))), 0)

    def test_seat_ones_gap_that_stops_seat_two_fails(self) -> None:
        self.assertGreater(self.failures(seats_section(**row("own", 2, skips=1))), 0)

    def test_seat_twos_kill_that_is_seat_ones_line_fails(self) -> None:
        self.assertGreater(self.failures(seats_section(ownP1Lines=2)), 0)

    def test_seat_twos_kill_counted_for_seat_one_fails(self) -> None:
        self.assertGreater(self.failures(seats_section(ownP1Skips=1)), 0)

    def test_seat_two_with_seat_ones_sound_fails(self) -> None:
        self.assertGreater(self.failures(seats_section(ownP2Last=TOSH)), 0)

    def test_no_second_hero_fails(self) -> None:
        self.assertGreater(self.failures(seats_section(hero2Valid=False)), 0)

    def test_assist_that_did_no_damage_fails(self) -> None:
        self.assertGreater(self.failures(seats_section(chipLife1000=50000)), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


class KillLineUnitCheckTests(Scenario):
    section = "kill_line_unit"
    check = staticmethod(kill_line.check_kill_line_unit)

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(unit_section()), 0)

    def test_each_kill_that_is_nobodys_and_counts_fails(self) -> None:
        for key in ("heroAlly", "heroOwn", "marineEnemy", "noneEnemy"):
            self.assertGreater(self.failures(unit_section(**{key: 1})), 0, key)

    def test_heros_kill_that_is_nobodys_fails(self) -> None:
        self.assertGreater(self.failures(unit_section(heroEnemy=0)), 0)

    def test_each_call_with_no_seat_or_hero_that_says_a_line_fails(self) -> None:
        for key in ("seat0Said", "seat7Said", "noHeroSaid"):
            self.assertGreater(self.failures(unit_section(**{key: True})), 0, key)

    def test_unit_with_no_line_set_that_says_one_fails(self) -> None:
        section = unit_section(noSetSaid=True, **row("noSet", 1, lines=1, last=TOSH, at=5000))
        self.assertGreater(self.failures(section), 0)

    def test_sound_the_game_lacks_that_plays_fails(self) -> None:
        section = unit_section(badSaid=True, **row("bad", 1, lines=1, mute=1, last=kill_line.NO_SOUND, at=5000))
        self.assertGreater(self.failures(section), 0)

    def test_made_up_sound_that_the_game_has_fails(self) -> None:
        # The negative did not measure a missing sound.
        self.assertGreater(self.failures(unit_section(badValid=True)), 0)

    def test_table_left_with_the_harness_row_fails(self) -> None:
        self.assertGreater(self.failures(unit_section(sets=3, marineSound=kill_line.NO_SOUND)), 0)

    def test_hero_that_says_nothing_fails(self) -> None:
        section = unit_section(heroSaid=False, **row("hero", 1, mute=2))
        self.assertGreater(self.failures(section), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


class KillLineGroupTests(unittest.TestCase):
    def test_group_is_registered(self) -> None:
        self.assertIn("killline", progress.GROUPS)
        self.assertIs(progress.CHECKS["killline"], kill_line.check_kill_line)
        self.assertIn(HARNESS, progress.HARNESS_FILES)

    def test_group_runs_all_five_scenarios(self) -> None:
        data = {
            "kill_line_hero": hero_section(),
            "kill_line_gap": gap_section(),
            "kill_line_wave": wave_section(),
            "kill_line_seats": seats_section(),
            "kill_line_unit": unit_section(),
        }
        checks = Checks(data)
        kill_line.check_kill_line(checks)
        self.assertEqual(checks.failures, 0)
        for name in data:
            broken = Checks({key: value for key, value in data.items() if key != name})
            kill_line.check_kill_line(broken)
            self.assertGreater(broken.failures, 0, name)


class KillLineSourceTests(unittest.TestCase):
    """The values the checks hold are the map's, and the harness measures what the checks say."""

    def test_table_is_the_maps(self) -> None:
        text = _read(APP / "systems" / "progress" / "kill_line.galaxy")
        constants = _read(APP / "core" / "constants.galaxy")
        table: dict[str, str] = {}
        for named, sound in re.findall(r'gf_KillLineSet\(([^,]+), "(\w+)"\);', _body(text, "void gf_KillLineInit ()")):
            unit_type = named if named.startswith('"') else _constant(constants, "string", named)
            table[unit_type.strip('"')] = sound
        self.assertEqual(table, kill_line.LINES)
        self.assertGreaterEqual(int(_constant(text, "int", "c_KILL_LINE_SETS")), len(table))

    def test_gap_is_the_maps(self) -> None:
        text = _read(APP / "systems" / "progress" / "kill_line.galaxy")
        self.assertEqual(round(float(_constant(text, "fixed", "c_KILL_LINE_GAP")) * 1000), kill_line.GAP_1000)

    def test_death_trigger_asks_one_rule_for_the_line_and_the_bounty(self) -> None:
        text = _read(APP / "systems" / "progress" / "wallet.galaxy")
        trigger = _body(text, "bool gt_Bounty_Func (")
        self.assertIn("gf_KillLine(gf_HeroKillPlayer(lv_killer, EventUnit()), lv_killer);", trigger)
        self.assertIn("gf_BountyPay(lv_killer, EventUnit());", trigger)
        pay = _body(text, "bool gf_BountyPay (")
        self.assertIn("lv_player = gf_HeroKillPlayer(lp_killer, lp_victim);", pay)
        self.assertIn("lv_player = gf_DefenseKillPlayer(lp_killer, lp_victim);", pay)
        # Negative: the line is no part of the payment. A victim that costs nothing still gets one.
        self.assertNotIn("gf_KillLine(", _body(text, "bool gf_BountyPay ("))

    def test_table_is_made_before_the_death_trigger(self) -> None:
        text = _read(APP / "main.galaxy")
        self.assertLess(
            text.index('include "scripts/app/systems/progress/kill_line"'),
            text.index('include "scripts/app/systems/progress/wallet"'),
        )
        self.assertLess(text.index("gf_KillLineInit();"), text.index("gt_Wallet_Init();"))

    def test_harness_waits_measure_the_gap(self) -> None:
        text = _read(HARNESS)
        gap = kill_line.GAP_1000 / 1000.0
        # gf_PgKlKill waits 0.25 s after its shot: the next kill row is that much later.
        self.assertIn("Wait(0.25, c_timeGame);", _body(text, "bool gf_PgKlKill ("))
        self.assertLess(float(_constant(text, "fixed", "c_PG_KL_INSIDE")) + 2 * 0.25, gap)
        self.assertGreater(float(_constant(text, "fixed", "c_PG_KL_PAST")), gap + 0.5)

    def test_harness_values_match_the_checks(self) -> None:
        text = _read(HARNESS)
        self.assertEqual(_constant(text, "string", "c_PG_KL_NO_SOUND"), kill_line.NO_SOUND)
        self.assertNotIn(kill_line.NO_SOUND, kill_line.LINES.values())
        # The hero scenario's victim costs nothing (bounty_free uses the same type).
        self.assertIn('gf_PgKlKill(gv_tPSUNIT[1], "Broodling")', _body(text, "void gf_PgKlHero ()"))
        # The table is the map's again before the control.
        unit = _body(text, "void gf_PgKlUnit ()")
        self.assertLess(unit.index("gf_KillLineSet("), unit.index("gf_KillLineInit();"))
        self.assertLess(unit.index("gf_KillLineInit();"), unit.index('"heroSaid"'))


if __name__ == "__main__":
    unittest.main()
