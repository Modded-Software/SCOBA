"""Host tests for the progression profile: the XP arithmetic and the `xp` group's checks."""

from __future__ import annotations

import unittest
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from testkit.bank import BankData, BankSection, BankValue
from testkit.checks import Checks
from testkit.galaxy_source import body, constant, read
from testkit.profiles.progress import progress_xp
from testkit.profiles.progress import spec as progress

ROOT = Path(__file__).resolve().parents[4]
APP = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app"
HARNESS = ROOT / "scripts" / "testkit" / "galaxy" / "progress" / "progress_xp.galaxy"


class Kill(BaseModel):
    """How the victim died: whether the death trigger saw it, and the damage it took."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    seen: bool = True
    damage: int = progress.XP_LIFE


def xp_section(award: int, dist100: int, factor1000: int, t1_xp: int, **kill: int | bool) -> BankSection:
    """One XP scenario as the harness banks it: rows t0, kill, t1. `kill`: Kill fields."""
    how = Kill.model_validate(kill)
    damage = how.damage
    return {
        "dead": True,
        "killSeen": how.seen,
        "strays": 0,
        "realDist100": dist100,
        "victimLife1000": damage * 1000,
        "t0Xp": 0,
        "t0Level": 1,
        "killXp": award,
        "killAward": award,
        "killDamage100": damage * 100,
        "killDist100": dist100,
        "killFactor1000": factor1000,
        "t1Xp": t1_xp,
        "t1Level": 1,
    }


def heal_section(**changes: BankValue) -> BankSection:
    """The xp_heal scenario as the harness banks it (gf_PgXpHeal)."""
    section: BankSection = {
        "steps": "1,0,1,12,1,0,1",
        "carry1000": 0,
        "sum800": 100,
        "sum300": 37,
        "sumSmall": 0,
        "zero": 0,
        "below": 0,
        "noHero": 0,
        "carryEnd1000": 0,
    }
    section.update(changes)
    return section


def curve_section(costs: list[int] | None = None, **changes: BankValue) -> BankSection:
    """The xp_curve scenario as the harness banks it (gf_PgXpCurve)."""
    costs = costs or [level * 300 for level in range(1, 31)]
    section: BankSection = {
        "costs": "".join(f"{cost}," for cost in costs),
        "sumTo30": sum(costs[:29]),
        "step": 300,
        "short1Level": 1,
        "short1Xp": 299,
        "full1Level": 2,
        "full1Xp": 0,
        "short29Level": 29,
        "short29Xp": 8699,
        "full29Level": 30,
        "full29Xp": 0,
        "allLevel": 30,
        "allXp": 0,
        "allShortLevel": 29,
        "allShortXp": 8699,
    }
    section.update(changes)
    return section


class ProgressXpCurveTests(unittest.TestCase):
    """R-PROG-9: the check of the cost of a level, and the map code it stands on."""

    def failures(self, section: BankSection | None) -> int:
        checks = Checks({} if section is None else {"xp_curve": section})
        progress_xp.check_xp_curve(checks)
        return checks.failures

    def test_cost_is_the_level_by_300(self) -> None:
        self.assertEqual([progress_xp.level_cost(level) for level in (1, 2, 14, 29, 30)], [300, 600, 4200, 8700, 9000])
        self.assertEqual(sum(progress_xp.level_cost(level) for level in range(1, 15)), 31500)
        self.assertEqual(sum(progress_xp.level_cost(level) for level in range(1, 30)), progress_xp.XP_TO_TOP)

    def test_old_cost_differs_from_level_3_on(self) -> None:
        self.assertEqual([progress_xp.old_level_cost(level) for level in (1, 2, 3)], [300, 600, 902])
        for level in range(3, 31):
            self.assertNotEqual(progress_xp.old_level_cost(level), progress_xp.level_cost(level))

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(curve_section()), 0)

    def test_old_curve_fails(self) -> None:
        old = [progress_xp.old_level_cost(level) for level in range(1, 31)]
        self.assertGreater(self.failures(curve_section(old)), 0)

    def test_one_old_cost_fails(self) -> None:
        costs = [level * 300 for level in range(1, 31)]
        costs[9] = progress_xp.old_level_cost(10)
        self.assertGreater(self.failures(curve_section(costs, sumTo30=130500)), 0)

    def test_short_list_fails(self) -> None:
        self.assertGreater(self.failures(curve_section([300, 600])), 0)

    def test_level_one_xp_short_fails(self) -> None:
        self.assertGreater(self.failures(curve_section(short1Level=2, short1Xp=0)), 0)
        self.assertGreater(self.failures(curve_section(short29Level=30, short29Xp=0)), 0)

    def test_no_level_at_the_cost_fails(self) -> None:
        self.assertGreater(self.failures(curve_section(full1Level=1, full1Xp=300)), 0)
        self.assertGreater(self.failures(curve_section(full29Level=29, full29Xp=8700)), 0)

    def test_whole_way_that_ends_elsewhere_fails(self) -> None:
        self.assertGreater(self.failures(curve_section(allLevel=18, allXp=4000)), 0)
        self.assertGreater(self.failures(curve_section(allShortLevel=30, allShortXp=0)), 0)

    def test_other_step_fails(self) -> None:
        self.assertGreater(self.failures(curve_section(step=298)), 0)

    def test_no_section_fails(self) -> None:
        self.assertGreater(self.failures(None), 0)

    def test_values_are_the_map_constants(self) -> None:
        text = read(APP / "core" / "constants.galaxy")
        self.assertEqual(int(constant(text, "int", "c_XP_LEVEL_STEP")), progress_xp.XP_LEVEL_STEP)
        self.assertIn("* c_XP_LEVEL_STEP", body(text, "int gf_XpLevelCost (int lp_level)"))

    def test_map_has_one_place_of_the_cost(self) -> None:
        # The award and the bars call the function; the old formula is gone.
        for path in (
            APP / "systems" / "progress" / "xp.galaxy",
            APP / "ui" / "player_bars.galaxy",
            APP / "app" / "init.galaxy",
        ):
            text = read(path)
            self.assertIn("gf_XpLevelCost(", text, path.name)
            self.assertNotIn("* 298", text, path.name)
            self.assertNotIn("Pow(2", text, path.name)

    def test_harness_awards_the_numbers_of_the_check(self) -> None:
        text = body(read(HARNESS), "void gf_PgXpCurve ()")
        for tag, level, award in (
            ("short1", 1, 299),
            ("full1", 0, 1),
            ("short29", 29, 8699),
            ("full29", 0, 1),
            ("all", 1, 130500),
            ("allShort", 1, 130499),
        ):
            self.assertIn(f'gf_PgCurveStep(lv_s, "{tag}", {level}, {award});', text)
        self.assertEqual(set(progress_xp.CURVE_STEPS), {"short1", "full1", "short29", "full29", "all", "allShort"})
        self.assertIn("gf_PgXpCurve();", body(read(HARNESS), "void gf_PgXp ()"))


class ProgressXpArithmeticTests(unittest.TestCase):
    def test_kill_xp_is_the_damage_by_eight(self) -> None:
        self.assertEqual(progress.kill_xp(400.0, 1.0), 50)
        self.assertEqual(progress.kill_xp(400.0, 0.55), 27)
        self.assertEqual(progress.kill_xp(400.0, 0.1), 5)
        self.assertEqual(progress.kill_xp(35.0, 1.0), 4)

    def test_kill_xp_is_never_below_one(self) -> None:
        self.assertEqual(progress.kill_xp(35.0, 0.1), 1)
        self.assertEqual(progress.kill_xp(0.5, 1.0), 1)

    def test_kill_xp_is_not_the_old_award(self) -> None:
        # 35 damage x 2 = 70, x 6 = 210: the awards before.
        self.assertNotIn(progress.kill_xp(35.0, 1.0), (70, 210, 35))

    def test_heal_xp_keeps_the_part_below_one(self) -> None:
        self.assertEqual(progress.heal_xp([8.0, 4.0, 4.0, 100.0, 4.0, 7.9, 1.0]), ([1, 0, 1, 12, 1, 0, 1], 0.0))
        xp, carry = progress.heal_xp([3.0] * 100)
        self.assertEqual((sum(xp), carry), (37, 0.5))

    def test_heal_xp_makes_none(self) -> None:
        self.assertEqual(progress.heal_xp([0.9] * 100), ([0] * 100, 0.0))
        self.assertEqual(progress.heal_xp([0.0, -50.0]), ([0, 0], 0.0))
        self.assertEqual(sum(progress.heal_xp([8.0] * 100)[0]), 100)


class ProgressXpCheckTests(unittest.TestCase):
    def data(self, near: BankSection | None = None, **sections: BankSection) -> BankData:
        data: BankData = {
            "xp_near": xp_section(50, 999, 1000, 50) if near is None else near,
            "xp_mid": xp_section(27, 4999, 550, 27),
            "xp_far": xp_section(5, 9998, 100, 5),
            "xp_floor": xp_section(1, 9998, 100, 1, damage=progress.XP_FLOOR_LIFE),
            "xp_heal": heal_section(),
            "xp_curve": curve_section(),
        }
        data.update(sections)
        return data

    def failures(self, data: BankData) -> int:
        checks = Checks(data)
        progress.check_xp(checks)
        return checks.failures

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(self.data()), 0)

    def test_stray_xp_after_the_kill_does_not_fail(self) -> None:
        # Run 20261130-183921: a far death added 24 XP after the award of the kill.
        self.assertEqual(self.failures(self.data(xp_section(50, 999, 1000, 74))), 0)

    def test_no_kill_row_fails(self) -> None:
        near = xp_section(50, 999, 1000, 50, seen=False)
        for key in ("killXp", "killAward", "killDamage100", "killDist100", "killFactor1000"):
            del near[key]
        self.assertGreater(self.failures(self.data(near)), 0)

    def test_old_multiplier_fails(self) -> None:
        # 400 damage x 2 = 800: the award before the divisor.
        self.assertGreater(self.failures(self.data(xp_section(800, 999, 1000, 800))), 0)

    def test_multiplier_one_without_the_divisor_fails(self) -> None:
        self.assertGreater(self.failures(self.data(xp_section(400, 999, 1000, 400))), 0)

    def test_divisor_with_the_old_multiplier_fails(self) -> None:
        # 400 x 2 / 8 = 100.
        self.assertGreater(self.failures(self.data(xp_section(100, 999, 1000, 100))), 0)

    def test_no_falloff_fails(self) -> None:
        self.assertGreater(self.failures(self.data(xp_far=xp_section(50, 9998, 1000, 50))), 0)

    def test_xp_lost_after_the_kill_fails(self) -> None:
        self.assertGreater(self.failures(self.data(xp_section(50, 999, 1000, 10))), 0)

    def test_victim_without_its_400_life_fails(self) -> None:
        # The max was not raised: the Zergling died with its own 35.
        self.assertGreater(self.failures(self.data(xp_section(4, 999, 1000, 4, damage=35))), 0)

    def test_small_kill_far_away_that_pays_nothing_fails(self) -> None:
        floor = xp_section(0, 9998, 100, 0, damage=progress.XP_FLOOR_LIFE)
        self.assertGreater(self.failures(self.data(xp_floor=floor)), 0)

    def test_floor_scenario_that_is_not_below_one_fails(self) -> None:
        # Near, 35 damage is 4 XP: the least award was not what was measured.
        floor = xp_section(4, 999, 1000, 4, damage=progress.XP_FLOOR_LIFE)
        self.assertGreater(self.failures(self.data(xp_floor=floor)), 0)

    def test_heal_without_the_divisor_fails(self) -> None:
        heal = heal_section(steps="8,4,4,100,4,7,1", sum800=800, sum300=300)
        self.assertGreater(self.failures(self.data(xp_heal=heal)), 0)

    def test_heal_cut_at_each_heal_fails(self) -> None:
        # No part kept: 4 + 4 pays nothing, and neither do 100 heals of 3.
        heal = heal_section(steps="1,0,0,12,0,0,0", sum300=0)
        self.assertGreater(self.failures(self.data(xp_heal=heal)), 0)

    def test_heal_below_one_hp_that_pays_fails(self) -> None:
        self.assertGreater(self.failures(self.data(xp_heal=heal_section(sumSmall=11))), 0)

    def test_heal_xp_for_no_hero_player_fails(self) -> None:
        self.assertGreater(self.failures(self.data(xp_heal=heal_section(noHero=100))), 0)

    def test_heal_part_kept_from_no_heal_fails(self) -> None:
        self.assertGreater(self.failures(self.data(xp_heal=heal_section(carryEnd1000=500))), 0)

    def test_no_heal_section_fails(self) -> None:
        data = self.data()
        del data["xp_heal"]
        self.assertGreater(self.failures(data), 0)


if __name__ == "__main__":
    unittest.main()
