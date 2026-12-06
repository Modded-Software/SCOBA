"""Host tests for the progression profile: the `stats` group's pool and switch checks."""

from __future__ import annotations

import unittest

from testkit.bank import BankSection, BankValue
from testkit.checks import Checks
from testkit.profiles.progress import spec as progress


def pool_row(t: str, life: int, life_max: int, energy: int, energy_max: int) -> BankSection:
    """One gf_PgPoolRow: the unit's pools x 1000, and bars that show them."""
    hp = life / life_max
    nrg = energy / energy_max
    return {
        f"{t}Life1000": life * 1000,
        f"{t}LifeMax1000": life_max * 1000,
        f"{t}Energy1000": energy * 1000,
        f"{t}EnergyMax1000": energy_max * 1000,
        f"{t}BarHpCur": life,
        f"{t}BarHpMax": life_max,
        f"{t}BarNrgCur": energy,
        f"{t}BarNrgMax": energy_max,
        f"{t}BarHpR": int(30 + 70 * (1.0 - hp)),
        f"{t}BarHpG": int(100 * hp),
        f"{t}BarHpB": int(30 * hp),
        f"{t}BarNrgR": int(20 * nrg),
        f"{t}BarNrgG": int(60 * nrg),
        f"{t}BarNrgB": int(100 * nrg),
    }


def target_row(t: str, life: int, life_max: int, data: int = 45) -> BankSection:
    """One gf_PgTargetRow: a Marine (45 by its data) and the target bar."""
    return {
        f"{t}Cur": life,
        f"{t}Max": life_max,
        f"{t}Life1000": life * 1000,
        f"{t}LifeMax1000": life_max * 1000,
        f"{t}LifeMaxData1000": data * 1000,
    }


def pool_section(kept: int = 55, **changes: BankValue) -> BankSection:
    """The stat_pool scenario. kept: the life and energy left at half after ten points."""
    section: BankSection = {}
    for row in (
        pool_row("t0", 100, 100, 100, 100),
        pool_row("full", 101, 101, 100, 100),
        pool_row("half", 50, 100, 50, 100),
        pool_row("life", kept, 110, 50, 100),
        pool_row("energy", kept, 110, kept, 110),
        pool_row("top", 110, 110, 110, 110),
        target_row("plain", 45, 45),
        target_row("raised", 90, 90),
        target_row("hurt", 30, 90),
    ):
        section.update(row)
    section.update(changes)
    return section


class ProgressStatPoolCheckTests(unittest.TestCase):
    def failures(self, section: BankSection) -> int:
        checks = Checks({"stat_pool": section})
        progress.check_stat_pool(checks)
        return checks.failures

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(pool_section()), 0)

    def test_value_kept_or_raised_by_the_gain_passes(self) -> None:
        # What the engine does to the value is not asserted: 50, 55 and 60 pass.
        self.assertEqual(self.failures(pool_section(kept=50)), 0)
        self.assertEqual(self.failures(pool_section(kept=60)), 0)

    def test_full_life_that_stays_at_100_passes(self) -> None:
        self.assertEqual(self.failures(pool_section(fullLife1000=100000, fullBarHpCur=100)), 0)

    def test_bar_with_the_data_max_fails(self) -> None:
        # Operator 2026-11-30: 101/100 after one max HP point.
        self.assertGreater(self.failures(pool_section(fullBarHpMax=100)), 0)

    def test_a_fill_tint_that_ignores_the_share_fails(self) -> None:
        # Negative: half life still green, half energy still full blue.
        self.assertGreater(self.failures(pool_section(halfBarHpR=30, halfBarHpG=100)), 0)
        self.assertGreater(self.failures(pool_section(halfBarNrgB=100)), 0)

    def test_energy_bar_with_the_data_max_fails(self) -> None:
        self.assertGreater(self.failures(pool_section(energyBarNrgMax=100)), 0)

    def test_max_that_did_not_move_fails(self) -> None:
        section = pool_section(lifeLifeMax1000=100000, lifeBarHpMax=100, lifeLife1000=60000, lifeBarHpCur=60)
        self.assertGreater(self.failures(section), 0)

    def test_points_that_fill_the_life_fail(self) -> None:
        self.assertGreater(self.failures(pool_section(lifeLife1000=110000, lifeBarHpCur=110)), 0)

    def test_points_that_cost_life_fail(self) -> None:
        self.assertGreater(self.failures(pool_section(lifeLife1000=40000, lifeBarHpCur=40)), 0)

    def test_life_points_that_move_the_energy_fail(self) -> None:
        self.assertGreater(self.failures(pool_section(lifeEnergyMax1000=110000, lifeBarNrgMax=110)), 0)

    def test_energy_points_that_move_the_life_fail(self) -> None:
        self.assertGreater(self.failures(pool_section(energyLife1000=60000, energyBarHpCur=60)), 0)

    def test_pool_that_cannot_be_filled_fails(self) -> None:
        # The max reads 110 and the hero holds 100: no pool.
        self.assertGreater(self.failures(pool_section(topLife1000=100000, topBarHpCur=100)), 0)

    def test_target_bar_with_the_data_max_fails(self) -> None:
        self.assertGreater(self.failures(pool_section(raisedMax=45, raisedCur=45, hurtMax=45)), 0)

    def test_target_whose_max_was_not_raised_fails(self) -> None:
        section = pool_section()
        section.update(target_row("raised", 45, 45))
        section.update(target_row("hurt", 30, 45))
        self.assertGreater(self.failures(section), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


TOSH_DATA = (100000, 0, 100000, 1000, 3000)  # energy regen 1/s (R-PROG-81)
KERRIGAN_DATA = (100000, 0, 100000, 1000, 3500)


def stat_row(t: str, data: tuple[int, int, int, int, int], points: int) -> BankSection:
    """One gf_PgStatRow: points in max HP, HP regen and speed, with their values."""
    regen = progress.REGEN_BASE_1000 + (100000 + 1000 * points) * points // 1000
    values = (100000 + 1000 * points, regen, data[2], data[3], data[4] * (100 + points) // 100)
    row: BankSection = {f"{t}Points": 0, f"{t}Pick": -1, f"{t}L5": 0, f"{t}SpeedStacks": points}
    for i in range(5):
        row[f"{t}L{i}"] = points if i in (progress.LIFE, progress.LIFE_REGEN, progress.SPEED) else 0
        row[f"{t}V{i}"] = values[i]
        row[f"{t}B{i}"] = data[i]
    return row


def switch_section(**changes: BankValue) -> BankSection:
    """The stat_switch scenario: ten points each, Tosh, Kerrigan, cleared, back on Tosh."""
    section: BankSection = {"toshType": "ToshSCOBA", "kerriganType": "KerriganSCOBA", "switched": True, "back": True}
    for row in (
        stat_row("tosh", TOSH_DATA, 10),
        stat_row("kerrigan", KERRIGAN_DATA, 10),
        pool_row("kerriganBar", 110, 110, 100, 100),
        stat_row("cleared", KERRIGAN_DATA, 0),
        stat_row("back", TOSH_DATA, 0),
    ):
        section.update(row)
    section.update(changes)
    return section


class ProgressStatSwitchCheckTests(unittest.TestCase):
    def failures(self, section: BankSection) -> int:
        checks = Checks({"stat_switch": section})
        progress.check_stat_switch(checks)
        return checks.failures

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(switch_section()), 0)

    def test_body_that_keeps_its_data_values_fails(self) -> None:
        # Before R-PROG-16: the panel showed +10 % and Kerrigan had her data values.
        plain = stat_row("kerrigan", KERRIGAN_DATA, 0)
        changes = {key: plain[key] for key in plain if "V" in key}
        self.assertGreater(self.failures(switch_section(**changes)), 0)

    def test_speed_stacks_not_on_the_new_body_fail(self) -> None:
        self.assertGreater(self.failures(switch_section(kerriganSpeedStacks=0)), 0)

    def test_speed_stacks_that_are_not_the_points_fail(self) -> None:
        self.assertGreater(self.failures(switch_section(toshSpeedStacks=9)), 0)

    def test_speed_property_that_shows_no_buff_passes(self) -> None:
        # Raw (O-PROG-27): the engine may keep the property at the data value under a buff.
        self.assertEqual(self.failures(switch_section(kerriganV4=KERRIGAN_DATA[4], toshV4=TOSH_DATA[4])), 0)

    def test_speed_stacks_left_with_no_points_fail(self) -> None:
        self.assertGreater(self.failures(switch_section(clearedSpeedStacks=10)), 0)
        self.assertGreater(self.failures(switch_section(backSpeedStacks=10)), 0)

    def test_missing_speed_stacks_fail(self) -> None:
        section = switch_section()
        del section["kerriganSpeedStacks"]
        self.assertGreater(self.failures(section), 0)

    def test_regen_not_written_at_the_switch_fails(self) -> None:
        self.assertGreater(self.failures(switch_section(kerriganV1=progress.REGEN_BASE_1000)), 0)

    def test_bar_of_the_new_body_with_the_data_max_fails(self) -> None:
        self.assertGreater(self.failures(switch_section(kerriganBarBarHpMax=100)), 0)

    def test_body_left_that_keeps_the_points_fails(self) -> None:
        # Tosh had 110 when he was left; with no points he is back at 100.
        self.assertGreater(self.failures(switch_section(backV0=110000)), 0)

    def test_points_cleared_that_stay_on_the_body_fail(self) -> None:
        self.assertGreater(self.failures(switch_section(clearedV4=3850)), 0)

    def test_no_switch_fails(self) -> None:
        self.assertGreater(self.failures(switch_section(switched=False)), 0)

    def test_switch_to_the_same_type_fails(self) -> None:
        self.assertGreater(self.failures(switch_section(kerriganType="ToshSCOBA")), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


PCT_TEXTS = ("101 (+1%)", "1.1 /s (0.1% of max HP)", "101 (+1%)", "1.01 /s (+1%)", "3.03 (+1%)")


def pct_row(t: str, stat: int | None) -> BankSection:
    """One gf_PgStatRow of stat_pct: no point (t0), or one point in one stat alone."""
    values = [100000, progress.REGEN_BASE_1000, 100000, 1000, 3000]
    row: BankSection = {f"{t}Points": 0, f"{t}Pick": -1 if stat is None else stat, f"{t}L5": 0, f"{t}SpeedStacks": 0}
    if stat == progress.LIFE_REGEN:
        values[stat] += 100
    elif stat == progress.SPEED:
        row[f"{t}SpeedStacks"] = 1
        values[stat] = 3030
    elif stat is not None:
        values[stat] = round(values[stat] * 1.01)
    for i in range(5):
        row[f"{t}L{i}"] = 1 if i == stat else 0
        row[f"{t}V{i}"] = values[i]
        row[f"{t}B{i}"] = TOSH_DATA[i]
        row[f"{t}Text{i}"] = PCT_TEXTS[i] if i == stat else "100 (+0%)"
    if stat is not None:
        row[f"{t}Spent"] = True
    return row


def pct_section(**changes: BankValue) -> BankSection:
    section = pct_row("t0", None)
    for stat in range(5):
        section.update(pct_row(f"s{stat}", stat))
    section.update(changes)
    return section


class ProgressStatPctCheckTests(unittest.TestCase):
    def failures(self, section: BankSection) -> int:
        checks = Checks({"stat_pct": section})
        progress.check_stat_pct(checks)
        return checks.failures

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(pct_section()), 0)

    def test_speed_point_with_no_stack_fails(self) -> None:
        # R-PROG-17: the point is the buff's stack.
        self.assertGreater(self.failures(pct_section(s4SpeedStacks=0)), 0)

    def test_speed_point_with_two_stacks_fails(self) -> None:
        self.assertGreater(self.failures(pct_section(s4SpeedStacks=2)), 0)

    def test_speed_property_that_shows_no_buff_passes(self) -> None:
        # Raw (O-PROG-27).
        self.assertEqual(self.failures(pct_section(s4V4=3000)), 0)

    def test_stack_for_a_point_in_another_stat_fails(self) -> None:
        self.assertGreater(self.failures(pct_section(s0SpeedStacks=1)), 0)

    def test_stack_with_no_point_fails(self) -> None:
        self.assertGreater(self.failures(pct_section(t0SpeedStacks=1)), 0)

    def test_point_that_moves_another_stat_fails(self) -> None:
        self.assertGreater(self.failures(pct_section(s2V0=101000)), 0)

    def test_speed_point_that_moves_another_stat_fails(self) -> None:
        self.assertGreater(self.failures(pct_section(s4V2=101000)), 0)

    def test_other_point_that_moves_the_speed_property_fails(self) -> None:
        # No stack, so the property is the data value: a script wrote it.
        self.assertGreater(self.failures(pct_section(s0V4=3030)), 0)

    def test_point_with_no_gain_fails(self) -> None:
        self.assertGreater(self.failures(pct_section(s0V0=100000)), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


if __name__ == "__main__":
    unittest.main()
