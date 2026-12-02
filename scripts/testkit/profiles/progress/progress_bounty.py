"""Progression checks, groups `bounty` and `hire`.

The hero-kill bounty (R-PROG-20 to 23) and the hire cost text (R-PROG-30,
31). Both read the player's minerals and gas.
Harness: testkit/galaxy/progress/progress_bounty.galaxy.
"""

from __future__ import annotations

from functools import partial

from .progress_base import ICON_SIZE, bounty_text, resource_text
from .progress_base import report as _ok
from .progress_base import strays as _strays

BOUNTY_PERCENT = 10         # R-PROG-21


def bounty_share(cost: int) -> int:
    """10 % of a cost, to the nearest whole, half up (R-PROG-21)."""
    return (cost * BOUNTY_PERCENT + 50) // 100 if cost > 0 else 0


# --- bounty -------------------------------------------------------------


def _wallet(checks, s: str, player: int, before: str = "t0", after: str = "t1") -> tuple[int, int, int, int]:
    def delta(key: str) -> int:
        a, b = checks.value(s, f"{before}P{player}", key), checks.value(s, f"{after}P{player}", key)
        return -999999 if a is None or b is None else b - a
    return delta("Minerals"), delta("Vespene"), delta("Bounties"), delta("Floaters")


def _kill_raw(checks, s: str) -> None:
    """The "kill" row is the victim's own death; t1 is the last death on the map."""
    v = partial(checks.value, s, "kill")
    print(f"{s} raw: victim={checks.value(s, '', 'victimType')} cost={checks.value(s, '', 'costMinerals')}/"
          f"{checks.value(s, '', 'costVespene')} killSeen={checks.value(s, '', 'killSeen')} dead={v('Dead')} "
          f"killerValid={v('KillerValid')} killerOwner={v('KillerOwner')} killerHero={v('KillerHero')} "
          f"deaths {checks.value(s, 't0', 'Deaths')}->{v('Deaths')}->{checks.value(s, 't1', 'Deaths')} "
          f"p1={_wallet(checks, s, 1)}")
    _strays(checks, s)


def _paid(checks, s: str, race: str = "Terr") -> None:
    """Player 1 got 10 % of the victim's cost, and the floater says so."""
    cm, cg = checks.value(s, "", "costMinerals") or 0, checks.value(s, "", "costVespene") or 0
    want_m, want_g = bounty_share(cm), bounty_share(cg)
    dm, dg, count, floaters = _wallet(checks, s, 1)
    _ok(checks, s, "minerals +10 % of the cost", dm == want_m and want_m > 0, f"cost={cm} got={dm} want={want_m}")
    _ok(checks, s, "gas +10 % of the cost", dg == want_g and want_g > 0, f"cost={cg} got={dg} want={want_g}")
    _ok(checks, s, "one bounty, one floater", count == 1 and floaters == 1, f"bounties={count} floaters={floaters}")
    text = checks.value(s, "t1P1", "FloaterText")
    want = bounty_text(race, want_m, want_g)
    _ok(checks, s, "floater: icons and amounts", text == want, f"got={text!r} want={want!r}")


def _unpaid(checks, s: str, player: int) -> None:
    dm, dg, count, floaters = _wallet(checks, s, player)
    _ok(checks, s, f"player {player} not paid", (dm, dg, count, floaters) == (0, 0, 0, 0),
        f"minerals={dm} gas={dg} bounties={count} floaters={floaters}")


def check_bounty(checks) -> None:
    s = "bounty_share"
    for cost in (0, 4, 5, 25, 50, 125, 300):
        checks.eq(s, "", f"c{cost}", bounty_share(cost))
    checks.eq(s, "", "c300", 30)
    checks.eq(s, "", "c4", 0)
    # R-PROG-23: no gas yield, no gas part. Negative: no "+0" and no gas icon.
    no_gas = checks.value(s, "", "textNoGas") or ""
    checks.eq(s, "", "textNoGas", bounty_text("Terr", 5, 0))
    _ok(checks, s, "no gas, no gas part", "+0" not in no_gas and "icon-gas" not in no_gas, f"got={no_gas!r}")
    checks.eq(s, "", "textGas", bounty_text("Terr", 30, 20))

    # R-PROG-20, 21, 23: the hero's killing shot on a Thor.
    s = "bounty_kill"
    _kill_raw(checks, s)
    checks.true(s, "t1", "Dead")
    checks.true(s, "", "killSeen")
    checks.true(s, "kill", "KillerValid")
    checks.eq(s, "kill", "KillerHero", 1)
    checks.eq(s, "", "costMinerals", 300)
    checks.eq(s, "", "costVespene", 200)
    _paid(checks, s)

    # Negative: a victim that costs nothing pays nothing.
    s = "bounty_free"
    _kill_raw(checks, s)
    checks.true(s, "t1", "Dead")
    checks.true(s, "", "killSeen")
    checks.eq(s, "kill", "KillerHero", 1)
    checks.eq(s, "", "costMinerals", 0)
    checks.eq(s, "", "costVespene", 0)
    _unpaid(checks, s, 1)

    # Negative: an allied victim pays nothing. A unit test of gf_BountyPay:
    # the engine drops the hero's damage on an ally, so no allied death.
    s = "bounty_ally"
    v = partial(checks.value, s, "")
    control = _wallet(checks, s, 1, "t1", "t2")
    print(f"{s} raw: cost={v('costMinerals')}/{v('costVespene')} allyIsEnemy={v('allyIsEnemy')} "
          f"enemyIsEnemy={v('enemyIsEnemy')} allyPaid={v('allyPaid')} enemyPaid={v('enemyPaid')} "
          f"ally p1={_wallet(checks, s, 1)} enemy p1={control} "
          f"ally after the hero's hit: alive={v('allyAliveAfterHit')} life1000={v('allyLifeAfterHit1000')}")
    checks.gt(s, "", "costMinerals", 0)
    checks.false(s, "", "allyIsEnemy")
    checks.false(s, "", "allyPaid")
    _unpaid(checks, s, 1)
    # Control: the same unit type as an enemy pays, so the alliance is the cause.
    checks.true(s, "", "enemyIsEnemy")
    checks.true(s, "", "enemyPaid")
    want = (bounty_share(v("costMinerals") or 0), bounty_share(v("costVespene") or 0), 1, 1)
    _ok(checks, s, "control: an enemy Marine pays", control == want, f"got={control} want={want}")

    # R-PROG-22: the assist is not paid; the killing shot is.
    s = "bounty_assist"
    _kill_raw(checks, s)
    print(f"{s} raw: p2={_wallet(checks, s, 2)} chipLife1000={checks.value(s, '', 'chipLife1000')} "
          f"p2 award={checks.value(s, 't1p2', 'Award')} xp={checks.value(s, 't1p2', 'Xp')}")
    checks.true(s, "", "hero2Valid")
    checks.true(s, "", "wallet2")
    checks.true(s, "", "chipAlive")
    checks.lt(s, "", "chipLife1000", 50000)
    checks.true(s, "t1", "Dead")
    checks.true(s, "", "killSeen")
    checks.eq(s, "kill", "KillerHero", 1)
    _paid(checks, s)
    _unpaid(checks, s, 2)
    # R-PROG-7: the assist still gives XP, far away too.
    checks.gt(s, "killp2", "Award", 0)
    checks.gt(s, "killp2", "Xp", 0)

    # R-PROG-20 (negative): the hero damaged it, the player's Marine killed it.
    s = "bounty_wave"
    _kill_raw(checks, s)
    checks.true(s, "", "chipAlive")
    checks.true(s, "t1", "Dead")
    checks.true(s, "", "killSeen")
    checks.true(s, "kill", "KillerValid")
    checks.eq(s, "kill", "KillerOwner", 1)
    checks.eq(s, "kill", "KillerHero", 0)
    _ok(checks, s, "the bounty trigger saw the death",
        (checks.value(s, "kill", "Deaths") or 0) > (checks.value(s, "t0", "Deaths") or 0),
        f"deaths {checks.value(s, 't0', 'Deaths')}->{checks.value(s, 'kill', 'Deaths')}")
    _unpaid(checks, s, 1)


# --- hire ---------------------------------------------------------------

HIRE_OK, HIRE_OWN, HIRE_POOR = 0, 3, 8  # systems/hire c_HIRE_*


def check_hire(checks) -> None:
    s = "hire_cost"
    v = partial(checks.value, s)
    cm, cg = v("", "costMinerals") or 0, v("", "costVespene") or 0
    race = v("", "race") or ""
    want = resource_text(race, "", cm, cg, ICON_SIZE)
    for t in ("none", "target", "poor", "exact", "own", "clear"):
        print(f"{s} raw {t}: button={v(t, 'Button')!r} cost={v(t, 'Cost')!r} dialog={v(t, 'Dialog')} "
              f"check={v(t, 'Check')} owner={v(t, 'Owner')} wallet={v(t, 'Minerals')}/{v(t, 'Vespene')}")
    checks.eq(s, "", "costMinerals", 100)
    checks.eq(s, "", "costVespene", 25)
    # Negative: no target, no dialog.
    checks.false(s, "none", "Dialog")
    # R-PROG-30: "Hire" and the cost with icons, right of the button.
    checks.true(s, "target", "Dialog")
    checks.eq(s, "target", "Check", HIRE_OK)
    checks.eq(s, "target", "Button", "Hire")
    checks.eq(s, "target", "Cost", want)
    # Too poor: still offered with its cost. Negative: not hired, not paid.
    checks.eq(s, "poor", "Check", HIRE_POOR)
    checks.false(s, "", "poorHired")
    checks.eq(s, "poor", "Button", "Hire")
    checks.eq(s, "poor", "Cost", want)
    checks.eq(s, "poor", "Owner", 9)
    checks.eq(s, "poor", "Minerals", 0)
    # R-PROG-31: the wallet at the cost: the HUD line and the cost are one text.
    checks.eq(s, "exact", "Hud", want)
    checks.eq(s, "exact", "Cost", v("exact", "Hud"))
    # Hired: paid, the player's unit, "Order", no cost.
    checks.true(s, "", "hired")
    checks.eq(s, "own", "Owner", 1)
    checks.eq(s, "own", "Minerals", 0)
    checks.eq(s, "own", "Vespene", 0)
    checks.eq(s, "own", "Check", HIRE_OWN)
    checks.true(s, "own", "Dialog")
    checks.eq(s, "own", "Button", "Order")
    checks.eq(s, "own", "Cost", "")
    checks.false(s, "clear", "Dialog")
