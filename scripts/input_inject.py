"""Fake X input for the game window: keys, mouse buttons, pointer moves, screenshots.

The X libraries and the display open on first use, not on import, so a module
that imports this one runs on a host without X until it sends input.

Run: uv run python scripts/input_inject.py <command> [args]; see main().
"""

from __future__ import annotations

import ctypes
import functools
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable

GAME_WINDOW = "StarCraft II"
GEOMETRY_RE = re.compile(r"(\d+)x(\d+)\+(-?\d+)\+(-?\d+)")
WINDOW_ID_RE = re.compile(r"(0[xX])?[0-9a-fA-F]+")  # xwininfo writes a window id as 0x hex
DRAG_STEPS = 8


class NoDisplay(RuntimeError):
    def __init__(self) -> None:
        super().__init__("DISPLAY is not set: the X tools need the display the game runs on")


class DisplayUnopened(RuntimeError):
    def __init__(self, display: str) -> None:
        super().__init__(f"cannot open X display {display!r}")


def x_env() -> dict[str, str]:
    """This process's environment for the X tools. DISPLAY must name the game's display."""
    display = os.environ.get("DISPLAY")
    if not display:
        raise NoDisplay
    return {**os.environ, "DISPLAY": display}


class Xlib:
    """libX11 and libXtst on one display, with typed calls."""

    def __init__(self) -> None:
        display = x_env()["DISPLAY"]
        self.x11 = ctypes.CDLL("libX11.so.6")
        self.xt = ctypes.CDLL("libXtst.so.6")
        self.x11.XOpenDisplay.restype = ctypes.c_void_p
        opened = self.x11.XOpenDisplay(display.encode())
        if not opened:
            raise DisplayUnopened(display)
        self.display = ctypes.c_void_p(opened)
        self.x11.XStringToKeysym.restype = ctypes.c_ulong
        self.x11.XStringToKeysym.argtypes = [ctypes.c_char_p]
        self.x11.XKeysymToKeycode.restype = ctypes.c_ubyte
        self.x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        self.xt.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
        self.xt.XTestFakeButtonEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
        self.xt.XTestFakeRelativeMotionEvent.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_ulong]
        self.x11.XWarpPointer.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.c_ulong,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_uint,
            ctypes.c_uint,
            ctypes.c_int,
            ctypes.c_int,
        ]
        self.x11.XDefaultRootWindow.restype = ctypes.c_ulong
        self.x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        self.x11.XFlush.argtypes = [ctypes.c_void_p]
        self.x11.XRaiseWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        self.x11.XSetInputFocus.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        self.x11.XGetInputFocus.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_ulong),
            ctypes.POINTER(ctypes.c_int),
        ]

    def flush(self) -> None:
        self.x11.XFlush(self.display)

    def keycode(self, name: str) -> int:
        return int(self.x11.XKeysymToKeycode(self.display, self.x11.XStringToKeysym(name.encode())))

    def key_edge(self, code: int, down: bool) -> None:
        self.xt.XTestFakeKeyEvent(self.display, code, 1 if down else 0, 0)
        self.flush()

    def button_edge(self, number: int, down: bool) -> None:
        """1 left, 2 middle, 3 right."""
        self.xt.XTestFakeButtonEvent(self.display, number, 1 if down else 0, 0)
        self.flush()

    def nudge(self, dx: int, dy: int) -> None:
        """Relative pointer motion: what mouse look reads in relative mouse mode."""
        self.xt.XTestFakeRelativeMotionEvent(self.display, dx, dy, 0)
        self.flush()

    def warp(self, x: int, y: int) -> None:
        root = self.x11.XDefaultRootWindow(self.display)
        self.x11.XWarpPointer(self.display, 0, root, 0, 0, 0, 0, x, y)
        self.flush()

    def raise_and_focus(self, wid: int) -> None:
        self.x11.XRaiseWindow(self.display, wid)
        self.x11.XSetInputFocus(self.display, wid, 1, 0)
        self.flush()

    def input_focus(self) -> int:
        """The X window that holds the keyboard focus now."""
        window = ctypes.c_ulong(0)
        revert = ctypes.c_int(0)
        self.x11.XGetInputFocus(self.display, ctypes.byref(window), ctypes.byref(revert))
        return int(window.value)


@functools.cache
def xlib() -> Xlib:
    """The one Xlib of this process, opened on first use."""
    return Xlib()


def focus(wid: int) -> None:
    xlib().raise_and_focus(wid)
    time.sleep(0.3)


def key(name: str, hold_ms: int) -> None:
    code = xlib().keycode(name)
    xlib().key_edge(code, True)
    time.sleep(hold_ms / 1000.0)
    xlib().key_edge(code, False)


def click(x: int, y: int) -> None:
    xlib().warp(x, y)
    time.sleep(0.15)
    xlib().button_edge(1, True)
    time.sleep(0.08)
    xlib().button_edge(1, False)


def move(x: int, y: int) -> None:
    xlib().warp(x, y)
    time.sleep(0.1)


def button(number: int, down: bool) -> None:
    xlib().button_edge(number, down)
    time.sleep(0.08)


def rclick(x: int, y: int) -> None:
    move(x, y)
    button(3, True)
    button(3, False)


def rclick_fast(x: int, y: int) -> None:
    move(x, y)
    xlib().button_edge(3, True)
    time.sleep(0.002)
    xlib().button_edge(3, False)


def _drag(number: int, start: tuple[int, int], end: tuple[int, int]) -> None:
    (x1, y1), (x2, y2) = start, end
    move(x1, y1)
    button(number, True)
    for i in range(1, DRAG_STEPS + 1):
        move(x1 + (x2 - x1) * i // DRAG_STEPS, y1 + (y2 - y1) * i // DRAG_STEPS)
    button(number, False)


def ldrag(x1: int, y1: int, x2: int, y2: int) -> None:
    _drag(1, (x1, y1), (x2, y2))


def rdrag(x1: int, y1: int, x2: int, y2: int) -> None:
    _drag(3, (x1, y1), (x2, y2))


def bothclick(x: int, y: int, hold_ms: int) -> None:
    move(x, y)
    button(1, True)
    button(3, True)
    time.sleep(hold_ms / 1000.0)
    button(3, False)
    button(1, False)


def rhold(x: int, y: int, hold_ms: int) -> None:
    move(x, y)
    button(3, True)
    time.sleep(hold_ms / 1000.0)


class XwininfoFailed(RuntimeError):
    def __init__(self, stderr: str) -> None:
        super().__init__(f"xwininfo failed: {stderr.strip()}")


def _window_lines() -> list[str]:
    """The lines of the X window tree that name the game window."""
    try:
        proc = subprocess.run(
            ["xwininfo", "-root", "-tree"],
            capture_output=True,
            text=True,
            env=x_env(),
            check=True,
        )
    except subprocess.CalledProcessError as error:
        raise XwininfoFailed(error.stderr) from error
    return [line for line in proc.stdout.splitlines() if GAME_WINDOW in line]


def shot(path: str) -> None:
    lines = _window_lines()
    if not lines:
        print("no window")
        return
    wid = lines[0].split()[0]
    subprocess.run(["xwd", "-id", wid, "-out", path + ".xwd"], env=x_env(), check=True)
    ffmpeg = os.environ.get("FFMPEG", "ffmpeg")
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", path + ".xwd", path], check=True)


def auto_start() -> None:
    """Focus the game window, click its centre, press Space: past the start screen."""
    lines = _window_lines()
    if lines:
        first = lines[0]
        wid = first.split()[0]
        if WINDOW_ID_RE.fullmatch(wid):
            focus(int(wid, 16))
        else:
            print(f"no window id in: {first}", file=sys.stderr)
        found = GEOMETRY_RE.search(first)
        if found:
            w, h, x, y = (int(v) for v in found.groups())
            click(x + w // 2, y + h // 2)
    time.sleep(0.5)
    key("space", 150)
    print("auto ok")


class UnknownCommand(SystemExit):
    def __init__(self, command: str) -> None:
        super().__init__(f"unknown command: {command}")


def _ints(args: list[str], count: int) -> list[int]:
    return [int(arg) for arg in args[:count]]


COMMANDS: dict[str, Callable[[list[str]], None]] = {
    "auto": lambda args: auto_start(),
    "hold": lambda args: key(args[0], int(args[1])),
    "shot": lambda args: shot(args[0]),
    "click": lambda args: click(*_ints(args, 2)),
    "rclick": lambda args: rclick(*_ints(args, 2)),
    "ldrag": lambda args: ldrag(*_ints(args, 4)),
    "rdrag": lambda args: rdrag(*_ints(args, 4)),
    "both": lambda args: bothclick(*_ints(args, 3)),
    "rhold": lambda args: rhold(*_ints(args, 3)),
    "rrelease": lambda args: button(3, False),
}


def main(argv: list[str]) -> None:
    command, args = argv[0], argv[1:]
    run = COMMANDS.get(command)
    if run is None:
        raise UnknownCommand(command)
    run(args)
    if command != "auto":
        print("ok", command)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except XwininfoFailed as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1) from error
