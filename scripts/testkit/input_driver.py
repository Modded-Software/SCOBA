"""Game window input helpers for test profiles."""

from __future__ import annotations

import re
import subprocess
import time

import input_inject

GAME_TITLE = "StarCraft II"


class GameWindowMissing(RuntimeError):
    def __init__(self) -> None:
        super().__init__(f"{GAME_TITLE} window not found")


def _window_tree() -> list[str]:
    """The lines of the X window tree. A failed xwininfo raises with its message."""
    try:
        proc = subprocess.run(
            ["xwininfo", "-root", "-tree"],
            capture_output=True,
            text=True,
            check=True,
            env=input_inject.x_env(),
        )
    except subprocess.CalledProcessError as error:
        message = error.stderr.strip()
        if not message:
            message = f"xwininfo failed with exit code {error.returncode}"
        raise RuntimeError(message) from error
    return proc.stdout.splitlines()


def window_geometry() -> tuple[int, int, int, int] | None:
    for line in _window_tree():
        if GAME_TITLE not in line:
            continue
        match = re.search(r"(\d+)x(\d+)\+(-?\d+)\+(-?\d+)", line)
        if match:
            w, h, x, y = (int(v) for v in match.groups())
            return x, y, w, h
    return None


def center_point() -> tuple[int, int]:
    geometry = window_geometry()
    if geometry is None:
        raise GameWindowMissing
    x, y, w, h = geometry
    return x + w // 2, y + h // 2


def focus() -> None:
    for line in _window_tree():
        if GAME_TITLE not in line:
            continue
        wid = int(line.split()[0], 16)
        input_inject.focus(wid)
        return
    raise GameWindowMissing


def click(x: int, y: int) -> None:
    input_inject.click(x, y)


def rclick(x: int, y: int) -> None:
    input_inject.rclick(x, y)


def rclick_fast(x: int, y: int) -> None:
    input_inject.rclick_fast(x, y)


def ldrag(x1: int, y1: int, x2: int, y2: int) -> None:
    input_inject.ldrag(x1, y1, x2, y2)


def rdrag(x1: int, y1: int, x2: int, y2: int) -> None:
    input_inject.rdrag(x1, y1, x2, y2)


def rhold(x: int, y: int, hold_ms: int) -> None:
    input_inject.rhold(x, y, hold_ms)


def focus_id() -> int:
    """The X window that holds the keyboard focus now."""
    return input_inject.xlib().input_focus()


def move(x: int, y: int) -> None:
    input_inject.move(x, y)


def button(number: int, down: bool) -> None:
    """One mouse button edge: 1 left, 2 middle, 3 right."""
    input_inject.button(number, down)


def nudge(dx: int, dy: int) -> None:
    """Relative pointer motion: what mouse look reads in relative mouse mode."""
    input_inject.xlib().nudge(dx, dy)


def rpress() -> None:
    input_inject.button(3, True)


def rrelease() -> None:
    input_inject.button(3, False)


def key_down(key: str) -> None:
    key_edge(key, True)
    time.sleep(0.08)


def key_up(key: str) -> None:
    key_edge(key, False)
    time.sleep(0.08)


def key_edge(key: str, down: bool) -> None:
    """One key edge, sent at once: the caller keeps the time between edges."""
    xlib = input_inject.xlib()
    xlib.key_edge(xlib.keycode(key), down)


def button_edge(number: int, down: bool) -> None:
    """One mouse button edge, sent at once: 1 left, 2 middle, 3 right."""
    input_inject.xlib().button_edge(number, down)


def key(key: str, hold_ms: int) -> None:
    input_inject.key(key, hold_ms)
