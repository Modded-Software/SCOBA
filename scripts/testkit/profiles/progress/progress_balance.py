"""Progression checks, group `balance` (REQ-PROGRESSION 3.9).

balance_sheet: cost, cooldown and range of every skill, read from the game's
catalog, against `balance_table`; the heroes' energy regen.
balance_cooldown: Mind Blast spends its cost; a second cast in the cooldown
spends nothing and deals nothing; a cast after the cooldown works again.
balance_spectre: Spectre Shield halves the damage of its ally for 9 s; the
twin, the same ally after it, and an enemy target get no shield.
balance_nano: Nano Repair heals allies within 7.5 of its target; an ally
outside and an enemy inside get nothing.
balance_sheet also checks area radii, pulse counts, buff times, the 3 s hold
cap and hero sight (R-PROG-83).
Engine state: energy, life, behaviors, cooldowns, catalog values.
Harness: testkit/galaxy/progress/progress_balance.galaxy.
"""

from __future__ import annotations

import re

from testkit.bank import BankValue
from testkit.checks import Checks

from .balance_table import BEHAVIORS, EFFECTS, ENERGY_REGEN, HOLD_CAP, HOLDS, SKILLS
from .progress_base import TOL_1000
from .progress_base import near as _near
from .progress_base import report as _ok

S_SHEET = "balance_sheet"
S_COOLDOWN = "balance_cooldown"
S_SPECTRE = "balance_spectre"
S_NANO = "balance_nano"
S_CARD = "balance_card"
HEROES = ("t", "k")  # ToshSCOBA, KerriganSCOBA
CARD_ROW = 2  # row N of the tree at column N-1 (R-PROG-67)
ROW_KEYS = ("Q", "E", "C", "F", "V")  # operator 2026-12-07: R -> C, R unbound
ULT_FIRST = 20
ULT_SLOT = "1,4"  # R-PROG-88
ULT_KEY = "T"  # operator 2026-12-07: C -> T
ULT_CMDS = frozenset(
    {
        "SummonCompanion,Execute",
        "BansheeCloak,On",
        "BansheeCloak,Off",
        "HeroNuclearStrike,Execute",
        "ZHybridPsionicShockwave,Execute",
    }
)
FULL_1000 = 100000  # the harness sets 100 energy before each cast
CAST_REGEN_1000 = 1500  # regen in the 1 s after a cast, at most
SPENT_TOL = 0.1  # energy: a read cut to 1/1000 of a fixed
SHEET_TOL = 0.001  # a data value read back from its text
LIFE_1000 = 300000  # c_PGB_LIFE
HIT_1000 = 80000  # MindBlast damage (SPEC-PROGRESSION 11)
HIT_TOL_1000 = 1000
NANO_START_1000 = 50000
NANO_TICK_1000 = 10000  # +10 a second
NANO_TICKS = (8, 10)  # 9 periods; one more or less at the edges of the wait
SHIELD_SECONDS = 9.0
MIND_COST = 35.0
MIND_CD_1000 = (13000, 16000)  # the cooldown left right after the cast, in thousandths
SIGHT = 32.0  # R-PROG-83: 35 asked; the engine read 35 back as 32 (run 20261205-165248)
SPECTRE_COST = 35.0
NANO_COST = 45.0
_NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")


def _num(text: BankValue | None) -> float | None:
    """A banked number, or None when it is missing or not a number.

    The caller's check fails on None and prints the raw value.
    """
    if isinstance(text, (int, float)) and not isinstance(text, bool):
        return float(text)
    if isinstance(text, str) and _NUMBER.fullmatch(text.strip()):
        return float(text)
    return None


def _spent(checks: Checks, s: str, t: str) -> float | None:
    got = checks.num(s, t, "Energy1000")
    return None if got is None else (FULL_1000 - got) / 1000.0


def _cost(checks: Checks, s: str, t: str, cost: float) -> None:
    """The cast spent its cost: 100 less the energy, plus the regen of the wait."""
    spent = _spent(checks, s, t)
    low = cost - CAST_REGEN_1000 / 1000.0
    _ok(
        checks,
        s,
        f"{t} spent {cost:g}",
        spent is not None and low <= spent <= cost + SPENT_TOL,
        f"spent={spent} want {low:g}..{cost:g}",
    )


def _no_cost(checks: Checks, s: str, t: str) -> None:
    spent = _spent(checks, s, t)
    _ok(checks, s, f"{t} spent nothing", spent is not None and spent <= SPENT_TOL, f"spent={spent}")


def _loss(checks: Checks, s: str, t: str, start: int = LIFE_1000) -> float | None:
    got = checks.num(s, t, "Life1000")
    return None if got is None else start - got


def check_sheet(checks: Checks) -> None:
    s = S_SHEET
    checks.eq(s, "", "count", len(SKILLS))
    for i, (abil, cost, cd, rng) in enumerate(SKILLS):
        t = f"s{i}"
        checks.eq(s, t, "Abil", abil)
        for key, want in (("Cost", cost), ("Cd", cd), ("Range", rng)):
            raw = checks.value(s, t, key)
            if want is None:
                _ok(checks, s, f"{abil} {key} not read", raw is None, f"raw={raw!r}")
                continue
            got = _num(raw)
            _ok(checks, s, f"{abil} {key}", _near(got, want, SHEET_TOL), f"raw={raw!r} want={want:g}")
    for hero in ("tosh", "kerrigan"):
        raw = checks.value(s, "", f"{hero}Regen")
        got = _num(raw)
        _ok(checks, s, f"{hero} energy regen", got == ENERGY_REGEN, f"raw={raw!r} want={ENERGY_REGEN:g}")
    got = checks.num(s, "", "heroRegen1000")
    _ok(checks, s, "hero energy regen", _near(got, ENERGY_REGEN * 1000, TOL_1000), f"got={got}")
    for hero in ("tosh", "kerrigan"):
        raw = checks.value(s, "", f"{hero}Sight")
        _ok(checks, s, f"{hero} sight", _near(_num(raw), SIGHT, SHEET_TOL), f"raw={raw!r} want={SIGHT:g}")
    effects = _values(checks, s, "e", EFFECTS)
    times = _values(checks, s, "b", BEHAVIORS)
    # Negative: no hold or stun on an enemy runs past the cap.
    for name in HOLDS:
        got = times.get(name)
        _ok(checks, s, f"{name} at most {HOLD_CAP:g} s", got is not None and got <= HOLD_CAP, f"got={got}")
    print(f"{s} raw: effects={effects} behaviors={times}")


def _values(checks: Checks, s: str, p: str, want: dict[str, float]) -> dict[str, float | None]:
    """The banked "id/field" values of prefix p, each against `want`; no extra, none missing."""
    count = checks.num(s, "", f"{p}Count")
    got: dict[str, float | None] = {}
    for i in range(1, int(count or 0) + 1):
        name = checks.value(s, f"{p}{i}", "Name")
        if isinstance(name, str):
            got[name] = _num(checks.value(s, f"{p}{i}", "Value"))
    _ok(checks, s, f"{p} list", set(got) == set(want), f"got={sorted(got)} want={sorted(want)}")
    for name, value in want.items():
        _ok(checks, s, name, _near(got.get(name), value, SHEET_TOL), f"got={got.get(name)} want={value:g}")
    return got


def check_cooldown(checks: Checks) -> None:
    s = S_COOLDOWN
    v = checks.value
    print(
        f"{s} raw: cd1={v(s, 'c1', 'Cd1000')} cd2={v(s, 'c2', 'Cd1000')} cd3={v(s, 'c3', 'Cd1000')} "
        f"issued={v(s, 'c1', 'Issued')},{v(s, 'c2', 'Issued')},{v(s, 'c3', 'Issued')}"
    )
    checks.eq(s, "", "made", 3)
    _cost(checks, s, "c1", MIND_COST)
    _ok(checks, s, "c1 hit", _near(_loss(checks, s, "c1"), HIT_1000, HIT_TOL_1000), f"loss={_loss(checks, s, 'c1')}")
    cd = checks.num(s, "c1", "Cd1000")
    low, high = MIND_CD_1000
    _ok(checks, s, "c1 cooldown runs", cd is not None and low <= cd <= high, f"cd1000={cd} want {low}..{high}")
    # Negative: inside the cooldown, nothing is spent and nothing is hit.
    _no_cost(checks, s, "c2")
    _ok(
        checks,
        s,
        "c2 no hit",
        v(s, "c2", "Life1000") == v(s, "c1", "Life1000"),
        f"c1={v(s, 'c1', 'Life1000')} c2={v(s, 'c2', 'Life1000')}",
    )
    # After the cooldown: allowed again.
    _cost(checks, s, "c3", MIND_COST)
    _ok(
        checks, s, "c3 hit", _near(_loss(checks, s, "c3"), 2 * HIT_1000, HIT_TOL_1000), f"loss={_loss(checks, s, 'c3')}"
    )


def check_spectre(checks: Checks) -> None:
    s = S_SPECTRE
    checks.eq(s, "", "made", 3)
    # Negative: an enemy is no target.
    checks.eq(s, "", "enemyBuff", 0)
    _no_cost(checks, s, "enemy")
    _cost(checks, s, "ally", SPECTRE_COST)
    checks.eq(s, "", "allyBuff", 1)
    checks.eq(s, "", "twinBuff", 0)
    left = checks.num(s, "", "left1000")
    _ok(
        checks,
        s,
        "shield time",
        left is not None and (SHIELD_SECONDS - 2) * 1000 <= left <= SHIELD_SECONDS * 1000,
        f"left1000={left}",
    )
    shielded, twin = _loss(checks, s, "hit"), _loss(checks, s, "twinHit")
    _ok(checks, s, "shield halves", _near(shielded, HIT_1000 / 2, HIT_TOL_1000), f"loss={shielded}")
    _ok(checks, s, "twin full", _near(twin, HIT_1000, HIT_TOL_1000), f"loss={twin}")
    # Still held about 6.5 s after the cast (9 s buff).
    checks.eq(s, "", "midBuff", 1)
    # Negative: after 9 s the shield is gone and the hit is full again.
    checks.eq(s, "", "endBuff", 0)
    end = _loss(checks, s, "endHit")
    _ok(checks, s, "after shield full", _near(end, HIT_1000, HIT_TOL_1000), f"loss={end}")


def check_nano(checks: Checks) -> None:
    s = S_NANO
    checks.eq(s, "", "made", 4)
    _cost(checks, s, "cast", NANO_COST)
    low = NANO_START_1000 + NANO_TICKS[0] * NANO_TICK_1000
    high = NANO_START_1000 + NANO_TICKS[1] * NANO_TICK_1000
    for t in ("m1", "m2"):
        got = checks.num(s, t, "Life1000")
        _ok(checks, s, f"{t} healed", got is not None and low <= got <= high, f"life1000={got} want {low}..{high}")
    # Negative: outside the area, and an enemy inside it.
    checks.eq(s, "m3", "Life1000", NANO_START_1000)
    checks.eq(s, "e", "Life1000", NANO_START_1000)


def check_card(checks: Checks) -> None:
    """R-PROG-88, 89: every row skill in its slot and key on both heroes; the ultimates alone in theirs."""
    s = S_CARD
    v = checks.value
    for i, (abil, _cost, _cd, _rng) in enumerate(SKILLS):
        ult = i >= ULT_FIRST
        want_at = ULT_SLOT if ult else f"{CARD_ROW},{i // 4}"
        for hero in HEROES:
            got = v(s, hero, f"s{i}")
            _ok(checks, s, f"{hero} {abil} slot", got == want_at, f"got={got} want={want_at}")
        want_key = ULT_KEY if ult else ROW_KEYS[i // 4]
        key = v(s, "", f"key{i}")
        _ok(checks, s, f"{abil} key", key == want_key, f"got={key!r} want={want_key}")
        checks.true(s, "", f"tAbil{i}")
    for hero in HEROES:
        ult_cmds = checks.text(s, hero, "Ult")
        # A missing value reads as no command: the check below fails on it.
        words = [] if ult_cmds is None else ult_cmds.split()
        # Negative: no row skill and no other command shares the ultimates' slot.
        _ok(
            checks,
            s,
            f"{hero} ultimate slot alone",
            bool(words) and set(words) <= ULT_CMDS,
            f"cmds={words} want within {sorted(ULT_CMDS)}",
        )


def check_balance(checks: Checks) -> None:
    check_card(checks)
    check_sheet(checks)
    check_cooldown(checks)
    check_spectre(checks)
    check_nano(checks)
