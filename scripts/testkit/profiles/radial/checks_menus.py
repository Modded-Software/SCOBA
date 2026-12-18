"""Radial menu engine and Squad Controls checks (REQ-RADIAL-MENU R-RAD-12
to 18, REQ-SQUAD R-SQUAD-19 to 26). Harness:
scripts/testkit/galaxy/bullet/radial_menus.galaxy."""

from __future__ import annotations

import math

from testkit.checks import Checks
from testkit.profiles.bank_checks import _report
from testkit.profiles.radial.checks import GAS_ICON, MINERAL_ICON, cost_row

BY_PICK, BY_BACK = 3, 6
SQO_RETREAT, SQO_ASSIST, SQO_DEFEND, SQO_ATTACK = 3, 4, 1, 2
ARC_RAW = ("arcs", "menu", "root", "depth", "image", "arcVis", "keyVis", "boxVis", "iconVis", "on", "off", "turns")
MENU_RAW = ("open", "picks", "picked", "pickRefused", "subs", "backs", "byBack", "byPick", "calls", "lastArc", "fills")
# Revive of one level 2 member: 50 x 2 minerals, 10 x 2 gas.
REVIVE_MIN, REVIVE_GAS = 100, 20


def _same(checks: Checks, s: str, key: str, other: str, other_key: str) -> None:
    got = checks.whole(s, "", key)
    want = checks.whole(other, "", other_key)
    _report(checks, f"{s} {key} is {other} {other_key}", got is not None and got == want, f"got={got} want={want}")


def _menu_is(checks: Checks, s: str, menu_key: str) -> None:
    _same(checks, s, "menu", s, menu_key)


def _turns(checks: Checks, s: str, arcs: int) -> None:
    text = (checks.text(s, "", "turns") or "").split()
    want = [str(round(i * 360 / arcs)) for i in range(arcs)]
    _report(checks, f"{s} turns of {arcs} arcs", text == want, f"turns={text} want={want}")


def _layout(checks: Checks, s: str, arcs: int, *, keys: bool, boxes: str) -> None:
    """R-RAD-12: N arcs shown with the N-arc texture, the rest hidden."""
    checks.raw(s, "", ARC_RAW)
    shown = "1" * arcs + "0" * (8 - arcs)
    checks.eq(s, "", "arcs", arcs)
    checks.eq(s, "", "image", f"Ico\\ScobaRadialArc{arcs}.dds")
    checks.eq(s, "", "arcVis", shown)
    checks.eq(s, "", "keyVis", shown if keys else "0" * 8)
    checks.eq(s, "", "boxVis", boxes)
    _turns(checks, s, arcs)


def check_nav(checks: Checks) -> None:
    s = "n_open"
    checks.raw(s, "", (*MENU_RAW, "btOn", "btByMenuOn", "dofMix1000", "cost0", "cost1", "cost2"))
    checks.true(s, "", "opened")
    checks.true(s, "", "open")
    _menu_is(checks, s, "menuA")
    checks.eq(s, "", "depth", 0)
    # Menu A: number keys off (R-RAD-18), one toggle box on arc 1.
    _layout(checks, s, 3, keys=False, boxes="01000000")
    # Negative (R-RAD-18): no bullet time and no blur on menu A.
    checks.false(s, "", "btOn")
    checks.eq(s, "", "btByMenuOn", 0)
    checks.eq(s, "", "dofMix1000", 0)
    cost_row(checks, s, "cost2", (MINERAL_ICON,), ("75",))
    for key in ("cost0", "cost1"):
        text = checks.text(s, "", key) or ""
        _report(checks, f"{s} {key} empty", text == "", f"text={text!r}")

    s = "n_num"
    checks.raw(s, "", MENU_RAW)
    # Negative: a number key on a menu without numbers picks nothing.
    checks.false(s, "", "took")
    checks.true(s, "", "open")
    checks.eq(s, "", "picks", 0)

    s = "n_tog1"
    checks.raw(s, "", (*MENU_RAW, "on", "lastOn"))
    # R-RAD-16: a toggle flips, runs the callback, keeps the menu open.
    checks.true(s, "", "open")
    checks.eq(s, "", "on", "010")
    checks.eq(s, "", "calls", 1)
    checks.eq(s, "", "lastArc", 1)
    checks.true(s, "", "lastOn")
    _same(checks, s, "lastMenu", s, "menuA")
    s = "n_tog2"
    checks.raw(s, "", (*MENU_RAW, "on", "lastOn"))
    checks.true(s, "", "open")
    checks.eq(s, "", "on", "000")
    checks.eq(s, "", "calls", 2)
    checks.false(s, "", "lastOn")
    _nav_sub(checks)
    _nav_back(checks)


def _nav_sub(checks: Checks) -> None:
    s = "n_sub"
    checks.raw(s, "", MENU_RAW)
    # R-RAD-13: the sub-menu replaces the arcs in place.
    checks.true(s, "", "open")
    _menu_is(checks, s, "menuB")
    _same(checks, s, "root", s, "menuA")
    checks.eq(s, "", "depth", 1)
    checks.eq(s, "", "subs", 1)
    checks.eq(s, "", "fills", 1)
    _layout(checks, s, 8, keys=True, boxes="0" * 8)
    checks.eq(s, "", "off", "00000001")
    # Operator 2026-12-16: every label stays 100 % white, the disabled too.
    checks.eq(s, "", "white", "11111111")
    # Negative: opening a sub-menu runs no pick callback.
    checks.eq(s, "", "calls", 2)

    s = "n_off"
    checks.raw(s, "", MENU_RAW)
    # Negative (R-RAD-17): a disabled arc is refused.
    checks.false(s, "", "took")
    checks.eq(s, "", "pickRefused", 1)
    checks.true(s, "", "open")
    _menu_is(checks, s, "menuB")
    checks.eq(s, "", "calls", 2)


def _nav_back(checks: Checks) -> None:
    s = "n_back"
    checks.raw(s, "", MENU_RAW)
    # R-RAD-14: back one level, the menu stays open.
    checks.true(s, "", "open")
    _menu_is(checks, s, "menuA")
    checks.eq(s, "", "depth", 0)
    checks.eq(s, "", "backs", 1)
    checks.eq(s, "", "byBack", 0)
    _layout(checks, s, 3, keys=False, boxes="01000000")

    s = "n_close"
    checks.raw(s, "", (*MENU_RAW, "lastClose"))
    # Back at the top menu closes it.
    checks.false(s, "", "open")
    checks.eq(s, "", "byBack", 1)
    checks.eq(s, "", "lastClose", BY_BACK)
    checks.eq(s, "", "backs", 1)

    s = "n_again"
    checks.raw(s, "", (*MENU_RAW, "on"))
    # The toggle state is kept between opens.
    checks.true(s, "", "open")
    checks.eq(s, "", "on", "010")

    s = "n_act"
    checks.raw(s, "", (*MENU_RAW, "lastClose"))
    # R-RAD-15: an action closes the menu, then runs the callback.
    checks.false(s, "", "open")
    checks.eq(s, "", "lastArc", 2)
    checks.eq(s, "", "calls", 4)
    checks.eq(s, "", "byPick", 1)
    checks.eq(s, "", "lastClose", BY_PICK)


def check_back(checks: Checks) -> None:
    """R-RAD-14 with real input: right click and Space go back one level,
    then close at the top menu."""
    raw = (*MENU_RAW, "lastClose", "bySpace", "jumpStarts", "heroOrders", "keyLog", "realClicks")
    for s in ("b_open", "b_sub", "b_back", "b_close", "b_open2", "b_sub2", "b_space", "b_space2"):
        checks.raw(s, "", raw)
        checks.true(s, "", "came")
    s = "b_open"
    checks.true(s, "", "open")
    _menu_is(checks, s, "menuA")
    s = "b_sub"
    checks.true(s, "", "open")
    _menu_is(checks, s, "menuB")
    checks.eq(s, "", "depth", 1)
    s = "b_back"
    checks.true(s, "", "open")
    _menu_is(checks, s, "menuA")
    checks.eq(s, "", "backs", 1)
    checks.eq(s, "", "depth", 0)
    s = "b_close"
    checks.false(s, "", "open")
    checks.eq(s, "", "byBack", 1)
    # Negative: the right clicks gave the hero no order.
    checks.eq(s, "", "heroOrders", 0)
    s = "b_sub2"
    checks.true(s, "", "open")
    _menu_is(checks, s, "menuB")
    s = "b_space"
    checks.true(s, "", "open")
    _menu_is(checks, s, "menuA")
    checks.eq(s, "", "backs", 2)
    s = "b_space2"
    checks.false(s, "", "open")
    checks.eq(s, "", "bySpace", 1)
    # Negative: Space under the menu is no jump.
    checks.eq(s, "", "jumpStarts", 0)
    # Negative: no arc was picked as an action.
    checks.eq(s, "", "calls", 0)


SQUAD_RAW = tuple(f"{k}{i}" for i in range(3) for k in ("sel", "dead", "alive", "order", "glow"))
ORDER_RAW = (
    "ordersSent",
    "lastOrder",
    "assistValid",
    "minerals",
    "gas",
    "revives",
    "heroOrders",
    "homeNull",
    "homeX10",
    "homeY10",
)


def _glows(checks: Checks, s: str, want: str) -> None:
    got = "".join("1" if checks.whole(s, "", f"glow{i}") else "0" for i in range(3))
    _report(checks, f"{s} glow {want}", got == want, f"glow={got}")


SQUAD_SECTIONS = (
    "s_join",
    "s_open",
    "s_sub",
    "s_tog",
    "s_back",
    "s_retreat",
    "s_noassist",
    "s_assist",
    "s_revive",
    "s_none",
    "s_closed",
)


def check_squad(checks: Checks) -> None:
    for s in SQUAD_SECTIONS:
        checks.raw(s, "", (*MENU_RAW, *ARC_RAW, *SQUAD_RAW, *ORDER_RAW))
    _squad_menu(checks)
    _squad_orders(checks)


def _squad_menu(checks: Checks) -> None:
    s = "s_join"
    # R-SQUAD-20 (agent): every member starts selected; no glow while closed.
    for i in range(3):
        checks.true(s, "", f"sel{i}")
    checks.true(s, "", "dead2")
    _glows(checks, s, "000")

    s = "s_open"
    checks.true(s, "", "opened")
    _menu_is(checks, s, "menuSquad")
    _layout(checks, s, 7, keys=True, boxes="0" * 8)
    checks.eq(s, "", "off", "0000000")
    checks.eq(s, "", "name0", "Unit Selection")
    # One title, wrapped by its label over two lines (operator 2026-12-16).
    checks.eq(s, "", "name5", "Revive Selection")
    checks.eq(s, "", "name6", "Follow Me")
    # R-SQUAD-26: the summed cost of the dead selected member, only on Revive.
    cost_row(checks, s, "cost5", (MINERAL_ICON, GAS_ICON), (str(REVIVE_MIN), str(REVIVE_GAS)))
    for i in (0, 1, 2, 3, 4, 6):
        text = checks.text(s, "", f"cost{i}") or ""
        _report(checks, f"{s} cost{i} empty", text == "", f"text={text!r}")
    # R-SQUAD-21: the selected members glow while the menu is open.
    _glows(checks, s, "111")
    _centred(checks, s, 7, cost_arcs=(5,))


TEXT_R = 290  # ui/radial_view c_RADIAL_TEXT_R
BLOCK_DY, BLOCK_DY_COST = 31, 15  # gf_RadialBlockDy: keycap to name, keycap to cost


def _centred(checks: Checks, s: str, arcs: int, cost_arcs: tuple[int, ...]) -> None:
    """Operator 2026-12-17: with 7 arcs the texts sat off centre. Each arc's
    block centre is its arc centre (on the 290 ring at i x 360 / N), shifted
    down by half the block that hangs above the anchor."""
    for i in range(arcs):
        a = math.radians(i * 360 / arcs)
        want_x = round(TEXT_R * math.sin(a))
        want_y = -round(TEXT_R * math.cos(a)) + (BLOCK_DY_COST if i in cost_arcs else BLOCK_DY)
        got = checks.nums(s, [("", f"textX{i}"), ("", f"textY{i}")])
        ok = got is not None and abs(got[0] - want_x) <= 1 and abs(got[1] - want_y) <= 1
        _report(checks, f"{s} arc {i} block centred", ok, f"got={got} want=({want_x}, {want_y})")

    s = "s_sub"
    _menu_is(checks, s, "menuSel")
    checks.eq(s, "", "depth", 1)
    _layout(checks, s, 3, keys=True, boxes="11100000")
    checks.eq(s, "", "iconVis", "11100000")
    checks.eq(s, "", "on", "111")
    _glows(checks, s, "111")

    s = "s_tog"
    checks.true(s, "", "open")
    checks.false(s, "", "sel1")
    checks.true(s, "", "sel0")
    checks.eq(s, "", "on", "101")
    _glows(checks, s, "101")

    s = "s_back"
    checks.true(s, "", "open")
    _menu_is(checks, s, "menuSquad")
    checks.eq(s, "", "depth", 0)


def _squad_orders(checks: Checks) -> None:
    s = "s_retreat"
    # R-SQUAD-23: the selected living member moves; the unselected one does not.
    checks.false(s, "", "open")
    checks.false(s, "", "homeNull")
    checks.eq(s, "", "lastOrder", SQO_RETREAT)
    checks.eq(s, "", "ordersSent", 1)
    checks.eq(s, "", "order0", "move")
    checks.eq(s, "", "order1", "")
    checks.eq(s, "", "heroOrders", 0)
    _glows(checks, s, "000")

    s = "s_noassist"
    assist_raw = ("assistType", "assistOwner", "assistLife", "assistLifeMax", "assistFoes", "assistHit100", "now100")
    checks.raw(s, "", assist_raw)
    checks.raw("s_assist", "", assist_raw)
    checks.raw(s, "", ("sceneMarked",))
    # The set piece is there and marked: the case below is a real negative.
    checks.at_least(s, "", "sceneMarked", 1)
    # Negative (R-SQUAD-24): a low-life ally not under attack and the
    # damaged set piece are no danger. Map units may fight by now (a full
    # run reaches this group late): Assist may go there, never to these.
    checks.raw(s, "", ("assistIsAlly", "assistScene"))
    checks.false(s, "", "assistIsAlly")
    checks.false(s, "", "assistScene")
    if not checks.whole(s, "", "assistValid"):
        # Nobody in danger: no order.
        checks.eq(s, "", "ordersSent", 1)

    s = "s_assist"
    checks.true(s, "", "assistValid")
    checks.true(s, "", "assistIsAlly")
    checks.eq(s, "", "lastOrder", SQO_ASSIST)
    # One new order: the one selected living member.
    before = checks.whole("s_noassist", "", "ordersSent")
    got = checks.whole(s, "", "ordersSent")
    one_more = got is not None and before is not None and got == before + 1
    _report(checks, f"{s} one new order", one_more, f"sent={got} before={before}")
    checks.eq(s, "", "order0", "attack")
    checks.eq(s, "", "order1", "")

    s = "s_revive"
    # R-SQUAD-25, 26: the dead selected member is back, at the shown cost.
    checks.eq(s, "", "paidMin", REVIVE_MIN)
    checks.eq(s, "", "paidGas", REVIVE_GAS)
    checks.false(s, "", "dead2")
    checks.true(s, "", "alive2")
    revives = (checks.whole(s, "", "revives") or 0) - (checks.whole("s_join", "", "revives") or 0)
    _report(checks, f"{s} one revive", revives == 1, f"revives={revives}")

    s = "s_none"
    # Negative (R-SQUAD-26): no dead member, Revive disabled and refused.
    checks.false(s, "", "took")
    checks.eq(s, "", "off", "0000010")
    checks.eq(s, "", "white", "1111111")
    checks.true(s, "", "open")
    _same(checks, s, "minerals", "s_revive", "minerals")

    s = "s_closed"
    checks.false(s, "", "open")
    _glows(checks, s, "000")


AIM_RAW = (
    "aim",
    "aiming",
    "held",
    "free",
    "cursor",
    "relative",
    "aimStarts",
    "aimDone",
    "aimCancels",
    "aimMinimap",
    "aimMarks",
    "markLive",
    "aimAtX10",
    "aimAtY10",
    "orderX10_0",
    "orderY10_0",
    "crossX10",
    "crossY10",
    "mouseX10",
    "mouseY10",
    "shownX10",
    "shownY10",
    "spaces",
    "spaceHeld",
    "ctrlXs",
)
AREA_SECTIONS = (
    *("a_before", "a_aim", "a_attack", "a_free", "a_defend"),
    *("a_look", "a_return", "a_right", "a_space", "a_ctrlx"),
)
HIRE_WHY = "Hire some units first"
CROSS_TOL_X10 = 20  # the crosshair point read 0.3 s after the click, 2.0 away at most
MOUSE_TOL_X10 = 10  # the cursor's world point of the last move, 1.0 away at most


def _near(checks: Checks, s: str, key: str, other: str, tol: int) -> None:
    """Point key (x10) is within tol of point other (x10), in the same section."""
    ax, ay = checks.whole(s, "", f"{key}X10"), checks.whole(s, "", f"{key}Y10")
    bx, by = checks.whole(s, "", f"{other}X10"), checks.whole(s, "", f"{other}Y10")
    ok = None not in (ax, ay, bx, by) and abs((ax or 0) - (bx or 0)) <= tol and abs((ay or 0) - (by or 0)) <= tol
    _report(checks, f"{s} {key} near {other}", ok, f"{key}=({ax},{ay}) {other}=({bx},{by}) tol={tol}")


def _look(checks: Checks, s: str, *, free: bool) -> None:
    """Mouse look (cursor hidden, relative mouse) or the freed cursor."""
    look = not free
    checks.eq(s, "", "free", free)
    checks.eq(s, "", "cursor", free)
    checks.eq(s, "", "relative", look)


def check_area(checks: Checks) -> None:
    """R-SQUAD-22 (operator 2026-12-16): targeting keeps mouse look and the
    middle click; the point is the crosshair's in mouse look and the
    cursor's when freed; right click, Space and Ctrl+X cancel. No hired
    member: each action says "Hire some units first"."""
    for s in AREA_SECTIONS:
        checks.raw(s, "", (*AIM_RAW, *SQUAD_RAW, *ORDER_RAW, "defendReturns", "defending0", "jumpStarts", "realClicks"))
    _check_hire(checks)
    _look(checks, "a_before", free=False)
    s = "a_aim"
    # Targeting holds no input: mouse look stays, the marker shows.
    checks.eq(s, "", "aim", SQO_ATTACK)
    checks.true(s, "", "aiming")
    checks.false(s, "", "held")
    _look(checks, s, free=False)
    checks.eq(s, "", "aimMarks", 1)
    checks.true(s, "", "markLive")
    checks.false(s, "", "open")
    # Negative: the pick click is not taken as the point.
    checks.eq(s, "", "aimDone", 0)
    checks.eq(s, "", "ordersSent", 0)
    s = "a_attack"
    checks.true(s, "", "came")
    checks.false(s, "", "aiming")
    checks.false(s, "", "markLive")
    checks.eq(s, "", "aimDone", 1)
    checks.eq(s, "", "lastOrder", SQO_ATTACK)
    checks.eq(s, "", "order0", "attack")
    checks.eq(s, "", "order1", "attack")
    _same(checks, s, "orderX10_0", s, "aimAtX10")
    _same(checks, s, "orderY10_0", s, "aimAtY10")
    _near(checks, s, "aimAt", "cross", CROSS_TOL_X10)
    # Negative: the click gave the hero no order; mouse look is still on.
    checks.eq(s, "", "heroOrders", 0)
    _look(checks, s, free=False)
    _check_free(checks)
    s = "a_return"
    # A defender pushed 8 away and stopped walks back.
    checks.at_least(s, "", "defendReturns", 1)
    checks.eq(s, "", "order0", "attack")
    _check_cancel(checks)


def _check_hire(checks: Checks) -> None:
    """No hired member: each action is refused and says why."""
    s = "a_hire"
    checks.raw(s, "", ("whyLast", "open"))
    for arc in range(1, 7):
        checks.false(s, "", f"took{arc}")
    checks.eq(s, "", "whyShown", 6)
    checks.eq(s, "", "whyLast", HIRE_WHY)
    checks.eq(s, "", "aimStarts", 0)


def _check_free(checks: Checks) -> None:
    s = "a_free"
    # A middle click frees the cursor and targeting stays.
    checks.true(s, "", "came")
    checks.true(s, "", "aiming")
    checks.eq(s, "", "aim", SQO_DEFEND)
    checks.false(s, "", "held")
    _look(checks, s, free=True)
    s = "a_defend"
    checks.true(s, "", "came")
    checks.false(s, "", "aiming")
    checks.eq(s, "", "aimDone", 2)
    checks.eq(s, "", "lastOrder", SQO_DEFEND)
    checks.true(s, "", "defending0")
    _near(checks, s, "aimAt", "mouse", MOUSE_TOL_X10)
    # Negative (the reported bug): the cursor does not vanish after the order.
    _look(checks, s, free=True)
    s = "a_look"
    checks.true(s, "", "came")
    _look(checks, s, free=False)


def _check_cancel(checks: Checks) -> None:
    sent = checks.whole("a_return", "", "ordersSent")
    for s, cancels in (("a_right", 1), ("a_space", 2), ("a_ctrlx", 3)):
        # Negative: a cancel gives no point and no order; mouse look stays.
        checks.true(s, "", "came")
        checks.false(s, "", "aiming")
        checks.false(s, "", "markLive")
        checks.eq(s, "", "aimCancels", cancels)
        checks.eq(s, "", "aimDone", 2)
        checks.eq(s, "", "heroOrders", 0)
        _look(checks, s, free=False)
        got = checks.whole(s, "", "ordersSent")
        _report(checks, f"{s} no new order", got is not None and got == sent, f"sent={got} before={sent}")
    # Negative: Space that cancels is no jump.
    checks.eq("a_space", "", "jumpStarts", 0)
