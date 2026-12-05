"""Real keys and mouse of the combat group `keys`: section `key_combo`.

R-PNC-57 to 59, SPEC-POINT-AND-CLICK 5.8a. The host holds real keys in pairs
in TPS and adds a camera turn, an aim and clicks while they are down. The
harness (galaxy/combat/combat_keys_real.galaxy) writes one row each game
loop; combat_keys_trace.py checks those rows.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from typing import Literal, Protocol, assert_never

from testkit.bank import BankData

SECTION = "key_combo"
# The bit of a key in the trace columns: W 1, S 2, A 4, D 8.
KEYS = ("w", "s", "a", "d")
WA = 1 | 4
SD = 2 | 8
LEFT_BUTTON = 1
MIDDLE_BUTTON = 2
RIGHT_BUTTON = 3
MARK_KEY = "m"

# Real seconds. A pair stays down under 2 s: the group has 9 free each way.
STAGGER_S = 0.15
PAUSE_S = 0.6
TURN_STEPS = 24
# Real seconds between two mouse nudges of a `sweep` step.
SWEEP_SLICE_S = 0.004
# Real seconds to wait for the harness to arm the recorder.
ARM_WAIT_S = 40.0
ARM_POLL_S = 0.5

# One host step. `down`, `up`, `press` and `release` wait 80 ms after the
# edge. `kdown`, `kup`, `bdown` and `bup` send it at once: the waits of the
# sequence alone set the time between two edges (key_race, 5.8b).
type KeyOp = Literal["down", "up", "kdown", "kup"]
type ButtonOp = Literal["press", "release", "bdown", "bup"]
type Step = (
    tuple[Literal["wait"], float]  # seconds
    | tuple[KeyOp, str]  # key name
    | tuple[ButtonOp, int]  # button number
    | tuple[Literal["turn"], int, float]  # mouse x over the turn, seconds
    | tuple[Literal["sweep"], float, int]  # seconds, mouse x per nudge
)
# (`key` or `button`, name, down) of an edge step.
type Edge = tuple[Literal["key"], str, bool] | tuple[Literal["button"], int, bool]
type Sleep = Callable[[float], None]
type BankReader = Callable[[], BankData | None]


class Driver(Protocol):
    """The input calls a host sequence makes (testkit.input_driver)."""

    def focus(self) -> None: ...
    def move(self, x: int, y: int) -> None: ...
    def center_point(self) -> tuple[int, int]: ...
    def focus_id(self) -> int: ...
    def key_edge(self, key: str, down: bool) -> None: ...
    def key_down(self, key: str) -> None: ...
    def key_up(self, key: str) -> None: ...
    def button_edge(self, number: int, down: bool) -> None: ...
    def button(self, number: int, down: bool) -> None: ...
    def nudge(self, dx: int, dy: int) -> None: ...


class FocusLost(RuntimeError):
    """A key sent after the focus left the game window is typed into another
    window, and the game releases the keys it held (run combat/20261127-162040)."""

    def __init__(self, held: int, now: int, step: Step) -> None:
        super().__init__(f"the keyboard focus left the game window (window {held} to {now}) before {step}")


class NotArmed(RuntimeError):
    def __init__(self) -> None:
        super().__init__(f"{SECTION}: the harness did not arm the recorder in {ARM_WAIT_S:.0f} s")


def _pair(first: str, second: str, *inside: Step) -> tuple[Step, ...]:
    """`first` down, `second` down, the steps inside, both up, a pause."""
    head: tuple[Step, ...] = (("down", first), ("wait", STAGGER_S), ("down", second))
    tail: tuple[Step, ...] = (("up", second), ("wait", STAGGER_S), ("up", first), ("wait", PAUSE_S))
    return head + inside + tail


def _click(button: int) -> tuple[Step, Step]:
    return (("press", button), ("release", button))


# Each pair walks back what the pair before it walked.
SEQUENCE: tuple[Step, ...] = (
    # A, then W (operator 2026-11-27: A and W held, the hero walked straight).
    *_pair("a", "w", ("wait", 1.6)),
    *_pair("d", "s", ("wait", 1.6)),
    # An aim starts and ends with two keys down.
    *_pair("w", "a", ("wait", 0.5), ("press", RIGHT_BUTTON), ("wait", 0.6), ("release", RIGHT_BUTTON), ("wait", 0.5)),
    # Two shots with two keys down.
    *_pair("s", "d", ("wait", 0.5), *_click(LEFT_BUTTON), ("wait", 0.4), *_click(LEFT_BUTTON), ("wait", 0.5)),
    # The camera turns with two keys down, and back.
    *_pair("w", "a", ("wait", 0.3), ("turn", 360, 1.0), ("wait", 0.3)),
    *_pair("s", "d", ("wait", 0.3), ("turn", -360, 1.0), ("wait", 0.3)),
    # A shot inside an aim.
    *_pair(
        "w",
        "a",
        ("wait", 0.4),
        ("press", RIGHT_BUTTON),
        ("wait", 0.3),
        *_click(LEFT_BUTTON),
        ("wait", 0.3),
        ("release", RIGHT_BUTTON),
        ("wait", 0.4),
    ),
    # The free-cursor state on and off. Then the mark key of the recorders
    # (5.8b), as the operator presses it: with the direction keys held.
    *_pair(
        "s",
        "d",
        ("wait", 0.4),
        *_click(MIDDLE_BUTTON),
        ("wait", 0.5),
        *_click(MIDDLE_BUTTON),
        ("wait", 0.3),
        ("down", MARK_KEY),
        ("up", MARK_KEY),
        ("wait", 0.3),
    ),
)


def sent_edges(steps: Sequence[Step] = SEQUENCE) -> tuple[list[int], list[int]]:
    """Key downs and key ups of the sequence, by key index."""
    downs = [sum(1 for step in steps if step == ("down", key)) for key in KEYS]
    ups = [sum(1 for step in steps if step == ("up", key)) for key in KEYS]
    return downs, ups


def sent_buttons(steps: Sequence[Step] = SEQUENCE) -> int:
    """Mouse button downs of the sequence: what the harness counts as clicks."""
    return sum(1 for step in steps if step[0] == "press")


_DOWN: dict[KeyOp | ButtonOp, bool] = {
    "down": True,
    "up": False,
    "kdown": True,
    "kup": False,
    "press": True,
    "release": False,
    "bdown": True,
    "bup": False,
}
_AT_ONCE = ("kdown", "kup", "bdown", "bup")


def key_edge(op: KeyOp, name: str) -> Edge:
    return ("key", name, _DOWN[op])


def button_edge(op: ButtonOp, number: int) -> Edge:
    return ("button", number, _DOWN[op])


def step_edge(step: Step) -> Edge | None:
    """(`key` or `button`, name, down) of an edge step; None for the others."""
    match step:
        case ("down" | "up" | "kdown" | "kup" as op, str() as name):
            return key_edge(op, name)
        case ("press" | "release" | "bdown" | "bup" as op, int() as number):
            return button_edge(op, number)
    return None


class _Player:
    """Sends steps to the game window and remembers what it holds down."""

    def __init__(self, driver: Driver, sleep: Sleep) -> None:
        self.driver = driver
        self.sleep = sleep
        self.keys: list[str] = []
        self.buttons: list[int] = []

    def run(self, steps: Sequence[Step]) -> None:
        driver = self.driver
        driver.focus()
        driver.move(*driver.center_point())
        held = driver.focus_id()
        try:
            for step in steps:
                self._step(step, held)
        finally:
            # After an error: the keys first, then the buttons.
            for key in reversed(self.keys):
                driver.key_up(key)
            for button in reversed(self.buttons):
                driver.button(button, False)

    def _step(self, step: Step, held: int) -> None:
        match step:
            case ("wait", int() | float() as seconds):
                self.sleep(seconds)
                return
            case ("sweep", int() | float() as seconds, int() as dx):
                # The time of a wait, with the mouse moving through it.
                slices = max(1, round(seconds / SWEEP_SLICE_S))
                for _ in range(slices):
                    self.sleep(seconds / slices)
                    self.driver.nudge(dx, 0)
                return
        now = self.driver.focus_id()
        if now != held:
            raise FocusLost(held, now, step)
        match step:
            case ("down" | "up" | "kdown" | "kup" as op, str() as name):
                self._edge(key_edge(op, name), op in _AT_ONCE)
            case ("press" | "release" | "bdown" | "bup" as op, int() as number):
                self._edge(button_edge(op, number), op in _AT_ONCE)
            case ("turn", int() as dx, int() | float() as seconds):
                for _ in range(TURN_STEPS):
                    self.driver.nudge(dx // TURN_STEPS, 0)
                    self.sleep(seconds / TURN_STEPS)
            case _:
                assert_never(step)

    def _edge(self, edge: Edge, at_once: bool) -> None:
        driver = self.driver
        match edge:
            case ("key", str() as key, bool() as down):
                if down:
                    self.keys.append(key)
                if at_once:
                    driver.key_edge(key, down)
                elif down:
                    driver.key_down(key)
                else:
                    driver.key_up(key)
                if not down:
                    self.keys.remove(key)
            case ("button", int() as number, bool() as down):
                if down:
                    self.buttons.append(number)
                if at_once:
                    driver.button_edge(number, down)
                else:
                    driver.button(number, down)
                if not down:
                    self.buttons.remove(number)


def play(driver: Driver, steps: Sequence[Step] = SEQUENCE, sleep: Sleep = time.sleep) -> None:
    """Sends the sequence to the game window. Leaves no key or button down."""
    _Player(driver, sleep).run(steps)


def play_combo(
    read: BankReader, driver: Driver, sleep: Sleep = time.sleep, clock: Callable[[], float] = time.monotonic
) -> None:
    """key_combo: the sequence, once the harness has armed the recorder.

    `read` returns the test bank, or None while it cannot be read.
    """
    deadline = clock() + ARM_WAIT_S
    while True:
        bank = read()
        if bank is not None and "clicks0" in bank.get(SECTION, {}):
            break
        if clock() >= deadline:
            raise NotArmed
        sleep(ARM_POLL_S)
    play(driver, sleep=sleep)
