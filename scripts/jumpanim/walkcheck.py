"""Build checks of the walk jump clips (R-JUMP-18, 22), and the foot
measures the stand jump checks share (jumpanim.validate)."""

from __future__ import annotations

import math
from pathlib import Path

from character_anim_m3 import Vec3
from jumpanim.bake import (
    AIR,
    END,
    JUMP_BASES,
    STAND_BASE,
    START,
    STRIDES,
    TOUCHDOWN_MS,
    JumpBase,
    baked_name,
    base_time,
    walk_rate,
)
from jumpanim.kin import FEET, clip_pose, feet_distance, foot_positions, group_clip
from mapgen.checks.report import fail
from vendor.m3addon import m3

# Feet match between a jump clip and the clip it continues (model units).
SEAM_TOLERANCE = 0.01
# Feet horizontal position vs the base pose (stand feet are 0.37 apart).
STANCE_TOLERANCE = 0.02
# Walk jump in the air: feet at least this far apart along the ground (the
# forward flight frame has 0.64; the stand 0.39), and across the forward
# walk no wider than this part of the stand width (operator report
# 2026-11-16: legs spread left to right).
MIN_STRIDE_SPLIT = 0.45
MAX_STRIDE_WIDTH = 0.75
# Walk jump in the air: a foot moves at least and at most this far between
# the start of the air clip and touchdown (operator 2026-11-16: the walk
# plays on very slowly, not a freeze frame). Model units; a stride is 0.6.
# Walk under Start and End at clip time scale 1, as a part of the walk rate.
WALK_RATE_TOLERANCE = 0.1
MIN_AIR_DRIFT = 0.01
MAX_AIR_DRIFT = 0.12
STEP_MS = 33  # the clips are read every this many ms
NO_STRIDE = 9.0  # a split and drift larger than any the clips have
FORWARD_TOKENS = ("Walk Forward", "Walk Back")  # the walks whose width is checked
TOSH_MODEL = Path("Assets") / "Units" / "Terran" / "Tosh" / "ToshSCOBA.m3"

# The feet of one pose, by bone name.
Feet = dict[str, Vec3]


def clip_times(model: m3.MODL, name: str) -> range:
    _, start, end, _ = group_clip(model, name)
    return range(0, end - start + 1, STEP_MS)


def ground_gap(a: Feet, b: Feet) -> float:
    """Largest horizontal foot position difference between two foot sets."""
    return max(math.hypot(a[name][0] - b[name][0], a[name][1] - b[name][1]) for name in FEET)


def ground_split(feet: Feet) -> tuple[float, float]:
    """(distance, width across model X) between the feet along the ground."""
    dx, dy = feet[FEET[0]][0] - feet[FEET[1]][0], feet[FEET[0]][1] - feet[FEET[1]][1]
    return math.hypot(dx, dy), abs(dx)


class WalkJump:
    """Walk jump: the air pose is the stride of the walk; the seams match."""

    def __init__(self, model: m3.MODL, cycle: int) -> None:
        self.model = model
        self.cycle = cycle
        self.stand_width = ground_split(foot_positions(model, clip_pose(model, STAND_BASE.group, 0)))[1]
        self.worst_pose = 0.0
        self.worst_seam = 0.0
        self.split_min = NO_STRIDE
        self.width_max = 0.0
        self.drift_min, self.drift_max = NO_STRIDE, 0.0

    def check_stride(self, base: JumpBase, air_name: str, ms: float, feet: Feet) -> None:
        """The feet apart along the ground; across the forward walk not wide."""
        split, width = ground_split(feet)
        self.split_min = min(self.split_min, split)
        if split < MIN_STRIDE_SPLIT:
            fail(
                f"{TOSH_MODEL} {air_name} at {ms:.0f} ms: feet {split:.3f} apart, "
                f"want a stride of {MIN_STRIDE_SPLIT} (legs together)"
            )
        if base.token in FORWARD_TOKENS:
            self.width_max = max(self.width_max, width)
            if width > MAX_STRIDE_WIDTH * self.stand_width:
                fail(
                    f"{TOSH_MODEL} {air_name} at {ms:.0f} ms: feet {width:.3f} apart across the walk, "
                    f"stand {self.stand_width:.3f} (legs spread sideways)"
                )

    def check_air(self, base: JumpBase, stride: int) -> None:
        """Through the flight the legs are the walk, moving on slowly."""
        model, air_name = self.model, baked_name(AIR, base, stride)
        landing = TOUCHDOWN_MS - START.length_ms  # touchdown, in the air clip
        for ms in [t for t in clip_times(model, air_name) if t < landing] + [landing]:
            feet = foot_positions(model, clip_pose(model, air_name, ms))
            walk = clip_pose(model, base.group, base_time(AIR, base, stride, ms, self.cycle))
            gap = ground_gap(feet, foot_positions(model, walk))
            self.worst_pose = max(self.worst_pose, gap)
            if gap > STANCE_TOLERANCE:
                fail(f"{TOSH_MODEL} {air_name} at {ms:.0f} ms: feet {gap:.3f} off the walk stride along the ground")
            self.check_stride(base, air_name, ms, feet)
        # Not a freeze frame: the legs move in the air, but only a little.
        drift = feet_distance(model, clip_pose(model, air_name, 0), clip_pose(model, air_name, landing))
        self.drift_min, self.drift_max = min(self.drift_min, drift), max(self.drift_max, drift)
        if not MIN_AIR_DRIFT <= drift <= MAX_AIR_DRIFT:
            fail(f"{TOSH_MODEL} {air_name}: feet move {drift:.3f} in the air, want {MIN_AIR_DRIFT}..{MAX_AIR_DRIFT}")

    def check_seams(self, base: JumpBase, stride: int) -> None:
        model, cycle = self.model, self.cycle
        air_name = baked_name(AIR, base, stride)
        air = clip_pose(model, air_name, 0)
        landing = TOUCHDOWN_MS - START.length_ms
        start_name, end_name = baked_name(START, base, stride), baked_name(END, base, stride)
        seams = {
            f"{start_name} first frame vs the walk": feet_distance(
                model,
                clip_pose(model, start_name, 0),
                clip_pose(model, base.group, base_time(START, base, stride, 0, cycle)),
            ),
            f"{start_name} last frame vs the air pose": feet_distance(
                model, clip_pose(model, start_name, START.length_ms), air
            ),
            f"{end_name} first frame vs the air pose at touchdown": feet_distance(
                model, clip_pose(model, end_name, 0), clip_pose(model, air_name, landing)
            ),
            f"{end_name} last frame vs the walk": feet_distance(
                model,
                clip_pose(model, end_name, END.length_ms),
                clip_pose(model, base.group, base_time(END, base, stride, END.length_ms, cycle)),
            ),
        }
        for what, seam in seams.items():
            self.worst_seam = max(self.worst_seam, seam)
            if seam > SEAM_TOLERANCE:
                fail(f"{TOSH_MODEL} {what}: feet {seam:.3f} apart")


def check_walk(model: m3.MODL, cycle: int) -> list[str]:
    """Walk jump: the air pose is the stride of the walk; the seams match;
    on the ground the feet move at the walk's own rate (R-JUMP-22)."""
    rates = {phase.name: walk_rate(phase, cycle) for phase in (START, END)}
    for name, rate in rates.items():
        if abs(rate - 1.0) > WALK_RATE_TOLERANCE:
            fail(
                f"{name} plays the walk at {rate:.2f} of the walk rate: the feet slide on the ground "
                f"(want 1 +- {WALK_RATE_TOLERANCE})"
            )
    walk = WalkJump(model, cycle)
    for base in JUMP_BASES:
        if not base.walk:
            continue
        for stride in range(STRIDES):
            walk.check_air(base, stride)
            walk.check_seams(base, stride)
    return [
        f"walk jump air feet off the stride max {walk.worst_pose:.4f}/{STANCE_TOLERANCE}",
        f"walk jump stride split min {walk.split_min:.3f}/{MIN_STRIDE_SPLIT}, "
        f"forward width max {walk.width_max:.3f}/{MAX_STRIDE_WIDTH * walk.stand_width:.3f}",
        f"walk jump feet move in the air {walk.drift_min:.3f}..{walk.drift_max:.3f} "
        f"(want {MIN_AIR_DRIFT}..{MAX_AIR_DRIFT})",
        f"walk jump seams max {walk.worst_seam:.4f}/{SEAM_TOLERANCE}",
        "walk jump ground walk rate: "
        + ", ".join(f"{name} {rate:.3f}" for name, rate in rates.items())
        + f" (want 1 +- {WALK_RATE_TOLERANCE})",
    ]
