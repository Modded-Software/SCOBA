"""Progression checks: what every group shares.

How one check is reported, the compare helpers, the one form of a resource
text and the raw print of the stray deaths. The groups are the other
modules of this package; `testkit.profiles.progress.spec` runs them.
"""

from __future__ import annotations

from functools import partial

# Thousandths. A fixed keeps 1/4096; the reads cut to 1/1000.
TOL_1000 = 3
ICON = '<img path="Assets\\Textures\\{name}.dds" alignment="absolutemiddle" width="{size}" height="{size}"/>'
ICON_SIZE = 24              # c_WALLET_ICON_SIZE
FLOATER_ICON_SIZE = 32      # c_FLOATER_SIZE_BASE
STRAY_ROWS = 6              # c_PG_STRAY_ROWS


def report(checks, s: str, name: str, ok: bool, detail: str) -> None:
    """One named result that is not a single banked value (Checks.report)."""
    checks.report(s, name, ok, detail)


def near(got, want: float, tol: float) -> bool:
    return got is not None and abs(got - want) <= tol


def same(checks, s: str, name: str, got, want) -> None:
    """Two banked values are equal. A missing value fails (Checks.eq passes None against None)."""
    report(checks, s, name, got is not None and got == want, f"got={got} want={want}")


def ints(text) -> list[int]:
    return [int(part) for part in str(text or "").split(",") if part.strip().lstrip("-").isdigit()]


def resource_text(race: str, prefix: str, minerals: int, vespene: int, size: int) -> str:
    """gf_WalletResourceText: the one form of every resource text (R-PROG-31)."""
    gas = "icon-gas-zerg_nobg" if race == "Zerg" else "icon-gas-terran-nobg"
    return (
        f"{ICON.format(name='icon-mineral-nobg', size=size)} {prefix}{minerals}"
        f"     {ICON.format(name=gas, size=size)} {prefix}{vespene}"
    )


def bounty_text(race: str, minerals: int, vespene: int) -> str:
    """gf_BountyText: no gas, the minerals alone; else the full resource text."""
    if vespene <= 0:
        return f"{ICON.format(name='icon-mineral-nobg', size=FLOATER_ICON_SIZE)} +{minerals}"
    return resource_text(race, "+", minerals, vespene, FLOATER_ICON_SIZE)


def strays(checks, s: str) -> None:
    """Raw: the other deaths on the map while the scenario watched its victim."""
    count = checks.value(s, "", "strays") or 0
    print(f"{s} raw: strays={count}")
    for n in range(1, min(count, STRAY_ROWS) + 1):
        v = partial(checks.value, s, f"stray{n}")
        print(f"{s} raw stray{n}: type={v('Type')} owner={v('Owner')} killer={v('KillerType')} "
              f"killerOwner={v('KillerOwner')} dist100={v('Dist100')} p1 award={v('Award')} "
              f"damage100={v('Damage100')} xp={v('Xp')}")
