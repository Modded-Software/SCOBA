"""Host input of the itemprobe groups `model` and `keys` (galaxy/itemprobe.galaxy).

The harness sets `meta.ready` and then runs fixed real-time phases. The
host acts inside each phase, with margin for the time the runner takes to
see the ready flag.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Protocol

# Real seconds; must match c_IP_PHASE and c_IP_KEYPHASE in itemprobe.galaxy.
MODEL_PHASE_S = 8.0
KEY_PHASE_S = 4.0
# When the host acts inside a phase.
MODEL_AT_S = 2.0
KEY_AT_S = 1.5
DRAG_STEPS = 20
DRAG_DX = 15
DRAG_STEP_S = 0.05
KEY_HOLD_S = 0.12

type Sleep = Callable[[float], None]
type Clock = Callable[[], float]


class Driver(Protocol):
    """The calls the probes make (testkit.input_driver)."""

    def focus(self) -> None: ...
    def center_point(self) -> tuple[int, int]: ...
    def move(self, x: int, y: int) -> None: ...
    def button(self, number: int, down: bool) -> None: ...
    def key_down(self, key: str) -> None: ...
    def key_up(self, key: str) -> None: ...


def drag(driver: Driver, sleep: Sleep) -> None:
    """A left drag from the window centre to the right, in small steps."""
    x, y = driver.center_point()
    driver.move(x, y)
    sleep(0.2)
    driver.button(1, True)
    try:
        for step in range(1, DRAG_STEPS + 1):
            sleep(DRAG_STEP_S)
            driver.move(x + step * DRAG_DX, y)
    finally:
        driver.button(1, False)


def wait_until(at: float, start: float, sleep: Sleep, clock: Clock) -> None:
    """Sleeps until `at` seconds after `start` on `clock`."""
    sleep(max(0.0, start + at - clock()))


def model(driver: Driver, sleep: Sleep = time.sleep, clock: Clock = time.monotonic) -> None:
    """One drag in the phase with the portrait as mouse target, one without."""
    start = clock()
    driver.focus()
    for phase in range(2):
        wait_until(phase * MODEL_PHASE_S + MODEL_AT_S, start, sleep, clock)
        drag(driver, sleep)


def press(driver: Driver, key: str, shift: bool) -> None:
    if shift:
        driver.key_down("Shift_L")
    try:
        driver.key_down(key)
        driver.key_up(key)
    finally:
        if shift:
            driver.key_up("Shift_L")


# Phase -> (key, shift): 1, 1, Shift+1, 1.
KEY_PHASES = (("1", False), ("1", False), ("1", True), ("1", False))


def keys(driver: Driver, sleep: Sleep = time.sleep, clock: Clock = time.monotonic) -> None:
    """One key per phase, KEY_AT_S into it."""
    start = clock()
    driver.focus()
    for index, (key, shift) in enumerate(KEY_PHASES):
        wait_until(index * KEY_PHASE_S + KEY_AT_S, start, sleep, clock)
        press(driver, key, shift)
