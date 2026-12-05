"""Intro shot rows and camera math (SPEC-INTRO 3.4): the row model, easing,
samples along a row, and the eye from a target and an arm.

The table itself: hitvolumes/intro_shots.py.
"""

from __future__ import annotations

import math

from pydantic import BaseModel, ConfigDict

from .records import Vec3

# Soundtrack grid (operator 2026-11-28): cuts land on whole beats of the
# intro theme, 102 bpm. A clip shows only CUT_U of its camera move, so every
# cut lands mid-motion, before the row's final state.
BPM = 102.0
BEAT = 60.0 / BPM
CUT_U = 0.85

# Easing codes, shared with core/intro.galaxy.
EASES = {"E": 0, "L": 1, "S": 2, "A": 3, "O": 4, "Z": 5}
ARC_RAMP = 0.1  # A: smoothstep share at each end
DOLLY_DIST = 42.0  # Z: distance at the start FOV (3x: the Psi Destroyer is huge)
DOLLY_FOV = 70.0
# z is the camera height offset: above the ground under the target. The
# engine has no usable ground getter (SPEC-INTRO F13: WorldHeight Ground
# reads 0, Air reads the cliff level), so shots meant at an absolute height
# (over the river) take their offset from the survey ground, and the host
# test pins the absolute height (ABSOLUTE).
# Variants on odd passes.
VAR_NONE, VAR_TARGET, VAR_YAW = 0, 1, 2
# The per-row fixed fields the map reads, in its column order.
ROW_FIELDS = (
    "x0",
    "y0",
    "x1",
    "y1",
    "z0",
    "z1",
    "yaw0",
    "yaw1",
    "pitch0",
    "pitch1",
    "dist0",
    "dist1",
    "fov0",
    "fov1",
    "near",
    "far",
)


class Shot(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    beats: int
    ease: str
    x0: float
    y0: float
    x1: float
    y1: float
    z0: float
    z1: float
    yaw0: float
    yaw1: float
    pitch0: float
    pitch1: float
    dist0: float
    dist1: float
    fov0: float
    fov1: float
    dof: bool
    variant: int
    # Per-shot DOF (operator 2026-11-17). near: near-blur strength (1 =
    # default, lower = weaker). far: 0 = no far blur, else far blur from
    # far x arm past the focus, full at 3 x that (lower = stronger).
    near: float = 1.0
    far: float = 0.0
    # Focal distance; 0 = the shot's arm (dist0). Near falloffs scale with it.
    focus: float = 0.0

    @property
    def length(self) -> float:
        """On-screen clip: whole beats of the theme (operator 2026-11-28)."""
        return self.beats * BEAT

    @property
    def move(self) -> float:
        """The camera move's full span; the cut lands at CUT_U of it."""
        return self.length / CUT_U


def dolly_k() -> float:
    return DOLLY_DIST * math.tan(math.radians(DOLLY_FOV / 2))


def dolly_dist(fov: float) -> float:
    return dolly_k() / math.tan(math.radians(fov / 2))


def smooth(u: float) -> float:
    return u * u * (3 - 2 * u)


def linear(u: float) -> float:
    return u


def still(_u: float) -> float:
    return 0.0


def arc(u: float) -> float:
    """Smoothstep share ARC_RAMP at each end, linear between."""
    r = ARC_RAMP
    v = 1 / (1 - r)
    if u < r:
        return v * u * u / (2 * r)
    if u > 1 - r:
        return 1 - v * (1 - u) * (1 - u) / (2 * r)
    return v * (u - r / 2)


def out_cubic(u: float) -> float:
    return 1 - (1 - u) ** 3


EASE_CURVES = {"E": smooth, "Z": smooth, "L": linear, "S": still, "A": arc, "O": out_cubic}


class UnknownEase(ValueError):
    def __init__(self, code: str) -> None:
        super().__init__(code)


def ease(code: str, u: float) -> float:
    """Eased progress at u = time in shot / move, in [0, 1]."""
    curve = EASE_CURVES.get(code)
    if curve is None:
        raise UnknownEase(code)
    return curve(min(max(u, 0.0), 1.0))


class Arm(BaseModel):
    """The camera arm: yaw and pitch in degrees, length."""

    model_config = ConfigDict(frozen=True)

    yaw: float
    pitch: float
    dist: float


class Sample(BaseModel):
    model_config = ConfigDict(frozen=True)

    x: float
    y: float
    z: float  # height offset above the ground under the target
    yaw: float
    pitch: float
    dist: float
    fov: float

    @property
    def arm(self) -> Arm:
        return Arm(yaw=self.yaw, pitch=self.pitch, dist=self.dist)


def sample(shot: Shot, u: float, *, odd: bool = False) -> Sample:
    e = ease(shot.ease, u)
    x0, y0, x1, y1 = shot.x0, shot.y0, shot.x1, shot.y1
    yaw0, yaw1 = shot.yaw0, shot.yaw1
    if odd and shot.variant == VAR_TARGET:
        x0, y0, x1, y1 = x1, y1, x0, y0
    if odd and shot.variant == VAR_YAW:
        yaw0, yaw1 = yaw1, yaw0

    def lerp(a: float, b: float) -> float:
        return a + (b - a) * e

    fov = lerp(shot.fov0, shot.fov1)
    dist = dolly_dist(fov) if shot.ease == "Z" else lerp(shot.dist0, shot.dist1)
    return Sample(
        x=lerp(x0, x1),
        y=lerp(y0, y1),
        z=lerp(shot.z0, shot.z1),
        yaw=lerp(yaw0, yaw1),
        pitch=lerp(shot.pitch0, shot.pitch1),
        dist=dist,
        fov=fov,
    )


def eye(target: Vec3, arm: Arm) -> Vec3:
    tx, ty, tz = target
    c = arm.dist * math.cos(math.radians(arm.pitch))
    return (
        tx - c * math.cos(math.radians(arm.yaw)),
        ty - c * math.sin(math.radians(arm.yaw)),
        tz + arm.dist * math.sin(math.radians(arm.pitch)),
    )


def start_eye(shot: Shot, yaw: float | None = None) -> Vec3:
    """The eye at the shot's start (target 0, arm 0), at another yaw if given."""
    arm = Arm(yaw=shot.yaw0 if yaw is None else yaw, pitch=shot.pitch0, dist=shot.dist0)
    return eye((shot.x0, shot.y0, shot.z0), arm)
