"""Host tests for the defenses profile: registration, groups, the hit log
parser and the checks against made-up bank data."""

from __future__ import annotations

import os
import re
import unittest
from unittest import mock

from project_root import project_root
from testkit.bank import BankData, BankSection
from testkit.checks import Checks
from testkit.profiles.defenses import spec as defenses
from testkit.profiles.profile_modules import profile_module
from testkit.profiles.registry import PROFILE_BANKS, profile_output


def good_data() -> BankData:
    stats: BankSection = {"spot": True}
    for unit, want in defenses.STOCK.items():
        for key, value in want.items():
            stats[unit + key] = value
    for unit, want in defenses.SCALED.items():
        for key, value in want.items():
            stats[unit + key] = value
    for unit, costs in defenses.SCALED_COST.items():
        for key, number in costs.items():
            stats[unit + key] = f"{number:.6f}"  # catalog text
    for unit, armor in defenses.DEFENSE_ARMOR.items():
        stats[unit + "Armor"] = armor
        stats[unit + "LifeArmor"] = f"{armor:.6f}"
        stats[unit + "Minerals"] = f"{defenses.DEFENSE_MINERALS[unit]:.6f}"
        stats[unit + "Vespene"] = "0.000000"
    for unit, period in defenses.STOCK_PERIOD_MS.items():
        stats[unit + "Weapon1PeriodMs"] = period
        stats[unit + "WeaponCount"] = 1
    stats.update(
        {"QueenWeaponCount": 3, "QueenWeapon1": "AcidSpines", "QueenWeapon2": "Talons", "QueenWeapon3": "TalonsMissile"}
    )
    stats.update(
        {
            "SunkenColonyLifeMax": 2000,
            "SunkenColonyWeapon1": "SunkenColony",
            "SunkenColonyWeapon1Range100": 700,
            "SunkenColonyWeapon1PeriodMs": 1200,
        }
    )
    stats.update(
        {
            "SporeCannonLifeMax": 2000,
            "SporeCannonWeaponCount": 1,
            "SporeCannonWeapon1": "SporeCannon",
            "SporeCannonWeapon1Range100": 12800,
        }
    )
    stats.update(
        {"SporeCannonWeapon1PeriodMs": 4000, "SporeCannonFootprint": "Footprint3x3Contour", "SporeCannonActorScale": ""}
    )
    ground = " ".join(f"{1000 + 1200 * i}:50" for i in range(7))
    return {
        "meta": {"done": 1, "realClicks": 0},
        "placed": {"SunkenColony": 12, "SporeCannon": 14, "SpineCrawler": 0, "SporeCrawler": 0},
        "stats": stats,
        "sunken": {"spot": True, "groundLog": ground, "groundHits": 7, "airHits": 0, "airLost": 0},
        "spore": {
            "spot": True,
            "airHits": 3,
            "airLog": "2000:44 6000:44 10000:44",
            "airNearHits": 2,
            "groundHits": 0,
            "groundLost": 0,
            "crawlerNearHits": 4,
            "crawlerFarHits": 0,
        },
    }


def failures(data: BankData) -> int:
    checks = Checks(data)
    with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "all"}):
        defenses.check(mock.Mock(errors=[]), data, checks)
    return checks.failures


class DefensesProfileTests(unittest.TestCase):
    def test_registered(self) -> None:
        self.assertIs(profile_module("defenses"), defenses)
        self.assertEqual(PROFILE_BANKS["defenses"], ("SCOBADEFENSES",))

    def test_map_spec(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "spore"}):
            spec = defenses.map_spec()
        self.assertEqual(spec.output, profile_output("defenses"))
        self.assertIn('gv_dbgGroup = "spore";', spec.init_calls)
        self.assertIn("gt_DefTest_Init();", spec.init_calls)

    def test_unknown_group(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "missing"}), self.assertRaises(SystemExit):
            defenses.selected_group()

    def test_groups_match_galaxy(self) -> None:
        text = (project_root() / "scripts" / "testkit" / "galaxy" / "defenses.galaxy").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r'gf_DbgGroup\("(\w+)"\)', text)), set(defenses.GROUPS))
        self.assertEqual(set(defenses.CHECKS), set(defenses.GROUPS))

    def test_hits(self) -> None:
        self.assertEqual(defenses.hits("500:50 1700:50 "), [(500, 50), (1700, 50)])
        self.assertEqual(defenses.hits(""), [])
        self.assertEqual(defenses.gaps([(500, 50), (1700, 50), (2900, 50)]), [1200, 1200])

    def test_good_data_passes(self) -> None:
        self.assertEqual(failures(good_data()), 0)

    def test_missing_hit_log_fails(self) -> None:
        # Negative: a log the harness never banked is a failure of its own, not an empty log.
        data = good_data()
        del data["spore"]["airLog"]
        checks = Checks(data)
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "all"}):
            defenses.check(mock.Mock(errors=[]), data, checks)
        failed = [r.key for r in checks.results if r.status == "FAIL"]
        self.assertIn("airLog recorded as text", failed)

    def test_stock_sunken_period_fails(self) -> None:
        data = good_data()
        data["sunken"]["groundLog"] = " ".join(f"{1000 + 2100 * i}:50" for i in range(4))
        data["sunken"]["groundHits"] = 4
        self.assertGreater(failures(data), 0)

    def test_air_shot_from_sunken_fails(self) -> None:
        data = good_data()
        data["sunken"]["airHits"] = 1
        self.assertGreater(failures(data), 0)

    def test_stock_cannon_miss_fails(self) -> None:
        data = good_data()
        data["spore"].update({"airHits": 0, "airLog": "", "airNearHits": 0})
        self.assertGreater(failures(data), 0)

    def test_ground_shot_from_cannon_fails(self) -> None:
        data = good_data()
        data["spore"]["groundHits"] = 1
        self.assertGreater(failures(data), 0)

    def test_crawler_left_on_map_fails(self) -> None:
        data = good_data()
        data["placed"]["SporeCrawler"] = 1
        self.assertGreater(failures(data), 0)

    def test_unit_scale(self) -> None:
        for text in (None, "", "1", "1.000000", "1,1,1"):
            self.assertTrue(defenses.is_unit_scale(text), text)
        for text in ("2", "2.000000", "1,1,2", "x"):
            self.assertFalse(defenses.is_unit_scale(text), text)

    def test_stock_infestor_fails(self) -> None:
        # Negative: the stock life and cost of an unscaled Infestor.
        data = good_data()
        data["stats"]["InfestorLifeMax"] = 90
        self.assertEqual(failures(data), 1)
        data["stats"]["InfestorMinerals"] = "100"
        self.assertEqual(failures(data), 2)

    def test_cannon_scale_two_fails(self) -> None:
        data = good_data()
        data["stats"]["SporeCannonActorScale"] = "2"
        self.assertGreater(failures(data), 0)


if __name__ == "__main__":
    unittest.main()
