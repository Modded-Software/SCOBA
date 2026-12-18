"""Radial menu profile (REQ-RADIAL-MENU): real Ctrl+Tab, Esc, Space and mouse
input from the host.

Groups: keys (open and close, blur, bullet time, Space and key repeat),
pick (closest arc, bold name, click pick) and walk (W under the open menu,
number keys), middle (TPS middle click across the menu), hold (Ctrl+Tab hold
mode). Harness: testkit/galaxy/bullet/radial.galaxy. Checks of keys,
pick, walk and hold: checks.py.
How the arcs, the blur and the hidden cursor look is an operator check.
"""

from __future__ import annotations

import math
import os
import time
from pathlib import Path

import workpaths
from project_root import project_root
from testkit import input_driver
from testkit.bank import BankData, BankUnreadable, find_latest_bank, read_bank
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.profiles.bank_checks import _report
from testkit.profiles.radial.checks import check_hold, check_keys, check_pick, check_walk
from testkit.profiles.radial.checks_follow import check_follow
from testkit.profiles.radial.checks_menus import check_area, check_back, check_nav, check_squad
from testkit.profiles.registry import PROFILE_BANKS, profile_output
from testkit.runner import TestContext, TestRunSpec

ROOT = project_root()
PROFILE = "radial"
GROUPS = ("keys", "pick", "walk", "middle", "hold", "nav", "back", "squad", "area", "follow", "probe")
TAP_S = 0.12
HOLD_S = 0.8  # a held Tab: the key repeats in this time
ARC_DEG = 360 / 7  # Squad Controls: 7 arcs (Follow Me, operator 2026-12-17)
DEAD_PX = 10  # screen pixels: inside the 30 UI unit dead zone
AIM_PX = 150  # screen pixels: well outside it
AREA_PX = 200  # screen pixels above the centre: a ground point in the view
WALK_S = 1.5  # W held under the open menu
SUITE_INPUT_S = 420.0  # the full run's case timeout (registry SUITE_TIMEOUTS)
BANK_POLL_S = 0.2


class UnknownGroup(SystemExit):
    def __init__(self, group: str) -> None:
        super().__init__(f"radial: unknown group {group}; groups: {', '.join(GROUPS)}")


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def _runs(group: str) -> bool:
    chosen = selected_group()
    return chosen in ("all", group)


def _tap(key: str) -> None:
    input_driver.key_edge(key, True)
    try:
        time.sleep(TAP_S)
    finally:
        input_driver.key_edge(key, False)


def _ctrl_tab() -> None:
    """Squad Controls' open key (operator 2026-12-17: Ctrl+Tab)."""
    input_driver.key_down("Control_L")
    try:
        _tap("Tab")
    finally:
        input_driver.key_up("Control_L")


def _ctrl_tab_hold(seconds: float) -> None:
    """Ctrl+Tab held `seconds`; Tab goes up before Ctrl."""
    input_driver.key_down("Control_L")
    try:
        input_driver.key_edge("Tab", True)
        try:
            time.sleep(seconds)
        finally:
            input_driver.key_edge("Tab", False)
    finally:
        input_driver.key_up("Control_L")


def toward(arc: int, px: int) -> tuple[int, int]:
    """Screen pixel `px` from the game window centre in arc `arc`'s
    direction: 0 at the top, clockwise."""
    geometry = input_driver.window_geometry()
    if geometry is None:
        raise input_driver.GameWindowMissing
    x, y, w, h = geometry
    a = math.radians(arc * ARC_DEG)
    return round(x + w / 2 + px * math.sin(a)), round(y + h / 2 - px * math.cos(a))


def _keys_input() -> None:
    # No Esc: it also opens the game menu (operator 2026-12-15).
    _ctrl_tab()
    time.sleep(4.0)
    _ctrl_tab()
    time.sleep(4.0)
    _ctrl_tab()
    time.sleep(1.0)
    _tap("space")
    time.sleep(2.5)
    _ctrl_tab_hold(HOLD_S)
    time.sleep(1.5)
    _ctrl_tab()
    time.sleep(3.5)
    # Negative (operator 2026-12-17): Tab alone opens nothing.
    _tap("Tab")
    time.sleep(3.0)


def _pick_input() -> None:
    input_driver.move(*toward(0, 0))
    time.sleep(0.3)
    _ctrl_tab()
    time.sleep(1.0)
    # Negative: inside the dead zone the highlight stays on arc 0.
    input_driver.move(*toward(2, DEAD_PX))
    time.sleep(1.0)
    input_driver.move(*toward(2, AIM_PX))
    time.sleep(1.5)
    input_driver.move(*toward(5, AIM_PX))
    time.sleep(1.5)
    # Negative: arc 5 (Revive) is disabled with no dead member.
    input_driver.click(*toward(5, AIM_PX))
    time.sleep(1.5)
    input_driver.click(*toward(3, AIM_PX))
    time.sleep(1.5)
    # Negative: a click with the menu closed picks nothing.
    input_driver.click(*toward(1, AIM_PX))
    time.sleep(3.0)
    # Open off the centre toward arc 4, then nudge on the same line.
    input_driver.move(*toward(4, AIM_PX))
    time.sleep(0.3)
    _ctrl_tab()
    time.sleep(0.8)
    input_driver.move(*toward(4, AIM_PX + DEAD_PX))
    time.sleep(1.5)
    _ctrl_tab()
    time.sleep(1.5)


def _walk_input() -> None:
    _ctrl_tab()
    time.sleep(1.5)
    input_driver.key_edge("w", True)
    try:
        time.sleep(WALK_S)
    finally:
        input_driver.key_edge("w", False)
    time.sleep(0.5)
    _tap("4")
    time.sleep(1.5)
    # Negative: a number key with the menu closed picks nothing.
    _tap("5")
    time.sleep(3.0)


def _middle() -> None:
    # With the free cursor on, a click goes where the pointer is: keep it in
    # the game window (run 20261216-035318 lost 5 of 6 clicks without this).
    input_driver.move(*toward(0, 0))
    time.sleep(0.1)
    input_driver.button_edge(2, True)
    try:
        time.sleep(TAP_S)
    finally:
        input_driver.button_edge(2, False)
    time.sleep(1.2)


def _middle_input() -> None:
    # Baseline: the middle click works before the menu.
    _middle()
    _middle()
    _ctrl_tab()
    time.sleep(1.5)
    _ctrl_tab()
    time.sleep(1.5)
    # After the menu, from mouse look.
    _middle()
    _middle()
    # The free cursor across the menu.
    _middle()
    _ctrl_tab()
    time.sleep(1.5)
    _ctrl_tab()
    time.sleep(1.5)
    _middle()
    time.sleep(1.0)


LONG_HOLD_S = 2.2  # over the 1.5 s line (core/radial_menu c_RADIAL_HOLD_S)


def _hold_input() -> None:
    _ctrl_tab_hold(LONG_HOLD_S)
    time.sleep(1.5)
    _ctrl_tab()
    time.sleep(2.5)
    _ctrl_tab()
    time.sleep(1.5)


def _none_input() -> None:
    """A group of direct calls: no host input."""


def _right() -> None:
    input_driver.button_edge(3, True)
    try:
        time.sleep(TAP_S)
    finally:
        input_driver.button_edge(3, False)


def _back_input() -> None:
    # Test menu A (3 arcs, key F8): arc 0 at the top is its sub-menu.
    _tap("F8")
    time.sleep(1.0)
    input_driver.move(*toward(0, AIM_PX))
    time.sleep(0.4)
    input_driver.click(*toward(0, AIM_PX))
    time.sleep(1.2)
    _right()
    time.sleep(1.2)
    _right()
    time.sleep(1.5)
    _tap("F8")
    time.sleep(1.0)
    input_driver.click(*toward(0, AIM_PX))
    time.sleep(1.2)
    _tap("space")
    time.sleep(1.2)
    _tap("space")
    time.sleep(2.0)


def _ctrl_x() -> None:
    input_driver.key_down("Control_L")
    try:
        _tap("x")
    finally:
        input_driver.key_up("Control_L")


def _area_input() -> None:
    # R-SQUAD-22 (operator 2026-12-16). Attack Area in mouse look: a click
    # orders to the crosshair's point.
    time.sleep(1.5)
    input_driver.click(*toward(0, 0))
    # Defend Area: a middle click frees the cursor and targeting stays; a
    # click above the centre is the point; a middle click gives mouse look back.
    time.sleep(2.0)
    _middle()
    time.sleep(1.0)
    input_driver.click(*toward(0, AREA_PX))
    time.sleep(1.5)
    _middle()
    # Cancels: right click, Space, Ctrl+X (the harness starts each aim).
    time.sleep(3.0)
    _right()
    time.sleep(2.0)
    _tap("space")
    time.sleep(2.5)
    _ctrl_x()
    time.sleep(2.0)


INPUTS = {
    "keys": _keys_input,
    "pick": _pick_input,
    "walk": _walk_input,
    "middle": _middle_input,
    "hold": _hold_input,
    "nav": _none_input,
    "back": _back_input,
    "squad": _none_input,
    "area": _area_input,
    "follow": _none_input,
}


PROBE_POINTS = ((0.5, 0.5), (0.25, 0.5), (0.75, 0.5), (0.5, 0.25), (0.5, 0.75))  # window share x, y


def _probe_input() -> None:
    geometry = input_driver.window_geometry()
    if geometry is None:
        raise input_driver.GameWindowMissing
    x, y, w, h = geometry
    print(f"probe window x={x} y={y} w={w} h={h}")
    time.sleep(1.0)
    for fx, fy in PROBE_POINTS:
        input_driver.move(round(x + w * fx), round(y + h * fy))
        time.sleep(1.0)
    time.sleep(1.5)


def check_probe(checks: Checks) -> None:
    """Raw: the mouse UI position at each window point. Only the presence of
    the values is checked; the mapping is read from the log."""
    for i, point in enumerate(PROBE_POINTS):
        s = f"q_{i}"
        checks.raw(s, "", ("mouseX", "mouseY"))
        print(f"{s} window share {point}")
        checks.at_least(s, "", "mouseX", 0)


def on_ready(ctx: TestContext, data: BankData) -> None:
    if data.get("rt_start", {}).get("waiting") != 1:
        return
    input_driver.focus()
    time.sleep(0.3)
    if selected_group() == "probe":
        _probe_input()
        return
    # Each group's input when the harness asks for it (rt_start.group, set
    # by gf_RtHostGo). A fixed schedule drifted once the groups grew (run
    # 20261216-212254: hold, back and area got their input too early).
    wanted = [group for group in INPUTS if _runs(group) and INPUTS[group] is not _none_input]
    group: str | None = str(data["rt_start"].get("group"))
    deadline = time.time() + SUITE_INPUT_S
    while group is not None and wanted:
        if group in wanted:
            wanted.remove(group)
            INPUTS[group]()
        group = _asked_group(group, deadline)


def _asked_group(last: str, deadline: float) -> str | None:
    """The group the harness asks input for next, once it differs from
    `last`. None: the harness is done, or the deadline passed."""
    while time.time() < deadline:
        bank = _read_test_bank()
        if bank is not None:
            asked = str(bank.get("rt_start", {}).get("group"))
            if asked != last:
                return asked
            if bank.get("meta", {}).get("done") == 1:
                return None
        time.sleep(BANK_POLL_S)
    return None


def _read_test_bank() -> BankData | None:
    """The test bank of this run (the runner deleted every older one)."""
    path = find_latest_bank(workpaths.path("SC2_DOCUMENTS"), PROFILE_BANKS[PROFILE][0], 0.0)
    if path is None:
        return None
    try:
        return read_bank(path)
    except BankUnreadable as error:
        # The game was writing the file: read again on the next poll.
        print(f"radial: bank mid-write ({error}); polling again", flush=True)
        return None


MIDDLE_RAW = (
    "came",
    "tps",
    "middle",
    "middleDown",
    "open",
    "held",
    "cursor",
    "relative",
    "sentValid",
    "cursorValid",
    "sentCursor",
    "sentRelative",
    "cursorSends",
    "relativeSends",
    "aim",
    "rotCam",
    "rotUnit",
    "realClicks",
)


def _free(checks: Checks, s: str, *, on: bool) -> None:
    """TPS free cursor `on`: cursor shown, mouse look off; else mouse look,
    cursor hidden. Script state and what was sent to the engine."""
    checks.raw(s, "", MIDDLE_RAW)
    checks.true(s, "", "came")
    checks.true(s, "", "tps")
    checks.eq(s, "", "middle", on)
    checks.eq(s, "", "cursor", on)
    checks.eq(s, "", "relative", not on)
    checks.eq(s, "", "sentCursor", on)
    checks.eq(s, "", "sentRelative", not on)
    # Operator 2026-12-16 (cursor hidden for good): the cursor value is
    # one the engine got after the last mouse look switch.
    checks.true(s, "", "cursorValid")


def _resent(checks: Checks, before: str, after: str) -> None:
    """The menu made the cursor unknown: closing it sent the cursor again."""
    got = checks.whole(after, "", "cursorSends")
    was = checks.whole(before, "", "cursorSends")
    ok = got is not None and was is not None and got > was
    _report(checks, f"{after} cursor sent after the menu", ok, f"{before}={was} {after}={got}")


def check_middle(checks: Checks) -> None:
    """Operator 2026-12-15: the radial menu must not break the TPS middle
    click that frees the cursor."""
    checks.raw("m_before", "", MIDDLE_RAW)
    checks.true("m_before", "", "tps")
    checks.false("m_before", "", "middle")
    _free(checks, "m_free1", on=True)
    _free(checks, "m_look1", on=False)
    checks.raw("m_open1", "", MIDDLE_RAW)
    checks.true("m_open1", "", "open")
    _free(checks, "m_closed1", on=False)
    checks.false("m_closed1", "", "open")
    _resent(checks, "m_open1", "m_closed1")
    # The case reported: a middle click after the menu frees the cursor.
    _free(checks, "m_free2", on=True)
    _free(checks, "m_look2", on=False)
    _free(checks, "m_free3", on=True)
    checks.raw("m_open2", "", MIDDLE_RAW)
    checks.true("m_open2", "", "open")
    # The free cursor survives the menu, and a middle click ends it.
    _free(checks, "m_closed2", on=True)
    checks.false("m_closed2", "", "open")
    _resent(checks, "m_open2", "m_closed2")
    _free(checks, "m_look3", on=False)


CHECKS = {
    "keys": check_keys,
    "pick": check_pick,
    "walk": check_walk,
    "middle": check_middle,
    "hold": check_hold,
    "nav": check_nav,
    "back": check_back,
    "squad": check_squad,
    "area": check_area,
    "follow": check_follow,
}


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile=PROFILE,
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output(PROFILE),
        bank_names=PROFILE_BANKS[PROFILE],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "bullet" / "radial.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "bullet" / "radial_menus.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "bullet" / "radial_area.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "bullet" / "radial_follow.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/radial/common",
            "scripts/test/radial/radial",
            "scripts/test/radial/radial_menus",
            "scripts/test/radial/radial_area",
            "scripts/test/radial/radial_follow",
        ),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_RadialTest_Init();"),
    )


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.raw("meta", "", ("group", "realClicks"))
    # Every group: the map's init set the test logs to "" (null broke every
    # key and click in play; operator 2026-12-16).
    # A null log stops the read with a script error: the key is missing.
    for key in ("keyLogLen", "dofLogLen", "keyLogLen2"):
        checks.gt("rt_init", "", key, -1)
    for group, check_group in CHECKS.items():
        if _runs(group):
            check_group(checks)
    if selected_group() == "probe":
        check_probe(checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile=PROFILE,
        map_name="SCOBA.SC2Map",
        map_source=profile_output(PROFILE),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS[PROFILE],
        ready_section="rt_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
