"""Host tests for closing the panels (REQ-UI-PANELS R-UI-8): the map script
of ui/panels_close and the ui profile checks of `space_real` and `close`."""

from __future__ import annotations

import time
import unittest
from collections.abc import Callable, Sequence
from pathlib import Path
from unittest import mock

from testkit import galaxy_source
from testkit.bank import BankData, BankSection, BankValue
from testkit.checks import Checks
from testkit.profiles import ui

MAP = Path(__file__).resolve().parents[4] / "src" / "SCOBA.SC2Map"
APP = MAP / "scripts" / "app"


def panels(t: str, value: bool, keys: Sequence[str] = ui.PANEL_KEYS) -> BankSection:
    return {f"{t}{key}": value for key in keys}


def space(**changes: BankValue) -> BankData:
    section: BankSection = {
        "spaces0": 0,
        "spaces": 1,
        "closed": ui.PANELS,
        **panels("open", True),
        **panels("after", False),
        "jumps0": 2,
        "jumps": 2,
        "presses0": 4,
        "presses": 4,
        "taken": 2,
        "held": False,
    }
    section.update(changes)
    return {"space_real": section}


def take(**changes: BankValue) -> BankData:
    section: BankSection = {
        "other": False,
        **panels("other", True),
        "first": True,
        **panels("first", False),
        "closed0": 3,
        "closed1": 3 + ui.PANELS,
        "closed2": 3 + ui.PANELS,
        "repeat": True,
        "heldRepeat": True,
        "heldUp": False,
        "free": False,
    }
    section.update(changes)
    return {"space_take": section}


def close(**changes: BankValue) -> BankData:
    section: BankSection = {
        "allOther": 0,
        "all": ui.PANELS,
        "allAgain": 0,
        "noX": -1,
        **panels("other", True),
        **panels("all", False),
        **panels("noX", True),
    }
    for panel in range(ui.PANELS):
        x = f"x{panel}"
        section.update({f"{x}Valid": True, f"{x}Shown": True, f"{x}On": True, f"{x}Panel": panel})
        section.update({f"{x}{key}": key not in ui.X_CLOSES[panel] for key in ui.PANEL_KEYS})
    section.update(changes)
    return {"close": section}


def failures(check: Callable[[Checks], None], data: BankData) -> int:
    checks = Checks(data)
    check(checks)
    return checks.failures


class SpaceCheckTest(unittest.TestCase):
    def test_good_run_passes(self) -> None:
        self.assertEqual(failures(ui.check_space, space()), 0)

    def test_no_space_seen_fails(self) -> None:
        self.assertEqual(failures(ui.check_space, space(spaces=0)), 1)

    def test_a_panel_left_open_fails(self) -> None:
        self.assertEqual(failures(ui.check_space, space(afterUpg=True, closed=2)), 2)

    def test_missing_section_fails(self) -> None:
        self.assertGreater(failures(ui.check_space, {}), 0)

    def test_jump_on_the_closing_press_fails(self) -> None:
        # The first design: Space closed the panels and jumped too.
        self.assertEqual(failures(ui.check_space, space(jumps=3, presses=5, taken=0)), 3)

    def test_key_still_taken_after_release_fails(self) -> None:
        self.assertEqual(failures(ui.check_space, space(held=True)), 1)


class SpaceTakeCheckTest(unittest.TestCase):
    def test_good_run_passes(self) -> None:
        self.assertEqual(failures(ui.check_space_take, take()), 0)

    def test_other_player_taking_fails(self) -> None:
        self.assertEqual(failures(ui.check_space_take, take(other=True, otherStats=False)), 2)

    def test_repeat_jumping_fails(self) -> None:
        self.assertEqual(failures(ui.check_space_take, take(repeat=False, heldRepeat=False)), 2)

    def test_free_press_taken_fails(self) -> None:
        self.assertEqual(failures(ui.check_space_take, take(free=True, closed2=99)), 2)

    def test_missing_section_fails(self) -> None:
        self.assertGreater(failures(ui.check_space_take, {}), 0)


class CloseCheckTest(unittest.TestCase):
    def test_good_run_passes(self) -> None:
        self.assertEqual(failures(ui.check_close, close()), 0)

    def test_other_player_closing_fails(self) -> None:
        self.assertEqual(failures(ui.check_close, close(allOther=3, otherStats=False)), 2)

    def test_x_closing_another_panel_fails(self) -> None:
        self.assertEqual(failures(ui.check_close, close(x0Upg=False)), 1)

    def test_x_not_closing_its_panel_fails(self) -> None:
        self.assertEqual(failures(ui.check_close, close(x1Abil=True, x1Col=True)), 2)

    def test_a_click_elsewhere_closing_fails(self) -> None:
        self.assertEqual(failures(ui.check_close, close(noX=1, noXAbil=False)), 2)

    def test_a_missing_x_button_fails(self) -> None:
        self.assertEqual(failures(ui.check_close, close(x2Valid=False, x2Shown=False)), 2)


class SpaceKeyTest(unittest.TestCase):
    def test_presses_space_only_when_the_harness_waits(self) -> None:
        driver = mock.MagicMock()
        with (
            mock.patch.object(ui, "input_driver", driver),
            mock.patch.object(time, "sleep"),
        ):
            ui.on_ready(mock.Mock(errors=[]), {"ui_start": {"ready": 1}})
            driver.key_down.assert_not_called()
            ui.on_ready(mock.Mock(errors=[]), {"space_real": {"waiting": 1}})
        driver.key_down.assert_called_once_with("space")
        driver.key_up.assert_called_once_with("space")


class MapScriptTest(unittest.TestCase):
    def setUp(self) -> None:
        self.close = galaxy_source.read(APP / "ui" / "panels_close.galaxy")

    def test_wired_into_the_map(self) -> None:
        main = galaxy_source.read(APP / "main.galaxy")
        self.assertLess(
            main.index('include "scripts/app/ui/upgrades_dialog"'), main.index('include "scripts/app/ui/panels_close"')
        )
        self.assertIn("    gt_PanelsClose_Init();\n", main)
        self.assertIn("void gf_PanelCloseButtonsCreate ();", galaxy_source.read(APP / "header.galaxy"))
        stats = galaxy_source.read(APP / "ui" / "stats_dialog.galaxy")
        # After every panel exists: only the Reset buttons (ui/panels_reset) come later.
        self.assertIn("    gf_PanelCloseButtonsCreate();\n    gf_PanelResetButtonsCreate();\n}", stats)

    def test_space_closes_all_and_takes_the_press(self) -> None:
        self.assertIn("TriggerAddEventKeyPressed(gt_PanelsSpace, c_playerAny, c_keySpace, true,", self.close)
        self.assertIn("TriggerAddEventKeyPressed(gt_PanelsSpaceUp, c_playerAny, c_keySpace, false,", self.close)
        self.assertIn("gv_panelSpaceClosed[lp_player] += lv_closed;", self.close)
        self.assertIn("bool gf_PanelsSpaceTake (int lp_player);", galaxy_source.read(APP / "header.galaxy"))
        # The jump and the climb ask first, before any other rule of theirs.
        for path, func, later in (
            (APP / "systems" / "jump.galaxy", "bool gt_JumpKey_Func", "gf_InputHeld"),
            (APP / "systems" / "flight.galaxy", "bool gt_FlightUpPress_Func", "gv_flightUp"),
        ):
            code = galaxy_source.read(path)
            body = code[code.index(func) :]
            body = body[: body.index("\n}\n")]
            self.assertIn("if (gf_PanelsSpaceTake(EventPlayer())) {\n        return true;\n    }", body)
            self.assertLess(body.index("gf_PanelsSpaceTake"), body.index(later))

    def test_the_x_is_at_the_top_right(self) -> None:
        self.assertIn("c_anchorTopRight, c_PANEL_CLOSE_INSET, c_PANEL_CLOSE_INSET,", self.close)
        styles = (MAP / "Base.SC2Data" / "UI" / "FontStyles.SC2Style").read_text(encoding="utf-8")
        self.assertIn('<Style name="SCOBAPanelClose"', styles)

    def test_the_old_close_control_is_gone(self) -> None:
        # Negative: one close path, not a second one in the abilities callback.
        update = galaxy_source.read(APP / "ui" / "abilities_dialog_update.galaxy")
        self.assertNotIn("gv_abilitiesSelectionDialogCloseButton", update)


if __name__ == "__main__":
    unittest.main()
