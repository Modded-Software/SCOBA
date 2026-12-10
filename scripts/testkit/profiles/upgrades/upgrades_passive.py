"""Upgrades checks, group `passive`.

Damage Reduction, Ability Energy Cost Reduction, Ammunition (R-UPG-20 to
22) and the commander rule (R-UPG-13, R-UPG-16). Harness:
testkit/galaxy/upgrades/upgrades_passive.galaxy. Engine state: the life a
hit takes, the energy a cast takes, the engine's level of each upgrade and
the data fields it holds for a player. All values are x 1000.
"""

from __future__ import annotations

from testkit.checks import Checks

from .upgrades_base import (
    COMMANDER,
    HERO_ROWS,
    OTHER_BODY,
    ROW_AMMO,
    ROW_ARMOR,
    ROW_ENERGY,
    ranks_word,
    raw_keys,
    state_raw,
    words,
)

STEP = 50  # 5 % a rank, of 1000 (R-UPG-20, R-UPG-21)
SKILL = "VoodooShield"  # c_UGP_SKILL
SKILL_COST = 15000  # row 1 (R-PROG-80)
ENERGY_SKILLS = 24  # every skill costs energy (R-PROG-80; UpgradeData.xml SCOBAUpgEnergy)
SHOT_LOW, SHOT_HIGH = 1000, 4000  # Tosh's shot at rank 0: 1 to 4 (R-UPG-22)
MEAN_SLACK = 800  # the mean of 40 shots of a 4-wide spread
ARMOR_KEYS = ("Tech", "Fraction", "Fraction2", "Buff", "Loss")
SHOT_KEYS = ("Shots", "Min", "Max", "Sum", "Tech", "Amount", "Amount2")
COST_SLACK = 2  # a skill cost against the data cost less its rank
FRACTION_SLACK = 3  # the damage fraction, of 1000
LOSS_SLACK_MIN = 200  # a hit's loss: at least this much slack
LOSS_SLACK_REL = 0.03  # or 3 % of the rank-0 loss
CAST_SLACK = 400  # two loops of energy regen


def _costs(checks: Checks, s: str, tag: str, key: str) -> dict[str, int]:
    """A banked "name:cost" list as a dict. A skill with no cost entry is
    banked as "name:none" and is left out."""
    out: dict[str, int] = {}
    for word in words(checks, s, tag, key):
        name, _, cost = word.partition(":")
        if cost.lstrip("-").isdigit():
            out[name] = int(cost)
    return out


def _wrong_costs(costs: dict[str, int], data: dict[str, int], rank: int) -> dict[str, tuple[int | None, float | None]]:
    """The skills whose cost at a rank is not the data cost less 5 % a rank, as (got, want).
    A skill with no cost in the data must have none at every rank."""
    wrong: dict[str, tuple[int | None, float | None]] = {}
    for name, cost in data.items():
        want = cost * (1000 - STEP * rank) / 1000
        got = costs.get(name)
        if got is None or abs(got - want) > COST_SLACK:
            wrong[name] = (got, want)
    for name, cost in costs.items():
        if name not in data:
            wrong[name] = (cost, None)
    return wrong


def _mean(checks: Checks, s: str, tag: str) -> float | None:
    """The mean shot; None when the sum or the count is missing, or no shot landed."""
    total, shots = checks.num(s, tag, "Sum"), checks.num(s, tag, "Shots")
    return None if shots is None or shots == 0 or total is None else total / shots


def check_armor(checks: Checks) -> None:
    """R-UPG-20: each rank takes 5 % off a hit on Tosh; a rank taken away gives it back."""
    s = "passive_armor"
    top = HERO_ROWS[ROW_ARMOR][1]
    steps = [*((f"r{rank}", rank) for rank in range(top + 1)), ("down3", 3), ("down0", 0)]
    for tag, _rank in steps:
        raw_keys(checks, s, tag, ARMOR_KEYS)
    base = checks.num(s, "r0", "Loss")
    checks.gt(s, "r0", "Loss", 0)
    for tag, rank in steps:
        checks.eq(s, tag, "Tech", rank)
        checks.eq(s, tag, "Buff", 1)
        checks.between(s, tag, "Fraction", 1000 - STEP * rank - FRACTION_SLACK, 1000 - STEP * rank + FRACTION_SLACK)
        # Negative: the field of player 2 never moves.
        checks.eq(s, tag, "Fraction2", 1000)
        loss = checks.num(s, tag, "Loss")
        if base is None:
            continue  # the r0 Loss check above failed already; no rank has a base to compare
        want = base * (1000 - STEP * rank) / 1000
        slack = max(LOSS_SLACK_MIN, base * LOSS_SLACK_REL)
        ok = loss is not None and abs(loss - want) <= slack
        checks.report(s, f"{tag} loss", ok, f"got={loss} want={want:.0f}+-{slack:.0f}")
    for rank in range(1, top + 1):
        checks.decrease(s, f"r{rank - 1}", f"r{rank}", "Loss")


def check_ammo(checks: Checks) -> None:
    """R-UPG-22: each rank adds 1 to the base damage of Tosh's shot, up to the last rank."""
    s = "passive_ammo"
    top = HERO_ROWS[ROW_AMMO][1]
    steps = (("r0", 0), ("r1", 1), ("r7", 7), ("rTop", top))
    for tag, _rank in steps:
        raw_keys(checks, s, tag, SHOT_KEYS)
    checks.eq(s, "", "top", top)
    base = _mean(checks, s, "r0")
    for tag, rank in steps:
        checks.eq(s, tag, "Tech", rank)
        checks.between(s, tag, "Min", SHOT_LOW + 1000 * rank - 10, SHOT_HIGH + 1000 * rank + 10)
        checks.between(s, tag, "Max", SHOT_LOW + 1000 * rank - 10, SHOT_HIGH + 1000 * rank + 10)
        mean = _mean(checks, s, tag)
        want = None if base is None else base + 1000 * rank
        checks.report(
            s,
            f"{tag} mean shot",
            mean is not None and want is not None and abs(mean - want) <= MEAN_SLACK,
            f"got={mean} want={want}+-{MEAN_SLACK}",
        )
        # Negative: the amount of player 2 stays the data's.
        checks.eq(s, tag, "Amount2", checks.value(s, "r0", "Amount"))


def check_energy(checks: Checks) -> None:
    """R-UPG-21: each rank takes 5 % of the data cost off every skill's energy cost."""
    s = "passive_energy"
    for tag in ("r0", "r1", "r7", "back0"):
        raw_keys(checks, s, tag, ("Ordered", "Spent", "Regen", "Tech", "Costs"))
    checks.gt(s, "", "skillRow", -1)
    data = _costs(checks, s, "r0", "Costs")
    paid = [name for name, cost in data.items() if cost > 0]
    checks.report(s, "skills with an energy cost", len(paid) == ENERGY_SKILLS, f"got={len(paid)}: {sorted(paid)}")
    checks.report(s, "the cast skill's data cost", data.get(SKILL) == SKILL_COST, f"got={data.get(SKILL)}")
    for tag, rank in (("r0", 0), ("r1", 1), ("r7", 7), ("back0", 0)):
        checks.eq(s, tag, "Tech", rank)
        wrong = _wrong_costs(_costs(checks, s, tag, "Costs"), data, rank)
        checks.report(s, f"{tag} every skill cost", bool(data) and not wrong, f"wrong={wrong}")
        # Negative: the costs of player 2 stay the data's.
        checks.report(s, f"{tag} player 2 costs", _costs(checks, s, tag, "Costs2") == data, "the data's")
        # One cast takes the cost. The slack is two loops of energy regen.
        checks.true(s, tag, "Ordered")
        want = SKILL_COST * (1000 - STEP * rank) / 1000
        spent = checks.num(s, tag, "Spent")
        checks.report(
            s,
            f"{tag} cast",
            spent is not None and abs(spent - want) <= CAST_SLACK,
            f"got={spent} want={want:.0f}+-{CAST_SLACK}",
        )


def check_body(checks: Checks) -> None:
    """R-UPG-13, R-UPG-16: on Kerrigan the ranks stay bought and nothing acts."""
    s = "passive_body"
    state_raw(checks, s, ("k7", "t7"))
    for tag in ("k0", "k7"):
        raw_keys(checks, s, tag, (*SHOT_KEYS, "Loss", "Buff"))
    bought = {ROW_ARMOR: 7, ROW_ENERGY: 7, ROW_AMMO: 7}
    checks.eq(s, "", "bodyType", OTHER_BODY)
    checks.eq(s, "k7", "Ranks", ranks_word(bought))
    checks.eq(s, "k7", "RanksOn", ranks_word({}))
    for key in ("TechArmor", "TechEnergy", "TechAmmo"):
        checks.eq(s, "k7", key, 0)
    checks.eq(s, "", "k7Buff", 0)
    before, after = checks.num(s, "", "k0Loss"), checks.num(s, "", "k7Loss")
    checks.gt(s, "", "k0Loss", 0)
    checks.report(
        s,
        "a hit on Kerrigan is as before",
        before is not None and after is not None and abs(after - before) <= LOSS_SLACK_MIN,
        f"rank 0: {before} rank 7: {after}",
    )
    a, b = _mean(checks, s, "k0"), _mean(checks, s, "k7")
    checks.report(
        s,
        "Tosh's shot is as before",
        a is not None and b is not None and abs(b - a) <= MEAN_SLACK,
        f"rank 0: {a} rank 7: {b}",
    )
    checks.lt(s, "k7", "Max", SHOT_HIGH + 11)
    checks.report(
        s,
        "the skill cost is the data's",
        _costs(checks, s, "", "k7Costs").get(SKILL) == SKILL_COST,
        f"got={_costs(checks, s, '', 'k7Costs').get(SKILL)}",
    )
    # Back on Tosh: the ranks act again.
    checks.eq(s, "", "backType", COMMANDER)
    checks.eq(s, "t7", "RanksOn", ranks_word(bought))
    for key in ("TechArmor", "TechEnergy", "TechAmmo"):
        checks.eq(s, "t7", key, 7)
    lower = SKILL_COST * (1000 - STEP * 7) // 1000
    checks.report(
        s,
        "the skill cost is lower again",
        _costs(checks, s, "", "t7Costs").get(SKILL) == lower,
        f"got={_costs(checks, s, '', 't7Costs').get(SKILL)} want={lower}",
    )
    checks.eq(s, "t7", "TechMissing", 0)


def check_passive(checks: Checks) -> None:
    check_armor(checks)
    check_ammo(checks)
    check_energy(checks)
    check_body(checks)
