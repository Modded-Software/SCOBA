"""Upgrades checks, group `panel`.

The HUD button, the panel and its two tabs (R-UPG-1 to 3, R-UPG-8).
Harness: testkit/galaxy/upgrades/upgrades_panel.galaxy. The visibility of
the panel and of a tab's item is engine state (DialogIsVisible,
DialogControlIsVisible). The texts are script state. How the panel looks is
an operator check.
"""

from __future__ import annotations

from testkit.checks import Checks

from .upgrades_base import BANNED_NAME, BUTTON_TIP, TAB_ARMY, TAB_HERO, TAB_NAMES, gain, raw

TOGGLE_TAGS = ("t0", "open", "p2open", "p2close", "xp", "lvl", "p2lvl", "close", "closedLvl", "noSeat")
CINE_TAGS = ("open", "cineOn", "cineOff", "closedAfter")
TAB_TAGS = ("closed", "open", "army", "p2open", "p2back", "shut", "reopen", "armyAgain", "hero", "noTab")
XP_TRICKLE = 10  # gf_UgPanelToggle: ten awards of 1 XP


def _panels(checks: Checks, s: str, tag: str, one: int, two: int) -> None:
    checks.eq(s, tag, "Panel1", one)
    checks.eq(s, tag, "Panel2", two)


def _page(checks: Checks, s: str, tag: str, player: int, tab: int) -> None:
    """The player is on `tab`: its item is shown, the other tab's is hidden."""
    checks.eq(s, tag, f"Tab{player}", tab)
    checks.eq(s, tag, f"Hero{player}", 1 if tab == TAB_HERO else 0)
    checks.eq(s, tag, f"Army{player}", 1 if tab == TAB_ARMY else 0)


def check_toggle(checks: Checks) -> None:
    """R-UPG-1, R-UPG-3: the button opens and closes; XP and a level do neither."""
    s = "panel_toggle"
    raw(checks, s, TOGGLE_TAGS)
    checks.eq(s, "", "dialogMade", 1)
    checks.eq(s, "", "buttonMade", 1)
    # It starts closed, with the HUD button shown.
    _panels(checks, s, "t0", 0, 0)
    checks.eq(s, "t0", "Button1", 1)
    _panels(checks, s, "open", 1, 0)
    checks.eq(s, "open", "Open1", 1)
    checks.report(
        s,
        "one press, one toggle",
        gain(checks, s, "t0", "open", "Toggles1") == 1,
        f"toggles +{gain(checks, s, 't0', 'open', 'Toggles1')}",
    )
    # Negative: player 2's button is player 2's panel.
    _panels(checks, s, "p2open", 1, 1)
    _panels(checks, s, "p2close", 1, 0)
    # XP with no level: open stays open.
    _panels(checks, s, "xp", 1, 0)
    checks.eq(s, "xp", "Xp1", XP_TRICKLE)
    checks.report(
        s,
        "the trickle is no level",
        gain(checks, s, "t0", "xp", "Level1") == 0,
        f"level +{gain(checks, s, 't0', 'xp', 'Level1')}",
    )
    # A level: open stays open.
    _panels(checks, s, "lvl", 1, 0)
    up = gain(checks, s, "xp", "lvl", "Level1")
    checks.report(s, "the award is a level", up is not None and up >= 1, f"level +{up}")
    _panels(checks, s, "p2lvl", 1, 0)
    # The button closes it.
    _panels(checks, s, "close", 0, 0)
    checks.eq(s, "close", "Open1", 0)
    checks.eq(s, "close", "Button1", 1)
    # Negative: closed stays closed on XP and a level.
    _panels(checks, s, "closedLvl", 0, 0)
    up = gain(checks, s, "close", "closedLvl", "Level1")
    checks.report(s, "the closed award is a level", up is not None and up >= 1, f"level +{up}")
    # Negative: a player that is no seat opens nothing and is not counted.
    _panels(checks, s, "noSeat", 0, 0)
    checks.eq(s, "", "noSeatOpenLow", 0)
    checks.eq(s, "", "noSeatOpenHigh", 0)
    checks.report(
        s,
        "no press counted for player 1",
        gain(checks, s, "closedLvl", "noSeat", "Toggles1") == 0,
        f"toggles +{gain(checks, s, 'closedLvl', 'noSeat', 'Toggles1')}",
    )
    check_texts(checks, s)


def check_texts(checks: Checks, s: str) -> None:
    """R-UPG-1, R-UPG-2: the texts the script sends. Negative: none holds the banned name."""
    checks.eq(s, "", "buttonTip", BUTTON_TIP)
    checks.eq(s, "", "tabHero", TAB_NAMES[TAB_HERO])
    checks.eq(s, "", "tabArmy", TAB_NAMES[TAB_ARMY])
    checks.eq(s, "", "tabNone", "")
    texts = [checks.text(s, "", key) for key in ("buttonTip", "tabHero", "tabArmy")]
    banned = [text for text in texts if text is None or BANNED_NAME in str(text).lower()]
    checks.report(s, "no text holds the banned name", not banned, f"texts={texts}")


def check_cine(checks: Checks) -> None:
    """The panel is one of the map dialogs cinematic mode hides and brings back."""
    s = "panel_cine"
    raw(checks, s, CINE_TAGS)
    checks.eq(s, "open", "Panel1", 1)
    checks.eq(s, "cineOn", "Panel1", 0)
    checks.eq(s, "cineOff", "Panel1", 1)
    # Negative: leaving cinematic mode opens no closed panel.
    checks.eq(s, "closedAfter", "Panel1", 0)


def check_tabs(checks: Checks) -> None:
    """R-UPG-2: two tabs, one page each, per player; the tab is kept."""
    s = "panel_tabs"
    raw(checks, s, TAB_TAGS)
    checks.gt(s, "", "heroItems", 0)
    checks.gt(s, "", "armyItems", 0)
    checks.eq(s, "", "itemsLost", 0)
    checks.eq(s, "", "tabButtonsMade", 1)
    # It opens on the Hero tab.
    checks.eq(s, "open", "Panel1", 1)
    _page(checks, s, "open", 1, TAB_HERO)
    _page(checks, s, "army", 1, TAB_ARMY)
    checks.report(
        s,
        "one click, one show",
        gain(checks, s, "open", "army", "Shows1") == 1,
        f"shows +{gain(checks, s, 'open', 'army', 'Shows1')}",
    )
    # Negative: player 2's tab did not change with player 1's.
    checks.eq(s, "army", "Tab2", TAB_HERO)
    checks.eq(s, "army", "Army2", 0)
    # Player 2 opens on Hero while player 1 is on Army; its clicks are its own.
    checks.eq(s, "p2open", "Panel2", 1)
    _page(checks, s, "p2open", 2, TAB_HERO)
    _page(checks, s, "p2open", 1, TAB_ARMY)
    _page(checks, s, "p2back", 2, TAB_HERO)
    _page(checks, s, "p2back", 1, TAB_ARMY)
    # The tab is kept over a close and an open.
    checks.eq(s, "shut", "Panel1", 0)
    checks.eq(s, "shut", "Tab1", TAB_ARMY)
    checks.eq(s, "reopen", "Panel1", 1)
    _page(checks, s, "reopen", 1, TAB_ARMY)
    _page(checks, s, "armyAgain", 1, TAB_ARMY)
    _page(checks, s, "hero", 1, TAB_HERO)
    # Negative: a tab that is none and a player that is no seat change nothing.
    _page(checks, s, "noTab", 1, TAB_HERO)
    checks.eq(s, "noTab", "Tab2", TAB_HERO)
    checks.report(
        s,
        "no show for a tab that is none",
        gain(checks, s, "hero", "noTab", "Shows1") == 0,
        f"shows +{gain(checks, s, 'hero', 'noTab', 'Shows1')}",
    )


def check_panel(checks: Checks) -> None:
    check_toggle(checks)
    check_cine(checks)
    check_tabs(checks)
