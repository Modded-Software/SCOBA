from __future__ import annotations

import unittest

from testkit.bank import BankData
from testkit.checks import Checks


class CheckTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data: BankData = {
            "case": {
                "t0Auto": 0,
                "t0Stand": 1,
                "t0Flag": True,
                "t0HeroX": 10,
                "t0HeroY": 10,
                "t1HeroX": 14,
                "t1HeroY": 10,
                "t0EnemyHp": 500,
                "t1EnemyHp": 400,
                "t0Value": 5,
                "t0Text": "5",
            }
        }

    def test_pass(self) -> None:
        checks = Checks(self.data)
        checks.eq("case", "t0", "Auto", 0)
        checks.true("case", "t0", "Flag")
        checks.displacement("case", "t0", "t1")
        checks.damage("case", "t0", "t1")
        self.assertEqual(checks.failures, 0)

    def test_missing_value_fails(self) -> None:
        checks = Checks(self.data)
        checks.eq("case", "t0", "Missing", 1)
        self.assertEqual(checks.failures, 1)

    def test_ranges(self) -> None:
        checks = Checks(self.data)
        checks.gt("case", "t0", "Value", 4)
        checks.lt("case", "t0", "Value", 6)
        checks.between("case", "t0", "Value", 4, 6)
        self.assertEqual(checks.failures, 0)

    def test_a_range_on_text_fails(self) -> None:
        checks = Checks(self.data)
        checks.gt("case", "t0", "Text", 4)
        checks.lt("case", "t0", "Text", 6)
        checks.between("case", "t0", "Text", 4, 6)
        self.assertEqual(checks.failures, 3)
        self.assertEqual([row.got for row in checks.results], ["5", "5", "5"])

    def test_report_counts_a_failure_and_keeps_the_row(self) -> None:
        checks = Checks(self.data)
        checks.report("case", "worked out", True, "got=1 want=1")
        self.assertEqual(checks.failures, 0)
        checks.report("case", "worked out", False, "got=2 want=1")
        self.assertEqual(checks.failures, 1)
        self.assertEqual([row.status for row in checks.results], ["PASS", "FAIL"])
        self.assertEqual(checks.results[1].key, "worked out")
        self.assertEqual(checks.results[1].got, "got=2 want=1")

    def test_failed_compare(self) -> None:
        checks = Checks(self.data)
        checks.decrease("case", "t0", "t1", "Value")
        self.assertEqual(checks.failures, 1)


if __name__ == "__main__":
    unittest.main()
