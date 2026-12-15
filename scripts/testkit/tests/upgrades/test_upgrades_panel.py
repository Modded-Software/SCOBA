"""Host tests for the upgrades profile, group `panel`: its checks pass on the
rows a correct game banks and fail on each fault (R-UPG-1 to 3)."""

from __future__ import annotations

import contextlib
import io
import unittest

from records import Frozen
from testkit.bank import BankData, BankSection, BankValue
from testkit.checks import Checks
from testkit.profiles.upgrades import upgrades_panel as panel
from testkit.profiles.upgrades.upgrades_base import SNAP_KEYS, TAB_ARMY, TAB_HERO
from testkit.tests.upgrades.checkrun import failed
from testkit.tests.upgrades.checkrun import run_section as run


class Snap(Frozen):
    """One gf_UgPanelSnap row of a correct game. A tab's item is shown to a
    player once that player has opened the panel on it."""

    panel1: int = 0
    panel2: int = 0
    tab1: int = TAB_HERO
    tab2: int = TAB_HERO
    shown2: bool = False
    shows: int = 0
    toggles: int = 0
    level: int = 1
    xp: int = 0

    def row(self) -> BankSection:
        return {
            "Panel1": self.panel1,
            "Panel2": self.panel2,
            "Open1": self.panel1,
            "Tab1": self.tab1,
            "Tab2": self.tab2,
            "Hero1": int(self.tab1 == TAB_HERO),
            "Army1": int(self.tab1 == TAB_ARMY),
            "Hero2": int(self.shown2 and self.tab2 == TAB_HERO),
            "Army2": int(self.shown2 and self.tab2 == TAB_ARMY),
            "Shows1": self.shows,
            "Toggles1": self.toggles,
            "Button1": 1,
            "Level1": self.level,
            "Xp1": self.xp,
        }


def section(snaps: dict[str, Snap], /, **values: BankValue) -> BankSection:
    out: BankSection = dict(values)
    for tag, snap in snaps.items():
        row = snap.row()
        if set(row) != set(SNAP_KEYS):
            raise AssertionError(set(row) ^ set(SNAP_KEYS))
        out.update({tag + key: value for key, value in row.items()})
    return out


def toggle_rows() -> BankSection:
    return section(
        {
            "t0": Snap(shows=1),
            "open": Snap(panel1=1, shows=2, toggles=1),
            "p2open": Snap(panel1=1, panel2=1, shown2=True, shows=2, toggles=1),
            "p2close": Snap(panel1=1, shown2=True, shows=2, toggles=1),
            "xp": Snap(panel1=1, shown2=True, shows=2, toggles=1, xp=10),
            "lvl": Snap(panel1=1, shown2=True, shows=2, toggles=1, level=5, xp=40),
            "p2lvl": Snap(panel1=1, shown2=True, shows=2, toggles=1, level=5, xp=40),
            "close": Snap(shown2=True, shows=2, toggles=2, level=5, xp=40),
            "closedLvl": Snap(shown2=True, shows=2, toggles=2, level=7, xp=90),
            "noSeat": Snap(shown2=True, shows=2, toggles=2, level=7, xp=90),
        },
        dialogMade=1,
        buttonMade=1,
        noSeatOpenLow=0,
        noSeatOpenHigh=0,
        buttonTip="Upgrades",
        tabHero="Hero Upgrades",
        tabArmy="Army Upgrades",
        tabNone="",
    )


def cine_rows() -> BankSection:
    return section(
        {
            "open": Snap(panel1=1),
            "cineOn": Snap(),
            "cineOff": Snap(panel1=1),
            "closedAfter": Snap(),
        }
    )


def tab_rows() -> BankSection:
    return section(
        {
            "closed": Snap(shows=1),
            "open": Snap(panel1=1, shows=2),
            "army": Snap(panel1=1, tab1=TAB_ARMY, shows=3),
            "p2open": Snap(panel1=1, tab1=TAB_ARMY, panel2=1, shown2=True, shows=3),
            "p2back": Snap(panel1=1, tab1=TAB_ARMY, panel2=1, shown2=True, shows=3),
            "shut": Snap(tab1=TAB_ARMY, shown2=True, shows=3),
            "reopen": Snap(panel1=1, tab1=TAB_ARMY, shown2=True, shows=4),
            "armyAgain": Snap(panel1=1, tab1=TAB_ARMY, shown2=True, shows=5),
            "hero": Snap(panel1=1, shown2=True, shows=6),
            "noTab": Snap(panel1=1, shown2=True, shows=6),
        },
        heroItems=1,
        armyItems=1,
        itemsLost=0,
        tabButtonsMade=1,
    )


class PanelToggleCheckTests(unittest.TestCase):
    name = "panel_toggle"

    def fails(self, **edits: BankValue) -> list[str]:
        rows = toggle_rows()
        rows.update(edits)
        return failed(run(panel.check_toggle, self.name, rows))

    def test_correct_rows_pass(self) -> None:
        checks = run(panel.check_toggle, self.name, toggle_rows())
        self.assertEqual(failed(checks), [])
        self.assertGreater(len(checks.results), 30)

    def test_no_rows_fail(self) -> None:
        self.assertGreater(run(panel.check_toggle, self.name, {}).failures, 20)

    def test_button_that_opens_nothing_fails(self) -> None:
        self.assertIn("openPanel1", self.fails(openPanel1=0))

    def test_panel_open_at_the_start_fails(self) -> None:
        self.assertIn("t0Panel1", self.fails(t0Panel1=1))

    def test_other_players_press_opening_mine_fails(self) -> None:
        self.assertIn("p2closePanel1", self.fails(p2closePanel1=0))

    def test_my_press_opening_the_other_players_fails(self) -> None:
        self.assertIn("openPanel2", self.fails(openPanel2=1))

    def test_xp_closing_the_panel_fails(self) -> None:
        self.assertIn("xpPanel1", self.fails(xpPanel1=0))

    def test_level_closing_the_panel_fails(self) -> None:
        self.assertIn("lvlPanel1", self.fails(lvlPanel1=0))

    def test_other_players_level_closing_the_panel_fails(self) -> None:
        self.assertIn("p2lvlPanel1", self.fails(p2lvlPanel1=0))

    def test_level_opening_a_closed_panel_fails(self) -> None:
        self.assertIn("closedLvlPanel1", self.fails(closedLvlPanel1=1))

    def test_no_level_in_the_level_step_fails(self) -> None:
        # The scenario proves nothing when the award was no level.
        self.assertIn("the award is a level", self.fails(lvlLevel1=1))
        self.assertIn("the closed award is a level", self.fails(closedLvlLevel1=5))

    def test_button_that_does_not_close_fails(self) -> None:
        self.assertIn("closePanel1", self.fails(closePanel1=1))

    def test_hud_button_hidden_fails(self) -> None:
        self.assertIn("t0Button1", self.fails(t0Button1=0))

    def test_player_that_is_no_seat_fails(self) -> None:
        self.assertIn("noSeatOpenHigh", self.fails(noSeatOpenHigh=1))
        self.assertIn("no press counted for player 1", self.fails(noSeatToggles1=3))

    def test_banned_name_fails(self) -> None:
        got = self.fails(buttonTip="Inventory")
        self.assertIn("buttonTip", got)
        self.assertIn("no text holds the banned name", got)
        self.assertIn("no text holds the banned name", self.fails(tabHero="Hero inventory"))

    def test_tab_name_for_no_tab_fails(self) -> None:
        self.assertIn("tabNone", self.fails(tabNone="Army Upgrades"))


class PanelCineCheckTests(unittest.TestCase):
    name = "panel_cine"

    def fails(self, **edits: BankValue) -> list[str]:
        rows = cine_rows()
        rows.update(edits)
        return failed(run(panel.check_cine, self.name, rows))

    def test_correct_rows_pass(self) -> None:
        self.assertEqual(self.fails(), [])

    def test_panel_shown_in_cinematic_mode_fails(self) -> None:
        self.assertEqual(self.fails(cineOnPanel1=1), ["cineOnPanel1"])

    def test_panel_lost_after_cinematic_mode_fails(self) -> None:
        self.assertEqual(self.fails(cineOffPanel1=0), ["cineOffPanel1"])

    def test_closed_panel_opened_by_cinematic_mode_fails(self) -> None:
        self.assertEqual(self.fails(closedAfterPanel1=1), ["closedAfterPanel1"])


class PanelTabsCheckTests(unittest.TestCase):
    name = "panel_tabs"

    def fails(self, **edits: BankValue) -> list[str]:
        rows = tab_rows()
        rows.update(edits)
        return failed(run(panel.check_tabs, self.name, rows))

    def test_correct_rows_pass(self) -> None:
        checks = run(panel.check_tabs, self.name, tab_rows())
        self.assertEqual(failed(checks), [])
        self.assertGreater(len(checks.results), 30)

    def test_no_rows_fail(self) -> None:
        self.assertGreater(run(panel.check_tabs, self.name, {}).failures, 20)

    def test_opening_on_the_army_tab_fails(self) -> None:
        self.assertIn("openTab1", self.fails(openTab1=TAB_ARMY))

    def test_tab_click_that_shows_nothing_fails(self) -> None:
        self.assertIn("armyArmy1", self.fails(armyArmy1=0))

    def test_both_pages_shown_fails(self) -> None:
        # Negative: the other tab's item must be hidden.
        self.assertIn("armyHero1", self.fails(armyHero1=1))

    def test_my_click_changing_the_other_players_tab_fails(self) -> None:
        self.assertIn("armyTab2", self.fails(armyTab2=TAB_ARMY))
        self.assertIn("p2openArmy2", self.fails(p2openArmy2=1))

    def test_other_players_click_changing_my_tab_fails(self) -> None:
        self.assertIn("p2backTab1", self.fails(p2backTab1=TAB_HERO))

    def test_tab_lost_over_a_close_fails(self) -> None:
        self.assertIn("reopenTab1", self.fails(reopenTab1=TAB_HERO))
        self.assertIn("reopenArmy1", self.fails(reopenArmy1=0))

    def test_no_way_back_to_the_hero_tab_fails(self) -> None:
        self.assertIn("heroHero1", self.fails(heroHero1=0))

    def test_tab_that_is_none_fails(self) -> None:
        self.assertIn("noTabTab1", self.fails(noTabTab1=2))
        self.assertIn("no show for a tab that is none", self.fails(noTabShows1=7))

    def test_empty_tab_fails(self) -> None:
        self.assertIn("armyItems", self.fails(armyItems=0))

    def test_item_lost_fails(self) -> None:
        self.assertIn("itemsLost", self.fails(itemsLost=1))

    def test_one_button_for_both_tabs_fails(self) -> None:
        self.assertIn("tabButtonsMade", self.fails(tabButtonsMade=0))


class PanelGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self) -> None:
        data: BankData = {"panel_toggle": toggle_rows(), "panel_cine": cine_rows(), "panel_tabs": tab_rows()}
        checks = Checks(data)
        with contextlib.redirect_stdout(io.StringIO()):
            panel.check_panel(checks)
        self.assertEqual(checks.failures, 0)
        self.assertEqual({row.section for row in checks.results}, set(data))


if __name__ == "__main__":
    unittest.main()
