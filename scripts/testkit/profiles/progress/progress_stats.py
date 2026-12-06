"""Progression checks, groups `hero` and `stats`.

The start values of the heroes (R-PROG-1), the percent stats (R-PROG-10 to
14), the pools and their bars (R-PROG-15), the points on a body switched to
(R-PROG-16). Harness: testkit/galaxy/progress/progress_stats.galaxy.
"""

from __future__ import annotations

from functools import partial

from testkit.checks import Change, Checks

from .progress_base import TOL_1000, Scope
from .progress_base import near as _near
from .progress_base import report as _ok
from .progress_base import same as _same

# REQ-PROGRESSION values. The map holds the same in core/constants.galaxy.
HERO_START = 100  # R-PROG-1
STAT_STEP = 0.01  # R-PROG-10: one point, of the data value
REGEN_STEP = 0.001  # R-PROG-11: one point, of the max HP per second
REGEN_BASE_1000 = 1000  # R-PROG-11: 1 HP per second with no point (c_STAT_REGEN_BASE)
STATS = ("max HP", "HP regen", "max energy", "energy regen", "speed")
LIFE, LIFE_REGEN, ENERGY, ENERGY_REGEN, SPEED, RANDOM = range(6)
STAT_COUNT = len(STATS)
RANDOM_POINTS = 40  # stat_random: the points spent at random
POOL_GAIN_MAX_1000 = 60000  # half of 100 plus the 10 points: the most a raised pool may hold
RAISED_MAX_1000 = 90000  # stat_pool: the raised target's max life


# --- hero ---------------------------------------------------------------


def check_hero(checks: Checks) -> None:
    s = "hero_start"
    v = partial(checks.value, s)
    want = HERO_START * 1000
    for k, energy in (
        ("tosh", True),
        ("kerrigan", True),
        ("newTosh", True),
        ("newKerrigan", True),
        ("viking", False),
        ("newViking", False),
        ("newVikingLanded", False),
    ):
        print(
            f"{s} raw {k}: type={v(k, 'Type')} lifeMax={v(k, 'LifeMax1000')} data={v(k, 'LifeMaxData1000')} "
            f"life={v(k, 'Life1000')} energyMax={v(k, 'EnergyMax1000')} energy={v(k, 'Energy1000')} "
            f"regen={v(k, 'LifeRegen1000')}"
        )
        checks.true(s, k, "Valid")
        checks.eq(s, k, "LifeMax1000", want)
        checks.eq(s, k, "LifeMaxData1000", want)
        checks.eq(s, k, "Life1000", want)
        if energy:
            checks.eq(s, k, "EnergyMax1000", want)
            checks.eq(s, k, "Energy1000", want)
    # R-PROG-11: the played hero, as the game made it and before any reset,
    # regenerates the base alone. (It read 2000 in run 20261130-195336: a
    # behavior added 2 HP/s, and this was printed but not checked.)
    checks.between(s, "tosh", "LifeRegen1000", REGEN_BASE_1000 - TOL_1000, REGEN_BASE_1000 + TOL_1000)
    # The data alone gives none: a unit that is no played hero has no regen.
    checks.eq(s, "newTosh", "LifeRegen1000", 0)
    checks.eq(s, "newKerrigan", "LifeRegen1000", 0)
    # Negative: a unit that is no hero keeps its own life.
    _ok(
        checks,
        s,
        "a Marine is not 100",
        v("marine", "LifeMax1000") not in (None, want),
        f"lifeMax={v('marine', 'LifeMax1000')}",
    )


# --- stats --------------------------------------------------------------


def _stat_raw(checks: Checks, s: str, t: str) -> str:
    levels = [checks.num(s, t, f"L{i}") for i in range(6)]
    values = [checks.num(s, t, f"V{i}") for i in range(5)]
    bases = [checks.num(s, t, f"B{i}") for i in range(5)]
    return (
        f"levels={levels} values={values} data={bases} points={checks.value(s, t, 'Points')} "
        f"speedStacks={checks.value(s, t, 'SpeedStacks')}"
    )


def _speed_stacks(checks: Checks, s: str, t: str) -> None:
    """The speed stat is its buff: one stack per point, none with no point (R-PROG-17).

    The speed property (V4, B4) is raw: whether it shows a buff is the
    engine's, not confirmed (O-PROG-27). The travel is measured in the
    `slowwalk stat` group.
    """
    level, stacks = checks.num(s, t, f"L{SPEED}"), checks.num(s, t, "SpeedStacks")
    _ok(
        checks,
        s,
        f"{t} speed stacks are its points",
        level is not None and stacks == level,
        f"level={level} stacks={stacks}",
    )


def _stat_values(checks: Checks, s: str, t: str) -> None:
    """Every stat of the hero is the value of its points (R-PROG-10, 11, 17)."""
    print(f"{s} raw {t}: {_stat_raw(checks, s, t)}")
    life = checks.num(s, t, f"V{LIFE}")
    for i, name in enumerate(STATS):
        if i == SPEED:
            _speed_stacks(checks, s, t)
            continue
        level = checks.num(s, t, f"L{i}")
        got = checks.num(s, t, f"V{i}")
        base = checks.num(s, t, f"B{i}")
        if level is None or base is None or life is None:
            _ok(checks, s, f"{t} {name}", False, "no value")
            continue
        want = (REGEN_BASE_1000 + life * level * REGEN_STEP) if i == LIFE_REGEN else base * (1.0 + level * STAT_STEP)
        # A fixed keeps 1/4096 of a factor: allow that share of the value too.
        tol = TOL_1000 + abs(want) / 2048.0
        _ok(checks, s, f"{t} {name}", _near(got, want, tol), f"level={level} got={got} want={want:.1f} tol={tol:.1f}")


def check_stat_pct(checks: Checks) -> None:
    s = "stat_pct"
    _stat_values(checks, s, "t0")
    for i in range(6):
        checks.eq(s, "t0", f"L{i}", 0)
    checks.between(s, "t0", f"V{LIFE_REGEN}", REGEN_BASE_1000 - TOL_1000, REGEN_BASE_1000 + TOL_1000)
    for i, name in enumerate(STATS):
        t = f"s{i}"
        checks.true(s, t, "Spent")
        checks.eq(s, t, "Pick", i)
        checks.eq(s, t, "Points", 0)
        for j in range(6):
            # Negative: the point went into this stat alone.
            checks.eq(s, t, f"L{j}", 1 if j == i else 0)
        _stat_values(checks, s, t)
        # The speed stat grows in its buff stacks, the others in their property.
        key = "SpeedStacks" if i == SPEED else f"V{i}"
        got, before = checks.num(s, t, key), checks.num(s, "t0", key)
        _ok(
            checks,
            s,
            f"{t} {name} grew",
            got is not None and before is not None and got > before,
            f"{key} before={before} after={got}",
        )
        for j in range(5):
            # Negative: no other stat moved. With a speed point the speed property is raw (O-PROG-27).
            if j != i and not (i == LIFE and j == LIFE_REGEN):
                _same(checks, s, f"{t} {STATS[j]} stayed", checks.num(s, t, f"V{j}"), checks.num(s, "t0", f"V{j}"))
    # R-PROG-10 on the 100 base: one point is 1 HP, 1 energy.
    checks.eq(s, f"s{LIFE}", f"V{LIFE}", 101000)
    checks.eq(s, f"s{ENERGY}", f"V{ENERGY}", 101000)
    # R-PROG-11: the base, and one point is 0.1 % of 100 HP per second.
    checks.between(
        s, f"s{LIFE_REGEN}", f"V{LIFE_REGEN}", REGEN_BASE_1000 + 100 - TOL_1000, REGEN_BASE_1000 + 100 + TOL_1000
    )
    # R-PROG-13: the value column, the value now and the percent.
    # (how the text starts, what else it holds)
    for i, start, parts in (
        (LIFE, "101", ("(+1%)",)),
        (LIFE_REGEN, "1.", ("/s", "(0.1% of max HP)")),
        (ENERGY, "101", ("(+1%)",)),
        (ENERGY_REGEN, "1.", ("/s", "(+1%)")),
        (SPEED, "3.", ("(+1%)",)),
    ):
        text = checks.text(s, f"s{i}", f"Text{i}")
        _ok(
            checks,
            s,
            f"s{i} {STATS[i]} text",
            text is not None and text.startswith(start) and all(part in text for part in parts),
            f"text={text!r} want start={start!r} parts={parts}",
        )
    # Negative: a stat without a point shows +0%.
    text = checks.text(s, f"s{LIFE}", f"Text{ENERGY}")
    _ok(
        checks,
        s,
        "no point shows +0%",
        text is not None and text.startswith("100") and "(+0%)" in text,
        f"text={text!r}",
    )


def check_stat_regen(checks: Checks) -> None:
    s = "stat_regen"
    none = checks.num(s, "", "noneLife1000")
    heal = checks.num(s, "", "healLife1000")
    print(f"{s} raw: noneLife={none} healLife={heal}")
    # No regen point: the engine heals the base alone, 1 HP/s: 2 s from 20,
    # a window of +-1 s. Negative: not the 2 HP/s of the old behavior (4 HP
    # in 2 s is the edge, so the top of the window is below it).
    checks.between(s, "", "noneLife1000", 20000 + 1000, 20000 + 3000)
    _stat_values(checks, s, "regen")
    checks.eq(s, "regen", f"L{LIFE_REGEN}", 50)
    # 50 points: the base and 5 % of 100 HP per second.
    checks.between(s, "regen", f"V{LIFE_REGEN}", 6000 - TOL_1000, 6000 + TOL_1000)
    _stat_values(checks, s, "life")
    checks.eq(s, "life", f"V{LIFE}", 150000)
    # The regen follows the max HP: the base and 5 % of 150.
    checks.between(s, "life", f"V{LIFE_REGEN}", 8500 - 2 * TOL_1000, 8500 + 2 * TOL_1000)
    # The engine heals 8.5 HP/s: 2 s from 20, a window of +-1 s.
    checks.between(s, "", "healLife1000", 20000 + 8500, 20000 + 25500)
    text = checks.text(s, "life", f"Text{LIFE_REGEN}")
    _ok(
        checks,
        s,
        "regen text",
        text is not None and "(5.0% of max HP)" in text and text.startswith("8.5"),
        f"text={text!r}",
    )


def check_stat_nocap(checks: Checks) -> None:
    s = "stat_nocap"
    checks.eq(s, "", "spends", 120)
    _stat_values(checks, s, "t120")
    checks.eq(s, "t120", f"L{LIFE}", 120)
    checks.eq(s, "t120", f"V{LIFE}", 220000)
    checks.eq(s, "t120", "Points", 30)
    text = checks.text(s, "t120", f"Text{LIFE}")
    _ok(
        checks,
        s,
        "120 points text",
        text is not None and text.startswith("220") and "(+120%)" in text,
        f"text={text!r}",
    )
    # Negative: a row that does not exist spends nothing.
    checks.false(s, "", "badLow")
    checks.false(s, "", "badHigh")
    checks.eq(s, "bad", "Points", 30)
    checks.eq(s, "bad", f"V{LIFE}", 220000)
    # Negative: no point, no gain.
    checks.false(s, "", "emptySpent")
    checks.eq(s, "empty", f"L{LIFE}", 120)
    checks.eq(s, "empty", f"V{LIFE}", 220000)


def check_stat_random(checks: Checks) -> None:
    s = "stat_random"
    print(f"{s} raw: picks={checks.value(s, '', 'picks')}")
    checks.eq(s, "", "badSteps", 0)
    read = [checks.whole(s, "t40", f"L{i}") for i in range(STAT_COUNT)]
    levels = [n for n in read if n is not None]
    whole = len(levels) == STAT_COUNT
    _ok(checks, s, "40 points in the five stats", whole and sum(levels) == RANDOM_POINTS, f"levels={read}")
    checks.eq(s, "t40", f"L{RANDOM}", RANDOM_POINTS)
    checks.eq(s, "t40", "Points", 0)
    picked = [n for n in levels if n > 0]
    _ok(checks, s, "more than one stat picked", whole and len(picked) > 1, f"levels={read}")
    _stat_values(checks, s, "t40")
    text = checks.text(s, "t40", f"Text{RANDOM}")
    _ok(checks, s, "random text", text == f"{RANDOM_POINTS} spent", f"text={text!r}")


POOL_ROWS = ("t0", "full", "half", "life", "energy", "top")
POOLS = (("Life", "BarHp", "HP"), ("Energy", "BarNrg", "energy"))
# The fill tint at full life / energy, percent per channel (ui/player_bars).
HP_FULL = (30, 100, 30)
HP_EMPTY_R = 100
NRG_FULL = (20, 60, 100)
TINT_SLACK = 1  # FixedToInt truncates the channel


def _pool_bars(checks: Checks, s: str, t: str) -> None:
    """The HUD bars show the pool of the unit: its value and its max now (R-PROG-15)."""
    v = partial(checks.value, s, t)
    n = partial(checks.num, s, t)
    print(
        f"{s} raw {t}: life={v('Life1000')}/{v('LifeMax1000')} bar={v('BarHpCur')}/{v('BarHpMax')} "
        f"energy={v('Energy1000')}/{v('EnergyMax1000')} bar={v('BarNrgCur')}/{v('BarNrgMax')}"
    )
    for unit_key, bar_key, name in POOLS:
        cur, top = n(f"{unit_key}1000"), n(f"{unit_key}Max1000")
        bar_cur, bar_top = n(f"{bar_key}Cur"), n(f"{bar_key}Max")
        if cur is None or top is None or bar_cur is None or bar_top is None:
            _ok(checks, s, f"{t} {name} bar", False, "no value")
            continue
        _ok(checks, s, f"{t} {name} bar max is the unit's max", bar_top == top // 1000, f"bar={bar_top} unit={top}")
        _ok(checks, s, f"{t} {name} bar value is the unit's value", bar_cur == cur // 1000, f"bar={bar_cur} unit={cur}")
        # Negative: never more in the pool than its max ("101/100").
        _ok(
            checks,
            s,
            f"{t} {name} not above its max",
            cur <= top and bar_cur <= bar_top,
            f"unit={cur}/{top} bar={bar_cur}/{bar_top}",
        )
        # The fill tint follows the remaining share (operator 2026-12-06):
        # life green to red, energy to black.
        share = cur / top
        if bar_key == "BarHp":
            want = (
                round(HP_FULL[0] + (HP_EMPTY_R - HP_FULL[0]) * (1.0 - share)),
                round(HP_FULL[1] * share),
                round(HP_FULL[2] * share),
            )
        else:
            want = (
                round(NRG_FULL[0] * share),
                round(NRG_FULL[1] * share),
                round(NRG_FULL[2] * share),
            )
        for channel, key in zip(want, ("R", "G", "B"), strict=True):
            got = n(f"{bar_key}{key}")
            _ok(
                checks,
                s,
                f"{t} {name} tint {key}",
                got is not None and abs(got - channel) <= TINT_SLACK,
                f"got={got} want={channel}",
            )


def _pool_grew(at: Scope, pool: Change, name: str) -> None:
    """Ten points at half: the max is 110, and the value did not fill it.

    `pool.key` is the pool (Life, Energy). What the engine does to the value
    when the max goes up is raw: it may keep it (50), keep its share (55) or
    add the gain (60). Not more.
    """
    checks, s, t, before, unit_key = at.checks, at.s, pool.after, pool.before, pool.key
    checks.eq(s, t, f"{unit_key}Max1000", 110000)
    got, was = checks.num(s, t, f"{unit_key}1000"), checks.num(s, before, f"{unit_key}1000")
    _ok(
        checks,
        s,
        f"{t} {name}: the value did not drop",
        was is not None and got is not None and got >= was,
        f"before={was} after={got}",
    )
    _ok(
        checks,
        s,
        f"{t} {name}: the points did not fill the pool",
        got is not None and got <= POOL_GAIN_MAX_1000 + TOL_1000,
        f"after={got}",
    )


def check_stat_pool(checks: Checks) -> None:
    """R-PROG-15: a max HP or max energy point raises the pool, and the bars show it."""
    s = "stat_pool"
    for t in POOL_ROWS:
        _pool_bars(checks, s, t)
    checks.eq(s, "t0", "LifeMax1000", 100000)
    checks.eq(s, "t0", "BarHpMax", 100)
    checks.eq(s, "t0", "EnergyMax1000", 100000)
    checks.eq(s, "t0", "BarNrgMax", 100)
    # One point at full life: the pool is 101, and so is the bar's max.
    # (It read 101/100: the bar took the data value. Operator 2026-11-30.)
    checks.eq(s, "full", "LifeMax1000", 101000)
    checks.eq(s, "full", "BarHpMax", 101)
    checks.between(s, "full", "Life1000", 100000, 101000)
    # Negative: the energy pool did not move.
    checks.eq(s, "full", "EnergyMax1000", 100000)
    checks.eq(s, "half", "LifeMax1000", 100000)
    checks.eq(s, "half", "Life1000", 50000)
    checks.eq(s, "half", "Energy1000", 50000)
    _pool_grew(Scope(checks=checks, s=s), Change(key="Life", before="half", after="life"), "HP")
    checks.eq(s, "life", "BarHpMax", 110)
    # Negative: max HP points do nothing to the energy.
    checks.eq(s, "life", "EnergyMax1000", 100000)
    checks.eq(s, "life", "Energy1000", 50000)
    _pool_grew(Scope(checks=checks, s=s), Change(key="Energy", before="life", after="energy"), "energy")
    checks.eq(s, "energy", "BarNrgMax", 110)
    # Negative: max energy points do nothing to the life.
    checks.eq(s, "energy", "LifeMax1000", 110000)
    _same(checks, s, "energy: the life stayed", checks.num(s, "energy", "Life1000"), checks.num(s, "life", "Life1000"))
    # The pool is real: filled, the hero holds 110 of each.
    for key in ("Life1000", "LifeMax1000", "Energy1000", "EnergyMax1000"):
        checks.eq(s, "top", key, 110000)
    for key in ("BarHpCur", "BarHpMax", "BarNrgCur", "BarNrgMax"):
        checks.eq(s, "top", key, 110)

    # The target bar: the target's max now, not its data value.
    v = partial(checks.value, s)
    for t in ("plain", "raised", "hurt"):
        print(
            f"{s} raw target {t}: bar={v(t, 'Cur')}/{v(t, 'Max')} life={v(t, 'Life1000')}/{v(t, 'LifeMax1000')} "
            f"data={v(t, 'LifeMaxData1000')}"
        )
    data = checks.num(s, "plain", "LifeMaxData1000")
    _ok(
        checks,
        s,
        "plain target: the bar max is its data max",
        data is not None
        and 0 < data < RAISED_MAX_1000
        and v("plain", "Max") == data // 1000
        and v("plain", "Cur") == data // 1000,
        f"bar={v('plain', 'Cur')}/{v('plain', 'Max')} data={data}",
    )
    checks.eq(s, "raised", "LifeMax1000", 90000)
    # Negative: the data value did not move, so a bar that reads it stays low.
    _same(checks, s, "raised target: its data max stayed", v("raised", "LifeMaxData1000"), data)
    checks.eq(s, "raised", "Max", 90)
    checks.eq(s, "raised", "Cur", 90)
    checks.eq(s, "hurt", "Max", 90)
    checks.eq(s, "hurt", "Cur", 30)


def check_stat_switch(checks: Checks) -> None:
    """R-PROG-16: the points are the player's; the body it plays holds them."""
    s = "stat_switch"
    v = partial(checks.value, s)
    print(
        f"{s} raw: toshType={v('', 'toshType')} kerriganType={v('', 'kerriganType')} "
        f"switched={v('', 'switched')} back={v('', 'back')}"
    )
    checks.true(s, "", "switched")
    checks.true(s, "", "back")
    _ok(
        checks,
        s,
        "another body",
        v("", "toshType") not in (None, "", v("", "kerriganType")),
        f"tosh={v('', 'toshType')} kerrigan={v('', 'kerriganType')}",
    )
    for t in ("tosh", "kerrigan"):
        _stat_values(checks, s, t)
        for i in (LIFE, LIFE_REGEN, SPEED):
            checks.eq(s, t, f"L{i}", 10)
        checks.eq(s, t, f"V{LIFE}", 110000)
        # The base and 1 % of 110 HP per second.
        checks.between(
            s, t, f"V{LIFE_REGEN}", REGEN_BASE_1000 + 1100 - 2 * TOL_1000, REGEN_BASE_1000 + 1100 + 2 * TOL_1000
        )
        # The speed points are on this body as stacks (R-PROG-17). Property raw (O-PROG-27).
        checks.eq(s, t, "SpeedStacks", 10)
        print(f"{s} raw {t}: speed={v(t, f'V{SPEED}')} data={v(t, f'B{SPEED}')}")
        # Negative: a stat without a point is the data value.
        _same(checks, s, f"{t} max energy is its data value", v(t, f"V{ENERGY}"), v(t, f"B{ENERGY}"))
    _pool_bars(checks, s, "kerriganBar")
    checks.eq(s, "kerriganBar", "BarHpMax", 110)
    # Negative: no points, no gain, on the body played and on the one
    # switched back to (Tosh had 110 when he was left).
    for t in ("cleared", "back"):
        _stat_values(checks, s, t)
        for i in range(5):
            checks.eq(s, t, f"L{i}", 0)
        checks.eq(s, t, f"V{LIFE}", 100000)
        # No stack is left, and no script wrote the speed: it is the data value.
        checks.eq(s, t, "SpeedStacks", 0)
        _same(checks, s, f"{t} speed is its data value", v(t, f"V{SPEED}"), v(t, f"B{SPEED}"))
        checks.between(s, t, f"V{LIFE_REGEN}", REGEN_BASE_1000 - TOL_1000, REGEN_BASE_1000 + TOL_1000)
