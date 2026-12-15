"""Progression checks, group `wol`.

The WoL skills Mind Blast (slot 10) and Implosion (slot 18) of the offensive
tree, on Tosh and on Kerrigan (operator 2026-12-02). Engine state: the
abilities on a fresh hero unit, its energy, and the life, alive state and
stun behavior of the targets. How the casts look and sound is an operator
check.
Harness: testkit/galaxy/progress/progress_wol.galaxy.
"""

from __future__ import annotations

from testkit.bank import BankValue
from testkit.checks import Checks

from .progress_base import Scope
from .progress_base import report as _ok

HEROES = {"wol_tosh": "ToshSCOBA", "wol_kerrigan": "KerriganSCOBA"}
MARK_LIFE = 200.0  # c_PGW_LIFE
MIND_COST = 35.0  # row 3 (R-PROG-80; map AbilData.xml)
MIND_DAMAGE = 80.0  # SPEC-PROGRESSION 11 (map EffectData.xml MindBlast)
IMPL_COST = 55.0  # row 5 (R-PROG-80)
ENERGY_START = 100.0  # the harness sets it before each cast
# Energy regen during a wait of up to 2 s: far above the data's rate.
REGEN_ROOM = 4.0
# A cast may read up to half an energy more than its cost (the fixed-point read).
COST_UNDER = 0.5
# Armor of a Zergling can take a little of a hit.
ARMOR_ROOM = 3.0
ABILS = ("Mind", "Impl")
EXCLUDED = ("Nova", "Siphon")
PICKS = 5  # c_PGW_PICKS: the offensive tree up to Implosion


def _v(checks: Checks, s: str, key: str) -> BankValue | None:
    return checks.value(s, "", key)


def _k(checks: Checks, s: str, key: str) -> float | None:
    """A value banked in thousandths, as a float. None for a missing or text value."""
    got = checks.num(s, "", key)
    return None if got is None else got / 1000.0


def _raw(checks: Checks, s: str) -> None:
    keys = [
        "weapons",
        "single",
        "made",
        "mindIssued",
        "implAllyIssued",
        "implIssued",
        "mechIssued",
        "mechAlive",
        "mech1Energy1000",
        "worker1Energy1000",
        "workerAlive",
    ]
    for t in ("impl0", "implNow", "impl1", "mech1"):
        keys += [f"{t}{k}" for k in ("Orders", "OrderImpl", "Cd1000", "Buff", "Visible", "CmdBits", "Stages")]
    for t in ("before", "after"):
        keys += [f"{t}Type"] + [f"{t}{a}{f}" for a in ABILS for f in ("Has", "On")] + [f"{t}{o}Has" for o in EXCLUDED]
    keys += [f"{t}Energy1000" for t in ("mind0", "mind1", "implAlly", "impl0", "impl1")]
    for t in ("mind0E1", "mind0Ally", "mind1E1", "mind1E2", "mind1Ally", "implE3", "implAlly"):
        keys += [f"{t}Alive", f"{t}Life1000", f"{t}Stun"]
    print(f"{s} raw: " + ", ".join(f"{key}={_v(checks, s, key)}" for key in keys))


def _abils(checks: Checks, s: str, hero: str) -> None:
    """The type has both skills in its data; they are off before the picks, on after; no excluded skill."""
    for t, on in (("before", False), ("after", True)):
        _ok(checks, s, f"{t} type", _v(checks, s, f"{t}Type") == hero, f"got={_v(checks, s, f'{t}Type')} want={hero}")
        for a in ABILS:
            has, got_on = _v(checks, s, f"{t}{a}Has"), _v(checks, s, f"{t}{a}On")
            _ok(checks, s, f"{t} {a}", has is True and got_on is on, f"has={has} on={got_on} want has=True on={on}")
        for o in EXCLUDED:
            checks.false(s, "", f"{t}{o}Has")
    checks.eq(s, "", "made", PICKS)
    # Attack single: the hero fires no shot of its own at the targets.
    checks.eq(s, "", "single", 1)


def _cost(at: Scope, rows: tuple[str, str], cost: float, name: str) -> None:
    """The energy fell from row `before` to row `after` by the cost, less what regen gave back in the wait."""
    checks, s = at.checks, at.s
    before, after = rows
    b, a = _k(checks, s, f"{before}Energy1000"), _k(checks, s, f"{after}Energy1000")
    step = None if a is None or b is None else a - b
    ok = step is not None and -cost - COST_UNDER <= step <= -cost + REGEN_ROOM
    _ok(checks, s, name, ok, f"{before}={b} {after}={a} step={step} want -{cost} (+regen <= {REGEN_ROOM})")


def _mind(checks: Checks, s: str) -> None:
    """Mind Blast hits and stuns both enemies in its radius. Negative: not the ally beside them."""
    checks.true(s, "", "mindIssued")
    _cost(Scope(checks=checks, s=s), ("mind0", "mind1"), MIND_COST, "mind cost")
    for t in ("mind1E1", "mind1E2"):
        life = _k(checks, s, f"{t}Life1000")
        loss = None if life is None else MARK_LIFE - life
        ok = loss is not None and MIND_DAMAGE - ARMOR_ROOM <= loss <= MIND_DAMAGE + 0.01
        _ok(checks, s, f"mind {t} damage", ok, f"life={life} loss={loss} want {MIND_DAMAGE} less armor")
        checks.true(s, "", f"{t}Alive")
        checks.gt(s, "", f"{t}Stun", 0)
    _ok(
        checks,
        s,
        "mind start life",
        _k(checks, s, "mind0E1Life1000") == MARK_LIFE,
        f"got={_k(checks, s, 'mind0E1Life1000')} want={MARK_LIFE}",
    )
    for t in ("mind0Ally", "mind1Ally"):
        life = _k(checks, s, f"{t}Life1000")
        _ok(checks, s, f"{t} not hit", life == MARK_LIFE, f"life={life} want={MARK_LIFE}")
        checks.eq(s, "", f"{t}Stun", 0)


def _impl(checks: Checks, s: str) -> None:
    """Implosion kills a biological enemy. Negative: a cast at an ally costs nothing and hurts it not."""
    ally = _k(checks, s, "implAllyEnergy1000")
    ok = ally is not None and ENERGY_START <= ally <= ENERGY_START + REGEN_ROOM
    _ok(checks, s, "impl ally no cost", ok, f"energy={ally} want {ENERGY_START} (+regen <= {REGEN_ROOM})")
    checks.true(s, "", "implIssued")
    _cost(Scope(checks=checks, s=s), ("impl0", "impl1"), IMPL_COST, "impl cost")
    checks.false(s, "", "implE3Alive")
    checks.true(s, "", "implAllyAlive")
    life = _k(checks, s, "implAllyLife1000")
    _ok(checks, s, "impl ally not hit", life == MARK_LIFE, f"life={life} want={MARK_LIFE}")
    worker = _k(checks, s, "worker1Energy1000")
    ok = worker is not None and ENERGY_START <= worker <= ENERGY_START + REGEN_ROOM
    _ok(checks, s, "impl worker no cost", ok, f"energy={worker} want {ENERGY_START} (+regen <= {REGEN_ROOM})")
    checks.true(s, "", "workerAlive")


def check_wol(checks: Checks) -> None:
    for s, hero in HEROES.items():
        _raw(checks, s)
        _abils(checks, s, hero)
        _mind(checks, s)
        _impl(checks, s)
