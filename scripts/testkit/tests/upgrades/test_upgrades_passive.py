"""Host tests for the upgrades profile, group `passive`: its checks pass on
the rows a correct game banks and fail on each fault (R-UPG-13, 16, 20 to 22)."""

from __future__ import annotations

import unittest

from testkit import galaxy_source
from testkit.bank import BankSection
from testkit.checks import Checks
from testkit.profiles.upgrades import spec as upgrades
from testkit.profiles.upgrades import upgrades_passive as passive
from testkit.profiles.upgrades.upgrades_base import COMMANDER, OTHER_BODY, ROW_AMMO, ROW_ARMOR, ROW_ENERGY
from testkit.tests.upgrades.checkrun import SectionCase, State, failed, run, tagged

HIT = 10000  # one hit of the damage effect at rank 0, x 1000
# Every skill's energy cost by row (R-PROG-80; UpgradeData.xml SCOBAUpgEnergy), x 1000.
ROWS = (
    ("heal", "VoodooShield", "HydraliskFrenzy", "ZHybridGravitonPrison"),
    ("GuardianShield", "BlindingCloud", "Irradiate", "ForceField"),
    ("InvulnerabilityShield", "SpectreShield", "MindBlast", "TemporalField"),
    ("NanoRepair", "ZeratulBlink", "KarassPsiStorm", "StunningBlast"),
    ("Frenzy", "RogueGhostCloak", "Implosion", "ArtanisVortex"),
    ("SummonCompanion", "BansheeCloak", "HeroNuclearStrike", "ZHybridPsionicShockwave"),
)
DATA = {name: cost for row, cost in zip(ROWS, (15000, 25000, 35000, 45000, 55000, 75000), strict=True) for name in row}
ALL7 = {ROW_ARMOR: 7, ROW_ENERGY: 7, ROW_AMMO: 7}


def costs(rank: int) -> str:
    return "".join(
        f"{name}:none " if cost is None else f"{name}:{cost * (1000 - passive.STEP * rank) // 1000} "
        for name, cost in DATA.items()
    )


def armor_step(rank: int) -> BankSection:
    left = 1000 - passive.STEP * rank
    return {"Tech": rank, "Fraction": left, "Fraction2": 1000, "Buff": 1, "Loss": HIT * left // 1000}


def armor_rows() -> BankSection:
    rows = {f"r{rank}": armor_step(rank) for rank in range(8)}
    rows.update({"down3": armor_step(3), "down0": armor_step(0)})
    return tagged(rows)


def shots(rank: int) -> BankSection:
    return {
        "Shots": 40,
        "Min": 1000 * (1 + rank),
        "Max": 1000 * (4 + rank),
        "Sum": 40 * 1000 * (rank + 2) + 20000,
        "Tech": rank,
        "Amount": str(1 + rank),
        "Amount2": "1",
    }


AMMO_TOP = 21  # Ammunition's last rank (operator 2026-12-09)


def ammo_rows() -> BankSection:
    return tagged({"r0": shots(0), "r1": shots(1), "r7": shots(7), "rTop": shots(AMMO_TOP)}, random="3", top=AMMO_TOP)


def cast(rank: int) -> BankSection:
    return {
        "Ordered": True,
        "Spent": 15000 * (1000 - passive.STEP * rank) // 1000,
        "Regen": 0,
        "Tech": rank,
        "Costs": costs(rank),
        "Costs2": costs(0),
    }


def energy_rows() -> BankSection:
    return tagged({"r0": cast(0), "r1": cast(1), "r7": cast(7), "back0": cast(0)}, skillRow=1, skills=len(DATA))


def body_rows() -> BankSection:
    return tagged(
        {"k0": shots(0), "k7": {**shots(0), **State(ranks=ALL7, on={}).row()}, "t7": State(ranks=ALL7).row()},
        bodyType=OTHER_BODY,
        backType=COMMANDER,
        k0Loss=HIT,
        k7Loss=HIT,
        k7Buff=0,
        k7Costs=costs(0),
        t7Loss=HIT * 650 // 1000,
        t7Costs=costs(7),
    )


class ArmorTests(SectionCase):
    section = "passive_armor"

    def check(self, checks: Checks) -> None:
        passive.check_armor(checks)

    def rows(self) -> BankSection:
        return armor_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(55)

    def test_a_rank_that_takes_nothing_off_fails(self) -> None:
        got = self.fails(r3Loss=HIT)
        self.assertIn("r3 loss", got)
        self.assertIn("r2->r3Loss", got)

    def test_a_level_the_engine_lacks_fails(self) -> None:
        self.assertEqual(self.fails(r5Tech=4), ["r5Tech"])

    def test_the_field_of_the_other_player_moving_fails(self) -> None:
        self.assertEqual(self.fails(r7Fraction2=650), ["r7Fraction2"])

    def test_a_level_that_does_not_come_off_fails(self) -> None:
        got = self.fails(down0Fraction=650, down0Loss=HIT * 650 // 1000)
        self.assertEqual(got, ["down0Fraction", "down0 loss"])

    def test_no_buff_on_tosh_fails(self) -> None:
        self.assertEqual(self.fails(r1Buff=0), ["r1Buff"])


class AmmoTests(SectionCase):
    section = "passive_ammo"

    def check(self, checks: Checks) -> None:
        passive.check_ammo(checks)

    def rows(self) -> BankSection:
        return ammo_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(15)

    def test_a_rank_with_no_damage_fails(self) -> None:
        got = self.fails(**{"r7" + key: value for key, value in shots(0).items() if key != "Tech"})
        self.assertIn("r7Min", got)
        self.assertIn("r7 mean shot", got)

    def test_seven_levels_given_as_one_fails(self) -> None:
        self.assertEqual(self.fails(r7Tech=1), ["r7Tech"])

    def test_the_amount_of_the_other_player_moving_fails(self) -> None:
        self.assertEqual(self.fails(r1Amount2="2"), ["r1Amount2"])

    def test_the_last_rank_capped_at_seven_fails(self) -> None:
        # The engine upgrade left at 7 levels: rank 21 hits as rank 7.
        got = self.fails(**{"rTop" + key: value for key, value in shots(7).items()})
        self.assertIn("rTopTech", got)
        self.assertIn("rTopMin", got)
        self.assertIn("rTop mean shot", got)

    def test_a_row_of_seven_ranks_fails(self) -> None:
        self.assertEqual(self.fails(top=7), ["top"])


class EnergyTests(SectionCase):
    section = "passive_energy"

    def check(self, checks: Checks) -> None:
        passive.check_energy(checks)

    def rows(self) -> BankSection:
        return energy_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(20)

    def test_every_skill_costs_energy(self) -> None:
        self.assertEqual(sum(1 for cost in DATA.values() if cost), passive.ENERGY_SKILLS)

    def test_a_skill_the_upgrade_lacks_fails(self) -> None:
        left = costs(7).replace("Frenzy:35750", "Frenzy:55000")
        self.assertEqual(self.fails(r7Costs=left), ["r7 every skill cost"])

    def test_a_skill_that_loses_its_cost_fails(self) -> None:
        # Negative (R-PROG-80): a skill banked with no cost entry.
        self.assertIn("heal:14250 ", costs(1))
        self.assertEqual(self.fails(r1Costs=costs(1).replace("heal:14250", "heal:none")), ["r1 every skill cost"])

    def test_a_skill_with_no_cost_is_not_a_paid_skill(self) -> None:
        # The word "none" is no cost of 0: it is in no cost table.
        rows = energy_rows()
        rows["r0Costs"] = costs(0).replace("heal:15000", "heal:none")
        self.assertNotIn(
            "heal", passive._costs(run(passive.check_energy, {self.section: rows}), self.section, "r0", "Costs")
        )

    def test_the_harness_reads_no_cost_of_an_ability_without_one(self) -> None:
        # A read of Cost[0] on an ability with no cost entry is a trigger
        # error (run upgrades/20261202-112628): the count is read first.
        body = galaxy_source.body(
            galaxy_source.read(upgrades.HARNESS / "upgrades" / "upgrades_passive.galaxy"),
            "string gf_UgpCostOf (string lp_abil, int lp_player)",
        )
        count = body.index('CatalogFieldValueCount(c_gameCatalogAbil, lp_abil, "Cost", lp_player) < 1')
        self.assertLess(count, body.index("CatalogFieldValueGet("))
        self.assertIn('return "none";', body)

    def test_the_costs_of_the_other_player_moving_fail(self) -> None:
        self.assertEqual(self.fails(r7Costs2=costs(7)), ["r7 player 2 costs"])

    def test_a_cast_at_the_data_cost_fails(self) -> None:
        self.assertEqual(self.fails(r7Spent=15000), ["r7 cast"])

    def test_a_level_that_does_not_come_off_fails(self) -> None:
        got = self.fails(back0Costs=costs(7), back0Spent=9750)
        self.assertEqual(got, ["back0 every skill cost", "back0 cast"])

    def test_a_missing_skill_fails(self) -> None:
        self.assertIn("skills with an energy cost", self.fails(r0Costs=costs(0).replace("BansheeCloak:75000 ", "")))


class BodyTests(SectionCase):
    section = "passive_body"

    def check(self, checks: Checks) -> None:
        passive.check_body(checks)

    def rows(self) -> BankSection:
        return body_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(18)

    def test_a_rank_lost_on_the_switch_fails(self) -> None:
        self.assertEqual(self.fails(k7Ranks=State().row()["Ranks"]), ["k7Ranks"])

    def test_a_level_left_on_kerrigan_fails(self) -> None:
        self.assertEqual(self.fails(k7TechArmor=7), ["k7TechArmor"])

    def test_kerrigan_taking_less_fails(self) -> None:
        self.assertEqual(self.fails(k7Loss=HIT * 650 // 1000), ["a hit on Kerrigan is as before"])

    def test_the_shot_from_kerrigan_hitting_harder_fails(self) -> None:
        got = self.fails(k7Sum=shots(7)["Sum"], k7Max=shots(7)["Max"])
        self.assertEqual(got, ["Tosh's shot is as before", "k7Max"])

    def test_a_lower_skill_cost_on_kerrigan_fails(self) -> None:
        self.assertEqual(self.fails(k7Costs=costs(7)), ["the skill cost is the data's"])

    def test_levels_not_back_on_tosh_fail(self) -> None:
        got = self.fails(**{"t7" + key: value for key, value in State(ranks=ALL7, on={}).row().items()})
        self.assertIn("t7TechArmor", got)
        self.assertIn("t7RanksOn", got)


class PassiveGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self) -> None:
        data = {
            "passive_armor": armor_rows(),
            "passive_ammo": ammo_rows(),
            "passive_energy": energy_rows(),
            "passive_body": body_rows(),
        }
        checks = run(passive.check_passive, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row.section for row in checks.results}, set(data))


if __name__ == "__main__":
    unittest.main()
