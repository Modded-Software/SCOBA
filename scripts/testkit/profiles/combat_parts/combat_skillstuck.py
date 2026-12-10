"""Group `skillstuck`: a targeted skill behind the hero under the no-turn buff.

The operator's move log (2026-12-10) held MindBlast@point first in the queue,
the WASD move behind it, turning suppressed: the hero stood. Each case banks
tags a (before the order), b (one loop after), c (0.5 s), d (1.5 s).
"""

from __future__ import annotations

import math

from testkit.checks import Checks
from testkit.profiles.bank_checks import _report

WALK_LEAST = 1.0  # world units from b to d with W held (speed 3.1: ~4.6)
STILL_MOST = 0.5  # world units from b to d with no key
FIRED_CD_LEAST = 1000  # x1000 s: the skill's cooldown runs after a cast
RAW = ("X1000", "Y1000", "Facing", "SkillOrder", "Orders", "Cd1000", "Energy", "NoTurn")
CASES = ("skill_behind_walk", "skill_behind_still", "skill_behind_turn", "skill_front_still")


def _travel(checks: Checks, section: str, a: str, b: str) -> float | None:
    got = checks.nums(section, [(a, "X1000"), (a, "Y1000"), (b, "X1000"), (b, "Y1000")])
    if got is None:
        return None
    return math.hypot(got[2] - got[0], got[3] - got[1]) / 1000


def _setup(checks: Checks, section: str, no_turn: bool) -> None:
    checks.true(section, "", "abilExists")
    checks.true(section, "", "issued")
    want = 1 if no_turn else 0
    checks.eq(section, "b", "NoTurn", want)


def _fired(checks: Checks, section: str) -> None:
    """The cast ran: its cooldown started; no skill order is left."""
    checks.at_least(section, "d", "Cd1000", FIRED_CD_LEAST)
    checks.false(section, "d", "SkillOrder")


def _walked(checks: Checks, section: str) -> None:
    got = _travel(checks, section, "b", "d")
    ok = got is not None and got >= WALK_LEAST
    _report(checks, f"{section} walks with W held", ok, f"travel={got} least={WALK_LEAST}")
    checks.false(section, "d", "SkillOrder")


def _stood(checks: Checks, section: str) -> None:
    got = _travel(checks, section, "b", "d")
    ok = got is not None and got <= STILL_MOST
    _report(checks, f"{section} no key: no walk", ok, f"travel={got} most={STILL_MOST}")


def check_skill_stuck(checks: Checks) -> None:
    for section in CASES:
        for tag in ("a", "b", "c", "d"):
            checks.raw(section, tag, RAW)
    _setup(checks, "skill_behind_walk", True)
    _walked(checks, "skill_behind_walk")
    _setup(checks, "skill_behind_still", True)
    _fired(checks, "skill_behind_still")
    _stood(checks, "skill_behind_still")
    _setup(checks, "skill_behind_turn", False)
    _fired(checks, "skill_behind_turn")
    _setup(checks, "skill_front_still", True)
    _fired(checks, "skill_front_still")
    _stood(checks, "skill_front_still")
