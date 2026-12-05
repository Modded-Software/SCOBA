"""baseai checks that read text and flag bank values: each passes on the kind the harness writes.

Found 2026-12-04: these reads went through the number accessor, which gives
None for text and 0/1 for a flag, so the checks could not pass.
"""

from __future__ import annotations

import unittest

from testkit.bank import BankData, BankValue
from testkit.checks import Checks
from testkit.profiles.baseai import baseai_feel, baseai_hall, baseai_probe

S = "ba_test"
FOUND = f"p{baseai_probe.DEPOT_OWNER}t0 PlaceDepotLowFound"


def _checks(values: dict[str, BankValue]) -> Checks:
    data: BankData = {S: dict(values)}
    return Checks(data)


def _statuses(checks: Checks, key: str) -> list[str]:
    return [result.status for result in checks.results if result.key == key]


class ClearPointsTests(unittest.TestCase):
    """baseai_hall.clear_points: A100 and B100 are "x,y" text (gf_BaXY100)."""

    def test_text_points_pass(self) -> None:
        checks = _checks({"A100": "1200,3400", "B100": "5600,7800"})
        baseai_hall.clear_points(checks, S)
        self.assertEqual(_statuses(checks, "clear test points found"), ["PASS"])

    def test_null_point_fails(self) -> None:
        checks = _checks({"A100": "1200,3400", "B100": "null"})
        baseai_hall.clear_points(checks, S)
        self.assertEqual(_statuses(checks, "clear test points found"), ["FAIL"])

    def test_missing_point_fails(self) -> None:
        checks = _checks({"A100": "1200,3400"})
        baseai_hall.clear_points(checks, S)
        self.assertEqual(_statuses(checks, "clear test points found"), ["FAIL"])


class RestoredTests(unittest.TestCase):
    """baseai_feel._restored: `Follows` is a flag (BankValueSetFromFlag)."""

    def test_flag_true_passes(self) -> None:
        checks = _checks({"camLostRefollows": 1, "camLostFollows": True})
        baseai_feel._restored(checks, S, "camLost", "restored")
        self.assertEqual(_statuses(checks, "restored"), ["PASS"])

    def test_flag_false_fails(self) -> None:
        checks = _checks({"camLostRefollows": 1, "camLostFollows": False})
        baseai_feel._restored(checks, S, "camLost", "restored")
        self.assertEqual(_statuses(checks, "restored"), ["FAIL"])

    def test_no_refollow_fails(self) -> None:
        checks = _checks({"camLostRefollows": 0, "camLostFollows": True})
        baseai_feel._restored(checks, S, "camLost", "restored")
        self.assertEqual(_statuses(checks, "restored"), ["FAIL"])


class FootfallTicksTests(unittest.TestCase):
    """baseai_feel._texts: each tick banks the actor text (BankValueSetFromText); empty is not shown."""

    def test_counts_shown_ticks(self) -> None:
        checks = _checks({"fxDryD1": "Actor FootDust1", "fxDryD2": "", "fxDryD3": "Actor FootDust1"})
        self.assertEqual(baseai_feel._texts(checks, S, "fxDry", "D"), ["Actor FootDust1", "Actor FootDust1"])

    def test_no_ticks(self) -> None:
        checks = _checks({"fxDryD1": ""})
        self.assertEqual(baseai_feel._texts(checks, S, "fxDry", "D"), [])


class DepotsTests(unittest.TestCase):
    """baseai_probe._depots: PlaceDepotLow is "x,y" text; "null" when no spot."""

    def _depots(self, place: str) -> Checks:
        owner = baseai_probe.DEPOT_OWNER
        k = f"p{owner}"
        checks = _checks(
            {
                f"{k}t0PlaceDepotLow": place,
                f"{k}t120Supply": 1,
                f"{k}t120SupplyLow": 0,
                f"{k}t120SupplyMade": baseai_probe.START_SUPPLY[owner] + 8,
            }
        )
        baseai_probe._depots(checks, S, k, owner)
        return checks

    def test_spot_passes(self) -> None:
        checks = self._depots("4500,6700")
        self.assertEqual(_statuses(checks, FOUND), ["PASS"])
        self.assertEqual(checks.failures, 0)

    def test_null_spot_fails(self) -> None:
        checks = self._depots("null")
        self.assertEqual(_statuses(checks, FOUND), ["FAIL"])

    def test_owner_is_a_probe_owner(self) -> None:
        self.assertIn(baseai_probe.DEPOT_OWNER, baseai_probe.PROBE_PLAYERS)


if __name__ == "__main__":
    unittest.main()
