"""Upgrades checks, group `angel`.

Guardian Angel (R-UPG-60 to 67). Harness:
testkit/galaxy/upgrades/upgrades_angel.galaxy. Engine state: units alive,
their types, owners, positions, heights, orders, life and energy. Script
state: the drop phase and the counts. How the Medivac looks and flies on
screen is an operator check.
"""

from __future__ import annotations

from testkit.checks import Change, Checks

from .upgrades_base import COMMANDER, OTHER_BODY, raw_keys

MEDIVAC = "SCOBAAngelMedivac"  # c_ANGEL_UNIT
IDLE, WAIT, ANGEL = 0, 1, 5  # c_DROP_PHASE_IDLE, _WAIT, _ANGEL
ENERGY = 200  # the Medivac starts full (O-UPG-31)
SPEED = 800  # its data speed x 100 (O-UPG-31)
HEIGHT = 375  # its data height x 100
ORDER_HOME_100 = 50  # the home order's target within 0.5 of home
AT_HOME_100 = 100  # the Medivac within 1 of home
SNAP_KEYS = (
    "Phase",
    "Pending",
    "Flown",
    "PodNext",
    "Made",
    "Starts",
    "Drops",
    "Refused",
    "Lost",
    "Failed",
    "MedAlive",
    "MedType",
    "MedOwner",
    "MedBound",
    "MedDirect",
    "MedH100",
    "MedEnergy",
    "MedSpeed100",
    "MedMove",
    "MedHome100",
    "BoundType",
    "BoundAlive",
    "BoundDirect",
    "BoundFollowed",
    "Flight",
    "ToshAlive",
    "Pods",
    "Landings",
    "Returns",
    "Blocked",
    "Level",
    "Medics",
)


def _raw(checks: Checks, s: str, tags: tuple[str, ...], keys: tuple[str, ...]) -> None:
    for tag in tags:
        raw_keys(checks, s, tag, SNAP_KEYS)
    raw_keys(checks, s, "", keys)


def _grew(checks: Checks, s: str, change: Change, by: int) -> None:
    """A count of one snapshot is `by` above the same count of an earlier one."""
    a, b = checks.num(s, change.before, change.key), checks.num(s, change.after, change.key)
    checks.report(
        s,
        f"{change.before}->{change.after} {change.key}",
        a is not None and b is not None and b - a == by,
        f"before={a} after={b} want=+{by}",
    )


def _waits(checks: Checks, s: str, tag: str, dead: str = "ToshAlive") -> None:
    """The hero is dead and waits; no one flies. `dead`: the key of the body that died."""
    checks.eq(s, tag, "Phase", WAIT)
    checks.true(s, tag, "Pending")
    checks.false(s, tag, "Flown")
    checks.false(s, tag, dead)


def _flies(checks: Checks, s: str, tag: str) -> None:
    """The player's bound unit is its Medivac (R-UPG-60, 61)."""
    checks.eq(s, tag, "Phase", ANGEL)
    checks.true(s, tag, "Pending")
    checks.true(s, tag, "Flown")
    checks.true(s, tag, "MedAlive")
    checks.eq(s, tag, "MedType", MEDIVAC)
    checks.eq(s, tag, "MedOwner", 1)
    checks.true(s, tag, "MedBound")
    checks.eq(s, tag, "BoundType", MEDIVAC)
    checks.eq(s, tag, "MedDirect", 1)
    checks.true(s, tag, "Flight")
    checks.false(s, tag, "ToshAlive")
    checks.eq(s, tag, "Failed", 0)


def _back(checks: Checks, s: str, tag: str, body: str = COMMANDER) -> None:
    """The hero is alive and the player's bound unit again (R-UPG-64, R-DROP-6)."""
    checks.eq(s, tag, "Phase", IDLE)
    checks.false(s, tag, "Pending")
    checks.false(s, tag, "Flown")
    checks.eq(s, tag, "BoundType", body)
    checks.true(s, tag, "BoundAlive")
    checks.false(s, tag, "MedBound")


def check_none(checks: Checks) -> None:
    """R-UPG-66: without the upgrade the pod. R-UPG-41, 55: the death ends an aim and a dash."""
    s = "angel_none"
    _raw(
        checks,
        s,
        ("dead", "start", "back"),
        ("aimBefore", "dashBefore", "dashLegsBefore", "aimAfter", "dashAfter", "dashLegsAfter", "throws", "started"),
    )
    checks.true(s, "", "aimBefore")
    checks.true(s, "", "dashBefore")
    checks.true(s, "", "dashLegsBefore")
    checks.false(s, "", "aimAfter")
    checks.false(s, "", "dashAfter")
    checks.false(s, "", "dashLegsAfter")
    checks.eq(s, "", "throws", 0)
    _waits(checks, s, "dead")
    # Negative: no Medivac, no flight.
    checks.false(s, "", "started")
    _waits(checks, s, "start")
    checks.eq(s, "start", "Made", 0)
    checks.eq(s, "start", "Starts", 0)
    checks.false(s, "start", "MedAlive")
    _back(checks, s, "back")
    checks.true(s, "back", "ToshAlive")
    _grew(checks, s, Change(key="Pods", before="dead", after="back"), 1)
    _grew(checks, s, Change(key="Landings", before="dead", after="back"), 1)
    _grew(checks, s, Change(key="Returns", before="dead", after="back"), 1)
    checks.eq(s, "back", "Made", 0)


def check_fly(checks: Checks) -> None:
    """R-UPG-60 to 65: the Medivac, its flight, its heal, a refused drop, the drop, the way home."""
    s = "angel_fly"
    _raw(
        checks,
        s,
        ("t0", "dead", "fly", "switch", "refuse", "drop", "home"),
        (
            "started",
            "hasDrop",
            "hasHeal",
            "hasLoad",
            "climb100",
            "flown100",
            "healEnergy0",
            "healLife1000",
            "healEnergy1",
            "wallFree",
            "refuseOrdered",
            "dropFree",
            "dropOrdered",
            "heroAt100",
            "heroH100",
            "medicAt100",
            "medicAlive",
            "heroHasDrop",
            "orderHome100",
        ),
    )
    checks.eq(s, "t0", "Phase", IDLE)
    checks.eq(s, "t0", "Made", 0)
    _waits(checks, s, "dead")
    # R-UPG-60: the Medivac in place of the pod.
    checks.true(s, "", "started")
    _flies(checks, s, "fly")
    checks.eq(s, "fly", "Made", 1)
    checks.eq(s, "fly", "Starts", 1)
    checks.eq(s, "fly", "Drops", 0)
    checks.true(s, "fly", "BoundFollowed")
    checks.eq(s, "fly", "MedEnergy", ENERGY)
    checks.eq(s, "fly", "MedSpeed100", SPEED)
    _grew(checks, s, Change(key="Pods", before="t0", after="fly"), 0)
    # Its abilities: the drop and the heal, no load (R-UPG-62, 63).
    checks.true(s, "", "hasDrop")
    checks.true(s, "", "hasHeal")
    checks.false(s, "", "hasLoad")
    # Negative (R-DROP-7): no hero switch while the hero waits.
    _flies(checks, s, "switch")
    _grew(checks, s, Change(key="Blocked", before="fly", after="switch"), 1)
    # R-UPG-61: it climbs by the flight keys and flies by a move order.
    checks.gt(s, "", "climb100", 50)
    checks.gt(s, "", "flown100", 300)
    # R-UPG-62: it heals, and the heal takes its energy.
    checks.gt(s, "", "healLife1000", 10000)
    before, after = checks.num(s, "", "healEnergy0"), checks.num(s, "", "healEnergy1")
    checks.report(
        s,
        "the heal takes energy",
        before is not None and after is not None and after < before,
        f"before={before} after={after}",
    )
    # Negative (R-UPG-65): over a building the drop is refused and the hero still waits.
    checks.false(s, "", "wallFree")
    checks.true(s, "", "refuseOrdered")
    _flies(checks, s, "refuse")
    checks.eq(s, "refuse", "Refused", 1)
    checks.eq(s, "refuse", "Drops", 0)
    _grew(checks, s, Change(key="Returns", before="fly", after="refuse"), 0)
    _drop(checks, s)


def _drop(checks: Checks, s: str) -> None:
    """R-UPG-63, 64: the drop, the Medic, the way home."""
    checks.true(s, "", "dropFree")
    checks.true(s, "", "dropOrdered")
    _back(checks, s, "drop")
    checks.true(s, "drop", "ToshAlive")
    checks.eq(s, "drop", "Drops", 1)
    checks.eq(s, "drop", "Refused", 1)
    _grew(checks, s, Change(key="Returns", before="dead", after="drop"), 1)
    _grew(checks, s, Change(key="Level", before="t0", after="drop"), 0)
    checks.lt(s, "", "heroAt100", 50)
    checks.eq(s, "", "heroH100", 0)
    # One Medic, there.
    _grew(checks, s, Change(key="Medics", before="fly", after="drop"), 1)
    checks.true(s, "", "medicAlive")
    checks.between(s, "", "medicAt100", 30, 300)
    # Negative: no pod came, and the hero has no drop ability (R-UPG-17).
    _grew(checks, s, Change(key="Pods", before="t0", after="drop"), 0)
    _grew(checks, s, Change(key="Landings", before="t0", after="drop"), 0)
    checks.false(s, "", "heroHasDrop")
    # The Medivac is no one's body and is on its way home.
    checks.true(s, "drop", "MedAlive")
    checks.eq(s, "drop", "MedDirect", 0)
    order, left = checks.num(s, "", "orderHome100"), checks.num(s, "drop", "MedHome100")
    checks.report(
        s,
        "the Medivac is ordered home",
        (order is not None and 0 <= order <= ORDER_HOME_100) or (left is not None and 0 <= left <= AT_HOME_100),
        f"order to home={order} medivac to home={left}",
    )
    # R-UPG-64: home, and it stays.
    _back(checks, s, "home")
    checks.true(s, "home", "MedAlive")
    checks.eq(s, "home", "MedOwner", 1)
    checks.between(s, "home", "MedHome100", 0, AT_HOME_100)
    checks.false(s, "home", "MedMove")
    checks.between(s, "home", "MedH100", HEIGHT - 10, HEIGHT + 10)
    checks.eq(s, "home", "Drops", 1)


def check_again(checks: Checks) -> None:
    """R-UPG-60, 64: the same Medivac at the next death. O-UPG-31: shot down, the pod."""
    s = "angel_again"
    _raw(
        checks,
        s,
        ("t0", "fly", "lost", "lostStart", "pod", "next", "nextDrop"),
        ("started", "lostStarted", "nextStarted"),
    )
    checks.true(s, "t0", "MedAlive")
    checks.true(s, "", "started")
    _flies(checks, s, "fly")
    _grew(checks, s, Change(key="Made", before="t0", after="fly"), 0)
    _grew(checks, s, Change(key="Starts", before="t0", after="fly"), 1)
    # Shot down in flight: the hero waits, the next reinforcement is the pod.
    _waits(checks, s, "lost")
    checks.false(s, "lost", "MedAlive")
    checks.true(s, "lost", "PodNext")
    _grew(checks, s, Change(key="Lost", before="t0", after="lost"), 1)
    checks.false(s, "", "lostStarted")
    _waits(checks, s, "lostStart")
    checks.false(s, "lostStart", "PodNext")
    _grew(checks, s, Change(key="Made", before="t0", after="lostStart"), 0)
    _back(checks, s, "pod")
    checks.true(s, "pod", "ToshAlive")
    _grew(checks, s, Change(key="Pods", before="t0", after="pod"), 1)
    _grew(checks, s, Change(key="Drops", before="t0", after="pod"), 0)
    # The death after it: a new Medivac, and its drop.
    checks.true(s, "", "nextStarted")
    _flies(checks, s, "next")
    _grew(checks, s, Change(key="Made", before="t0", after="next"), 1)
    _back(checks, s, "nextDrop")
    checks.true(s, "nextDrop", "ToshAlive")
    _grew(checks, s, Change(key="Drops", before="t0", after="nextDrop"), 1)
    _grew(checks, s, Change(key="Pods", before="t0", after="nextDrop"), 1)


def check_body(checks: Checks) -> None:
    """R-UPG-13, R-UPG-67: Kerrigan, a seat with no rank and no seat get the pod or nothing."""
    s = "angel_body"
    _raw(
        checks,
        s,
        ("t0", "dead", "start", "back"),
        ("started", "seat2Started", "noSeatStarted", "seat2Made", "bodyType", "backType"),
    )
    checks.eq(s, "", "bodyType", OTHER_BODY)
    # Kerrigan is the bound body that died.
    _waits(checks, s, "dead", "BoundAlive")
    checks.false(s, "", "started")
    _waits(checks, s, "start", "BoundAlive")
    _grew(checks, s, Change(key="Made", before="t0", after="start"), 0)
    _grew(checks, s, Change(key="Starts", before="t0", after="start"), 0)
    checks.false(s, "", "seat2Started")
    checks.false(s, "", "noSeatStarted")
    checks.eq(s, "", "seat2Made", 0)
    _back(checks, s, "back", OTHER_BODY)
    checks.eq(s, "", "backType", OTHER_BODY)
    _grew(checks, s, Change(key="Pods", before="t0", after="back"), 1)
    _grew(checks, s, Change(key="Drops", before="t0", after="back"), 0)


def check_angel(checks: Checks) -> None:
    check_none(checks)
    check_fly(checks)
    check_again(checks)
    check_body(checks)
