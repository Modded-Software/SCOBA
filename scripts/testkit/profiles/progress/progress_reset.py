"""Progression checks, group `reset`.

The Reset button of the stats and abilities panels (R-PROG-65, 68, operator
2026-12-02): at the bottom centre of its panel in a small font; a hold of 3 s
gives every point back and starts the tree as in a first game, for 10
minerals per stat point or 100 per skill point; after a stats reset at
least 9 stat points a level past the first are free; a click only says
how; the hover shows the price now.
Engine state: minerals, the hero's max life and speed buff stacks, the skills
on the hero, the button's place, size, style, text and hover. Script state:
the points, stat levels and skills.
Harness: testkit/galaxy/progress/progress_reset.galaxy.
"""

from __future__ import annotations

from testkit.bank import BankValue
from testkit.checks import Checks

from .progress_base import TOL_1000
from .progress_base import grew as _grew
from .progress_base import near as _near
from .progress_base import report as _ok

S_STATS = "reset_stats"
S_SKILLS = "reset_skills"
STAT_PRICE = 10  # c_RESET_MINERALS_STAT (operator 2026-12-02; was 100)
SKILL_PRICE = 100  # c_RESET_MINERALS_SKILL
POINTS_PER_LEVEL = 9  # c_STAT_POINTS_PER_LEVEL (R-PROG-18)
HOLD_SECONDS = 3  # c_RESET_HOLD
DONE, NOTHING, POOR, NO_SEAT = 1, 0, -1, -2
NONE = -1  # c_RESET_NONE: no Reset button
NO_RUN = 99  # c_PGR_NO_RUN: no reset ran
PANEL_STATS, PANEL_ABILITIES = 0, 1
BUTTON: dict[str, BankValue] = {"W": 70, "H": 20, "X": 0, "Y": 8, "Style": "SCOBAPanelReset", "Text": "Reset"}
HINT = "Click and hold reset to refund."


def _v(checks: Checks, s: str, key: str) -> BankValue | None:
    return checks.value(s, "", key)


def _n(checks: Checks, s: str, key: str) -> float | None:
    return checks.num(s, "", key)


def _row(checks: Checks, s: str, t: str, **want: BankValue) -> None:
    for key, value in want.items():
        checks.eq(s, "", f"{t}{key}", value)


def _same_life(checks: Checks, s: str, a: str, b: str, name: str) -> None:
    x, y = _n(checks, s, f"{a}LifeMax1000"), _n(checks, s, f"{b}LifeMax1000")
    _ok(checks, s, name, x is not None and _near(y, x, TOL_1000), f"{a}={x} {b}={y}")


def _has(checks: Checks, s: str, key: str, *parts: str) -> None:
    got = checks.text(s, "", key)
    missing = [p for p in parts if got is None or p not in got]
    _ok(checks, s, f"{key} has {parts}", not missing, f"got={_v(checks, s, key)!r} missing={missing}")


def _lacks(checks: Checks, s: str, key: str, part: str) -> None:
    got = checks.text(s, "", key)
    _ok(checks, s, f"{key} lacks {part!r}", got is not None and part not in got, f"got={_v(checks, s, key)!r}")


def check_buttons(checks: Checks) -> None:
    """Both buttons at the bottom centre, small, in their own style. Negative: none on the upgrades panel."""
    s = S_STATS
    anchor = _v(checks, s, "anchorBottom")
    for t in ("stats", "abil"):
        checks.true(s, "", f"{t}Shown")
        checks.true(s, "", f"{t}Enabled")
        checks.eq(s, "", f"{t}Anchor", anchor)
        for key, want in BUTTON.items():
            checks.eq(s, "", f"{t}{key}", want)
    checks.true(s, "", "upgNone")


def check_stats_tips(checks: Checks) -> None:
    """The hover's price is the points now times 10; red when the wallet is short or nothing is put in."""
    s = S_STATS
    print(f"{s} tips raw: " + " | ".join(f"{t}={_v(checks, s, t + 'TipUi')!r}" for t in ("spent", "poor", "none")))
    _has(
        checks,
        s,
        "spentTip",
        "Reset Stats",
        f" {5 * STAT_PRICE}</s>",
        "gives back 5 stat points",
        f"for {STAT_PRICE} minerals each",
        "icon-mineral-terran",
    )
    _lacks(checks, s, "spentTip", "Not enough minerals")
    _has(checks, s, "spentTipUi", str(5 * STAT_PRICE))
    _has(checks, s, "poorTip", f" {3 * STAT_PRICE}</s>", "Not enough minerals", HINT)
    _has(checks, s, "noneTip", " 0</s>", "No stat points to give back")


def check_stats_reset(checks: Checks) -> None:
    """A full hold: 5 points back for 50 minerals; max life and speed back.

    Negatives: click, short, left, poor, none, other.
    """
    s = S_STATS
    _row(checks, s, "spent", Levels=6, Random=1, Points=0, Minerals=1000)
    life_base, life_spent = _n(checks, s, "baseLifeMax1000"), _n(checks, s, "spentLifeMax1000")
    _ok(
        checks,
        s,
        "spent life up",
        _grew(life_spent, life_base),
        f"base={life_base} spent={life_spent}",
    )
    # A click says how, once, and resets nothing.
    checks.eq(s, "", "clickPanel", PANEL_STATS)
    checks.eq(s, "", "clickHints", 1)
    _row(checks, s, "click", Levels=6, Points=0, Minerals=1000)
    # A short hold, and a hold the mouse leaves: nothing.
    checks.eq(s, "", "shortResult", NO_RUN)
    checks.eq(s, "", "shortHalfText", str(HOLD_SECONDS))
    _row(checks, s, "short", Levels=6, Points=0, Minerals=1000)
    checks.eq(s, "", "leftResult", NO_RUN)
    _row(checks, s, "left", Levels=6, Points=0, Minerals=1000)
    # The full hold: the reset, the seconds left on the button halfway.
    checks.eq(s, "", "result", DONE)
    checks.eq(s, "", "holdHalfText", str(HOLD_SECONDS - 1))
    _row(checks, s, "reset", Levels=0, Random=0, Points=5, Minerals=1000 - 5 * STAT_PRICE, Speed=0)
    _same_life(checks, s, "base", "reset", "reset life is the base")
    checks.eq(s, "", "afterText", BUTTON["Text"])
    # The click that ends a hold with a reset says nothing.
    h0, h1 = _v(checks, s, "doneHints0"), _v(checks, s, "doneHints1")
    _ok(checks, s, "no hint after a reset", h0 is not None and h0 == h1, f"before={h0} after={h1}")
    # Too poor: nothing changes.
    checks.eq(s, "", "poorResult", POOR)
    _row(checks, s, "poor1", Levels=3, Points=0, Minerals=3 * STAT_PRICE - 1)
    _same_life(checks, s, "poor0", "poor1", "poor life kept")
    # Nothing spent: nothing paid.
    checks.eq(s, "", "noneResult", NOTHING)
    _row(checks, s, "none", Levels=0, Minerals=500)
    # Another item: no Reset button, no hint, nothing reset.
    checks.eq(s, "", "otherPanel", NONE)
    checks.eq(s, "", "otherHints", 0)
    _row(checks, s, "other", Levels=1, Points=0, Minerals=500)
    check_level_pool(checks)


def check_level_pool(checks: Checks) -> None:
    """9 free stat points a level past the first after a reset. Negative: more free points are kept."""
    s = S_STATS
    checks.eq(s, "", "lvl4Result", DONE)
    _row(checks, s, "lvl4", Levels=0, Points=3 * POINTS_PER_LEVEL, Minerals=1000 - 3 * STAT_PRICE)
    checks.eq(s, "", "lvl2Result", DONE)
    _row(checks, s, "lvl2", Levels=0, Points=11, Minerals=1000 - 6 * STAT_PRICE)


def check_skills_reset(checks: Checks) -> None:
    """A full hold: 3 skills back for 300 minerals, the tree as new, then new picks. Negatives: poor, none."""
    s = S_SKILLS
    checks.eq(s, "", "made", 3)
    _row(checks, s, "picked", Points=0, Learned=3, Order="0 4 8", Trees=3, KeyColumn=4, On=3, Minerals=1000)
    _has(checks, s, "pickedTip", "Reset Skills", " 300</s>", "gives back 3 skill points")
    checks.eq(s, "", "result", DONE)
    _row(
        checks,
        s,
        "reset",
        Points=3,
        Learned=0,
        Order="",
        Trees=0,
        KeyColumn=1,
        On=0,
        Minerals=700,
        Button0=True,
        Button4=False,
    )
    checks.eq(s, "", "again", 2)
    _row(checks, s, "again", Points=1, Learned=2, Order="2 6", On=2, Minerals=700)
    checks.eq(s, "", "poorResult", POOR)
    _row(checks, s, "poor", Points=1, Learned=2, Order="2 6", On=2, Minerals=199)
    checks.eq(s, "", "noneResult", NOTHING)
    _row(checks, s, "none", Learned=0, Minerals=500)


def check_reset(checks: Checks) -> None:
    check_buttons(checks)
    check_stats_tips(checks)
    check_stats_reset(checks)
    check_skills_reset(checks)
