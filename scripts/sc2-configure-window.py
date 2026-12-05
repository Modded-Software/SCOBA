#!/usr/bin/env python3
import os
import re
import subprocess
import sys

import workpaths

WIDTH = os.environ.get("SC2_WINDOW_WIDTH", "1920")
HEIGHT = os.environ.get("SC2_WINDOW_HEIGHT", "1080")
SHADOW_MAP_SIZE = "8192"  # operator 2026-11-16: forced on every launch (4096, 2048 tried, then 8192)
TERRAIN_TEXTURE_SIZE = "2048"  # operator 2026-11-16: forced on every launch (was 768; 4096 tried, then 2048)
# One monitor of `xrandr --listmonitors`: " 0: +*DP-1 1080/480x1920/270+0+0  DP-1".
MONITOR = re.compile(r"^\s*\d+:\s+\+(\*?)\S+\s+(\d+)/\d+x(\d+)/\d+\+(-?\d+)\+(-?\d+)")

Monitor = tuple[bool, int, int, int, int]  # primary, width, height, x, y


def monitors() -> list[Monitor]:
    """The connected monitors. SC2_MONITORS gives the xrandr text instead (the host tests)."""
    text = os.environ.get("SC2_MONITORS")
    if text is None:
        try:
            result = subprocess.run(["xrandr", "--listmonitors"], capture_output=True, text=True, check=True)
        except subprocess.CalledProcessError as error:
            sys.stderr.write(f"xrandr --listmonitors failed ({error.returncode}): {error.stderr}")
            raise
        if result.stderr:
            sys.stderr.write(result.stderr)
        text = result.stdout
    found = []
    for line in text.splitlines():
        match = MONITOR.match(line)
        if match:
            star, w, h, x, y = match.groups()
            found.append((star == "*", int(w), int(h), int(x), int(y)))
    return found


def place(saved_x: str | None, saved_y: str | None, screens: list[Monitor]) -> tuple[str, str] | None:
    """Where the window opens. The game keeps its last spot; a spot off every monitor
    (operator 2026-12-05: a layout change left it at x 2360, past the last screen, and
    no window showed) moves to the top left of the primary monitor. None: keep it."""
    if saved_x is not None and saved_y is not None:
        x, y = int(saved_x), int(saved_y)
        for _primary, w, h, mx, my in screens:
            if mx <= x < mx + w and my <= y < my + h:
                return None
    primary = [s for s in screens if s[0]] or screens
    return str(primary[0][3]), str(primary[0][4])


def main() -> int:
    path = os.path.join(str(workpaths.path("SC2_DOCUMENTS")), "Variables.txt")
    if not os.path.isfile(path):
        print("missing", path)
        return 1

    with open(path, encoding="utf-8", errors="replace") as handle:
        lines = handle.read().splitlines()

    screens = monitors()
    if not screens:
        print("no monitor found (xrandr --listmonitors)")
        return 1
    saved = dict(line.split("=", 1) for line in lines if line.startswith(("windowx=", "windowy=")))
    values = {
        "displaymode": "0",
        "windowwidth": WIDTH,
        "windowheight": HEIGHT,
        "shadowmapsize": SHADOW_MAP_SIZE,
        "TerrainTextureSize": TERRAIN_TEXTURE_SIZE,
    }
    spot = place(saved.get("windowx"), saved.get("windowy"), screens)
    if spot is not None:
        values["windowx"], values["windowy"] = spot
        print("window moved on screen:", saved.get("windowx"), saved.get("windowy"), "->", *spot)
    seen = set()
    result = []
    for line in lines:
        match = re.match(r"^([A-Za-z0-9_]+)=", line)
        key = match.group(1) if match else None
        if key in values:
            result.append(f"{key}={values[key]}")
            seen.add(key)
        else:
            result.append(line)
    for key, value in values.items():
        if key not in seen:
            result.append(f"{key}={value}")

    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write("\n".join(result) + "\n")

    with open(path, encoding="utf-8", errors="replace") as handle:
        written = handle.read().splitlines()
    for key, want in (
        ("shadowmapsize", SHADOW_MAP_SIZE),
        ("TerrainTextureSize", TERRAIN_TEXTURE_SIZE),
    ):
        found = [line for line in written if line.startswith(key + "=")]
        if found != [f"{key}={want}"]:
            print(key, "not set to", want, "in", path, found)
            return 1

    print(
        "configured",
        path,
        WIDTH,
        HEIGHT,
        "shadowmapsize=" + SHADOW_MAP_SIZE,
        "TerrainTextureSize=" + TERRAIN_TEXTURE_SIZE,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
