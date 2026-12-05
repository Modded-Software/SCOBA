"""The slowwalk profile: the Caps Lock and Shift keys (REQ-SLOW-WALK R-SLOW-1,
REQ-UPGRADES R-UPG-50).

`slow_toggle`: Caps Lock switches the slow walk. One press on, it stays on
with no key held, a second press off. Negative: Shift, the dash key,
changes nothing of it. Harness: testkit/galaxy/slowwalk.galaxy gf_SwToggle.

`slow_keys`: real keys from the host. Caps Lock twice, then W held and
Shift pressed. The game must see two toggles and one dash. Harness:
gf_SwKeysArm and gf_SwKeysWait.

The buff count is engine state. Key flags and counts are script state.
"""

from __future__ import annotations

import time

from testkit import input_driver
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.runner import TestContext

CAPS_GAP_S = 1.0  # between the Caps Lock presses: the harness polls in it
TAP_S = 0.15  # how long a tapped key is held
W_LEAD_S = 0.3  # W held before Shift goes down


def _tap(key: str) -> None:
    input_driver.key_edge(key, True)
    try:
        time.sleep(TAP_S)
    finally:
        input_driver.key_edge(key, False)


def on_ready(ctx: TestContext, data: BankData) -> None:
    """slow_keys: the real keys, when the harness waits. Two Caps Lock presses
    leave the host's Caps Lock as it was. Every key down gets its key up."""
    if data.get("slow_keys", {}).get("waiting") != 1:
        return
    input_driver.focus()
    time.sleep(0.2)
    _tap("Caps_Lock")
    time.sleep(CAPS_GAP_S)
    _tap("Caps_Lock")
    time.sleep(0.3)
    input_driver.key_edge("w", True)
    try:
        time.sleep(W_LEAD_S)
        _tap("Shift_L")
        time.sleep(TAP_S)
    finally:
        input_driver.key_edge("w", False)


def check_toggle(checks: Checks) -> None:
    s = "slow_toggle"
    checks.true(s, "", "onKey")
    checks.true(s, "", "onSlowOn")
    checks.eq(s, "", "onBuff", 1)
    # Shift: still on.
    checks.true(s, "", "shiftKey")
    checks.eq(s, "", "shiftBuff", 1)
    checks.false(s, "", "offKey")
    checks.false(s, "", "offSlowOn")
    checks.eq(s, "", "offBuff", 0)
    # Shift: still off.
    checks.false(s, "", "offShiftKey")
    checks.eq(s, "", "toggles", 2)


def check_keys(checks: Checks) -> None:
    s = "slow_keys"
    checks.raw(s, "", ("dashWait8", "upWait8", "dashRefused"))
    checks.eq(s, "", "rank", 1)
    checks.eq(s, "", "toggles", 2)
    checks.true(s, "", "slowSeen")
    checks.false(s, "", "slowKeyEnd")
    checks.true(s, "", "fwdSeen")
    checks.eq(s, "", "shiftDowns", 1)
    checks.eq(s, "", "dashStarts", 1)
    # Every key let go reached the game.
    checks.false(s, "", "shiftEnd")
    checks.false(s, "", "fwdEnd")
