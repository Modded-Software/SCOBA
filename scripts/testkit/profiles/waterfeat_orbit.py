"""The orbit of the waterfeat profile: the camera circles each site, the host takes screenshots.

Camera values are engine state. What the screenshots show is not checked:
the agent looks at them for scenery only (AGENTS.md "Screenshots").
"""

from __future__ import annotations

import math
import os
import subprocess
import time

from input_inject import x_env
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.runner import TestContext

from .bank_checks import _report
from .waterfeat_scene import (
    ORBIT_DIST,
    ORBIT_PITCH,
    ORBIT_SECONDS,
    ORBIT_TURN,
    SHOT_GAP_S,
    SHOTS,
    Point,
    Scene,
    orbit,
)

ORBIT_TARGET_TOL = 1.0
ORBIT_ARM_TOL = 0.5  # camera distance and pitch
ORBIT_YAW_TOL = 6.0  # degrees
ORBIT_SLACK_S = 2.0  # real seconds past the planned orbit
SHOT_LATE_S = 1.0  # a grab may end this late after its slot
ORBIT_TAGS = (("start", 0.0), ("mid", 0.5), ("end", 1.0))  # tag, share of the turn
CAMERA_KEYS = ("X", "Y", "Yaw", "Pitch", "Dist")


class NoGameWindow(RuntimeError):
    """xwininfo lists no StarCraft II window."""

    def __init__(self) -> None:
        super().__init__("no StarCraft II window")


def game_window() -> str:
    """X id of the game window. Slow (3.2 s, 14760 windows on 2026-11-20): asked once."""
    env = x_env()
    tree = subprocess.run(["xwininfo", "-root", "-tree"], capture_output=True, text=True, env=env, check=True).stdout
    for line in tree.splitlines():
        if "StarCraft II" in line:
            return line.split()[0]
    raise NoGameWindow


def shoot(ctx: TestContext, name: str, window: str) -> list[tuple[float, str]]:
    """SHOTS screenshots, SHOT_GAP_S apart. Returns (seconds from the first grab to the end of this grab, file name).

    input_inject.shot looks the window up before every grab, which put the
    grabs seconds late (run 20261120-122128: a shot stamped 9 s showed the
    view after the orbit). Here the window is known, each grab is timed to
    its end, and the PNGs are made after the last grab."""
    env = x_env()
    start = time.monotonic()
    rows: list[tuple[float, str]] = []
    for k in range(SHOTS):
        time.sleep(max(0.0, start + k * SHOT_GAP_S - time.monotonic()))
        path = ctx.frames.dir / f"{name}-{k + 1:04d}.png"
        subprocess.run(["xwd", "-id", window, "-out", str(path) + ".xwd"], env=env, check=True)
        rows.append((time.monotonic() - start, path.name))
    for _stamp, file_name in rows:
        grab = ctx.frames.dir / (file_name + ".xwd")
        subprocess.run(
            [
                os.environ.get("FFMPEG", "ffmpeg"),
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(grab),
                str(ctx.frames.dir / file_name),
            ],
            check=True,
        )
        grab.unlink()
    (ctx.frames.dir / f"{name}-timestamps.tsv").write_text(
        "".join(f"{t:.3f}\t{n}\n" for t, n in rows), encoding="utf-8"
    )
    return rows


def _turn(a: float, b: float) -> float:
    """Smallest angle between two yaws, degrees."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


def check_orbit(checks: Checks, ctx: TestContext, data: BankData, sc: Scene, index: int) -> None:
    """The camera circled the site, and the host has its screenshots.

    Camera values are engine state. What the screenshots show is not checked:
    the agent looks at them for scenery only (AGENTS.md)."""
    section = f"s{index}_orbit"
    row = data.get(section, {})
    (x, y), yaw = orbit(sc, index)
    print(f"{section} raw: plan target=({x:.2f},{y:.2f}) yaw={yaw:.1f} turn={ORBIT_TURN} {row}")
    keys = [tag + key for tag, _share in ORBIT_TAGS for key in CAMERA_KEYS] + ["seconds"]
    read = checks.nums(section, [("", k) for k in keys])
    if read is None:
        missing = [k for k in keys if checks.num(section, "", k) is None]
        _report(checks, f"{section} camera read", False, f"missing={missing}")
    else:
        _orbit_camera(checks, section, dict(zip(keys, read, strict=True)), (x, y), yaw)
    # Negative: the hero camera is off; nothing pulls the view back to the hero.
    _report(
        checks,
        f"{section} camera does not follow the hero",
        row.get("followsHero") is False and row.get("scene") is True,
        f"followsHero={row.get('followsHero')} scene={row.get('scene')}",
    )
    _orbit_shots(checks, ctx, section)


def _orbit_camera(checks: Checks, section: str, cam: dict[str, float], target: Point, yaw: float) -> None:
    off = max(math.dist((cam[t + "X"], cam[t + "Y"]), target) for t, _share in ORBIT_TAGS)
    _report(checks, f"{section} camera target stays on the site", off <= ORBIT_TARGET_TOL, f"off={off:.2f}")
    arm = max(abs(cam[t + "Dist"] - ORBIT_DIST) for t, _share in ORBIT_TAGS)
    tilt = max(abs(cam[t + "Pitch"] - ORBIT_PITCH) for t, _share in ORBIT_TAGS)
    _report(
        checks,
        f"{section} camera distance and pitch as planned",
        arm <= ORBIT_ARM_TOL and tilt <= ORBIT_ARM_TOL,
        f"distance off={arm:.2f} pitch off={tilt:.2f}",
    )
    at = [_turn(cam[t + "Yaw"], yaw + ORBIT_TURN * share) for t, share in ORBIT_TAGS]
    _report(
        checks,
        f"{section} camera yaw follows the orbit",
        max(at) <= ORBIT_YAW_TOL,
        f"off start={at[0]:.1f} mid={at[1]:.1f} end={at[2]:.1f}",
    )
    _report(
        checks,
        f"{section} orbit lasts {ORBIT_SECONDS:.0f} s of real time",
        ORBIT_SECONDS <= cam["seconds"] <= ORBIT_SECONDS + ORBIT_SLACK_S,
        f"seconds={cam['seconds']:.2f}",
    )


def _orbit_shots(checks: Checks, ctx: TestContext, section: str) -> None:
    """The host hook sets ctx.orbit_shots; without it this check fails."""
    shots = [] if ctx.orbit_shots is None else ctx.orbit_shots.get(section, [])
    files = [n for _t, n in shots if (ctx.frames.dir / n).is_file() and (ctx.frames.dir / n).stat().st_size > 0]
    # Each time is the end of a grab, so a slow grab shows as a late shot.
    late = [t - k * SHOT_GAP_S for k, (t, _n) in enumerate(shots)]
    spaced = len(shots) == SHOTS and all(0.0 <= d <= SHOT_LATE_S for d in late) and shots[-1][0] < ORBIT_SECONDS
    _report(
        checks,
        f"{section} {SHOTS} screenshots {SHOT_GAP_S:.0f} s apart, inside the orbit",
        len(files) == SHOTS and spaced,
        f"hook ran={ctx.orbit_shots is not None} files={files} seconds={[round(t, 2) for t, _n in shots]}",
    )
