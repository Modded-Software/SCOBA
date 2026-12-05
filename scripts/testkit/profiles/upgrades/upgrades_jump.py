"""Upgrades checks, group `jump`.

Double Jump (R-UPG-45 to 48). Harness:
testkit/galaxy/upgrades/upgrades_jump.galaxy. The unit's height each game
loop is engine state. The phase, the counts and the jump part of the camera
height are script state. Which leg clip an air jump shows is an operator
check.
"""

from __future__ import annotations

from testkit.checks import Checks

from .upgrades_base import COMMANDER, HERO_ROWS, OTHER_BODY, ROW_DOUBLE_JUMP, raw_keys

PEAK = 60  # c_JUMP_PEAK x 100
PEAK_SLACK = 10  # the top between two game loops
LOOPS = 128  # c_UGJ_LOOPS
CAMERA_SLACK = 15  # the camera's top against the hero's, x 100
FLIGHT_KEYS = (
    "PressOk",
    "AirGiven",
    "CrouchOk",
    "CrouchLeft",
    "Sent",
    "Ok",
    "OkAt",
    "Starts",
    "AirStarts",
    "Rejects",
    "AirLeft",
    "Peak100",
    "CamMax100",
    "CamEnd100",
    "EndH100",
    "EndPhase",
    "Thumps",
    "AirLoops",
    "Loops",
    "Raw",
)


def _flight(checks: Checks, s: str, tag: str, jumps: int) -> None:
    """One flight with `jumps` air jumps allowed: that many start, and no more."""
    raw_keys(checks, s, tag, FLIGHT_KEYS)
    checks.true(s, tag, "PressOk")
    checks.eq(s, tag, "AirGiven", jumps)
    # Negative: the press in the takeoff crouch starts no air jump.
    checks.false(s, tag, "CrouchOk")
    checks.eq(s, tag, "CrouchLeft", jumps)
    checks.eq(s, tag, "Starts", 1)
    checks.eq(s, tag, "Ok", jumps)
    checks.eq(s, tag, "AirStarts", jumps)
    # Negative: at least one press in the air past the count, and it is refused.
    sent, ok = checks.num(s, tag, "Sent"), checks.num(s, tag, "Ok")
    checks.gt(s, tag, "Sent", jumps)
    checks.eq(s, tag, "Rejects", None if sent is None or ok is None else 1 + sent - ok)
    # R-UPG-48: one thump, the height 0 after, the camera carries the height.
    checks.eq(s, tag, "Thumps", 1)
    checks.eq(s, tag, "EndH100", 0)
    checks.eq(s, tag, "EndPhase", 0)
    checks.eq(s, tag, "CamEnd100", 0)
    checks.eq(s, tag, "AirLeft", 0)
    checks.lt(s, tag, "Loops", LOOPS)
    peak, cam = checks.num(s, tag, "Peak100"), checks.num(s, tag, "CamMax100")
    checks.report(
        s,
        f"{tag} the camera carries the height",
        peak is not None and cam is not None and abs(cam - peak) <= CAMERA_SLACK,
        f"peak={peak} camera={cam}",
    )


def check_air(checks: Checks) -> None:
    """R-UPG-45, 46: rank n gives n air jumps a flight, each from the height at the press."""
    s = "jump_air"
    top = HERO_ROWS[ROW_DOUBLE_JUMP][1]
    checks.eq(s, "", "peak100", PEAK)
    for rank in range(top + 1):
        _flight(checks, s, f"r{rank}", rank)
    # Rank 0 is the ground jump (R-JUMP-4): its top and no more.
    checks.between(s, "r0", "Peak100", PEAK - PEAK_SLACK, PEAK + 2)
    for rank in range(1, top + 1):
        low, high = checks.num(s, f"r{rank - 1}", "Peak100"), checks.num(s, f"r{rank}", "Peak100")
        checks.report(
            s,
            f"rank {rank} flies higher than rank {rank - 1}",
            low is not None and high is not None and high >= low + 20,
            f"{low} -> {high}",
        )


def check_again(checks: Checks) -> None:
    """R-UPG-47: the count of air jumps starts over at each touchdown."""
    s = "jump_again"
    _flight(checks, s, "a", 1)
    _flight(checks, s, "b", 1)


def check_body(checks: Checks) -> None:
    """R-UPG-13, R-UPG-16: Kerrigan has no air jump, also with the rank bought."""
    s = "jump_body"
    checks.eq(s, "", "bodyType", OTHER_BODY)
    checks.eq(s, "", "rankOf", 3)
    checks.eq(s, "", "rankOn", 0)
    _flight(checks, s, "k", 0)
    checks.lt(s, "k", "Peak100", PEAK + 3)
    checks.eq(s, "", "backType", COMMANDER)


def check_jump(checks: Checks) -> None:
    check_air(checks)
    check_again(checks)
    check_body(checks)
