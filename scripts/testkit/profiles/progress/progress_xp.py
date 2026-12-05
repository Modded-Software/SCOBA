"""Progression checks, group `xp`.

The cost of a level (R-PROG-9), kill XP by damage and distance (R-PROG-5 to 7)
and heal XP (R-PROG-8).
Harness: testkit/galaxy/progress/progress_xp.galaxy.
"""

from __future__ import annotations

from functools import partial

from testkit.checks import Checks

from .progress_base import TOL_1000
from .progress_base import ints as _ints
from .progress_base import near as _near
from .progress_base import report as _ok
from .progress_base import strays as _strays

# REQ-PROGRESSION values. The map holds the same in core/constants.galaxy.
XP_MULT = 1.0  # R-PROG-5 (c_XP_DAMAGE_MULT)
XP_DIVISOR = 8.0  # R-PROG-5, R-PROG-8 (c_XP_BASE_DIVISOR)
XP_LIFE = 400  # c_PG_XP_LIFE: the life of the XP victims
XP_FLOOR_LIFE = 35  # xp_floor: a victim whose far award is below 1
XP_FULL_R = 20.0  # R-PROG-6
XP_FAR_R = 80.0
XP_FAR_FLOOR = 0.1
XP_LEVEL_STEP = 300  # R-PROG-9 (c_XP_LEVEL_STEP)
XP_TOP_LEVEL = 30
XP_TO_TOP = 130500  # R-PROG-9: levels 1 to 29, each level x 300
OLD_COST_DIFFERS = 3  # the first level whose old cost is not the new one
# gf_PgXpCurve, tag: (level, XP left) after the award.
CURVE_STEPS = {
    "short1": (1, 299),
    "full1": (2, 0),
    "short29": (29, 8699),
    "full29": (30, 0),
    "all": (30, 0),
    "allShort": (29, 8699),
}


def xp_factor(dist: float) -> float:
    """R-PROG-6."""
    if dist <= XP_FULL_R:
        return 1.0
    if dist >= XP_FAR_R:
        return XP_FAR_FLOOR
    return 1.0 - (1.0 - XP_FAR_FLOOR) * (dist - XP_FULL_R) / (XP_FAR_R - XP_FULL_R)


def kill_xp(damage: float, factor: float) -> int:
    """gf_XpDeathAward: damage x 1 x factor / 8, cut to a whole, at least 1 (R-PROG-5, 7)."""
    return max(int(damage * XP_MULT * factor / XP_DIVISOR), 1)


def heal_xp(amounts: list[float], carry: float = 0.0) -> tuple[list[int], float]:
    """gf_XpHealAward over a row of heals: (the XP of each, the part kept).

    The whole HP of a heal / 8; the part below 1 XP waits for the next heal
    (R-PROG-8). No heal, or a heal below 0, pays nothing and keeps nothing.
    """
    out = []
    for amount in amounts:
        if amount <= 0:
            out.append(0)
            continue
        carry += int(amount) / XP_DIVISOR
        out.append(int(carry))
        carry -= int(carry)
    return out, carry


# --- XP -----------------------------------------------------------------


def _xp(checks: Checks, s: str) -> tuple[int, float, float]:
    """One kill: the award is damage x 1 x the distance factor / 8.

    The "kill" row is taken at the victim's own death. The t1 row is half a
    second later: a stray death in between adds XP to it, so it is raw only.
    """
    v = partial(checks.value, s)
    award = checks.whole(s, "kill", "Award")
    damage, dist, factor = (checks.num(s, "kill", key) for key in ("Damage100", "Dist100", "Factor1000"))
    print(
        f"{s} raw: award={award} damage100={damage} dist100={dist} factor1000={factor} "
        f"victimLife1000={v('', 'victimLife1000')} "
        f"realDist100={v('', 'realDist100')} xp {v('t0', 'Xp')}->{v('kill', 'Xp')}->{v('t1', 'Xp')} "
        f"level {v('t0', 'Level')}->{v('t1', 'Level')}"
    )
    _strays(checks, s)
    checks.true(s, "", "dead")
    checks.true(s, "", "killSeen")
    checks.eq(s, "t0", "Xp", 0)
    checks.eq(s, "t1", "Level", v("t0", "Level"))
    if award is None or damage is None or dist is None or factor is None:
        _ok(checks, s, "award recorded", False, "no value")
        return 0, 0.0, 0.0
    checks.gt(s, "kill", "Damage100", 0)
    # The XP of the player grew by the award, at the death.
    checks.eq(s, "kill", "Xp", award)
    # Negative: the XP does not shrink after it.
    checks.gt(s, "t1", "Xp", award - 1)
    want_factor = xp_factor(dist / 100.0)
    _ok(
        checks,
        s,
        "distance factor",
        _near(factor, want_factor * 1000.0, 15),
        f"dist={dist / 100.0:.2f} got={factor} want={want_factor * 1000.0:.0f}",
    )
    want = kill_xp(damage / 100.0, factor / 1000.0)
    _ok(checks, s, "award = damage x 1 x factor / 8", abs(award - want) <= 1, f"got={award} want={want}")
    return award, damage / 100.0, factor / 1000.0


def check_xp_heal(checks: Checks) -> None:
    """R-PROG-8: a heal pays its whole HP / 8, the rest waits for the next heal."""
    s = "xp_heal"
    v = partial(checks.value, s, "")
    amounts = [8.0, 4.0, 4.0, 100.0, 4.0, 7.9, 1.0]  # gf_PgXpHeal
    want, carry = heal_xp(amounts)
    got = _ints(v("steps"))
    print(
        f"{s} raw: steps={v('steps')} carry1000={v('carry1000')} sum800={v('sum800')} sum300={v('sum300')} "
        f"sumSmall={v('sumSmall')} zero={v('zero')} below={v('below')} noHero={v('noHero')} "
        f"carryEnd1000={v('carryEnd1000')}"
    )
    _ok(checks, s, "each heal: whole HP / 8, with the part kept", got == want, f"got={got} want={want}")
    _ok(
        checks,
        s,
        "the part kept after them",
        _near(checks.num(s, "", "carry1000"), carry * 1000.0, TOL_1000),
        f"got={v('carry1000')} want={carry * 1000.0:.0f}",
    )
    # 800 HP in 100 heals: 100 XP. Negative: not the 800 of before.
    checks.eq(s, "", "sum800", 100)
    # 300 HP in heals of 3: 37 XP, and a half kept. Cut per heal it would be 0.
    more, _ = heal_xp([3.0] * 100, carry)
    checks.eq(s, "", "sum300", sum(more))
    # Negative: heals below 1 HP pay nothing; no heal, a heal below 0 and a
    # player that is no hero player pay nothing and keep nothing.
    checks.eq(s, "", "sumSmall", 0)
    checks.eq(s, "", "zero", 0)
    checks.eq(s, "", "below", 0)
    checks.eq(s, "", "noHero", 0)
    checks.eq(s, "", "carryEnd1000", 0)


def level_cost(level: int) -> int:
    """gf_XpLevelCost: the step from a level to the next (R-PROG-9)."""
    return level * XP_LEVEL_STEP


def old_level_cost(level: int) -> int:
    """The cost before R-PROG-9. Equal to the new one at levels 1 and 2 only."""
    return level * 298 + (1 << level)


def check_xp_curve(checks: Checks) -> None:
    """R-PROG-9: a level costs level x 300; level 30 is 130,500 XP in all."""
    s = "xp_curve"
    v = partial(checks.value, s)
    costs = _ints(v("", "costs"))
    print(
        f"{s} raw: step={v('', 'step')} sumTo30={v('', 'sumTo30')} costs={v('', 'costs')} "
        + " ".join(f"{t}={v(t, 'Level')}/{v(t, 'Xp')}" for t in CURVE_STEPS)
    )
    checks.eq(s, "", "step", XP_LEVEL_STEP)
    want = [level_cost(level) for level in range(1, XP_TOP_LEVEL + 1)]
    _ok(checks, s, "gf_XpLevelCost is level x 300 at levels 1 to 30", costs == want, f"got={costs} want={want}")
    # Negative: from level 3 on, no cost is the one of before.
    old = [
        level
        for level, cost in enumerate(costs, start=1)
        if level >= OLD_COST_DIFFERS and cost == old_level_cost(level)
    ]
    _ok(
        checks,
        s,
        "no cost from level 3 on is the old one",
        len(costs) == XP_TOP_LEVEL and not old,
        f"levels with the old cost={old} read={len(costs)}",
    )
    checks.eq(s, "", "sumTo30", XP_TO_TOP)
    # The award. Negative: one XP short of the cost gives no level.
    for tag, (level, xp) in CURVE_STEPS.items():
        checks.eq(s, tag, "Level", level)
        checks.eq(s, tag, "Xp", xp)


def check_xp(checks: Checks) -> None:
    check_xp_curve(checks)
    near, near_damage, _ = _xp(checks, "xp_near")
    mid, mid_damage, _ = _xp(checks, "xp_mid")
    far, far_damage, _ = _xp(checks, "xp_far")
    floor, floor_damage, floor_factor = _xp(checks, "xp_floor")
    checks.between("xp_near", "kill", "Dist100", 500, 1500)
    checks.eq("xp_near", "kill", "Factor1000", 1000)
    checks.between("xp_mid", "kill", "Dist100", 4500, 5500)
    checks.between("xp_mid", "kill", "Factor1000", 450, 650)
    checks.between("xp_far", "kill", "Dist100", 9500, 10500)
    checks.between("xp_far", "kill", "Factor1000", 95, 105)
    s = "xp"
    # R-PROG-5: the damage / 8, near: 400 damage is 50 XP.
    _ok(
        checks,
        s,
        "the victims had 400 life, all of it damage",
        near_damage == XP_LIFE,
        f"damage={near_damage} want={XP_LIFE}",
    )
    _ok(
        checks,
        s,
        "near: damage x 1 / 8",
        near_damage > 0 and near == kill_xp(near_damage, 1.0),
        f"award={near} damage={near_damage} want={kill_xp(near_damage, 1.0)}",
    )
    # Negative: not the multiplier 2 of before, and not without the divisor.
    _ok(
        checks,
        s,
        "near is not the old award",
        near_damage > 0 and near < near_damage * 0.2,
        f"award={near} old={near_damage * 2.0:.0f}",
    )
    _ok(
        checks,
        s,
        "same damage in all three",
        near_damage == mid_damage == far_damage,
        f"near={near_damage} mid={mid_damage} far={far_damage}",
    )
    _ok(checks, s, "mid below near, far below mid", near > mid > far, f"near={near} mid={mid} far={far}")
    # R-PROG-6: far is cut hard. R-PROG-7 (negative): it is not removed.
    _ok(checks, s, "far at most 15 % of near", far <= near * 0.15, f"near={near} far={far}")
    _ok(checks, s, "far XP is not 0", far > 0, f"far={far}")
    # R-PROG-7: 35 damage far away is 0.44 XP by the formula; the award is 1.
    raw = floor_damage * XP_MULT * floor_factor / XP_DIVISOR
    _ok(
        checks,
        s,
        "floor: the formula is below 1",
        floor_damage == XP_FLOOR_LIFE and 0 < raw < 1,
        f"damage={floor_damage} factor={floor_factor} formula={raw:.3f}",
    )
    _ok(checks, s, "floor: the award is 1, not 0", floor == 1, f"award={floor}")
    check_xp_heal(checks)
