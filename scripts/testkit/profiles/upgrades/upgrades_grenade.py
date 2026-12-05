"""Upgrades checks, group `grenade`.

The grenades (R-UPG-30 to 41). Harness:
testkit/galaxy/upgrades/upgrades_grenade.galaxy. Engine state: the life a
unit lost, the stun buff on a unit, how far a unit walked, the hero's
energy and orders, the data fields the engine holds for the player. Script
state: the chosen type, the aim, the counts. The pose, the grenade's
flight, its blast, its fire and its sounds are operator checks.
"""

from __future__ import annotations

from testkit.checks import Checks

from .upgrades_base import COMMANDER, OTHER_BODY, near, number, raw_keys

STUN, BLAST, BURN = 0, 1, 2  # the types, in the order of the hero rows
RADIUS = {1: 2.0, 5: 3.0}  # R-UPG-36
BLAST_LOSS = {1: 20000, 5: 60000}  # R-UPG-38, x 1000
STUN_TIME = {1: 1.0, 5: 3.0}  # R-UPG-37
BURN_HIT = {1: 2, 5: 6}  # R-UPG-39: 4 and 12 a second, one hit each half second
BURN_HITS = 10  # 5 s of fire
FLIGHT = (4, 14)  # game loops to the landing: the arc is 0.5 s (R-UPG-34)
COOLDOWN = 8000  # c_GRENADE_COOLDOWN x 1000 (R-UPG-35)
RANGE = 1000  # c_GRENADE_RANGE x 100 (R-UPG-34)
LOSS_SLACK = 100
BURN_SPAN_LOOPS = (64, 84)  # first to last fire hit: 5 s is 80 loops, one hit of slack
BURN_WATCH_END = 112  # loops watched; the last half second has no hit
THROW_KEYS = ("Clicked", "LossA", "LossB", "LossC", "LossOwn", "LossAlly", "Throws", "Cold", "Refused", "Type")
BLAST_KEYS = ("Radius", "Amount", "AtOnceLossA", "HitLoop", "ToOff100", "Energy", "LossHero", "Left1000", "ColdClicked")
STUN_KEYS = (
    "Duration",
    "FirstLoop",
    "StunLoops",
    "MovedOn100",
    "MovedAfter100",
    "OthersLoops",
    "FarLoops",
    "WalkerLoss",
)
BURN_KEYS = ("Amount", "FirstLoop", "LastLoop", "Hits", "Raw")


def _around(want: int, slack: int = LOSS_SLACK) -> tuple[int, int]:
    """The window want +- slack, for checks.between."""
    return want - slack, want + slack


def _thrown(checks: Checks, s: str, tag: str, kind: int) -> None:
    """One throw of a type, taken by the click. Negative: no friendly fire (R-UPG-40)."""
    checks.true(s, tag, "Clicked")
    checks.eq(s, tag, "Throws", 1)
    checks.eq(s, tag, "Cold", 0)
    checks.eq(s, tag, "Refused", 0)
    checks.eq(s, tag, "Type", kind)
    checks.eq(s, tag, "LossOwn", 0)
    checks.eq(s, tag, "LossAlly", 0)


def check_cycle(checks: Checks) -> None:
    """R-UPG-30, 31, 33: G with no type, the tap, the hold, the release."""
    s = "grenade_cycle"
    raw_keys(
        checks,
        s,
        "",
        (
            "noneType",
            "noneAim",
            "noneClick",
            "noneIdle",
            "noneCycles",
            "noneThrows",
            "noneAimStarts",
            "twoSeq",
            "twoCycles",
            "twoAimStarts",
            "holdAim",
            "holdPose",
            "holdType",
            "upAim",
            "upStarts",
            "upEnds",
            "upThrows",
            "upCycles",
            "upType",
            "oneSeq",
        ),
    )
    # Negative: with no type G does nothing.
    checks.eq(s, "", "noneType", -1)
    checks.false(s, "", "noneAim")
    checks.false(s, "", "noneClick")
    checks.eq(s, "", "noneIdle", 2)
    checks.eq(s, "", "noneCycles", 0)
    checks.eq(s, "", "noneThrows", 0)
    checks.eq(s, "", "noneAimStarts", 0)
    # Stun and Burning: a tap goes to the other. Negative: never Explosive, never the aim.
    checks.eq(s, "", "twoSeq", f"{BURN}{STUN}{BURN}{STUN}")
    checks.eq(s, "", "twoCycles", 4)
    checks.eq(s, "", "twoAimStarts", 0)
    # The hold aims, and is no tap.
    checks.true(s, "", "holdAim")
    checks.gt(s, "", "holdPose", 0)
    checks.eq(s, "", "holdType", STUN)
    # Negative: the release with no click throws nothing.
    checks.false(s, "", "upAim")
    checks.eq(s, "", "upStarts", 1)
    checks.eq(s, "", "upEnds", 1)
    checks.eq(s, "", "upThrows", 0)
    checks.eq(s, "", "upCycles", 4)
    checks.eq(s, "", "upType", STUN)
    checks.eq(s, "", "oneSeq", f"{STUN}{STUN}{STUN}")


def _blast_at(checks: Checks, s: str, rank: int) -> None:
    tag = f"r{rank}"
    raw_keys(checks, s, tag, BLAST_KEYS + THROW_KEYS)
    raw_keys(checks, s, tag + "Cold", THROW_KEYS)
    near(checks, s, tag, "Radius", RADIUS[rank])
    near(checks, s, tag, "Amount", BLAST_LOSS[rank] / 1000)
    _thrown(checks, s, tag, BLAST)
    # R-UPG-34: it flies, and lands at the point.
    checks.eq(s, tag, "AtOnceLossA", 0)
    checks.between(s, tag, "HitLoop", *FLIGHT)
    checks.lt(s, tag, "ToOff100", 10)
    # R-UPG-35: no energy. R-UPG-40: Tosh is not hurt.
    checks.lt(s, tag, "Energy", 1)
    checks.lt(s, tag, "LossHero", 1)
    # R-UPG-36, 38: who is in the radius takes the damage, who is outside none.
    checks.between(s, tag, "LossA", *_around(BLAST_LOSS[rank]))
    checks.between(s, tag, "LossB", *_around(BLAST_LOSS[rank]))
    checks.between(s, tag, "LossC", *_around(0 if rank == 1 else BLAST_LOSS[rank]))
    # Negative (R-UPG-35): the click inside the cooldown is taken and throws nothing.
    checks.between(s, tag, "Left1000", COOLDOWN - 2500, COOLDOWN - 500)
    checks.true(s, tag, "ColdClicked")
    checks.eq(s, tag + "Cold", "Throws", 1)
    checks.eq(s, tag + "Cold", "Cold", 1)
    checks.eq(s, tag + "Cold", "LossA", checks.value(s, tag, "LossA"))


def check_blast(checks: Checks) -> None:
    """R-UPG-33 to 36, 38, 40: the Explosive grenade by rank, the range, the cooldowns."""
    s = "grenade_blast"
    _blast_at(checks, s, 1)
    _blast_at(checks, s, 5)
    raw_keys(
        checks,
        s,
        "",
        ("farThrows", "farTo100", "selfThrows", "selfLoss", "ownType", "ownClicked", "ownThrows", "ownCold", "ownLast"),
    )
    # O-UPG-25: a point past the range lands at the range.
    checks.eq(s, "", "farThrows", 1)
    checks.between(s, "", "farTo100", RANGE - 10, RANGE + 10)
    # R-UPG-40: at his own feet Tosh is not hurt.
    checks.eq(s, "", "selfThrows", 1)
    checks.lt(s, "", "selfLoss", 1)
    # R-UPG-35: Stun is cold, Explosive goes.
    checks.eq(s, "", "ownType", BLAST)
    checks.true(s, "", "ownClicked")
    checks.eq(s, "", "ownThrows", 2)
    checks.eq(s, "", "ownCold", 0)
    checks.eq(s, "", "ownLast", BLAST)


def _stun_at(checks: Checks, s: str, rank: int) -> None:
    tag = f"r{rank}"
    raw_keys(checks, s, tag, STUN_KEYS + THROW_KEYS)
    near(checks, s, tag, "Duration", STUN_TIME[rank])
    _thrown(checks, s, tag, STUN)
    checks.between(s, tag, "FirstLoop", *FLIGHT)
    loops = round(STUN_TIME[rank] * 16)
    checks.between(s, tag, "StunLoops", loops - 3, loops + 3)
    # The stunned unit stays under a move order, and walks when the stun is over.
    checks.lt(s, tag, "MovedOn100", 20)
    checks.gt(s, tag, "MovedAfter100", 50)
    # Negative: no damage; no stun on Tosh, an own unit, an ally or a structure (R-UPG-40, O-UPG-27).
    checks.between(s, tag, "WalkerLoss", -10, 10)
    checks.eq(s, tag, "LossA", 0)
    checks.eq(s, tag, "OthersLoops", 0)
    # R-UPG-36: the enemy at 2.6 is outside at rank 1 and inside at rank 5.
    if rank == 1:
        checks.eq(s, tag, "FarLoops", 0)
    else:
        checks.gt(s, tag, "FarLoops", 0)


def check_stun(checks: Checks) -> None:
    """R-UPG-37: the stun by rank."""
    s = "grenade_stun"
    _stun_at(checks, s, 1)
    _stun_at(checks, s, 5)


def _burn_at(checks: Checks, s: str, rank: int) -> None:
    tag = f"r{rank}"
    raw_keys(checks, s, tag, BURN_KEYS + THROW_KEYS)
    near(checks, s, tag, "Amount", BURN_HIT[rank])
    _thrown(checks, s, tag, BURN)
    checks.between(s, tag, "FirstLoop", FLIGHT[0], FLIGHT[1] + 8)
    # R-UPG-39: 5 s of fire. One hit of slack: the first one is at the landing or half a second after.
    checks.between(s, tag, "Hits", BURN_HITS - 1, BURN_HITS + 1)
    first, last = checks.num(s, tag, "FirstLoop"), checks.num(s, tag, "LastLoop")
    span = None if first is None or last is None else last - first
    low, high = BURN_SPAN_LOOPS
    ok = span is not None and low <= span <= high
    checks.report(s, f"{tag} the fire lasts", ok, f"loops={span} want={low}..{high}")
    # Negative: the fire is over. No hit in the last half second watched.
    checks.lt(s, tag, "LastLoop", BURN_WATCH_END)
    whole = BURN_HIT[rank] * BURN_HITS * 1000
    one = BURN_HIT[rank] * 1000
    checks.between(s, tag, "LossA", *_around(whole, one + LOSS_SLACK))
    checks.between(s, tag, "LossB", *_around(whole, one + LOSS_SLACK))
    if rank == 1:
        checks.eq(s, tag, "LossC", 0)
    else:
        checks.between(s, tag, "LossC", *_around(whole, one + LOSS_SLACK))


def check_burn(checks: Checks) -> None:
    """R-UPG-39: the fire by rank."""
    s = "grenade_burn"
    _burn_at(checks, s, 1)
    _burn_at(checks, s, 5)


def check_end(checks: Checks) -> None:
    """R-UPG-33: the click is the throw and no shot. R-UPG-41, R-UPG-13: the switch, Kerrigan."""
    s = "grenade_end"
    raw_keys(
        checks,
        s,
        "",
        (
            "tps",
            "aim",
            "crossNull",
            "clickThrows",
            "clickRefused",
            "clickTarget",
            "clickShot",
            "clickCdMs",
            "clickAttack",
            "clickLoss",
            "switchAimBefore",
            "switchAim",
            "switchDown",
            "switchEnds",
            "switchThrows",
            "kAim",
            "kClick",
            "kIdle",
            "kThrows",
            "kRankOf",
        ),
    )
    checks.true(s, "", "tps")
    checks.true(s, "", "aim")
    checks.false(s, "", "crossNull")
    checks.eq(s, "", "clickThrows", 1)
    checks.eq(s, "", "clickRefused", 0)
    # Negative: no UI target, no shot, no weapon cooldown, no attack order.
    checks.false(s, "", "clickTarget")
    checks.eq(s, "", "clickShot", 0)
    checks.eq(s, "", "clickCdMs", 0)
    checks.false(s, "", "clickAttack")
    # The enemy ahead lost nothing or the grenade's damage: never a weapon hit.
    loss = number(checks, s, "", "clickLoss")
    checks.report(
        s,
        "the click's damage is the grenade's or none",
        loss is not None and (abs(loss) <= LOSS_SLACK or abs(loss - BLAST_LOSS[1]) <= LOSS_SLACK),
        f"got={loss}",
    )
    # The hero switch ends the aim and throws nothing.
    checks.true(s, "", "switchAimBefore")
    checks.eq(s, "", "bodyType", OTHER_BODY)
    checks.false(s, "", "switchAim")
    checks.false(s, "", "switchDown")
    checks.eq(s, "", "switchEnds", 1)
    checks.eq(s, "", "switchThrows", 0)
    # Kerrigan: the rank stays bought, G does nothing.
    checks.eq(s, "", "kRankOf", 1)
    checks.false(s, "", "kAim")
    checks.false(s, "", "kClick")
    checks.eq(s, "", "kIdle", 1)
    checks.eq(s, "", "kThrows", 0)
    checks.eq(s, "", "backType", COMMANDER)


PITCH_ROWS = ("down", "up", "pncDown", "pncUp")


def check_pitch(checks: Checks) -> None:
    """R-UPG-32 (operator 2026-12-02): in Actions the pose's pitch step is the
    camera's, as the weapon aim pose takes it. Looking up is a higher step.
    Negative: in Point & Click the camera leaves it on the level step."""
    s = "grenade_pitch"
    raw_keys(
        checks,
        s,
        "",
        (
            "tps",
            "pncTps",
            "level",
            *(f"{t}{k}" for t in PITCH_ROWS for k in ("Pose", "Camera", "Weapon", "Pitch10", "Aim")),
        ),
    )
    checks.true(s, "", "tps")
    for t in ("down", "up"):
        checks.true(s, t, "Aim")
        pose, camera = checks.num(s, t, "Pose"), checks.num(s, t, "Camera")
        checks.report(
            s,
            f"{t} pose step is the camera's",
            pose is not None and pose > 0 and pose == camera,
            f"pose={pose} camera={camera}",
        )
    down, up = checks.num(s, "down", "Pose"), checks.num(s, "up", "Pose")
    checks.report(
        s, "looking up raises the pose step", down is not None and up is not None and up > down, f"down={down} up={up}"
    )
    checks.false(s, "", "pncTps")
    level = checks.num(s, "", "level")
    for t in ("pncDown", "pncUp"):
        checks.true(s, t, "Aim")
        pose = checks.num(s, t, "Pose")
        checks.report(s, f"{t} pose stays level", pose is not None and pose == level, f"pose={pose} level={level}")


def check_grenade(checks: Checks) -> None:
    check_cycle(checks)
    check_blast(checks)
    check_stun(checks)
    check_burn(checks)
    check_pitch(checks)
    check_end(checks)
