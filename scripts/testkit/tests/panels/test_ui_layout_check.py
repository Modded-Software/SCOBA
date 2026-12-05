"""Host tests for the abilities panel layout checks of the ui profile (R-UI-7)."""

from __future__ import annotations

import unittest

from testkit.bank import BankData, BankSection, BankValue
from testkit.checks import Checks
from testkit.profiles import ui


def layout(**changes: BankValue) -> BankData:
    """The layout section of a good run: panel 382 wide at +66, column 124 wide at -195."""
    section: BankSection = {
        "panelX": 66,
        "panelW": 382,
        "colX": -195,
        "colW": 124,
        "closedOpen": False,
        "closedShown": True,
        "closedOn": False,
    }
    for i in range(1, ui.TREES + 1):
        section.update({f"tree{i}Shown": True, f"tree{i}On": False})
    for i in range(1, ui.KEYS + 1):
        section.update({f"key{i}Shown": True, f"key{i}On": False})
    section.update(changes)
    return {"layout": section}


def failures(data: BankData) -> int:
    checks = Checks(data)
    ui.check_layout(checks)
    return checks.failures


class LayoutCheckTests(unittest.TestCase):
    def test_good_run_passes(self) -> None:
        self.assertEqual(failures(layout()), 0)

    def test_panel_alone_centred_fails(self) -> None:
        # The screenshot of 2026-12-02: the panel at 0, the column left of it.
        self.assertEqual(failures(layout(panelX=0, colX=-261)), 2)

    def test_wrong_gap_fails(self) -> None:
        self.assertEqual(failures(layout(colX=-205)), 2)

    def test_a_clickable_label_fails(self) -> None:
        self.assertEqual(failures(layout(tree2On=True)), 1)
        self.assertEqual(failures(layout(key6On=True)), 1)

    def test_a_hidden_closed_skill_fails(self) -> None:
        self.assertEqual(failures(layout(closedShown=False)), 1)

    def test_a_clickable_closed_skill_fails(self) -> None:
        self.assertEqual(failures(layout(closedOn=True)), 1)

    def test_missing_values_fail(self) -> None:
        self.assertEqual(failures({"layout": {}}), 3 + 2 * ui.TREES + 2 * ui.KEYS + 3)


if __name__ == "__main__":
    unittest.main()
