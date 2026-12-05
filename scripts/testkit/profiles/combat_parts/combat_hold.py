"""Hold walks of the combat group `hold`: right and middle button holds (R-PNC-62 to 65)."""

from __future__ import annotations

import math

from testkit.checks import Checks
from testkit.profiles.bank_checks import _delta, _report

# Hold walks: camera degrees, facing off x10, least step x1000, travel x1000.
TURN_LEAST = 80
FACING_OFF_MOST10 = 60
STEP_LEAST1000 = 50
MIDDLE_WALK1000 = 1500
WALK_SCALE_TOL = 20  # x1000
# A hold move: turned away at the start; on the camera yaw while held.
TURNED_AWAY = 90
ON_YAW = 15
AXIS_LEAST = 1.5  # travel on the input axis
AXIS_ACROSS = 1.0  # most travel across it
# Strafe and backpedal walk clips vs the stock walk rate (operator 2026-11-16).
STRAFE_RATE = 1.25


def _yaw_off(checks: Checks, section: str, tag: str) -> float | None:
    facing = checks.num(section, tag, "Facing")
    yaw = checks.num(section, tag, "CamYaw")
    if facing is None or yaw is None:
        return None
    return abs((facing - yaw + 180) % 360 - 180)


def _walk_scale(checks: Checks, section: str, tag: str) -> None:
    """Strafe walk clips play 1.25 times the stock walk rate (unit speed / WalkAnimMoveSpeed)."""
    got = checks.nums(section, [(tag, "WalkScale1000"), (tag, "UnitSpeed1000"), (tag, "WalkAnim1000")])
    if got is None:
        _report(checks, f"{section} {tag} walk clip rate", False, "scale, speed or walk rate missing")
        return
    scale, speed, walk = got
    want = STRAFE_RATE * speed * 1000 / walk if walk else 0.0
    ok = walk > 0 and speed > 0 and abs(scale - want) <= WALK_SCALE_TOL
    _report(checks, f"{section} {tag} walk clip rate", ok, f"scale={scale} speed={speed} walk={walk} want={want:.0f}")


def _hold_match(checks: Checks, middle: str, right: str) -> None:
    """A right hold walks forward and turns as a middle hold does."""
    for tag in ("t0000", "tturn"):
        # No lower override: the engine plays the stock walk under both holds.
        checks.eq(middle, tag, "FullState", 0)
        checks.eq(right, tag, "FullState", 0)
    for key, rel, floor in (("Dist1000", 0.05, 0), ("MinStep1000", 0.15, 0), ("MaxOff10", 0.0, 20)):
        a = checks.num(middle, "", key)
        b = checks.num(right, "", key)
        ok = a is not None and b is not None and abs(a - b) <= max(floor, rel * a)
        _report(checks, f"{right} {key} matches {middle}", ok, f"middle={a} right={b}")
    dist = checks.num(middle, "", "Dist1000")
    _report(checks, f"{middle} walks", dist is not None and dist >= MIDDLE_WALK1000, f"dist1000={dist}")


def _hold_turn(checks: Checks, section: str, strafe: bool = True) -> None:
    """Camera turns during a hold walk: facing follows, the hero keeps moving."""
    turned = checks.num(section, "", "YawTurned")
    off = checks.num(section, "", "MaxOff10")
    step = checks.num(section, "", "MinStep1000")
    _report(checks, f"{section} camera turned", turned is not None and turned >= TURN_LEAST, f"turned={turned}")
    _report(
        checks,
        f"{section} facing follows the camera",
        off is not None and off <= FACING_OFF_MOST10,
        f"max_off10={off}",
    )
    _report(
        checks,
        f"{section} no stall while turning",
        step is not None and step >= STEP_LEAST1000,
        f"min_step1000={step}",
    )
    checks.true(section, "tturn", "MoveOrder")
    if strafe:
        _walk_scale(checks, section, "tturn")
    checks.false(section, "tend", "MoveOrder")
    checks.eq(section, "tend", "NoTurn", 0)


def _hold_move(checks: Checks, section: str, axis: tuple[int, int], lower: int, direction: int) -> None:
    """R-PNC-64, R-PNC-65: facing stays on the camera yaw; the hero moves on
    the input axis (forward, left signs)."""
    start = _yaw_off(checks, section, "t0000")
    _report(checks, f"{section} starts turned away", start is not None and start >= TURNED_AWAY, f"off={start}")
    checks.true(section, "thold", "HoldStrafe")
    checks.eq(section, "thold", "NoTurn", 1)
    for tag in ("thold", "tmove"):
        off = _yaw_off(checks, section, tag)
        _report(checks, f"{section} {tag} facing on camera yaw", off is not None and off <= ON_YAW, f"off={off}")
    _hold_axis(checks, section, axis)

    checks.eq(section, "tmove", "LowerState", lower)
    checks.eq(section, "tmove", "AimDir", direction)
    _walk_scale(checks, section, "tmove")
    # AC-PNC-24: releasing leaves no order. The root returns in Chase stand.
    checks.false(section, "tstop", "MoveOrder")
    checks.false(section, "tend", "HoldStrafe")
    checks.eq(section, "tend", "NoTurn", 0)
    checks.false(section, "tend", "MoveOrder")
    checks.false(section, "tend", "AttackOrder")
    checks.eq(section, "tend", "Root", 1)


def _hold_axis(checks: Checks, section: str, axis: tuple[int, int]) -> None:
    """On the wanted axis at least AXIS_LEAST in the wanted direction. Off it under AXIS_ACROSS."""
    yaw = checks.need_num(section, "tmove", "CamYaw")
    dx10 = _delta(checks, section, "thold", "tmove", "HeroX10")
    dy10 = _delta(checks, section, "thold", "tmove", "HeroY10")
    if yaw is None or dx10 is None or dy10 is None:
        _report(checks, f"{section} moves on the input axis", False, f"yaw={yaw} dx10={dx10} dy10={dy10}")
        return
    rad, dx, dy = math.radians(yaw), dx10 / 10, dy10 / 10
    forward = dx * math.cos(rad) + dy * math.sin(rad)
    left = -dx * math.sin(rad) + dy * math.cos(rad)
    ok = True
    for got, want in zip((forward, left), axis, strict=True):
        ok = ok and (got * want >= AXIS_LEAST if want else abs(got) < AXIS_ACROSS)
    _report(checks, f"{section} moves on the input axis", ok, f"forward={forward:.1f} left={left:.1f}")


def check_hold(checks: Checks) -> None:
    # Lower state 3 is walk back, 2 is walk. Direction 4 is back, 2 is left.
    _hold_move(checks, "hold_right_back", (-1, 0), 3, 4)
    _hold_move(checks, "hold_right_left", (0, 1), 2, 2)
    _hold_turn(checks, "hold_right_turn")
    _hold_turn(checks, "hold_middle_fwd", strafe=False)
    _hold_turn(checks, "hold_right_fwd", strafe=False)
    _hold_match(checks, "hold_middle_fwd", "hold_right_fwd")

    # R-PNC-62, R-PNC-63: a middle hold is not a strafe hold.
    for tag in ("tmiddle", "tboth", "tend"):
        checks.false("hold_middle", tag, "HoldStrafe")
        checks.eq("hold_middle", tag, "NoTurn", 0)
