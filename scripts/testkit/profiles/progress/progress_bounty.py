"""Progression checks, groups `bounty` and `hire`.

The hero-kill bounty (R-PROG-20 to 23) and the hire cost text (R-PROG-30,
31). Both read the player's minerals and gas.
Harness: testkit/galaxy/progress/progress_bounty.galaxy.
"""

from __future__ import annotations

from functools import partial

from testkit.checks import Checks

from .progress_base import ICON_SIZE, bounty_text, resource_text
from .progress_base import grew as _grew
from .progress_base import report as _ok
from .progress_base import same as _same
from .progress_base import strays as _strays

BOUNTY_PERCENT = 10  # R-PROG-21
CREEP_PLAYER = 15  # the neutral creeps
LURKER_PLAYER = 8  # the lurkers of the overmind player
# R-PROG-24: creep costs, 3 x the regular unit (UnitData.xml holds the same).
CREEP_COST = {
    "HunterKiller": (300, 150),
    "HunterKillerBurrowed": (300, 150),  # Hydralisk 100/50
    "LurkerMP": (450, 450),
    "LurkerMPBurrowed": (450, 450),  # Lurker 150/150
    "Brakk": (825, 600),
    "InfestedAbomination": (825, 600),  # Ultralisk 275/200
    "InfestedTerran": (150, 0),
    "InfestedTerranCampaign": (150, 0),  # Marine 50/0
    "InfestedTerranCampaignBurrowed": (150, 0),
    "InfestedCivilian": (150, 0),
    "InfestedMedic": (300, 75),  # Medic 100/25
    "InfestedSiegeBreaker": (450, 375),
    "InfestedSiegeBreakerSieged": (450, 375),  # Siege Tank 150/125
    "InfestedColonistShip": (300, 300),  # Medivac 100/100
}


def bounty_share(cost: int) -> int:
    """10 % of a cost, to the nearest whole, half up (R-PROG-21)."""
    return (cost * BOUNTY_PERCENT + 50) // 100 if cost > 0 else 0


# --- bounty -------------------------------------------------------------


type Change = int | None


def _wallet(
    checks: Checks, s: str, player: int, before: str = "t0", after: str = "t1"
) -> tuple[Change, Change, Change, Change]:
    """The change of minerals, gas, bounties and floaters; None where a value is missing."""

    def change(key: str) -> Change:
        a, b = checks.whole(s, f"{before}P{player}", key), checks.whole(s, f"{after}P{player}", key)
        return None if a is None or b is None else b - a

    return change("Minerals"), change("Vespene"), change("Bounties"), change("Floaters")


def _kill_raw(checks: Checks, s: str) -> None:
    """The "kill" row is the victim's own death; t1 is the last death on the map."""
    v = partial(checks.value, s, "kill")
    print(
        f"{s} raw: victim={checks.value(s, '', 'victimType')} cost={checks.value(s, '', 'costMinerals')}/"
        f"{checks.value(s, '', 'costVespene')} killSeen={checks.value(s, '', 'killSeen')} dead={v('Dead')} "
        f"killerValid={v('KillerValid')} killerOwner={v('KillerOwner')} killerHero={v('KillerHero')} "
        f"deaths {checks.value(s, 't0', 'Deaths')}->{v('Deaths')}->{checks.value(s, 't1', 'Deaths')} "
        f"p1={_wallet(checks, s, 1)}"
    )
    _strays(checks, s)


def _paid(checks: Checks, s: str, race: str = "Terr") -> None:
    """Player 1 got 10 % of the victim's cost, and the floater says so."""
    cm, cg = checks.whole(s, "", "costMinerals"), checks.whole(s, "", "costVespene")
    if cm is None or cg is None:
        _ok(checks, s, "victim cost recorded", False, f"cost={cm}/{cg}")
        return
    want_m, want_g = bounty_share(cm), bounty_share(cg)
    dm, dg, count, floaters = _wallet(checks, s, 1)
    _ok(checks, s, "minerals +10 % of the cost", dm == want_m and want_m > 0, f"cost={cm} got={dm} want={want_m}")
    _ok(checks, s, "gas +10 % of the cost", dg == want_g and want_g > 0, f"cost={cg} got={dg} want={want_g}")
    _ok(checks, s, "one bounty, one floater", count == 1 and floaters == 1, f"bounties={count} floaters={floaters}")
    text = checks.text(s, "t1P1", "FloaterText")
    want = bounty_text(race, want_m, want_g)
    _ok(checks, s, "floater: icons and amounts", text == want, f"got={text!r} want={want!r}")


def _unpaid(checks: Checks, s: str, player: int) -> None:
    dm, dg, count, floaters = _wallet(checks, s, player)
    _ok(
        checks,
        s,
        f"player {player} not paid",
        (dm, dg, count, floaters) == (0, 0, 0, 0),
        f"minerals={dm} gas={dg} bounties={count} floaters={floaters}",
    )


def check_creeps(checks: Checks) -> None:
    """R-PROG-24: each creep type costs 3 x its regular unit, and the
    hero's kill pays 10 % of that. Raw: every type of players 7, 8, 15."""
    s = "bounty_types"
    n = checks.whole(s, "", "n")
    rows = range(1, n + 1) if n is not None else range(0)
    for i in rows:
        v = partial(checks.value, s, "")
        print(
            f"{s} raw: owner={v(f'owner{i}')} type={v(f'type{i}')} cost={v(f'm{i}')}/{v(f'g{i}')} "
            f"enemyOf1={v(f'enemy{i}')}"
        )
    for name, (m, g) in CREEP_COST.items():
        s = f"bounty_c_{name}"
        _kill_raw(checks, s)
        checks.eq(s, "", "costMinerals", m)
        checks.eq(s, "", "costVespene", g)
        checks.true(s, "t1", "Dead")
        checks.true(s, "", "killSeen")
        checks.eq(s, "kill", "KillerHero", 1)
        dm, dg, count, floaters = _wallet(checks, s, 1)
        want = (bounty_share(m), bounty_share(g), 1, 1)
        _ok(
            checks,
            s,
            "paid 10 % of the creep cost",
            (dm, dg, count, floaters) == want,
            f"got={(dm, dg, count, floaters)} want={want}",
        )
    # Every creep type placed on the map is in the table (player 15, and the
    # lurkers of player 8).
    s = "bounty_types"
    placed: set[str] = set()
    unread: list[int] = []
    for i in rows:
        kind, owner = checks.text(s, "", f"type{i}"), checks.whole(s, "", f"owner{i}")
        if kind is None or owner is None:
            unread.append(i)
        elif owner == CREEP_PLAYER or (owner == LURKER_PLAYER and kind.startswith("Lurker")):
            placed.add(kind)
    _ok(
        checks,
        s,
        "every placed creep type has a cost",
        not unread and placed <= set(CREEP_COST),
        f"missing={sorted(placed - set(CREEP_COST))} unread rows={unread}",
    )
    _ok(checks, s, "placed creeps were found", n is not None and n > 0, f"n={n}")


def check_bounty(checks: Checks) -> None:
    check_bounty_share(checks)
    check_bounty_kill(checks)
    check_creeps(checks)
    check_bounty_free(checks)
    check_bounty_ally(checks)
    check_bounty_assist(checks)
    check_bounty_wave(checks)
    check_defenses(checks)


def check_bounty_share(checks: Checks) -> None:
    """R-PROG-21, 23: the share of a cost, and the floater text with and without gas."""
    s = "bounty_share"
    for cost in (0, 4, 5, 25, 50, 125, 300):
        checks.eq(s, "", f"c{cost}", bounty_share(cost))
    checks.eq(s, "", "c300", 30)
    checks.eq(s, "", "c4", 0)
    # R-PROG-23: no gas yield, no gas part. Negative: no "+0" and no gas icon.
    no_gas = checks.text(s, "", "textNoGas")
    checks.eq(s, "", "textNoGas", bounty_text("Terr", 5, 0))
    _ok(
        checks,
        s,
        "no gas, no gas part",
        no_gas is not None and "+0" not in no_gas and "icon-gas" not in no_gas,
        f"got={no_gas!r}",
    )
    checks.eq(s, "", "textGas", bounty_text("Terr", 30, 20))


def check_bounty_kill(checks: Checks) -> None:
    """R-PROG-20, 21, 23: the hero's killing shot on a Thor."""
    s = "bounty_kill"
    _kill_raw(checks, s)
    checks.true(s, "t1", "Dead")
    checks.true(s, "", "killSeen")
    checks.true(s, "kill", "KillerValid")
    checks.eq(s, "kill", "KillerHero", 1)
    # Thor stock 300/200, x6 by the unit scale tool (REQ-UNIT-SCALE R-USC-41).
    checks.eq(s, "", "costMinerals", 1800)
    checks.eq(s, "", "costVespene", 1200)
    _paid(checks, s)


def check_bounty_free(checks: Checks) -> None:
    """Negative: a victim that costs nothing pays nothing."""
    s = "bounty_free"
    _kill_raw(checks, s)
    checks.true(s, "t1", "Dead")
    checks.true(s, "", "killSeen")
    checks.eq(s, "kill", "KillerHero", 1)
    checks.eq(s, "", "costMinerals", 0)
    checks.eq(s, "", "costVespene", 0)
    _unpaid(checks, s, 1)


def check_bounty_ally(checks: Checks) -> None:
    """Negative: an allied victim pays nothing.

    A unit test of gf_BountyPay: the engine drops the hero's damage on an
    ally, so no allied death.
    """
    s = "bounty_ally"
    v = partial(checks.value, s, "")
    control = _wallet(checks, s, 1, "t1", "t2")
    print(
        f"{s} raw: cost={v('costMinerals')}/{v('costVespene')} allyIsEnemy={v('allyIsEnemy')} "
        f"enemyIsEnemy={v('enemyIsEnemy')} allyPaid={v('allyPaid')} enemyPaid={v('enemyPaid')} "
        f"ally p1={_wallet(checks, s, 1)} enemy p1={control} "
        f"ally after the hero's hit: alive={v('allyAliveAfterHit')} life1000={v('allyLifeAfterHit1000')}"
    )
    checks.gt(s, "", "costMinerals", 0)
    checks.false(s, "", "allyIsEnemy")
    checks.false(s, "", "allyPaid")
    _unpaid(checks, s, 1)
    # Control: the same unit type as an enemy pays, so the alliance is the cause.
    checks.true(s, "", "enemyIsEnemy")
    checks.true(s, "", "enemyPaid")
    cm, cg = checks.whole(s, "", "costMinerals"), checks.whole(s, "", "costVespene")
    want = None if cm is None or cg is None else (bounty_share(cm), bounty_share(cg), 1, 1)
    _ok(checks, s, "control: an enemy Marine pays", want is not None and control == want, f"got={control} want={want}")


def check_bounty_assist(checks: Checks) -> None:
    """R-PROG-22: the assist is not paid; the killing shot is."""
    s = "bounty_assist"
    _kill_raw(checks, s)
    print(
        f"{s} raw: p2={_wallet(checks, s, 2)} chipLife1000={checks.value(s, '', 'chipLife1000')} "
        f"p2 award={checks.value(s, 't1p2', 'Award')} xp={checks.value(s, 't1p2', 'Xp')}"
    )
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


def check_bounty_wave(checks: Checks) -> None:
    """R-PROG-20 (negative): the hero damaged it, the player's Marine killed it."""
    s = "bounty_wave"
    _kill_raw(checks, s)
    checks.true(s, "", "chipAlive")
    checks.true(s, "t1", "Dead")
    checks.true(s, "", "killSeen")
    checks.true(s, "kill", "KillerValid")
    checks.eq(s, "kill", "KillerOwner", 1)
    checks.eq(s, "kill", "KillerHero", 0)
    _ok(
        checks,
        s,
        "the bounty trigger saw the death",
        _grew(checks.num(s, "kill", "Deaths"), checks.num(s, "t0", "Deaths")),
        f"deaths {checks.value(s, 't0', 'Deaths')}->{checks.value(s, 'kill', 'Deaths')}",
    )
    _unpaid(checks, s, 1)


# --- defenses (R-DEF-08) ---------------------------------------------------

DEFENSE_BOUNTY = 100
DEFENSE_TYPES = (
    "AutoTurret",
    "PerditionTurret",
    "KorhalPalaceTurret",
    "MissileTurret",
    "SunkenColony",
    "SporeCannon",
    "SpineCrawler",
    "SporeCrawler",
)


def _flat_paid(checks: Checks, s: str) -> None:
    dm, dg, count, floaters = _wallet(checks, s, 1)
    want = (DEFENSE_BOUNTY, DEFENSE_BOUNTY, 1, 1)
    got = (dm, dg, count, floaters)
    _ok(checks, s, "paid the flat defense bounty", got == want, f"got={got} want={want}")
    text = checks.text(s, "t1P1", "FloaterText")
    want_text = bounty_text("Terr", DEFENSE_BOUNTY, DEFENSE_BOUNTY)
    _ok(checks, s, "floater: icons and amounts", text == want_text, f"got={text!r}")


def check_defenses(checks: Checks) -> None:
    """R-DEF-08: every destroyed enemy turret or lane defense pays 100/100,
    by any unit of the seat. Outside the set the cost share stays."""
    for name in DEFENSE_TYPES:
        s = f"bounty_d_{name}"
        _kill_raw(checks, s)
        checks.true(s, "t1", "Dead")
        checks.true(s, "", "killSeen")
        _flat_paid(checks, s)
    # Negative: a structure outside the set keeps the 10 % share.
    s = "bounty_d_SupplyDepot"
    _kill_raw(checks, s)
    checks.true(s, "t1", "Dead")
    cm, cg = checks.whole(s, "", "costMinerals"), checks.whole(s, "", "costVespene")
    dm, dg, count, floaters = _wallet(checks, s, 1)
    want = None if cm is None or cg is None else (bounty_share(cm), bounty_share(cg), 1, 1)
    got = (dm, dg, count, floaters)
    _ok(checks, s, "outside the set: the cost share", want is not None and got == want, f"got={got} want={want}")
    # The player's Marine, not the hero, lands the killing shot: paid all the same.
    s = "bounty_d_wave"
    _kill_raw(checks, s)
    checks.true(s, "t1", "Dead")
    checks.eq(s, "kill", "KillerHero", 0)
    checks.eq(s, "kill", "KillerOwner", 1)
    _flat_paid(checks, s)
    # Negative: an allied turret pays nothing.
    s = "bounty_d_ally"
    checks.false(s, "", "allyPaid")
    _unpaid(checks, s, 1)


# --- hire ---------------------------------------------------------------

HIRE_OK, HIRE_OWN, HIRE_KIND, HIRE_POOR = 0, 3, 7, 8  # systems/hire c_HIRE_*


def check_hire(checks: Checks) -> None:
    s = "hire_cost"
    v = partial(checks.value, s)
    cm, cg = checks.whole(s, "", "costMinerals"), checks.whole(s, "", "costVespene")
    race = checks.text(s, "", "race")
    want = None if cm is None or cg is None or race is None else resource_text(race, "", cm, cg, ICON_SIZE)
    _ok(checks, s, "hire cost recorded", want is not None, f"race={race} cost={cm}/{cg}")
    for t in ("none", "target", "poor", "exact", "own", "clear"):
        print(
            f"{s} raw {t}: button={v(t, 'Button')!r} cost={v(t, 'Cost')!r} dialog={v(t, 'Dialog')} "
            f"check={v(t, 'Check')} owner={v(t, 'Owner')} wallet={v(t, 'Minerals')}/{v(t, 'Vespene')}"
        )
    checks.eq(s, "", "costMinerals", 100)
    checks.eq(s, "", "costVespene", 25)
    # Negative: no target, no dialog.
    checks.false(s, "none", "Dialog")
    # R-PROG-30: "Hire" and the cost with icons, right of the button.
    checks.true(s, "target", "Dialog")
    checks.eq(s, "target", "Check", HIRE_OK)
    checks.eq(s, "target", "Button", "Hire")
    _same(checks, s, "target cost text", v("target", "Cost"), want)
    # Too poor: still offered with its cost. Negative: not hired, not paid.
    checks.eq(s, "poor", "Check", HIRE_POOR)
    checks.false(s, "", "poorHired")
    checks.eq(s, "poor", "Button", "Hire")
    _same(checks, s, "poor cost text", v("poor", "Cost"), want)
    checks.eq(s, "poor", "Owner", 9)
    checks.eq(s, "poor", "Minerals", 0)
    # R-PROG-31: the wallet at the cost: the HUD line and the cost are one text.
    _same(checks, s, "exact HUD text", v("exact", "Hud"), want)
    _same(checks, s, "exact cost is the HUD text", v("exact", "Cost"), v("exact", "Hud"))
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
    # R-SQUAD-16: an SCV is hireable and hired. Negative: a structure is not.
    checks.eq(s, "", "scvCheck", HIRE_OK)
    checks.true(s, "", "scvHired")
    checks.eq(s, "", "scvOwner", 1)
    checks.eq(s, "", "depotCheck", HIRE_KIND)
