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


def check_caps(checks: Checks) -> None:
    """slow_caps: the Caps Lock edges (operator 2026-12-07: one press flipped
    the mode without end). Engine state: the slow buff."""
    s = "slow_caps"
    keys = ("Key", "Toggles", "Downs", "Repeats", "Ups", "UpToggles", "Buff")
    for tag in ("rep", "short", "off", "lockOn", "lockOff", "held"):
        checks.raw(s, tag, keys)
    # Five downs of one press: one toggle, four dropped, on.
    checks.eq(s, "rep", "Toggles", 1)
    checks.eq(s, "rep", "Repeats", 4)
    checks.true(s, "rep", "Key")
    checks.eq(s, "rep", "Buff", 1)
    # Negative: its short release toggles nothing.
    checks.true(s, "short", "Key")
    checks.eq(s, "short", "UpToggles", 0)
    # The next press: off.
    checks.false(s, "off", "Key")
    checks.eq(s, "off", "Toggles", 2)
    checks.eq(s, "off", "Buff", 0)
    # A lock reported as held: on, repeats dropped, off at the late release.
    checks.true(s, "lockOn", "Key")
    checks.eq(s, "lockOn", "Toggles", 3)
    checks.false(s, "lockOff", "Key")
    checks.eq(s, "lockOff", "UpToggles", 1)
    checks.eq(s, "lockOff", "Buff", 0)
    # Negative: a held-back release toggles nothing.
    checks.true(s, "held", "Key")
    checks.eq(s, "held", "UpToggles", 1)


def check_keys(checks: Checks) -> None:
    s = "slow_keys"
    checks.raw(s, "", ("dashWait8", "upWait8", "dashRefused"))
    # The raw Caps Lock edges the engine sent (unconfirmed engine behaviour).
    checks.raw(s, "", ("capsDowns", "capsRepeats", "capsUps", "capsUpToggles"))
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
