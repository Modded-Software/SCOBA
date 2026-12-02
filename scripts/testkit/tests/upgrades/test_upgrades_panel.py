"""Host tests for the upgrades profile, group `panel`: its checks pass on the
rows a correct game banks and fail on each fault (R-UPG-1 to 3)."""

from __future__ import annotations

import contextlib
import io
import unittest

from testkit.checks import Checks
from testkit.profiles.upgrades import upgrades_panel as panel
from testkit.profiles.upgrades.upgrades_base import SNAP_KEYS, TAB_ARMY, TAB_HERO
from testkit.tests.upgrades.checkrun import failed
from testkit.tests.upgrades.checkrun import run_section as run


def snap(panel1=0, panel2=0, tab1=TAB_HERO, tab2=TAB_HERO, shown2=False, shows=0, toggles=0, level=1, xp=0) -> dict:
    """One gf_UgPanelSnap row of a correct game. A tab's item is shown to a
    player once that player has opened the panel on it."""
    return {
        "Panel1": panel1, "Panel2": panel2, "Open1": panel1, "Tab1": tab1, "Tab2": tab2,
        "Hero1": int(tab1 == TAB_HERO), "Army1": int(tab1 == TAB_ARMY),
        "Hero2": int(shown2 and tab2 == TAB_HERO), "Army2": int(shown2 and tab2 == TAB_ARMY),
        "Shows1": shows, "Toggles1": toggles, "Button1": 1, "Level1": level, "Xp1": xp,
    }


def section(rows: dict, **values) -> dict:
    out = dict(values)
    for tag, row in rows.items():
        if set(row) != set(SNAP_KEYS):
            raise AssertionError(set(row) ^ set(SNAP_KEYS))
        out.update({tag + key: value for key, value in row.items()})
    return out


def toggle_rows() -> dict:
    return section(
        {
            "t0": snap(shows=1),
            "open": snap(panel1=1, shows=2, toggles=1),
            "p2open": snap(panel1=1, panel2=1, shown2=True, shows=2, toggles=1),
            "p2close": snap(panel1=1, shown2=True, shows=2, toggles=1),
            "xp": snap(panel1=1, shown2=True, shows=2, toggles=1, xp=10),
            "lvl": snap(panel1=1, shown2=True, shows=2, toggles=1, level=5, xp=40),
            "p2lvl": snap(panel1=1, shown2=True, shows=2, toggles=1, level=5, xp=40),
            "close": snap(shown2=True, shows=2, toggles=2, level=5, xp=40),
            "closedLvl": snap(shown2=True, shows=2, toggles=2, level=7, xp=90),
            "noSeat": snap(shown2=True, shows=2, toggles=2, level=7, xp=90),
        },
        dialogMade=1, buttonMade=1, noSeatOpenLow=0, noSeatOpenHigh=0,
        buttonTip="Upgrades", tabHero="Hero Upgrades", tabArmy="Army Upgrades", tabNone="",
    )


def cine_rows() -> dict:
    return section({
        "open": snap(panel1=1),
        "cineOn": snap(),
        "cineOff": snap(panel1=1),
        "closedAfter": snap(),
    })


def tab_rows() -> dict:
    army = {"panel1": 1, "tab1": TAB_ARMY}
    return section(
        {
            "closed": snap(shows=1),
            "open": snap(panel1=1, shows=2),
            "army": snap(shows=3, **army),
            "p2open": snap(panel2=1, shown2=True, shows=3, **army),
            "p2back": snap(panel2=1, shown2=True, shows=3, **army),
            "shut": snap(tab1=TAB_ARMY, shown2=True, shows=3),
            "reopen": snap(shown2=True, shows=4, **army),
            "armyAgain": snap(shown2=True, shows=5, **army),
            "hero": snap(panel1=1, shown2=True, shows=6),
            "noTab": snap(panel1=1, shown2=True, shows=6),
        },
        heroItems=1, armyItems=1, itemsLost=0, tabButtonsMade=1,
    )


class PanelToggleCheckTests(unittest.TestCase):
    name = "panel_toggle"

    def fails(self, **edits) -> list[str]:
        rows = toggle_rows()
        rows.update(edits)
        return failed(run(panel.check_toggle, self.name, rows))

    def test_correct_rows_pass(self):
        checks = run(panel.check_toggle, self.name, toggle_rows())
        self.assertEqual(failed(checks), [])
        self.assertGreater(len(checks.results), 30)

    def test_no_rows_fail(self):
        self.assertGreater(run(panel.check_toggle, self.name, {}).failures, 20)

    def test_button_that_opens_nothing_fails(self):
        self.assertIn("openPanel1", self.fails(openPanel1=0))

    def test_panel_open_at_the_start_fails(self):
        self.assertIn("t0Panel1", self.fails(t0Panel1=1))

    def test_other_players_press_opening_mine_fails(self):
        self.assertIn("p2closePanel1", self.fails(p2closePanel1=0))

    def test_my_press_opening_the_other_players_fails(self):
        self.assertIn("openPanel2", self.fails(openPanel2=1))

    def test_xp_closing_the_panel_fails(self):
        self.assertIn("xpPanel1", self.fails(xpPanel1=0))

    def test_level_closing_the_panel_fails(self):
        self.assertIn("lvlPanel1", self.fails(lvlPanel1=0))

    def test_other_players_level_closing_the_panel_fails(self):
        self.assertIn("p2lvlPanel1", self.fails(p2lvlPanel1=0))

    def test_level_opening_a_closed_panel_fails(self):
        self.assertIn("closedLvlPanel1", self.fails(closedLvlPanel1=1))

    def test_no_level_in_the_level_step_fails(self):
        # The scenario proves nothing when the award was no level.
        self.assertIn("the award is a level", self.fails(lvlLevel1=1))
        self.assertIn("the closed award is a level", self.fails(closedLvlLevel1=5))

    def test_button_that_does_not_close_fails(self):
        self.assertIn("closePanel1", self.fails(closePanel1=1))

    def test_hud_button_hidden_fails(self):
        self.assertIn("t0Button1", self.fails(t0Button1=0))

    def test_player_that_is_no_seat_fails(self):
        self.assertIn("noSeatOpenHigh", self.fails(noSeatOpenHigh=1))
        self.assertIn("no press counted for player 1", self.fails(noSeatToggles1=3))

    def test_old_name_fails(self):
        got = self.fails(buttonTip="Inventory")
        self.assertIn("buttonTip", got)
        self.assertIn("no text holds the old name", got)
        self.assertIn("no text holds the old name", self.fails(tabHero="Hero inventory"))

    def test_tab_name_for_no_tab_fails(self):
        self.assertIn("tabNone", self.fails(tabNone="Army Upgrades"))


class PanelCineCheckTests(unittest.TestCase):
    name = "panel_cine"

    def fails(self, **edits) -> list[str]:
        rows = cine_rows()
        rows.update(edits)
        return failed(run(panel.check_cine, self.name, rows))

    def test_correct_rows_pass(self):
        self.assertEqual(self.fails(), [])

    def test_panel_shown_in_cinematic_mode_fails(self):
        self.assertEqual(self.fails(cineOnPanel1=1), ["cineOnPanel1"])

    def test_panel_lost_after_cinematic_mode_fails(self):
        self.assertEqual(self.fails(cineOffPanel1=0), ["cineOffPanel1"])

    def test_closed_panel_opened_by_cinematic_mode_fails(self):
        self.assertEqual(self.fails(closedAfterPanel1=1), ["closedAfterPanel1"])


class PanelTabsCheckTests(unittest.TestCase):
    name = "panel_tabs"

    def fails(self, **edits) -> list[str]:
        rows = tab_rows()
        rows.update(edits)
        return failed(run(panel.check_tabs, self.name, rows))

    def test_correct_rows_pass(self):
        checks = run(panel.check_tabs, self.name, tab_rows())
        self.assertEqual(failed(checks), [])
        self.assertGreater(len(checks.results), 30)

    def test_no_rows_fail(self):
        self.assertGreater(run(panel.check_tabs, self.name, {}).failures, 20)

    def test_opening_on_the_army_tab_fails(self):
        self.assertIn("openTab1", self.fails(openTab1=TAB_ARMY))

    def test_tab_click_that_shows_nothing_fails(self):
        self.assertIn("armyArmy1", self.fails(armyArmy1=0))

    def test_both_pages_shown_fails(self):
        # Negative: the other tab's item must be hidden.
        self.assertIn("armyHero1", self.fails(armyHero1=1))

    def test_my_click_changing_the_other_players_tab_fails(self):
        self.assertIn("armyTab2", self.fails(armyTab2=TAB_ARMY))
        self.assertIn("p2openArmy2", self.fails(p2openArmy2=1))

    def test_other_players_click_changing_my_tab_fails(self):
        self.assertIn("p2backTab1", self.fails(p2backTab1=TAB_HERO))

    def test_tab_lost_over_a_close_fails(self):
        self.assertIn("reopenTab1", self.fails(reopenTab1=TAB_HERO))
        self.assertIn("reopenArmy1", self.fails(reopenArmy1=0))

    def test_no_way_back_to_the_hero_tab_fails(self):
        self.assertIn("heroHero1", self.fails(heroHero1=0))

    def test_tab_that_is_none_fails(self):
        self.assertIn("noTabTab1", self.fails(noTabTab1=2))
        self.assertIn("no show for a tab that is none", self.fails(noTabShows1=7))

    def test_empty_tab_fails(self):
        self.assertIn("armyItems", self.fails(armyItems=0))

    def test_item_lost_fails(self):
        self.assertIn("itemsLost", self.fails(itemsLost=1))

    def test_one_button_for_both_tabs_fails(self):
        self.assertIn("tabButtonsMade", self.fails(tabButtonsMade=0))


class PanelGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self):
        data = {"panel_toggle": toggle_rows(), "panel_cine": cine_rows(), "panel_tabs": tab_rows()}
        checks = Checks(data)
        with contextlib.redirect_stdout(io.StringIO()):
            panel.check_panel(checks)
        self.assertEqual(checks.failures, 0)
        self.assertEqual({row["section"] for row in checks.results}, set(data))


if __name__ == "__main__":
    unittest.main()
