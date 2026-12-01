"""Host tests for the defenses profile: registration, groups, the hit log
parser and the checks against made-up bank data."""

from __future__ import annotations

import os
import re
import unittest
from unittest import mock

from project_root import project_root

from testkit.checks import Checks
from testkit.profiles.defenses import spec as defenses
from testkit.profiles.registry import PROFILE_BANKS, profile_module, profile_output


class Ctx:
    errors: tuple = ()


def good_data() -> dict:
    stats: dict = {"spot": True}
    for unit, want in defenses.STOCK.items():
        for key, value in want.items():
            stats[unit + ("Weapon1PeriodMs" if key == "PeriodMs" else key)] = value
        if unit in ("SpineCrawler", "SporeCrawler"):
            stats[unit + "WeaponCount"] = 1
    stats.update({"QueenWeaponCount": 3, "QueenWeapon1": "AcidSpines", "QueenWeapon2": "Talons", "QueenWeapon3": "TalonsMissile"})
    stats.update({"SunkenColonyLifeMax": 2000, "SunkenColonyWeapon1": "SunkenColony", "SunkenColonyWeapon1Range100": 700, "SunkenColonyWeapon1PeriodMs": 1200})
    stats.update({"SporeCannonLifeMax": 2000, "SporeCannonWeaponCount": 1, "SporeCannonWeapon1": "SporeCannon", "SporeCannonWeapon1Range100": 12800})
    stats.update({"SporeCannonWeapon1PeriodMs": 4000, "SporeCannonFootprint": "Footprint3x3Contour", "SporeCannonActorScale": ""})
    ground = " ".join(f"{1000 + 1200 * i}:50" for i in range(7))
    return {
        "meta": {"done": 1, "realClicks": 0},
        "placed": {"SunkenColony": 12, "SporeCannon": 14, "SpineCrawler": 0, "SporeCrawler": 0},
        "stats": stats,
        "sunken": {"spot": True, "groundLog": ground, "groundHits": 7, "airHits": 0, "airLost": 0},
        "spore": {"spot": True, "airHits": 3, "airLog": "2000:44 6000:44 10000:44", "airNearHits": 2, "groundHits": 0, "groundLost": 0, "crawlerNearHits": 4, "crawlerFarHits": 0},
    }


def failures(data: dict) -> int:
    checks = Checks(data)
    with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "all"}):
        defenses.check(Ctx(), data, checks)
    return checks.failures


class DefensesProfileTests(unittest.TestCase):
    def test_registered(self):
        self.assertIs(profile_module("defenses"), defenses)
        self.assertEqual(PROFILE_BANKS["defenses"], ("SCOBADEFENSES",))

    def test_map_spec(self):
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "spore"}):
            spec = defenses.map_spec()
        self.assertEqual(spec.output, profile_output("defenses"))
        self.assertIn('gv_dbgGroup = "spore";', spec.init_calls)
        self.assertIn("gt_DefTest_Init();", spec.init_calls)

    def test_unknown_group(self):
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "missing"}), self.assertRaises(SystemExit):
            defenses.selected_group()

    def test_groups_match_galaxy(self):
        text = (project_root() / "scripts" / "testkit" / "galaxy" / "defenses.galaxy").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r'gf_DbgGroup\("(\w+)"\)', text)), set(defenses.GROUPS))
        self.assertEqual(set(defenses.CHECKS), set(defenses.GROUPS))

    def test_hits(self):
        self.assertEqual(defenses.hits("500:50 1700:50 "), [(500, 50), (1700, 50)])
        self.assertEqual(defenses.hits(None), [])
        self.assertEqual(defenses.gaps([(500, 50), (1700, 50), (2900, 50)]), [1200, 1200])

    def test_good_data_passes(self):
        self.assertEqual(failures(good_data()), 0)

    def test_stock_sunken_period_fails(self):
        data = good_data()
        data["sunken"]["groundLog"] = " ".join(f"{1000 + 2100 * i}:50" for i in range(4))
        data["sunken"]["groundHits"] = 4
        self.assertGreater(failures(data), 0)

    def test_air_shot_from_sunken_fails(self):
        data = good_data()
        data["sunken"]["airHits"] = 1
        self.assertGreater(failures(data), 0)

    def test_stock_cannon_miss_fails(self):
        data = good_data()
        data["spore"].update({"airHits": 0, "airLog": "", "airNearHits": 0})
        self.assertGreater(failures(data), 0)

    def test_ground_shot_from_cannon_fails(self):
        data = good_data()
        data["spore"]["groundHits"] = 1
        self.assertGreater(failures(data), 0)

    def test_crawler_left_on_map_fails(self):
        data = good_data()
        data["placed"]["SporeCrawler"] = 1
        self.assertGreater(failures(data), 0)

    def test_unit_scale(self):
        for text in (None, "", "1", "1.000000", "1,1,1"):
            self.assertTrue(defenses.is_unit_scale(text), text)
        for text in ("2", "2.000000", "1,1,2", "x"):
            self.assertFalse(defenses.is_unit_scale(text), text)

    def test_old_cannon_scale_fails(self):
        data = good_data()
        data["stats"]["SporeCannonActorScale"] = "2"
        self.assertGreater(failures(data), 0)


if __name__ == "__main__":
    unittest.main()
