"""Upgrades checks, group `dash`.

The dash (R-UPG-50 to 57). Harness:
testkit/galaxy/upgrades/upgrades_dash.galaxy. The unit's position and
height are engine state. The dash flags, counts and the swing clip sent are
script state. How the swing looks is an operator check. Distances are x 100.
"""

from __future__ import annotations

from typing import NamedTuple

from testkit.checks import Checks
from testkit.profiles.crushtest_sway import angle_gap, forward_of

from .upgrades_base import COMMANDER, OTHER_BODY, raw_keys

DIST = {1: 300, 2: 450, 3: 600}  # c_DASH_DIST_1 to 3 (O-UPG-22)
STEPS = 4  # c_DASH_TIME / one game loop
WAY_SLACK = 60  # a press also walks one short step
LAST_SLACK = 30  # the last dash's own distance, x 100
STILL = 60
TURN_SLACK = 1000  # 10 degrees x 100
FACING_SLACK = 500  # the hero faces W's way before a dash, x 100
WALL_AT = 300  # gf_UgdWall: the building's centre
WALL_HALF = 100  # half a Supply Depot
FULL_TURN = 36000  # x 100
# The arc's top, x 100 (c_DASH_ARC 0.25 at half way); a loop's sample may
# miss the top by a quarter of it.
ARC_LOW, ARC_HIGH = 15, 30
FLAT = 5  # no arc, x 100
# The way relative to the facing, x 100, in strafe movement: the body keeps
# facing W's way. In free movement the press turns the body to the way: 0.
TURN = {"back": 18000, "left": 9000, "right": -9000, "diag": 4500}
# The swing clip of each way relative to the body (R-UPG-51).
CLIP = {
    "fwd": "Fling,Forward,Leg",
    "back": "Fling,Back,Leg",
    "left": "Fling,Left,Leg",
    "right": "Fling,Right,Leg",
    "diag": "Fling,Forward,Left,Leg",
}
KEYS = (
    "OnAtOnce",
    "LowerAtOnce",
    "LegsGap",
    "LegsLate",
    "Clip",
    "Turn100",
    "Starts",
    "Refused",
    "Cooling",
    "Swooshes",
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
# Trail (R-UPG-58): the start copy and one each 0.02 s up to 0.25 s: 13.
# The 0.03 s rate before made 9.
TRAIL_COPIES = (12, 14)
# Game loops after the press until no copy is left: the last, made about
# loop 4, lives 0.3 s (5 loops). The 0.5 s life before: about loop 12.
TRAIL_GONE_LOOP = (7, 11)
TRAIL_KEYS = ("Ghosts", "GhostsGone", "GhostsGoneLoop", "GhostText", "GhostFacing")
FACE_SLACK = 10.0  # degrees between a copy and the hero's facing


def _open(checks: Checks, s: str) -> None:
    """The scenario found open ground round its start (raw: how far away)."""
    checks.true(s, "", "openFound")
    checks.gt(s, "", "openFromAnchor100", -1)


class Want(NamedTuple):
    """What a dash that ran its whole way leaves."""

    way: int  # its length, x 100
    clip: str = CLIP["fwd"]  # its swing clip
    starts: int = 1  # dashes started in the scenario so far
    turn: int = 0  # the way relative to the facing at the press, x 100
    refused: int = 0  # presses refused in the scenario so far
    swooshes: int = 1  # swooshes since the hero was placed (R-UPG-57)


def _turn_off(got: float, want: int) -> float:
    """How far one turn is from another, x 100, round the circle."""
    return abs((got - want + FULL_TURN // 2) % FULL_TURN - FULL_TURN // 2)


def _dashed(checks: Checks, s: str, tag: str, want: Want) -> None:
    """A dash on the ground: the legs trail in the clip of the way relative
    to the body at once, hold it every loop the dash runs, and let go the
    loop it ends (operator 2026-12-05)."""
    raw_keys(checks, s, tag, KEYS)
    checks.eq(s, tag, "Starts", want.starts)
    checks.eq(s, tag, "Refused", want.refused)
    checks.eq(s, tag, "Swooshes", want.swooshes)
    checks.true(s, tag, "OnAtOnce")
    checks.eq(s, tag, "Blocked", 0)
    checks.between(s, tag, "Moved100", want.way - WAY_SLACK, want.way + WAY_SLACK)
    checks.between(s, tag, "LastDist100", want.way - LAST_SLACK, want.way + LAST_SLACK)
    checks.between(s, tag, "Off100", -TURN_SLACK, TURN_SLACK)
    checks.false(s, tag, "OnEnd")
    checks.false(s, tag, "LowerEnd")
    # The small arc (operator 2026-12-05): up on the way, down at the end.
    checks.between(s, tag, "High100", ARC_LOW, ARC_HIGH)
    checks.eq(s, tag, "EndH100", 0)
    checks.true(s, tag, "Alive")
    checks.true(s, tag, "LowerAtOnce")
    checks.eq(s, tag, "LegsGap", 0)
    checks.eq(s, tag, "LegsLate", 0)
    turn = checks.num(s, tag, "Turn100")
    ok = turn is not None and _turn_off(turn, want.turn) <= TURN_SLACK
    checks.report(s, f"{tag} the way relative to the body", ok, f"turn={turn} want={want.turn}")
    checks.eq(s, tag, "Clip", want.clip)


def _none(checks: Checks, s: str, tag: str, refused: int, ground: bool = True) -> None:
    """Negative: no dash started, no swing, no swoosh of a dash, and the hero
    is where he was. On the ground: no arc either."""
    raw_keys(checks, s, tag, KEYS)
    checks.eq(s, tag, "Starts", 0)
    checks.eq(s, tag, "Refused", refused)
    checks.false(s, tag, "OnAtOnce")
    checks.false(s, tag, "LowerAtOnce")
    checks.eq(s, tag, "Clip", "")
    checks.eq(s, tag, "OnLoops", 0)
    checks.lt(s, tag, "Moved100", STILL)
    if ground:
        checks.eq(s, tag, "Swooshes", 0)
        checks.lt(s, tag, "High100", FLAT)


def _trail(checks: Checks, s: str, tag: str) -> None:
    """R-UPG-58 (operator 2026-12-16): a copy each 0.02 s of the 0.25 s dash,
    each gone 0.3 s after it was made. Negative: none outlives that."""
    raw_keys(checks, s, tag, TRAIL_KEYS)
    checks.between(s, tag, "Ghosts", TRAIL_COPIES[0], TRAIL_COPIES[1])
    made = checks.num(s, tag, "Ghosts")
    checks.eq(s, tag, "GhostsGone", made if made is not None else -1)
    checks.between(s, tag, "GhostsGoneLoop", TRAIL_GONE_LOOP[0], TRAIL_GONE_LOOP[1])
    # Operator 2026-12-16: the copy faces the way the hero faces (R.F of
    # its actor text). SetFacing left every copy at 0 (bullettime run
    # 20261216-120120).
    ghost = forward_of(checks.text(s, tag, "GhostText") or "")
    facing = checks.num(s, tag, "GhostFacing")
    gap = None if ghost is None or facing is None else angle_gap(ghost, facing)
    ok = gap is not None and gap <= FACE_SLACK
    checks.report(s, f"{tag} copy faces as the hero", ok, f"ghost={ghost} facing={facing}")


def check_ranks(checks: Checks) -> None:
    """R-UPG-50 to 52: Shift and a key dash the key's way; each rank farther."""
    s = "dash_ranks"
    _open(checks, s)
    for rank, way in DIST.items():
        checks.eq(s, "", f"want{rank}", way)
        checks.between(s, f"r{rank}", "Facing100", -FACING_SLACK, FACING_SLACK)
        _dashed(checks, s, f"r{rank}", Want(way))
        checks.eq(s, f"r{rank}", "Steps", STEPS)
        _trail(checks, s, f"r{rank}")
    for rank in (2, 3):
        low, high = checks.num(s, f"r{rank - 1}", "Moved100"), checks.num(s, f"r{rank}", "Moved100")
        checks.report(
            s,
            f"rank {rank} dashes farther than rank {rank - 1}",
            low is not None and high is not None and high > low + 100,
            f"{low} -> {high}",
        )
    for tag in ("back", "left", "right"):
        # Operator 2026-12-16: the press no longer turns the body, in free
        # movement too; the body keeps facing W's way, the swing is the key's.
        checks.between(s, tag, "Facing100", -FACING_SLACK, FACING_SLACK)
        _dashed(checks, s, tag, Want(DIST[1], CLIP[tag], turn=TURN[tag]))
        # Strafe: the body keeps facing W's way; the swing is the key's way.
        strafe = "s" + tag.capitalize()
        checks.between(s, strafe, "Facing100", -FACING_SLACK, FACING_SLACK)
        checks.true(s, strafe, "StrafeAtPress")
        _dashed(checks, s, strafe, Want(DIST[1], CLIP[tag], turn=TURN[tag]))


def check_order(checks: Checks) -> None:
    """R-UPG-50: a key held, then Shift; two keys held dash between them."""
    s = "dash_order"
    _open(checks, s)
    _dashed(checks, s, "keyFirst", Want(DIST[1]))
    _dashed(checks, s, "diag", Want(DIST[1]))
    checks.true(s, "sDiag", "StrafeAtPress")
    _dashed(checks, s, "sDiag", Want(DIST[1], CLIP["diag"], turn=TURN["diag"]))


def check_not(checks: Checks) -> None:
    """R-UPG-50, R-UPG-16: a key or Shift alone, repeats, rank 0."""
    s = "dash_not"
    _open(checks, s)
    _none(checks, s, "keyOnly", 0)
    _none(checks, s, "shiftOnly", 0)
    checks.eq(s, "", "shiftOnlyDowns", 1)
    checks.eq(s, "", "keyRepeatStarts", 1)
    checks.eq(s, "", "shiftRepeatStarts", 1)
    checks.eq(s, "", "shiftRepeatDowns", 1)
    _none(checks, s, "rank0", 1)


def check_chain(checks: Checks) -> None:
    """R-UPG-53: a dash waits 0.5 s after the last one ends; no press takes
    over a dash under way."""
    s = "dash_chain"
    _open(checks, s)
    _dashed(checks, s, "a", Want(DIST[1]))
    _dashed(checks, s, "b", Want(DIST[1], starts=2))
    checks.eq(s, "b", "Cooling", 0)
    # Negative: a press while a dash runs starts none and turns it not.
    checks.true(s, "", "onAtChain")
    checks.eq(s, "", "duringStarts", 1)
    checks.eq(s, "", "duringCooling", 1)
    checks.between(s, "", "duringDist100", DIST[1] - LAST_SLACK, DIST[1] + LAST_SLACK)
    checks.between(s, "", "duringOff100", -TURN_SLACK, TURN_SLACK)
    # Negative: a press 0.25 s after the end starts none.
    checks.eq(s, "", "earlyStarts", 1)
    checks.eq(s, "", "earlyCooling", 2)
    checks.false(s, "", "earlyOn")
    # 0.6 s after the end: a dash.
    _dashed(checks, s, "late", Want(DIST[1], starts=2, swooshes=2))
    checks.eq(s, "late", "Cooling", 2)


def check_wall(checks: Checks) -> None:
    """R-UPG-54: a dash ends before a building. With it gone the dash goes its way."""
    s = "dash_wall"
    _open(checks, s)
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
    _dashed(checks, s, "open", Want(DIST[3]))


def check_air(checks: Checks) -> None:
    """R-UPG-56 (operator 2026-12-05): no dash in a jump; the jump goes on.
    After the landing a dash starts."""
    s = "dash_air"
    _open(checks, s)
    checks.true(s, "", "jumpOk")
    checks.true(s, "", "airborne")
    checks.gt(s, "", "pressH100", 10)
    checks.true(s, "", "jumpOwns")
    # Negative: the press in the air is refused; one swoosh, the jump's.
    _none(checks, s, "air", 1, ground=False)
    checks.eq(s, "air", "Swooshes", 1)
    checks.eq(s, "air", "LegsLate", 0)
    checks.gt(s, "air", "High100", 20)
    checks.eq(s, "", "thumps", 1)
    checks.eq(s, "", "jumpPhase", 0)
    _dashed(checks, s, "landed", Want(DIST[1], refused=1, swooshes=2))


def check_body(checks: Checks) -> None:
    """R-UPG-55: a hero switch ends a dash and its swing. R-UPG-13: Kerrigan has none."""
    s = "dash_body"
    _open(checks, s)
    checks.true(s, "", "onBefore")
    checks.true(s, "", "lowerBefore")
    checks.eq(s, "", "bodyType", OTHER_BODY)
    checks.false(s, "", "onAfter")
    checks.false(s, "", "lowerAfter")
    checks.eq(s, "", "stepsLater", checks.value(s, "", "stepsAfter"))
    checks.lt(s, "", "kerriganMoved100", 30)
    _none(checks, s, "k", 1)
    checks.eq(s, "", "backType", COMMANDER)


FACE_RUNS = ("fwd", "fwdRev", "left", "back")
FACE_KEYS = ("Start100", "Clip", "Pick100", "Log", "Starts")
# Operator 2026-12-16 (option 1): the dash press does not turn the body. Per
# run: the facing off the dash's way at the start, and the clip of that way
# relative to the body.
FACE_WANT = {
    "fwd": (0, "Fling,Forward,Leg"),
    "fwdRev": (180, "Fling,Back,Leg"),
    "left": (90, "Fling,Left,Leg"),
    "back": (180, "Fling,Back,Leg"),
}
FACE_TOLERANCE = 5  # degrees
DASH_LOOPS = 2  # loops the dash runs (on) in the log


def face_log(log: str) -> list[tuple[int, str, bool]]:
    """(facing off the dash's way, clip, dash on) per loop from the `Log` key."""
    rows = []
    for part in log.split():
        off, clip, on = part.split(":")
        rows.append((int(off), clip, on == "on"))
    return rows


def _turn_gap(a: int, b: int) -> int:
    return abs((a - b + 180) % 360 - 180)


def check_face(checks: Checks) -> None:
    """Operator 2026-12-16: the dash press turned the body round at once.
    Each run: the facing stays where it started while the dash runs
    (negative: no turn to the dash's way), and the clip is the dash's way
    relative to that facing."""
    s = "dash_face"
    _open(checks, s)
    for t, (start, clip) in FACE_WANT.items():
        checks.raw(s, t, FACE_KEYS)
        checks.eq(s, t, "Starts", 1)
        checks.eq(s, t, "Clip", clip)
        rows = face_log(checks.text(s, t, "Log") or "")
        running = [off for off, _, on in rows if on]
        kept = len(running) == DASH_LOOPS and all(_turn_gap(abs(off), start) <= FACE_TOLERANCE for off in running)
        checks.report(s, f"{t} facing kept {start} off the dash's way while it runs", kept, f"running={running}")


def check_dash(checks: Checks) -> None:
    check_face(checks)
    check_ranks(checks)
    check_order(checks)
    check_not(checks)
    check_chain(checks)
    check_wall(checks)
    check_air(checks)
    check_body(checks)
