"""Host tests for the unitscale in-game profile's checks (testkit/profiles/unitscale)."""

from __future__ import annotations

import unittest

from testkit.bank import BankData, BankValue
from testkit.checks import Checks
from testkit.profiles.unitscale import spec


def acquire_bank(**changes: BankValue) -> BankData:
    section: dict[str, BankValue] = {}
    for gun, range100 in spec.RANGE100.items():
        for shot in spec.SHOTS:
            tag = gun + shot
            section[tag + "Spot"] = True
            section[tag + "Range100"] = range100
            section[tag + "GunAlive"] = True
            section[tag + "Acquired"] = shot != "Far"
            section[tag + "Hits"] = 0 if shot == "Far" else 3
    section.update(changes)
    return {"acquire": section}


def failures(data: BankData) -> list[str]:
    checks = Checks(data)
    spec.check_acquire(checks)
    return [f"{r.tag}{r.key}" for r in checks.results if r.status == "FAIL"]


class SameTest(unittest.TestCase):
    def test_numbers_and_lists_compare_as_numbers(self) -> None:
        self.assertTrue(spec.same("3,3,3", "3.000000,3.000000,3.000000"))
        self.assertTrue(spec.same(9000, "9000"))
        self.assertTrue(spec.same("FootprintScobaX2Footprint3x3", "FootprintScobaX2Footprint3x3"))
        # Negative.
        self.assertFalse(spec.same("1", "3"))
        self.assertFalse(spec.same("3,3", "3,3,3"))
        self.assertFalse(spec.same(None, "3"))


class WantedTest(unittest.TestCase):
    def test_the_plan_gives_unit_actor_and_weapon_keys(self) -> None:
        want = spec.wanted(spec.read_plan())
        self.assertEqual(want["CommandCenterLifeMax"], "9000")
        self.assertEqual(want["BarracksCostMinerals"], "450")
        self.assertEqual(want["LongboltMissileRange"], "21")
        self.assertIn("SupplyDepotScale", want)
        # Negative: copies and the buildings' kept fields are not read back (O-USC-2).
        for building in ("CommandCenter", "Barracks", "MissileTurret"):
            self.assertFalse(any(k == building + f for k in want for f in spec.SCALED_OR_KEPT), building)
        self.assertNotIn("SupplyDepotPlacementScaledScale", want)

    def test_ladder_units_read_back_their_scaled_fields(self) -> None:
        # R-USC-43, 44: the Thor (x6) reads sight, armor, speed and walk pace back.
        want = spec.wanted(spec.read_plan())
        for key in ("ThorSight", "ThorLifeArmor", "ThorSpeed", "ThorWalkAnimMoveSpeed", "ThorScale"):
            self.assertIn(key, want)


def supply_bank(**changes: BankValue) -> BankData:
    section: dict[str, BankValue] = {"done": True, "players": 15}
    for p in range(1, 16):
        section[f"p{p}Limit"] = spec.SUPPLY_MAX
        section[f"p{p}Made"] = spec.SUPPLY_MAX
    section.update(changes)
    return {"supply": section}


def supply_failures(data: BankData) -> list[str]:
    checks = Checks(data)
    spec.check_supply(checks)
    return [f"{r.tag}{r.key}" for r in checks.results if r.status == "FAIL"]


class SupplyTest(unittest.TestCase):
    def test_the_expected_bank_passes(self) -> None:
        self.assertEqual(supply_failures(supply_bank()), [])

    def test_a_player_left_at_200_fails(self) -> None:
        got = supply_failures(supply_bank(p9Limit=200))
        self.assertIn("p9Limit", got)
        self.assertEqual(len(got), 2)


class AcquireTest(unittest.TestCase):
    def test_the_expected_bank_passes(self) -> None:
        self.assertEqual(failures(acquire_bank()), [])

    def test_no_hit_past_the_stock_range_fails(self) -> None:
        got = failures(acquire_bank(turretMidHits=0, turretMidAcquired=False))
        self.assertEqual(got, ["turretMidHits", "turretMidAcquired"])

    def test_a_hit_past_the_scaled_range_fails(self) -> None:
        self.assertEqual(failures(acquire_bank(fortFarHits=1)), ["fortFarHits"])

    def test_a_stock_range_fails(self) -> None:
        self.assertEqual(failures(acquire_bank(turretNearRange100=700)), ["turretNearRange100"])


if __name__ == "__main__":
    unittest.main()
