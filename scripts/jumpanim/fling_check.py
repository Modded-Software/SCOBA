"""Dash leg clip checks for scripts/mapbuild/validate.py (REQ-UPGRADES R-UPG-51).

Forward kinematics of the baked clips: the clip starts on the base pose,
the feet trail the dash and hold the trail to the clip's end, never swing
past the body, and no leg bone changes length. The script's clip names and
dash time agree with the bake (jumpanim.fling).
"""

from __future__ import annotations

import re
from collections.abc import Callable

from jumpanim.fling import (
    BASE_CLIP,
    CLIP_MS,
    FLING_DIRECTIONS,
    LIMIT_DEG,
    RISE_MS,
    dash_way,
    fling_name,
    swing_deg,
)
from jumpanim.kin import FEET, LEGS, bone_world, clip_pose, dot, foot_positions, length, sample_times, sub
from jumpanim.walkcheck import TOSH_MODEL
from vendor.m3addon import m3

Fail = Callable[[str], None]
TRAIL_MIN = 0.15  # the held trail, at least this much (model units)
START_TOLERANCE = 1e-3  # the first key is the base pose
HOLD_TOLERANCE = 1e-3  # the trail after RISE_MS does not move
LENGTH_TOLERANCE = 1e-3
TIME_RE = re.compile(r"const fixed (c_DASH_TIME) = ([0-9.]+);")


def _feet_along(model: m3.MODL, name: str, ms: float, way: tuple[float, float, float]) -> float:
    """How far the feet are ahead along `way` of where the base pose has them."""
    base = foot_positions(model, clip_pose(model, BASE_CLIP, 0))
    got = foot_positions(model, clip_pose(model, name, ms))
    return sum(dot(sub(got[foot], base[foot]), way) for foot in FEET) / len(FEET)


def _leg_lengths(model: m3.MODL, name: str, ms: float) -> list[float]:
    world = bone_world(model, clip_pose(model, name, ms), [bone for leg in LEGS for bone in leg])
    pairs = [(thigh, calf) for thigh, calf, _ in LEGS] + [(calf, foot) for _, calf, foot in LEGS]
    return [length(sub(world[a][0], world[b][0])) for a, b in pairs]


def check_script(galaxy: str, fail: Fail) -> None:
    """The script's dash time is the clip's length; it names every way."""
    times = {name: round(float(value) * 1000) for name, value in TIME_RE.findall(galaxy)}
    if times.get("c_DASH_TIME") != CLIP_MS:
        fail(f"dash time {times} differs from the fling clip ({CLIP_MS} ms)")
    for direction, _ in FLING_DIRECTIONS:
        if f'"{direction.replace(" ", ",")}"' not in galaxy:
            fail(f"the map script names no dash clip way {direction!r}")


def check_fling(model: m3.MODL, galaxy: str, fail: Fail) -> list[str]:
    """Every way: from the base pose, trail, hold, sound bones. Returns log lines."""
    check_script(galaxy, fail)
    names = {str(group.name) for group in model.sequenceTransformationGroups}
    want = _leg_lengths(model, BASE_CLIP, 0)
    lines = []
    for direction, delta in FLING_DIRECTIONS:
        name = fling_name(direction)
        if name not in names:
            fail(f"{TOSH_MODEL} missing dash clip {name!r}")
            continue
        way = dash_way(delta)
        times = sample_times(CLIP_MS)
        along = {ms: _feet_along(model, name, ms, way) for ms in times}
        held = [along[ms] for ms in times if ms >= RISE_MS]
        trail = max(held)
        if abs(along[0]) > START_TOLERANCE:
            fail(f"{name}: the clip starts {along[0]:.4f} off the base pose")
        if trail > -TRAIL_MIN:
            fail(f"{name}: the feet trail the dash by {-trail:.3f}, want {TRAIL_MIN}")
        if max(along.values()) > START_TOLERANCE:
            fail(f"{name}: the feet swing past the body ({max(along.values()):.3f})")
        if max(held) - min(held) > HOLD_TOLERANCE:
            fail(f"{name}: the trail moves after {RISE_MS} ms by {max(held) - min(held):.4f}")
        worst = max(abs(swing_deg(delta, ms)) for ms in times)
        if worst > LIMIT_DEG:
            fail(f"{name}: the hip turns {worst:.1f} deg, limit {LIMIT_DEG}")
        gap = max(abs(a - b) for ms in times for a, b in zip(_leg_lengths(model, name, ms), want, strict=True))
        if gap > LENGTH_TOLERANCE:
            fail(f"{name}: a leg bone changes length by {gap:.4f}")
        lines.append(f"{name} trail {-trail:.2f} held from {RISE_MS} ms, hip max {worst:.0f} deg")
    return lines
