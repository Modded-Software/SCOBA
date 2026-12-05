"""Upgrades checks, group `dash`.

The dash (R-UPG-50 to 55). Harness:
testkit/galaxy/upgrades/upgrades_dash.galaxy. The unit's position and
height are engine state. The dash flags and counts are script state. The
pose of the dash is an operator check. Distances are x 100.
"""

from __future__ import annotations

from testkit.checks import Checks

from .upgrades_base import COMMANDER, OTHER_BODY, raw_keys

DIST = {1: 400, 2: 600, 3: 800}  # c_DASH_DIST_1 to 3 (O-UPG-22)
STEPS = 4  # c_DASH_TIME / one game loop
COOLDOWN = 3000  # c_DASH_COOLDOWN x 1000
WAY_SLACK = 60  # a press also walks one short step
LAST_SLACK = 30  # the last dash's own distance, x 100
STILL = 60
TURN_SLACK = 1000  # 10 degrees x 100
WALL_AT = 300  # gf_UgdWall: the building's centre
WALL_HALF = 100  # half a Supply Depot
KEYS = (
    "OnAtOnce",
    "LowerAtOnce",
    "Starts",
    "Refused",
    "Blocked",
    "Steps",
    "LastDist100",
    "Moved100",
    "Off100",
    "OnLoops",
    "OnEnd",
    "LowerEnd",
    "High100",
    "EndH100",
    "Alive",
)


def _dashed(checks: Checks, s: str, tag: str, starts: int, way: int) -> None:
    """A dash on the ground: the legs play the dash at once."""
    _dashed_any(checks, s, tag, starts, way)
    checks.true(s, tag, "LowerAtOnce")


def _dashed_any(checks: Checks, s: str, tag: str, starts: int, way: int) -> None:
    """A dash of `way` ran its whole way, along its key, and is over."""
    raw_keys(checks, s, tag, KEYS)
    checks.eq(s, tag, "Starts", starts)
    checks.true(s, tag, "OnAtOnce")
    checks.eq(s, tag, "Blocked", 0)
    checks.between(s, tag, "Moved100", way - WAY_SLACK, way + WAY_SLACK)
    checks.between(s, tag, "LastDist100", way - LAST_SLACK, way + LAST_SLACK)
    checks.between(s, tag, "Off100", -TURN_SLACK, TURN_SLACK)
    checks.false(s, tag, "OnEnd")
    checks.false(s, tag, "LowerEnd")
    checks.eq(s, tag, "EndH100", 0)
    checks.true(s, tag, "Alive")


def _none(checks: Checks, s: str, tag: str, starts: int, refused: int) -> None:
    """Negative: no dash started, and the hero is where he was."""
    raw_keys(checks, s, tag, KEYS)
    checks.eq(s, tag, "Starts", starts)
    checks.eq(s, tag, "Refused", refused)
    checks.false(s, tag, "OnAtOnce")
    checks.eq(s, tag, "OnLoops", 0)
    checks.lt(s, tag, "Moved100", STILL)


def check_ranks(checks: Checks) -> None:
    """R-UPG-50 to 52: a double press dashes the key's way; each rank farther."""
    s = "dash_ranks"
    checks.true(s, "", "anchorFree")
    for rank, way in DIST.items():
        checks.eq(s, "", f"want{rank}", way)
        _dashed(checks, s, f"r{rank}", 1, way)
        checks.eq(s, f"r{rank}", "Steps", STEPS)
        checks.eq(s, f"r{rank}", "Refused", 0)
    for rank in (2, 3):
        low, high = checks.num(s, f"r{rank - 1}", "Moved100"), checks.num(s, f"r{rank}", "Moved100")
        checks.report(
            s,
            f"rank {rank} dashes farther than rank {rank - 1}",
            low is not None and high is not None and high > low + 100,
            f"{low} -> {high}",
        )
    for tag in ("back", "left", "right"):
        _dashed(checks, s, tag, 1, DIST[1])


def check_not(checks: Checks) -> None:
    """R-UPG-50, R-UPG-16: what is no double press, and a double press at rank 0."""
    s = "dash_not"
    _none(checks, s, "single", 0, 0)
    _none(checks, s, "slow", 0, 0)
    checks.eq(s, "", "heldStarts", 0)
    checks.eq(s, "", "heldRefused", 0)
    _none(checks, s, "two", 0, 0)
    _none(checks, s, "rank0", 0, 1)


def check_cooldown(checks: Checks) -> None:
    """R-UPG-53: one cooldown; a double press inside it does not dash."""
    s = "dash_cooldown"
    checks.eq(s, "", "cooldown1000", COOLDOWN)
    _dashed(checks, s, "a", 1, DIST[1])
    _none(checks, s, "b", 1, 1)
    _dashed(checks, s, "c", 2, DIST[1])
    checks.eq(s, "c", "Refused", 1)


def check_wall(checks: Checks) -> None:
    """R-UPG-54: a dash ends before a building. With it gone the dash goes its way."""
    s = "dash_wall"
    raw_keys(checks, s, "wall", KEYS)
    checks.true(s, "", "wallMade")
    # Raw engine facts: the ground is free before, and not under the building.
    checks.true(s, "", "wallFreeBefore")
    checks.false(s, "", "wallFree")
    checks.eq(s, "wall", "Starts", 1)
    checks.eq(s, "wall", "Blocked", 1)
    checks.lt(s, "wall", "Moved100", WALL_AT - WALL_HALF + 1)
    checks.gt(s, "", "toWall100", WALL_HALF)
    checks.false(s, "wall", "OnEnd")
    _dashed(checks, s, "open", 1, DIST[3])


def check_air(checks: Checks) -> None:
    """O-UPG-23: a dash in a jump keeps the jump's height and the jump's legs."""
    s = "dash_air"
    checks.true(s, "", "jumpOk")
    checks.true(s, "", "airborne")
    checks.gt(s, "", "pressH100", 10)
    checks.true(s, "", "jumpOwns")
    _dashed_any(checks, s, "air", 1, DIST[1])
    checks.false(s, "air", "LowerAtOnce")
    checks.gt(s, "air", "High100", 20)
    checks.eq(s, "", "thumps", 1)
    checks.eq(s, "", "jumpPhase", 0)


def check_body(checks: Checks) -> None:
    """R-UPG-55: a hero switch ends a dash. R-UPG-13: Kerrigan has none."""
    s = "dash_body"
    checks.true(s, "", "onBefore")
    checks.eq(s, "", "bodyType", OTHER_BODY)
    checks.false(s, "", "onAfter")
    checks.false(s, "", "lowerAfter")
    checks.eq(s, "", "stepsLater", checks.value(s, "", "stepsAfter"))
    checks.lt(s, "", "kerriganMoved100", 30)
    _none(checks, s, "k", 0, 1)
    checks.eq(s, "", "backType", COMMANDER)


def check_dash(checks: Checks) -> None:
    check_ranks(checks)
    check_not(checks)
    check_cooldown(checks)
    check_wall(checks)
    check_air(checks)
    check_body(checks)
