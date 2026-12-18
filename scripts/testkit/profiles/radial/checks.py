"""Radial menu profile checks (REQ-RADIAL-MENU): the bank assertions of the
groups keys, pick, walk and hold. Input, the middle and probe groups, and
wiring: spec.py.
"""

from __future__ import annotations

import math
import re

from testkit.checks import Checks
from testkit.profiles.bank_checks import _report

SLOWER = 0
NORMAL = 2
NEAR100 = 150  # c_RADIAL_DOF_NEAR x 100
FAR100 = 1000  # c_RADIAL_DOF_FAR x 100
# Mouse UI units per screen pixel lie near 1 (run 20261215-203131: x 0.78
# of a 1920 wide guess on this window). A move of AIM_PX must show at least
# this far from the origin in the bank.
MOVE_MIN = 60
# The menu DOF ramp: 1 real second, ticked every 62.5 ms (ui/radial_menu).
DOF_RAW = ("dofMix1000", "dofMixSent1000", "dofDoneMs", "dofTicks", "dofLog")
DOF_DONE_MS = (950, 1250)
DOF_TICKS_MIN = 10
AIM_NEAR_END100 = 180  # c_CAM_DOF_AIM_NEAR_END x 100
FOCUS_TOL100 = 5
# The wallet's icons (systems/progress/wallet); the test seat is Terran.
MINERAL_ICON = 'path="Assets\\Textures\\icon-mineral-nobg.dds"'
GAS_ICON = 'path="Assets\\Textures\\icon-gas-terran-nobg.dds"'
STILL100 = 50  # x100 world units the hero may drift: 0.5
CAMERA_STILL100 = 100  # x100 degrees the camera may turn: 1
# x100 world units a 1 s walk under bullet time must cover at least: 0.3.
WALK100 = 30
# Reason codes of core/radial_menu.
BY_TAB, BY_ESC, BY_SPACE, BY_PICK, BY_NUMBER, BY_RELEASE = 0, 1, 2, 3, 4, 5


HOLD_RAW = ("came", "open", "opens", "tabDown", "heldMs", "byRelease", "byTab", "lastClose", "keyLog", "realClicks")


def check_hold(checks: Checks) -> None:
    """Operator 2026-12-16: Tab held over 1.5 s is hold mode, the release
    closes; a tap is toggle mode, the next press closes."""
    s = "h_held"
    checks.raw(s, "", HOLD_RAW)
    checks.true(s, "", "came")
    # Still down past 1.5 s: open, no close yet.
    checks.true(s, "", "tabDown")
    checks.true(s, "", "open")
    checks.eq(s, "", "byRelease", 0)

    s = "h_release"
    checks.raw(s, "", HOLD_RAW)
    checks.true(s, "", "came")
    _closed(checks, s, faded=False)
    checks.eq(s, "", "byRelease", 1)
    checks.eq(s, "", "lastClose", BY_RELEASE)
    # Negative: no Tab press closed it.
    checks.eq(s, "", "byTab", 0)
    checks.at_least(s, "", "heldMs", 1500)

    s = "h_tap"
    checks.raw(s, "", HOLD_RAW)
    checks.true(s, "", "came")
    # Negative: a short press's release does not close.
    checks.true(s, "", "open")
    checks.false(s, "", "tabDown")
    checks.eq(s, "", "byRelease", 1)
    checks.lt(s, "", "heldMs", 1500)

    s = "h_toggle"
    checks.raw(s, "", HOLD_RAW)
    checks.true(s, "", "came")
    _closed(checks, s, faded=False)
    checks.eq(s, "", "byTab", 1)
    checks.eq(s, "", "byRelease", 1)
    checks.eq(s, "", "lastClose", BY_TAB)


def _closed(checks: Checks, s: str, *, faded: bool = True) -> None:
    """Menu closed. `faded`: the 1 s menu DOF fade is over by this snap."""
    checks.false(s, "", "open")
    checks.false(s, "", "dialog")
    if faded:
        checks.false(s, "", "dofRadial")
    else:
        checks.true(s, "", "dofRadial")
        checks.between(s, "", "dofMix1000", 1, 750)
    checks.false(s, "", "held")
    checks.eq(s, "", "hot", -1)


KEY_RAW = (
    "focus100",
    "nearEnd100",
    "arm100",
    "open",
    "opens",
    "byTab",
    "byEsc",
    "bySpace",
    "dialog",
    "speed",
    "btOn",
    "dofNear100",
    "dofFar100",
    "cursor",
    "relative",
    "mouseX",
    "mouseY",
    "keyLog",
)


def _hero_blurred(checks: Checks, s: str, *, want: bool) -> None:
    """The hero, at the camera arm, lies in full near blur: between the
    camera and the near falloff end before the focus. Not wanted: the hero
    is at the focus."""
    focus = checks.num(s, "", "focus100")
    end = checks.num(s, "", "nearEnd100")
    arm = checks.num(s, "", "arm100")
    if focus is None or end is None or arm is None:
        _report(checks, f"{s} hero in near blur: {want}", False, f"focus={focus} end={end} arm={arm}")
        return
    ok = focus - end >= arm if want else abs(focus - arm) <= FOCUS_TOL100
    _report(checks, f"{s} hero in near blur: {want}", ok, f"focus={focus} end={end} arm={arm}")


def check_keys(checks: Checks) -> None:
    s = "k_before"
    checks.raw(s, "", KEY_RAW)
    _closed(checks, s)
    checks.eq(s, "", "speed", NORMAL)
    _check_open(checks)
    _check_dof_ramp(checks)
    _check_close_space(checks)
    _check_tab(checks)
    _check_plain_tab(checks)


def _check_plain_tab(checks: Checks) -> None:
    """Operator 2026-12-17: Squad Controls opens on Ctrl+Tab. Negative: Tab
    alone reaches the menu key and opens nothing."""
    s = "k_plain"
    checks.raw(s, "", (*KEY_RAW, "opened", "plainBefore", "plainKeys"))
    checks.false(s, "", "opened")
    counts = checks.nums(s, [("", "plainBefore"), ("", "plainKeys")])
    seen = None if counts is None else counts[1] - counts[0]
    _report(checks, f"{s} Tab alone seen and refused", seen is not None and seen >= 1, f"refused={seen}")
    _closed(checks, s)
    checks.eq(s, "", "opens", 3)


def _check_dof_ramp(checks: Checks) -> None:
    """R-DOF-9: the menu DOF comes in and goes out over 1 real second."""
    for s, low, high in (("k_half", 350, 750), ("k_close_half", 250, 650)):
        checks.raw(s, "", (*DOF_RAW, "open"))
        # Negative: halfway the mix is neither at its start nor its end.
        checks.between(s, "", "dofMix1000", low, high)
    for s, end in (("k_open", 1000), ("k_close", 0)):
        checks.raw(s, "", DOF_RAW)
        checks.eq(s, "", "dofMix1000", end)
        checks.eq(s, "", "dofMixSent1000", end)
        checks.between(s, "", "dofDoneMs", *DOF_DONE_MS)
        checks.at_least(s, "", "dofTicks", DOF_TICKS_MIN)


def _check_open(checks: Checks) -> None:
    s = "k_open"
    checks.raw(s, "", (*KEY_RAW, "refused", "hot"))
    checks.true(s, "", "came")
    checks.true(s, "", "open")
    checks.true(s, "", "dialog")
    checks.eq(s, "", "opens", 1)
    checks.true(s, "", "held")
    # No cursor call from the menu (a hide broke the TPS middle click,
    # operator 2026-12-16): the cursor state stays what it was.
    checks.false(s, "", "relative")
    checks.between(s, "", "hot", 0, 5)
    # The blur of R-RAD-3 and the bullet time of R-RAD-4.
    checks.true(s, "", "dofRadial")
    checks.eq(s, "", "dofNear100", NEAR100)
    checks.eq(s, "", "dofFar100", FAR100)
    # Near DOF covers the hero (operator 2026-12-15): full near blur starts
    # past the hero, with the aim falloffs.
    checks.eq(s, "", "nearEnd100", AIM_NEAR_END100)
    _hero_blurred(checks, s, want=True)
    checks.true(s, "", "btOn")
    checks.eq(s, "", "speed", SLOWER)
    checks.eq(s, "", "btByMenuOn", 1)
    _check_costs(checks, s)


def _check_costs(checks: Checks, s: str) -> None:
    """Negative: with no dead member no Squad Controls arc shows a cost
    (only Revive has one, R-SQUAD-26)."""
    keys = tuple(f"cost{i}" for i in range(7))
    checks.raw(s, "", keys)
    for key in keys:
        text = checks.text(s, "", key) or ""
        _report(checks, f"{s} {key} empty", text == "", f"text={text!r}")


def cost_row(checks: Checks, s: str, key: str, icons: tuple[str, ...], numbers: tuple[str, ...]) -> None:
    """A cost row: the wallet's resource icon and number, no words
    (operator 2026-12-15)."""
    text = checks.text(s, "", key) or ""
    bare = re.sub(r"<[^>]*>", "", text)
    ok = (
        all(icon in text for icon in icons)
        and bare.split() == list(numbers)
        # Negative: no letters outside the icon tags.
        and not re.search(r"[A-Za-z]", bare)
    )
    _report(checks, f"{s} {key} icon and number only", ok, f"text={text!r}")


def _check_close_space(checks: Checks) -> None:
    s = "k_close"
    checks.raw(s, "", KEY_RAW)
    checks.true(s, "", "came")
    _closed(checks, s)
    checks.eq(s, "", "byTab", 1)
    checks.eq(s, "", "lastClose", BY_TAB)
    checks.false(s, "", "btOn")
    checks.eq(s, "", "speed", NORMAL)
    checks.eq(s, "", "btByMenuOff", 1)
    # Negative: the menu blur is gone with the menu; the hero is at the
    # focus again.
    checks.lt(s, "", "dofFar100", FAR100)
    _hero_blurred(checks, s, want=False)

    s = "k_space_open"
    checks.raw(s, "", KEY_RAW)
    checks.true(s, "", "came")
    checks.true(s, "", "open")

    s = "k_space"
    checks.raw(s, "", (*KEY_RAW, "jumpStarts", "heroZ100"))
    checks.true(s, "", "came")
    _closed(checks, s)
    checks.eq(s, "", "bySpace", 1)
    checks.eq(s, "", "lastClose", BY_SPACE)
    # Negative: the Space that closed the menu does not jump.
    checks.eq(s, "", "jumpStarts", 0)
    checks.at_most(s, "", "heroZ100", 30)


def _check_tab(checks: Checks) -> None:
    s = "k_held"
    checks.raw(s, "", KEY_RAW)
    checks.true(s, "", "came")
    # Negative: the key repeat of a held Tab neither closes nor reopens.
    checks.true(s, "", "open")
    checks.eq(s, "", "opens", 3)
    checks.eq(s, "", "byTab", 1)

    s = "k_tab"
    checks.raw(s, "", KEY_RAW)
    checks.true(s, "", "came")
    _closed(checks, s)
    checks.eq(s, "", "byTab", 2)
    checks.eq(s, "", "opens", 3)
    checks.eq(s, "", "lastClose", BY_TAB)
    checks.false(s, "", "btOn")
    checks.eq(s, "", "speed", NORMAL)
    checks.eq(s, "", "btByMenuOn", 3)
    checks.eq(s, "", "btByMenuOff", 3)
    checks.eq(s, "", "picks", 0)


def _moved_far(checks: Checks, s: str) -> None:
    """The engine saw the mouse move away from the open spot."""
    vals = [checks.num(s, "", k) for k in ("mouseX", "mouseY", "originX", "originY")]
    if None in vals:
        _report(checks, f"{s} mouse left the dead zone", False, f"values={vals}")
        return
    mx, my, ox, oy = (float(v or 0) for v in vals)
    far = math.hypot(mx - ox, my - oy)
    _report(checks, f"{s} mouse left the dead zone", far >= MOVE_MIN, f"far={far:.0f}")


PICK_RAW = (
    "open",
    "hot",
    "hotChanges",
    "movesOpen",
    "mouseX",
    "mouseY",
    "originX",
    "originY",
    "picked",
    "picks",
    "realClicks",
)


def check_pick(checks: Checks) -> None:
    raw = PICK_RAW
    s = "p_before"
    checks.raw(s, "", raw)
    _closed(checks, s)

    s = "p_open"
    checks.raw(s, "", raw)
    checks.true(s, "", "came")
    checks.true(s, "", "open")
    checks.eq(s, "", "hot", 0)

    s = "p_dead"
    checks.raw(s, "", raw)
    # Negative: a nudge inside the dead zone moves no highlight.
    checks.true(s, "", "open")
    checks.at_least(s, "", "movesOpen", 1)
    checks.eq(s, "", "hot", 0)
    checks.eq(s, "", "picks", 0)
    _check_aim(checks)


def _check_aim(checks: Checks) -> None:
    raw = PICK_RAW
    s = "p_hot2"
    checks.raw(s, "", raw)
    checks.true(s, "", "came")
    checks.eq(s, "", "hot", 2)
    _moved_far(checks, s)
    # Negative: moving the mouse picks nothing and keeps the menu open.
    checks.true(s, "", "open")
    checks.eq(s, "", "picks", 0)

    s = "p_hot5"
    checks.raw(s, "", raw)
    checks.true(s, "", "came")
    checks.eq(s, "", "hot", 5)
    _moved_far(checks, s)
    checks.true(s, "", "open")
    # Negative (R-RAD-5): the mouse moves turned no camera.
    _camera_still(checks, "p_open", s)
    _check_click(checks)


def _check_click(checks: Checks) -> None:
    raw = PICK_RAW
    s = "p_refused"
    checks.raw(s, "", (*raw, "pickRefused", "off"))
    # Negative (R-RAD-17): a click on the disabled Revive arc picks nothing.
    checks.true(s, "", "came")
    checks.eq(s, "", "pickRefused", 1)
    checks.eq(s, "", "off", "0000010")
    # Operator 2026-12-16: the disabled arc's labels stay 100 % white.
    checks.eq(s, "", "white", "1111111")
    checks.true(s, "", "open")
    checks.eq(s, "", "picks", 0)

    s = "p_pick"
    raw_pick = ("clickX", "clickY", "swallow", "heroOrders", "heroOrder", "heroX100", "heroY100")
    checks.raw(s, "", (*raw, *raw_pick, "order0", "order1", "ordersSent", "lastOrder"))
    checks.true(s, "", "came")
    # 0.5 s after the close: the menu DOF is still fading out (R-DOF-9).
    _closed(checks, s, faded=False)
    checks.eq(s, "", "picked", 3)
    checks.eq(s, "", "picks", 1)
    # Retreat To Base: both members move (R-SQUAD-23).
    checks.eq(s, "", "lastOrder", 3)
    checks.eq(s, "", "ordersSent", 2)
    checks.eq(s, "", "order0", "move")
    checks.eq(s, "", "order1", "move")
    checks.eq(s, "", "byPick", 1)
    checks.eq(s, "", "lastClose", BY_PICK)
    checks.false(s, "", "swallow")
    checks.false(s, "", "btOn")
    # Negative: the pick click gives the hero no order and no move.
    checks.eq(s, "", "heroOrders", 0)
    _hero_still(checks, "p_before", s)

    s = "p_after"
    checks.raw(s, "", raw)
    checks.eq(s, "", "picks", 1)
    checks.eq(s, "", "picked", 3)
    checks.eq(s, "", "opens", 1)
    _closed(checks, s)
    _check_bold(checks)

    s = "p_off"
    checks.raw(s, "", (*raw, "hotCame"))
    checks.true(s, "", "came")
    # Opened off the centre: the old open-spot rule kept arc 0 here (the
    # nudge stays inside the dead zone around the open spot).
    checks.true(s, "", "hotCame")
    checks.eq(s, "", "hot", 4)
    checks.eq(s, "", "picks", 1)
    s = "p_off_closed"
    checks.raw(s, "", raw)
    checks.true(s, "", "came")
    checks.eq(s, "", "picks", 1)


def _check_bold(checks: Checks) -> None:
    """The highlighted arc's name is bold, and no other name (operator
    2026-12-15). The cost row keeps its style: it has its own label."""
    for s, flags in (
        ("p_open", "1000000"),
        ("p_dead", "1000000"),
        ("p_hot2", "0010000"),
        ("p_hot5", "0000010"),
        ("p_pick", "0000000"),
    ):
        checks.raw(s, "", ("bold", "hot"))
        checks.eq(s, "", "bold", flags)


def check_walk(checks: Checks) -> None:
    walk = ("keyW", "moveSteps", "heroX100", "heroY100", "heroOrders", "heroOrder")
    raw = (*PICK_RAW, *walk, "held", "byNumber", "lastClose")
    s = "w_open"
    checks.raw(s, "", raw)
    checks.true(s, "", "came")
    checks.true(s, "", "open")
    _check_names(checks, s)

    s = "w_still"
    checks.raw(s, "", raw)
    # Negative: no key, no walk.
    checks.eq(s, "", "moveSteps", 0)
    _hero_still(checks, "w_open", s)

    s = "w_walk"
    checks.raw(s, "", raw)
    checks.true(s, "", "came")
    checks.true(s, "", "open")
    checks.true(s, "", "held")
    checks.true(s, "", "btOn")
    checks.at_least(s, "", "moveSteps", 1)
    _hero_walked(checks, "w_still", s)

    s = "w_num"
    checks.raw(s, "", raw)
    checks.true(s, "", "came")
    _closed(checks, s, faded=False)
    checks.eq(s, "", "picked", 3)
    checks.eq(s, "", "picks", 1)
    checks.eq(s, "", "byNumber", 1)
    checks.eq(s, "", "lastClose", BY_NUMBER)
    checks.eq(s, "", "bold", "000000")

    s = "w_after"
    checks.raw(s, "", raw)
    # Negative: key 5 with the menu closed neither picks nor opens.
    _closed(checks, s)
    checks.eq(s, "", "picks", 1)
    checks.eq(s, "", "picked", 3)
    checks.eq(s, "", "opens", 1)


def _check_names(checks: Checks, s: str) -> None:
    """Each arc shows its key, a keycap labelled with the number (operator
    2026-12-15, ui/keycap). The name holds no number any more. How the
    keycap looks is O-RAD-1."""
    for arc in range(7):
        checks.raw(s, "", (f"key{arc}", f"keyMade{arc}", f"name{arc}"))
        checks.eq(s, "", f"key{arc}", str(arc + 1))
        checks.true(s, "", f"keyMade{arc}")
        text = checks.text(s, "", f"name{arc}") or ""
        # Negative: no digit and no bracket left in the name.
        bare = not re.search(r"[0-9\[\]]", text)
        _report(checks, f"{s} name{arc} without a number", bare, f"text={text!r}")


def _hero_walked(checks: Checks, before: str, after: str) -> None:
    moved = 0.0
    for key in ("heroX100", "heroY100"):
        a = checks.num(before, "", key)
        b = checks.num(after, "", key)
        if a is None or b is None:
            _report(checks, f"{after} hero walked", False, f"{key} missing")
            return
        moved += abs(b - a)
    _report(checks, f"{after} hero walked", moved >= WALK100, f"moved100={moved}")


def _camera_still(checks: Checks, before: str, after: str) -> None:
    """Engine camera yaw and pitch did not change (x100 degrees, 1 degree
    allowed)."""
    for key in ("yaw100", "pitch100"):
        a = checks.num(before, "", key)
        b = checks.num(after, "", key)
        checks.raw(after, "", (key,))
        if a is None or b is None:
            _report(checks, f"{after} {key} still", False, "missing")
            continue
        turn = abs(b - a) % 36000
        turn = min(turn, 36000 - turn)
        _report(checks, f"{after} {key} still", turn <= CAMERA_STILL100, f"before={a} after={b}")


def _hero_still(checks: Checks, before: str, after: str) -> None:
    moved = 0.0
    for key in ("heroX100", "heroY100"):
        a = checks.num(before, "", key)
        b = checks.num(after, "", key)
        if a is None or b is None:
            _report(checks, f"{after} hero still", False, f"{key} missing")
            return
        moved += abs(b - a)
    _report(checks, f"{after} hero still", moved <= STILL100, f"moved100={moved}")
