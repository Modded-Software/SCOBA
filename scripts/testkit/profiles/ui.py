"""UI panel profile (REQ-UI-PANELS).

XP and level-ups must not close the stats or abilities panel. A closed
panel stays closed. Another player's XP does not touch player 1's panels.
The last stat point keeps the stats panel open; a spend at 0 points does
nothing. Visibility is engine state (DialogIsVisible).
Space and the X buttons close panels (R-UI-8); the host presses one real
Space key (`space_real`).
"""

from __future__ import annotations

import time
from pathlib import Path

import workpaths
from project_root import project_root
from testkit import input_driver
from testkit.bank import BankData, BankValue
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .registry import PROFILE_BANKS, profile_output

ROOT = project_root()


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="ui",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("ui"),
        bank_names=PROFILE_BANKS["ui"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "ui.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/ui/common",
            "scripts/test/ui/ui",
        ),
        init_calls=("gt_UiTest_Init();",),
    )


SPACE_HOLD_S = 0.3  # how long the host holds the real Space key


def on_ready(ctx: TestContext, data: BankData) -> None:
    """space_real: one real Space key into the game window, when the harness waits."""
    if data.get("space_real", {}).get("waiting") != 1:
        return

    input_driver.focus()
    time.sleep(0.2)
    input_driver.key_down("space")
    # No focus call between the edges: run 20261202-172018 refocused here
    # and the engine reported no key up at all.
    try:
        time.sleep(SPACE_HOLD_S)
    finally:
        input_driver.key_up("space")


def _open(checks: Checks, section: str, tag: str, stats: int, abil: int) -> None:
    checks.eq(section, tag, "Stats", stats)
    checks.eq(section, tag, "Abil", abil)
    checks.eq(section, tag, "Col", abil)


def _derived(checks: Checks, key: str, got: BankValue | None) -> None:
    """Computed values go to a 'derived' section so the summary lists them.
    No value is stored for a missing input: the check on it then reads nothing and fails."""
    if got is not None:
        checks.data.setdefault("derived", {})[key] = got


def _level_up(checks: Checks, section: str, before: str, after: str) -> None:
    lb = checks.whole(section, before, "Level")
    la = checks.whole(section, after, "Level")
    got = None if lb is None or la is None else la - lb
    _derived(checks, f"{section}LevelGain", got)
    checks.eq("derived", "", f"{section}LevelGain", 1)


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.eq("meta", "", "hero", 1)
    checks.eq("ui_end", "", "RealClicks", 0)
    check_panels(checks)
    check_kill(checks)
    check_tips(checks)
    check_layout(checks)
    check_space(checks)
    check_space_take(checks)
    check_tip_look(checks)
    check_close(checks)
    check_msg_frames(checks)


def check_panels(checks: Checks) -> None:
    """R-UI-1..4: which panels open, stay open and close."""
    # R-UI-1: stats open through XP without level-up.
    _open(checks, "xp_stats", "open", 1, 0)
    _open(checks, "xp_stats", "after", 1, 0)
    checks.eq("xp_stats", "after", "Xp", 10)

    # R-UI-1: stats open through a level-up, 3 points added.
    _open(checks, "lvl_stats", "after", 1, 0)
    _level_up(checks, "lvl_stats", "open", "after")
    checks.eq("lvl_stats", "after", "StatPts", 9)

    print("abil raw spaces: " + " ".join(f"{t}={checks.value('abil', t, 'Spaces')}" for t in ("open", "xp", "lvl")))
    # R-UI-1: abilities panel and key column open through XP and a level-up.
    _open(checks, "abil", "open", 0, 1)
    _open(checks, "abil", "xp", 0, 1)
    _open(checks, "abil", "lvl", 0, 1)
    _level_up(checks, "abil", "xp", "lvl")

    # R-UI-2 (negative): closed panels stay closed; HUD buttons show.
    _open(checks, "closed", "before", 0, 0)
    _open(checks, "closed", "after", 0, 0)
    _level_up(checks, "closed", "before", "after")
    checks.eq("closed", "after", "StatsBtn", 1)
    checks.eq("closed", "after", "AbilBtn", 1)

    # R-UI-4 (negative): player 2 does not close player 1's panels.
    _open(checks, "other", "open", 1, 1)
    _open(checks, "other", "after", 1, 1)

    # R-UI-3: last point keeps the panel open; no spend at 0 points.
    checks.eq("spend", "", "first", 1)
    checks.eq("spend", "", "last", 1)
    checks.eq("spend", "last", "Stats", 1)
    checks.eq("spend", "last", "StatPts", 0)
    checks.eq("spend", "", "empty", 0)
    checks.eq("spend", "empty", "Stats", 1)
    checks.eq("spend", "empty", "StatPts", 0)

    # R-UI-4: toggles and the close button still work.
    _open(checks, "toggle", "statsOn", 1, 0)
    _open(checks, "toggle", "statsOff", 0, 0)
    _open(checks, "toggle", "abilOn", 0, 1)
    _open(checks, "toggle", "abilOff", 0, 0)
    _open(checks, "toggle", "abilClose", 0, 0)


def check_kill(checks: Checks) -> None:
    """R-UI-1 integration: a real kill awards XP; both panels stay open."""
    checks.eq("kill", "", "enemyDead", 1)
    _open(checks, "kill", "open", 1, 1)
    _open(checks, "kill", "after", 1, 1)
    xp = checks.num("kill", "after", "Xp")
    lb = checks.num("kill", "open", "Level")
    la = checks.num("kill", "after", "Level")
    awarded = xp is not None and la is not None and lb is not None and (xp > 0 or la > lb)
    print(f"kill raw: xp={xp} level {lb}->{la}")
    _derived(checks, "killXpAwarded", awarded)
    checks.true("derived", "", "killXpAwarded")


def check_msg_frames(checks: Checks) -> None:
    """R-UI-11, R-UI-12: both moved stock frames hook by path; lines go out
    with no script error (the runner fails on ScriptError.txt). Visibility of
    a never-set hooked frame cannot be read. Place and size are the build
    check's; the look is O-UI-6."""
    s = "msg_frames"
    print(f"{s} raw: chatId={checks.value(s, '', 'chatId')} errorId={checks.value(s, '', 'errorId')}")
    checks.eq(s, "", "done", 1)
    checks.gt(s, "", "chatId", 0)
    checks.gt(s, "", "errorId", 0)
    # Negative: outside the intro the chat is not hidden (R-INTRO-18 only).
    checks.false(s, "", "chatHidden")


PANEL_KEYS = ("Stats", "Abil", "Col", "Upg")
PANELS = 3  # c_PANELS: stats, abilities, upgrades
# The keys of gf_UiPanels each X button closes; the others stay open.
X_CLOSES = {0: ("Stats",), 1: ("Abil", "Col"), 2: ("Upg",)}


def _panels(checks: Checks, s: str, t: str, want: bool, keys: tuple[str, ...] = PANEL_KEYS) -> None:
    for key in keys:
        (checks.true if want else checks.false)(s, t, key)


def check_space(checks: Checks) -> None:
    """R-UI-8 integration: a real Space key closes every open panel."""
    s = "space_real"
    print(
        f"{s} raw: spaces0={checks.value(s, '', 'spaces0')} spaces={checks.value(s, '', 'spaces')} "
        f"closed={checks.value(s, '', 'closed')}"
    )
    print(
        f"{s} raw jump: jumps0={checks.value(s, '', 'jumps0')} jumps={checks.value(s, '', 'jumps')} "
        f"presses0={checks.value(s, '', 'presses0')} presses={checks.value(s, '', 'presses')} "
        f"taken={checks.value(s, '', 'taken')} held={checks.value(s, '', 'held')}"
    )
    _panels(checks, s, "open", True)
    checks.gt(s, "", "spaces", 0)
    _panels(checks, s, "after", False)
    checks.eq(s, "", "closed", PANELS)
    # Negative (operator 2026-12-02): the press that closed the panels did
    # not jump, and the key let go frees Space again.
    checks.eq(s, "", "jumps", checks.value(s, "", "jumps0"))
    checks.eq(s, "", "presses", checks.value(s, "", "presses0"))
    checks.gt(s, "", "taken", 0)
    checks.false(s, "", "held")


TIP_TITLE = '<s val="StandardTooltipHeader_White">'  # ui/tooltips c_TIP_STYLE_TITLE
TIP_BODY = '<s val="StandardTooltip">'  # c_TIP_STYLE_BODY
TIP_KEY = '<c val="ffd200">'  # c_TIP_KEY_COLOR
TIP_KEYS = ("stats", "abil", "upg", "mode", "soon", "tree", "skill", "close", "reset", "stat", "tab", "order")
TIP_WITH_BODY = ("stats", "abil", "upg", "mode", "tree", "skill", "close", "reset", "stat", "order")
UPGRADES_ICON = "Assets\\Textures\\btn-ability-zerg-dehaka-levelup.dds"  # c_HUD_ICON_UPGRADES


def _tip_has(checks: Checks, s: str, key: str, part: str) -> None:
    got = checks.text(s, "", key)
    checks.report(s, f"{key} has {part!r}", got is not None and part in got, f"got={got!r}")


def check_tip_look(checks: Checks) -> None:
    """R-UI-10: every hover starts with the stock title style; the description in the stock body
    style; the skill's key in gold; the cost icons. The Upgrades button shows the level up icon."""
    s = "tip_look"
    for key in TIP_KEYS:
        print(f"{s} raw {key}: {checks.value(s, '', key)!r}")
        got = checks.text(s, "", key)
        checks.report(s, f"{key} starts with the title", got is not None and got.startswith(TIP_TITLE), f"got={got!r}")
    for key in TIP_WITH_BODY:
        _tip_has(checks, s, key, TIP_BODY)
    checks.eq(s, "", "skillKey", "Q")
    _tip_has(checks, s, "skill", f"{TIP_KEY}Q</c>")
    # Frenzy (skill 2) has a cooldown and no energy cost (run 20261202-170610).
    _tip_has(checks, s, "skill", "icon-time-terran")
    _tip_has(checks, s, "reset", "icon-mineral-terran")
    checks.eq(s, "", "upgIcon", UPGRADES_ICON)


def check_space_take(checks: Checks) -> None:
    """R-UI-8 unit: a press with panels open is taken until the key is let go."""
    s = "space_take"
    checks.false(s, "", "other")
    _panels(checks, s, "other", True)
    checks.true(s, "", "first")
    _panels(checks, s, "first", False)
    c0, c1, c2 = (checks.whole(s, "", f"closed{i}") for i in range(3))
    ok = c0 is not None and c1 is not None and c1 - c0 == PANELS and c2 == c1
    checks.report(s, "closed counts", ok, f"closed0={c0} closed1={c1} closed2={c2} want +{PANELS} then +0")
    checks.true(s, "", "repeat")
    checks.true(s, "", "heldRepeat")
    checks.false(s, "", "heldUp")
    checks.false(s, "", "free")


def check_close(checks: Checks) -> None:
    """R-UI-8: close all, and each X button closes its own panel only."""
    s = "close"
    # Negative: player 2's close leaves player 1's panels open.
    checks.eq(s, "", "allOther", 0)
    _panels(checks, s, "other", True)
    checks.eq(s, "", "all", PANELS)
    _panels(checks, s, "all", False)
    checks.eq(s, "", "allAgain", 0)
    for panel in range(PANELS):
        x = f"x{panel}"
        checks.true(s, "", f"{x}Valid")
        checks.true(s, "", f"{x}Shown")
        checks.true(s, "", f"{x}On")
        checks.eq(s, "", f"{x}Panel", panel)
        _panels(checks, s, x, False, X_CLOSES[panel])
        # Negative: the other panels stay open.
        _panels(checks, s, x, True, tuple(k for k in PANEL_KEYS if k not in X_CLOSES[panel]))
    # Negative: a click on an item that is no X button closes nothing.
    checks.eq(s, "", "noX", -1)
    _panels(checks, s, "noX", True)


COLUMN_GAP = 8  # c_ABIL_COLUMN_GAP
TREES = 4  # tree name buttons
KEYS = 6  # level key buttons


def check_layout(checks: Checks) -> None:
    """R-UI-7: the key column and the skill panel are centred as one, with
    the gap between them. Tree names and level keys are shown and disabled.
    A closed skill keeps its button for its hover text, disabled."""
    s = "layout"

    def v(key: str) -> float | None:
        return checks.num(s, "", key)

    px, pw, cx, cw = v("panelX"), v("panelW"), v("colX"), v("colW")
    print(f"{s} raw: panelX={px} panelW={pw} colX={cx} colW={cw}")
    if px is None or pw is None or cx is None or cw is None:
        for name in ("layout pair centred", "layout column gap", "layout panel not centred alone"):
            _tip_ok(checks, name, False, "a layout value is missing", s)
    else:
        left = cx - cw / 2
        right = px + pw / 2
        gap = (px - pw / 2) - (cx + cw / 2)
        _tip_ok(checks, "layout pair centred", abs(left + right) <= 1, f"left={left} right={right}", s)
        _tip_ok(checks, "layout column gap", abs(gap - COLUMN_GAP) <= 1, f"gap={gap} want={COLUMN_GAP}", s)
        # Negative: the panel alone centred leaves the pair off centre.
        _tip_ok(checks, "layout panel not centred alone", px != 0, f"panelX={px}", s)
    for i in range(1, TREES + 1):
        checks.true(s, "", f"tree{i}Shown")
        checks.false(s, "", f"tree{i}On")
    for i in range(1, KEYS + 1):
        checks.true(s, "", f"key{i}Shown")
        checks.false(s, "", f"key{i}On")
    checks.false(s, "", "closedOpen")
    checks.true(s, "", "closedShown")
    checks.false(s, "", "closedOn")


SKILLS = 24  # gf_InitializeAbilitiesButtons
TIP_LINK = "Button/Tooltip/"  # the stock text key of a command button


def cost_line(energy: int, cooldown10: int) -> str:
    """gf_AbilityCostLine: a part that is 0 is left out."""
    parts = []
    if energy > 0:
        parts.append(f"Energy: {energy}")
    if cooldown10 > 0:
        parts.append(f"Cooldown: {cooldown10 // 10}.{cooldown10 % 10} s")
    return "   ".join(parts)


def _tip_ok(checks: Checks, name: str, ok: bool, detail: str, section: str = "tips") -> None:
    checks.report(section, name, ok, detail)


def _tip(checks: Checks, s: str, k: str) -> tuple[str | None, str | None, int | None]:
    """One skill button's hover: its description link and its cost line. Gives (ability, cost line, energy)."""
    checks.raw(s, k, ("Abil", "AbilValid", "Scope", "Face", "FaceValid", "Link", "HasCost"))
    abil, face, link = checks.text(s, k, "Abil"), checks.text(s, k, "Face"), checks.text(s, k, "Link")
    energy, cooldown, cost = checks.whole(s, k, "Energy"), checks.whole(s, k, "Cooldown10"), checks.text(s, k, "Cost")
    print(f"{s} raw {k}: energy={energy} cooldown10={cooldown} cost={cost!r}")
    described = (
        bool(face)
        and checks.value(s, k, "FaceValid") is True
        and link is not None
        and link.startswith(TIP_LINK)
        and len(link) > len(TIP_LINK)
    )
    _tip_ok(checks, f"{k} {abil} description", described, f"face={face!r} link={link!r}")
    want = None if energy is None or cooldown is None else cost_line(energy, cooldown)
    _tip_ok(checks, f"{k} {abil} cost line", want is not None and cost == want, f"got={cost!r} want={want!r}")
    return abil, cost, energy


def check_tips(checks: Checks) -> None:
    """R-UI-6: every skill's hover text has its button's description and its cost.

    The data the panel read is script state; the button is checked against
    the engine catalog in the harness. What the hover draws is an operator
    check.
    """
    s = "tips"
    checks.eq(s, "", "count", SKILLS)
    hero_energy = checks.whole(s, "", "heroEnergyMax")
    with_cost: list[str] = []
    too_dear: list[str] = []
    # Every one of the SKILLS buttons: a row the harness did not bank fails on its own.
    for i in range(SKILLS):
        abil, cost, energy = _tip(checks, s, f"a{i}")
        if cost:
            with_cost.append(str(abil))
        if energy is not None and hero_energy is not None and energy > hero_energy:
            too_dear.append(f"{abil}={energy}")
    # The cost line is in use: not every skill is free.
    count = checks.value(s, "", "count")
    _tip_ok(checks, "some skill has a cost", len(with_cost) > 0, f"with cost: {len(with_cost)} of {count}")
    # Raw, no verdict: skills the hero cannot pay with a full bar (R-PROG-1).
    print(f"{s} raw: hero max energy={hero_energy}; skills above it: {too_dear}")
    # Negative: no ability, no button. No cost, no line.
    checks.eq(s, "", "noneFace", "")
    checks.eq(s, "", "emptyFace", "")
    checks.eq(s, "", "costNone", "")
    checks.eq(s, "", "costEnergy", "Energy: 50")
    checks.eq(s, "", "costCooldown", "Cooldown: 10.5 s")
    checks.eq(s, "", "costBoth", "Energy: 75   Cooldown: 10.0 s")


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="ui",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("ui"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["ui"],
        ready_section="ui_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
