"""Intro checks: what every group shares.

The states and tolerances of the intro, how one check is reported and the
angle compare. The groups are the other modules of this package;
`testkit.profiles.intro` runs them.
"""

from __future__ import annotations

LOOP_MS = 62.5
STATE_LOOP, STATE_DROP, STATE_DONE = 1, 2, 3
PHASE_FALL = 3  # drop phase (core/hero_drop.galaxy)
ANGLE_TOL = 2.0       # degrees, engine against script
DIST_TOL = 0.03       # share, engine against script


def report(checks, name: str, ok: bool, detail: str) -> None:
    """One named result that is not a single banked value."""
    status = "PASS" if ok else "FAIL"
    print(f"{name}: {detail} {status}")
    checks.results.append({"section": name, "tag": "", "key": "", "got": detail, "want": "", "status": status})
    if not ok:
        checks.failures += 1


def angle(a: float, b: float) -> float:
    """The smaller angle between two headings, in degrees."""
    return abs((a - b + 180.0) % 360.0 - 180.0)
