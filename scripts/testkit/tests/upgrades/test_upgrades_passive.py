"""Host tests for the upgrades profile, group `passive`: its checks pass on
the rows a correct game banks and fail on each fault (R-UPG-13, 16, 20 to 22)."""

from __future__ import annotations

import unittest

from testkit import galaxy_source
from testkit.profiles.upgrades import spec as upgrades
from testkit.profiles.upgrades import upgrades_passive as passive
from testkit.profiles.upgrades.upgrades_base import COMMANDER, OTHER_BODY, ROW_AMMO, ROW_ARMOR, ROW_ENERGY
from testkit.tests.upgrades.checkrun import SectionCase, failed, run, state, tagged

HIT = 10000                         # one hit of the damage effect at rank 0, x 1000
# The skills with an energy cost (UpgradeData.xml SCOBAUpgEnergy), x 1000, and
# one with no cost entry: the harness banks it as "heal:none".
DATA = {
    "heal": None, "VoodooShield": 30000, "GuardianShield": 75000, "BlindingCloud": 100000, "ForceField": 50000,
    "InvulnerabilityShield": 75000, "DisablingCloud": 75000, "Irradiate": 25000, "TemporalField": 75000,
    "BuildingStasis": 50000, "KarassPsiStorm": 75000, "Frenzy": 25000, "RogueGhostCloak": 25000,
    "ArtanisVortex": 75000, "BansheeCloak": 25000,
}
ALL7 = {ROW_ARMOR: 7, ROW_ENERGY: 7, ROW_AMMO: 7}


def costs(rank: int) -> str:
    return "".join(f"{name}:none " if cost is None else f"{name}:{cost * (1000 - passive.STEP * rank) // 1000} "
                   for name, cost in DATA.items())


def armor_step(rank: int) -> dict:
    left = 1000 - passive.STEP * rank
    return {"Tech": rank, "Fraction": left, "Fraction2": 1000, "Buff": 1, "Loss": HIT * left // 1000}


def armor_rows() -> dict:
    rows = {f"r{rank}": armor_step(rank) for rank in range(8)}
    rows.update({"down3": armor_step(3), "down0": armor_step(0)})
    return tagged(rows)


def shots(rank: int) -> dict:
    return {"Shots": 40, "Min": 1000 * (1 + rank), "Max": 1000 * (4 + rank), "Sum": 40 * 1000 * (rank + 2) + 20000,
            "Tech": rank, "Amount": str(1 + rank), "Amount2": "1"}


def ammo_rows() -> dict:
    return tagged({"r0": shots(0), "r1": shots(1), "r7": shots(7)}, random="3")


def cast(rank: int) -> dict:
    return {"Ordered": True, "Spent": 30000 * (1000 - passive.STEP * rank) // 1000, "Regen": 0, "Tech": rank,
            "Costs": costs(rank), "Costs2": costs(0)}


def energy_rows() -> dict:
    return tagged({"r0": cast(0), "r1": cast(1), "r7": cast(7), "back0": cast(0)}, skillRow=1, skills=len(DATA))


def body_rows() -> dict:
    return tagged(
        {"k0": shots(0), "k7": {**shots(0), **state(ALL7, on={})}, "t7": state(ALL7)},
        bodyType=OTHER_BODY, backType=COMMANDER, k0Loss=HIT, k7Loss=HIT, k7Buff=0, k7Costs=costs(0),
        t7Loss=HIT * 650 // 1000, t7Costs=costs(7),
    )


class ArmorTests(SectionCase):
    section = "passive_armor"

    def check(self, checks):
        passive.check_armor(checks)

    def rows(self):
        return armor_rows()

    def test_correct_rows_pass(self):
        self.passes(55)

    def test_a_rank_that_takes_nothing_off_fails(self):
        got = self.fails(r3Loss=HIT)
        self.assertIn("r3 loss", got)
        self.assertIn("r2->r3Loss", got)

    def test_a_level_the_engine_lacks_fails(self):
        self.assertEqual(self.fails(r5Tech=4), ["r5Tech"])

    def test_the_field_of_the_other_player_moving_fails(self):
        self.assertEqual(self.fails(r7Fraction2=650), ["r7Fraction2"])

    def test_a_level_that_does_not_come_off_fails(self):
        got = self.fails(down0Fraction=650, down0Loss=HIT * 650 // 1000)
        self.assertEqual(got, ["down0Fraction", "down0 loss"])

    def test_no_buff_on_tosh_fails(self):
        self.assertEqual(self.fails(r1Buff=0), ["r1Buff"])


class AmmoTests(SectionCase):
    section = "passive_ammo"

    def check(self, checks):
        passive.check_ammo(checks)

    def rows(self):
        return ammo_rows()

    def test_correct_rows_pass(self):
        self.passes(15)

    def test_a_rank_with_no_damage_fails(self):
        got = self.fails(**{"r7" + key: value for key, value in shots(0).items() if key != "Tech"})
        self.assertIn("r7Min", got)
        self.assertIn("r7 mean shot", got)

    def test_seven_levels_given_as_one_fails(self):
        self.assertEqual(self.fails(r7Tech=1), ["r7Tech"])

    def test_the_amount_of_the_other_player_moving_fails(self):
        self.assertEqual(self.fails(r1Amount2="2"), ["r1Amount2"])


class EnergyTests(SectionCase):
    section = "passive_energy"

    def check(self, checks):
        passive.check_energy(checks)

    def rows(self):
        return energy_rows()

    def test_correct_rows_pass(self):
        self.passes(20)

    def test_the_data_holds_fourteen_skills(self):
        self.assertEqual(sum(1 for cost in DATA.values() if cost), passive.ENERGY_SKILLS)

    def test_a_skill_the_upgrade_lacks_fails(self):
        left = costs(7).replace("Frenzy:16250", "Frenzy:25000")
        self.assertEqual(self.fails(r7Costs=left), ["r7 every skill cost"])

    def test_a_skill_with_no_cost_that_gets_one_fails(self):
        self.assertIn("heal:none ", costs(1))
        self.assertEqual(self.fails(r1Costs=costs(1).replace("heal:none", "heal:-250")), ["r1 every skill cost"])

    def test_a_skill_with_no_cost_is_not_a_paid_skill(self):
        # The word "none" is no cost of 0: it is in no cost table.
        self.assertNotIn("heal", passive._costs(run(passive.check_energy, {self.section: energy_rows()}),
                                                self.section, "r0", "Costs"))

    def test_the_harness_reads_no_cost_of_an_ability_without_one(self):
        # A read of Cost[0] on an ability with no cost entry is a trigger
        # error (run upgrades/20261202-112628): the count is read first.
        body = galaxy_source.body(galaxy_source.read(upgrades.HARNESS / "upgrades" / "upgrades_passive.galaxy"),
                                  "string gf_UgpCostOf (string lp_abil, int lp_player)")
        count = body.index('CatalogFieldValueCount(c_gameCatalogAbil, lp_abil, "Cost", lp_player) < 1')
        self.assertLess(count, body.index("CatalogFieldValueGet("))
        self.assertIn('return "none";', body)

    def test_the_costs_of_the_other_player_moving_fail(self):
        self.assertEqual(self.fails(r7Costs2=costs(7)), ["r7 player 2 costs"])

    def test_a_cast_at_the_data_cost_fails(self):
        self.assertEqual(self.fails(r7Spent=30000), ["r7 cast"])

    def test_a_level_that_does_not_come_off_fails(self):
        got = self.fails(back0Costs=costs(7), back0Spent=19500)
        self.assertEqual(got, ["back0 every skill cost", "back0 cast"])

    def test_a_missing_skill_fails(self):
        self.assertIn("skills with an energy cost", self.fails(r0Costs=costs(0).replace("BansheeCloak:25000 ", "")))


class BodyTests(SectionCase):
    section = "passive_body"

    def check(self, checks):
        passive.check_body(checks)

    def rows(self):
        return body_rows()

    def test_correct_rows_pass(self):
        self.passes(18)

    def test_a_rank_lost_on_the_switch_fails(self):
        self.assertEqual(self.fails(k7Ranks=state()["Ranks"]), ["k7Ranks"])

    def test_a_level_left_on_kerrigan_fails(self):
        self.assertEqual(self.fails(k7TechArmor=7), ["k7TechArmor"])

    def test_kerrigan_taking_less_fails(self):
        self.assertEqual(self.fails(k7Loss=HIT * 650 // 1000), ["a hit on Kerrigan is as before"])

    def test_the_shot_from_kerrigan_hitting_harder_fails(self):
        got = self.fails(k7Sum=shots(7)["Sum"], k7Max=shots(7)["Max"])
        self.assertEqual(got, ["Tosh's shot is as before", "k7Max"])

    def test_a_lower_skill_cost_on_kerrigan_fails(self):
        self.assertEqual(self.fails(k7Costs=costs(7)), ["the skill cost is the data's"])

    def test_levels_not_back_on_tosh_fail(self):
        got = self.fails(**{"t7" + key: value for key, value in state(ALL7, on={}).items()})
        self.assertIn("t7TechArmor", got)
        self.assertIn("t7RanksOn", got)


class PassiveGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self):
        data = {"passive_armor": armor_rows(), "passive_ammo": ammo_rows(), "passive_energy": energy_rows(),
                "passive_body": body_rows()}
        checks = run(passive.check_passive, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row["section"] for row in checks.results}, set(data))


if __name__ == "__main__":
    unittest.main()
