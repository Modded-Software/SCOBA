"""Host tests for the progression profile: the XP arithmetic and the `xp` group's checks."""

from __future__ import annotations

import unittest

from testkit.checks import Checks
from testkit.profiles.progress import spec as progress


def xp_section(award: int, dist100: int, factor1000: int, t1_xp: int, seen: bool = True,
               damage: int = progress.XP_LIFE) -> dict:
    """One XP scenario as the harness banks it: 400 damage, rows t0, kill, t1."""
    return {
        "dead": True, "killSeen": seen, "strays": 0, "realDist100": dist100, "victimLife1000": damage * 1000,
        "t0Xp": 0, "t0Level": 1,
        "killXp": award, "killAward": award, "killDamage100": damage * 100, "killDist100": dist100,
        "killFactor1000": factor1000,
        "t1Xp": t1_xp, "t1Level": 1,
    }


def heal_section(**changes) -> dict:
    """The xp_heal scenario as the harness banks it (gf_PgXpHeal)."""
    section = {
        "steps": "1,0,1,12,1,0,1", "carry1000": 0, "sum800": 100, "sum300": 37, "sumSmall": 0,
        "zero": 0, "below": 0, "noHero": 0, "carryEnd1000": 0,
    }
    section.update(changes)
    return section


class ProgressXpArithmeticTests(unittest.TestCase):
    def test_kill_xp_is_the_damage_by_eight(self):
        self.assertEqual(progress.kill_xp(400.0, 1.0), 50)
        self.assertEqual(progress.kill_xp(400.0, 0.55), 27)
        self.assertEqual(progress.kill_xp(400.0, 0.1), 5)
        self.assertEqual(progress.kill_xp(35.0, 1.0), 4)

    def test_kill_xp_is_never_below_one(self):
        self.assertEqual(progress.kill_xp(35.0, 0.1), 1)
        self.assertEqual(progress.kill_xp(0.5, 1.0), 1)

    def test_kill_xp_is_not_the_old_award(self):
        # 35 damage x 2 = 70, x 6 = 210: the awards before.
        self.assertNotIn(progress.kill_xp(35.0, 1.0), (70, 210, 35))

    def test_heal_xp_keeps_the_part_below_one(self):
        self.assertEqual(progress.heal_xp([8.0, 4.0, 4.0, 100.0, 4.0, 7.9, 1.0]), ([1, 0, 1, 12, 1, 0, 1], 0.0))
        xp, carry = progress.heal_xp([3.0] * 100)
        self.assertEqual((sum(xp), carry), (37, 0.5))

    def test_heal_xp_makes_none(self):
        self.assertEqual(progress.heal_xp([0.9] * 100), ([0] * 100, 0.0))
        self.assertEqual(progress.heal_xp([0.0, -50.0]), ([0, 0], 0.0))
        self.assertEqual(sum(progress.heal_xp([8.0] * 100)[0]), 100)


class ProgressXpCheckTests(unittest.TestCase):
    def data(self, near: dict | None = None, **sections) -> dict:
        data = {
            "xp_near": near or xp_section(50, 999, 1000, 50),
            "xp_mid": xp_section(27, 4999, 550, 27),
            "xp_far": xp_section(5, 9998, 100, 5),
            "xp_floor": xp_section(1, 9998, 100, 1, damage=progress.XP_FLOOR_LIFE),
            "xp_heal": heal_section(),
        }
        data.update(sections)
        return data

    def failures(self, data: dict) -> int:
        checks = Checks(data)
        progress.check_xp(checks)
        return checks.failures

    def test_good_run_passes(self):
        self.assertEqual(self.failures(self.data()), 0)

    def test_stray_xp_after_the_kill_does_not_fail(self):
        # Run 20261130-183921: a far death added 24 XP after the award of the kill.
        self.assertEqual(self.failures(self.data(xp_section(50, 999, 1000, 74))), 0)

    def test_no_kill_row_fails(self):
        near = xp_section(50, 999, 1000, 50, seen=False)
        for key in ("killXp", "killAward", "killDamage100", "killDist100", "killFactor1000"):
            del near[key]
        self.assertGreater(self.failures(self.data(near)), 0)

    def test_old_multiplier_fails(self):
        # 400 damage x 2 = 800: the award before the divisor.
        self.assertGreater(self.failures(self.data(xp_section(800, 999, 1000, 800))), 0)

    def test_multiplier_one_without_the_divisor_fails(self):
        self.assertGreater(self.failures(self.data(xp_section(400, 999, 1000, 400))), 0)

    def test_divisor_with_the_old_multiplier_fails(self):
        # 400 x 2 / 8 = 100.
        self.assertGreater(self.failures(self.data(xp_section(100, 999, 1000, 100))), 0)

    def test_no_falloff_fails(self):
        self.assertGreater(self.failures(self.data(xp_far=xp_section(50, 9998, 1000, 50))), 0)

    def test_xp_lost_after_the_kill_fails(self):
        self.assertGreater(self.failures(self.data(xp_section(50, 999, 1000, 10))), 0)

    def test_victim_without_its_400_life_fails(self):
        # The max was not raised: the Zergling died with its own 35.
        self.assertGreater(self.failures(self.data(xp_section(4, 999, 1000, 4, damage=35))), 0)

    def test_small_kill_far_away_that_pays_nothing_fails(self):
        floor = xp_section(0, 9998, 100, 0, damage=progress.XP_FLOOR_LIFE)
        self.assertGreater(self.failures(self.data(xp_floor=floor)), 0)

    def test_floor_scenario_that_is_not_below_one_fails(self):
        # Near, 35 damage is 4 XP: the least award was not what was measured.
        floor = xp_section(4, 999, 1000, 4, damage=progress.XP_FLOOR_LIFE)
        self.assertGreater(self.failures(self.data(xp_floor=floor)), 0)

    def test_heal_without_the_divisor_fails(self):
        heal = heal_section(steps="8,4,4,100,4,7,1", sum800=800, sum300=300)
        self.assertGreater(self.failures(self.data(xp_heal=heal)), 0)

    def test_heal_cut_at_each_heal_fails(self):
        # No part kept: 4 + 4 pays nothing, and neither do 100 heals of 3.
        heal = heal_section(steps="1,0,0,12,0,0,0", sum300=0)
        self.assertGreater(self.failures(self.data(xp_heal=heal)), 0)

    def test_heal_below_one_hp_that_pays_fails(self):
        self.assertGreater(self.failures(self.data(xp_heal=heal_section(sumSmall=11))), 0)

    def test_heal_xp_for_no_hero_player_fails(self):
        self.assertGreater(self.failures(self.data(xp_heal=heal_section(noHero=100))), 0)

    def test_heal_part_kept_from_no_heal_fails(self):
        self.assertGreater(self.failures(self.data(xp_heal=heal_section(carryEnd1000=500))), 0)

    def test_no_heal_section_fails(self):
        data = self.data()
        del data["xp_heal"]
        self.assertGreater(self.failures(data), 0)


if __name__ == "__main__":
    unittest.main()
