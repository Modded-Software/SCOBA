"""The slowwalk profile's groups, windows and map constants (REQ-SLOW-WALK)."""

from __future__ import annotations

import re

from project_root import project_root

SLOW_CORE = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "core" / "slow_walk.galaxy"
GROUPS = ("walk", "mode", "hero", "stat", "jump")
SECTIONS = {
    "walk": ("slow_keys", "slow_free", "slow_pnc", "slow_toggle", "slow_caps"),
    "mode": ("slow_strafe", "slow_back", "slow_aim"),
    "hero": ("slow_kerrigan", "slow_kerrigan_aim", "slow_switch", "slow_intro"),
    "stat": ("slow_stat",),
    "jump": ("slow_jump_aim", "slow_jump_pnc"),
}
# R-SLOW-23, R-PROG-17: c_SW_STAT_POINTS movement speed points, +1 % each.
STAT_POINTS = 20
STAT_RATIO = (1.14, 1.26)
# R-SLOW-2, 3, 5: travel ratios against the normal walk window.
SLOW_RATIO = (0.25, 0.35)  # operator 2026-11-22: 30 % (was 40 %)
SAME_RATIO = (0.95, 1.05)
# R-SLOW-21: speed ratio 0.25, 0.5, 0.75, 1.0 s after the key change.
RAMP_IN = (0.825, 0.65, 0.475, 0.3)
RAMP_OUT = (0.475, 0.65, 0.825, 1.0)
RAMP_TOLERANCE = 0.08
# R-SLOW-22 (operator 2026-11-23): Kerrigan walks 2.6, slow walks 1.3.
KERRIGAN_PROP1000 = (2600, 1300)
KERRIGAN_PROP_TOLERANCE = 20
KERRIGAN_SLOW_RATIO = (0.45, 0.55)
KERRIGAN_RAMP_IN = (0.875, 0.75, 0.625, 0.5)
KERRIGAN_RAMP_OUT = (0.625, 0.75, 0.875, 1.0)
# R-SLOW-20: c_ANIM_SLOW_BLEND, 3 x the 0.15 s clip blend (operator 2026-11-21).
SLOW_BLEND_MS = 450
# R-SLOW-15: clip rate vs engine travel / stride, part of the rate.
RATE_TOLERANCE = 0.10
# R-SLOW-4: facing kept, degrees.
FACING_TOLERANCE = 10
LOWER_WALK, LOWER_WALK_BACK, LOWER_SLOW, LOWER_SLOW_BACK = 2, 3, 6, 7
LOWER_NONE = 0
UPPER_AIM_MID = 4
UPPER_SLOW, UPPER_SLOW_BACK = 10, 11
ARM, ARM_BACK = "Walk,Slow,Arm", "Walk,Slow,Arm,Back"
JUMP_NONE = 0


RAMP_SAMPLES = 4  # 0.25 s apart
RAMP_GAP = 0.3  # first sample at least this far off the end value
KERRIGAN_RAMP_GAP = 0.2
KERRIGAN_LEVEL_AWAY = 16  # ramp level with Kerrigan's buff on, the slow walk on


class MissingConst(SystemExit):
    """The map script does not define a constant the profile reads."""

    def __init__(self, name: str) -> None:
        super().__init__(f"{name} not in {SLOW_CORE}")


def slow_const(name: str) -> float:
    """A c_ANIM_SLOW_* or c_SLOW_WALK_* value from the map script."""
    match = re.search(rf"const fixed {name} = (-?[0-9.]+);", SLOW_CORE.read_text(encoding="utf-8"))
    if match is None:
        raise MissingConst(name)
    return float(match.group(1))
