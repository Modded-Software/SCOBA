"""Progression checks: what every group shares.

How one check is reported, the compare helpers, the one form of a resource
text and the raw print of the stray deaths. The groups are the other
modules of this package; `testkit.profiles.progress.spec` runs them.
"""

from __future__ import annotations

from functools import partial

from pydantic import BaseModel, ConfigDict

from testkit.bank import BankValue
from testkit.checks import Change, Checks

# Thousandths. A fixed keeps 1/4096; the reads cut to 1/1000.
TOL_1000 = 3
ICON = '<img path="Assets\\Textures\\{name}.dds" alignment="absolutemiddle" width="{size}" height="{size}"/>'
ICON_SIZE = 24  # c_WALLET_ICON_SIZE
FLOATER_ICON_SIZE = 32  # c_FLOATER_SIZE_BASE
STRAY_ROWS = 6  # c_PG_STRAY_ROWS


class Scope(BaseModel):
    """The checks of one run and the bank section a check reads."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    checks: Checks
    s: str


def report(checks: Checks, s: str, name: str, ok: bool, detail: str) -> None:
    """One named result that is not a single banked value (Checks.report)."""
    checks.report(s, name, ok, detail)


def step(at: Scope, change: Change, want: int, name: str) -> None:
    """A counter moved by exactly `want` between two rows. A missing value fails."""
    a, b = at.checks.num(at.s, change.after, change.key), at.checks.num(at.s, change.before, change.key)
    report(
        at.checks,
        at.s,
        name,
        delta(a, b) == want,
        f"{change.key} {change.before}={b} {change.after}={a} want +{want}",
    )


def near(got: float | None, want: float, tol: float) -> bool:
    """A number within tol of want. A missing number fails."""
    return got is not None and abs(got - want) <= tol


def delta(after: float | None, before: float | None) -> float | None:
    """after - before; None when either value is missing."""
    return None if after is None or before is None else after - before


def grew(after: float | None, before: float | None) -> bool:
    """after is above before. A missing value fails."""
    return after is not None and before is not None and after > before


def same(checks: Checks, s: str, name: str, got: BankValue | None, want: BankValue | None) -> None:
    """Two banked values are equal. A missing value fails (Checks.eq passes None against None)."""
    report(checks, s, name, got is not None and got == want, f"got={got} want={want}")


def ints(text: BankValue | None) -> list[int]:
    """The integers of a comma list read from the bank. A missing value gives no integer, so a
    comparison with the wanted list fails."""
    if text is None:
        return []
    return [int(part) for part in str(text).split(",") if part.strip().lstrip("-").isdigit()]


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


def strays(checks: Checks, s: str) -> None:
    """Raw: the other deaths on the map while the scenario watched its victim."""
    count = checks.whole(s, "", "strays")
    print(f"{s} raw: strays={count}")
    if count is None:
        return
    for n in range(1, min(count, STRAY_ROWS) + 1):
        v = partial(checks.value, s, f"stray{n}")
        print(
            f"{s} raw stray{n}: type={v('Type')} owner={v('Owner')} killer={v('KillerType')} "
            f"killerOwner={v('KillerOwner')} dist100={v('Dist100')} p1 award={v('Award')} "
            f"damage100={v('Damage100')} xp={v('Xp')}"
        )
