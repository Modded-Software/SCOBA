"""Base AI macro: melee map and live game checks (REQ-BASE-AI 3.5, 3.6;
SPEC-BASE-AI A11-A13, R-BASE-33, 34).

Raw values first, so a failure shows what the stock melee scripts read.
"""

from __future__ import annotations

from testkit.checks import Checks

from .baseai_common import _ok

MELEE_KEYS = (
    "StartLoc100",
    "GroundStartLocs",
    "TotalStartLocs",
    "NumEnemies",
    "NumAllies",
    "NumTeams",
    "EnemyBuildings",
    "OpeningType",
    "BuildIndex",
    "MainState",
    "AttackState",
    "WaveMain",
    "WaveAttack",
    "WaveAttackState",
    "TownStates",
    "MineralsLeft",
    "NearbyOpen",
    "NextTownSlot",
    "SupplyUsed",
    "SupplyLost",
    "UnitsLost",
    "AttackEntries",
    "LostTypes",
    "LostHalls",
    "HallTries",
    "HallTypes",
    "HallLegOpen",
    "Town1At",
    "Town1Place",
)
START_TOL_100 = 400  # hall centre within 4 of its start location
ATTACK_STATE = 3  # e_attackState_Attack (core meleeai.galaxy)
WAVE_ATTACK = 4  # c_waveStateAttack (core ai.galaxy)
ATTACKERS_MIN = 4  # R-BASE-34: owners in attack state by the end
REPEAT_ATTACKS = 2  # R-BASE-34: one owner enters attack state this often
XY_PARTS = 2
# Raw seat keys (baseai_live gf_BaLiveSeatWatch).
SEAT_KEYS = ("Type", "Race", "UnitsMax", "InWaveMax", "IdleMax", "HomeMax", "Abils", "WaveAt", "Units")


def _xy(raw: str | None) -> tuple[int, int] | None:
    """ "x,y" in hundredths; None for a missing or "null" bank value."""
    parts = str(raw).split(",")
    if len(parts) != XY_PARTS or not all(p.lstrip("-").isdigit() for p in parts):
        return None
    return int(parts[0]), int(parts[1])


def check_growth(checks: Checks, s: str, k: str, tags: tuple[str, ...]) -> None:
    """R-BASE-33: supply used plus supply lost grows within every two
    minutes. Losses do not lower it, so a flat line after a loss means the
    owner did not replace what it lost. Window wider than any build time."""
    used = [checks.num(s, k + t, "SupplyUsed") for t in tags]
    lost = [checks.num(s, k + t, "SupplyLost") for t in tags]
    name = f"{k} supply used + lost grows within 2 min"
    if None in used or None in lost:
        _ok(checks, s, name, False, f"a value is missing: used={used} lost={lost}")
        return
    made = [u + v for u, v in zip(used, lost, strict=True) if u is not None and v is not None]
    # From the second sample on: a sample whose next two stay at or below it is a stall.
    stalls = [tags[i + 2] for i in range(1, len(made) - 2) if max(made[i + 1], made[i + 2]) <= made[i]]
    _ok(checks, s, name, not stalls, f"used={used} lost={lost} stalls at={stalls}")


def check_melee(checks: Checks, owners: tuple[int, ...], tags: tuple[str, ...]) -> None:
    s = "ba_macro"
    end = tags[-1]
    attackers: list[int] = []
    repeats: list[int] = []
    losers: list[int] = []
    for p in owners:
        for t in tags:
            checks.raw(s, f"p{p}{t}", MELEE_KEYS)
    for p in owners:
        k = f"p{p}"
        start = _xy(checks.text(s, k + "t1", "StartLoc100"))
        hall = _xy(checks.text(s, k, "HallAt100"))
        near = (
            start is not None
            and hall is not None
            and max(abs(start[0] - hall[0]), abs(start[1] - hall[1])) <= START_TOL_100
        )
        _ok(checks, s, f"{k} hall at its start location", near, f"start={start} hall={hall}")
        # A12: ground start locations seen, so no forced air opening (F20).
        checks.gt(s, k + "t1", "GroundStartLocs", 0)
        # A13: the other team is the enemy.
        checks.gt(s, k + "t1", "NumEnemies", 0)
        if any(
            checks.num(s, f"{k}{t}", "WaveAttackState") == WAVE_ATTACK
            or checks.num(s, f"{k}{t}", "AttackState") == ATTACK_STATE
            for t in tags
        ):
            attackers.append(p)
        entries = checks.need_num(s, k + end, "AttackEntries")
        if entries is not None and entries >= REPEAT_ATTACKS:
            repeats.append(p)
        lost_units = checks.need_num(s, k + end, "UnitsLost")
        if lost_units is not None and lost_units > 0:
            losers.append(p)
    _ok(
        checks,
        s,
        f"at least {ATTACKERS_MIN} owners attacked by {end}",
        len(attackers) >= ATTACKERS_MIN,
        f"attackers={attackers}",
    )
    _ok(checks, s, f"an owner attacked {REPEAT_ATTACKS} times by {end}", bool(repeats), f"repeats={repeats}")
    # The loss counter works: an owner that attacked lost units (a fight costs units).
    _ok(
        checks,
        s,
        "an attacker lost units (losses counted)",
        bool(set(attackers) & set(losers)),
        f"attackers={attackers} lost={losers}",
    )
    # Raw (operator 2026-11-19: ally lane units retreat and hold): the seat
    # wave units, maxima up to each minute (baseai_live gf_BaLiveSeatWatch).
    for t in tags[1:]:
        for seat in (1, 2, 3):
            checks.raw(f"ba_seats_{t}", f"seat{seat}", SEAT_KEYS)
