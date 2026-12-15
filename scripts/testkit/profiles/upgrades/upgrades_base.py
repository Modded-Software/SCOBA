"""Upgrades checks: what every group shares.

The values of REQ-UPGRADES the checks stand on, and the read of one panel
snapshot (gf_UgPanelSnap). The groups are the other modules of this package;
`testkit.profiles.upgrades.spec` runs them.
"""

from __future__ import annotations

import re
from fractions import Fraction

from testkit.bank import BankValue
from testkit.checks import Checks

# REQ-UPGRADES values. The map holds the same in core/upgrades.galaxy.
BUTTON_TIP = "Upgrades"  # c_UPG_BUTTON_TIP (R-UPG-1)
TAB_HERO = 0  # c_UPG_TAB_HERO
TAB_ARMY = 1  # c_UPG_TAB_ARMY
TAB_NAMES = ("Hero Upgrades", "Army Upgrades")  # R-UPG-2
BANNED_NAME = "inventory"  # R-UPG-1: no UI text may hold this name

# The keys of one panel snapshot.
SNAP_KEYS = (
    "Panel1",
    "Panel2",
    "Open1",
    "Tab1",
    "Tab2",
    "Hero1",
    "Army1",
    "Hero2",
    "Army2",
    "Shows1",
    "Toggles1",
    "Button1",
    "Level1",
    "Xp1",
)


def snap(checks: Checks, s: str, tag: str) -> dict[str, float | None]:
    """One snapshot by key. A value the bank lacks is None."""
    return {key: checks.num(s, tag, key) for key in SNAP_KEYS}


def raw(checks: Checks, s: str, tags: tuple[str, ...]) -> None:
    """Raw: every snapshot of a scenario, so a failure shows what the engine said."""
    for tag in tags:
        checks.raw(s, tag, SNAP_KEYS)


def gain(checks: Checks, s: str, before: str, after: str, key: str) -> float | None:
    """How much one snapshot value grew. A missing value gives None."""
    a, b = checks.num(s, before, key), checks.num(s, after, key)
    return None if a is None or b is None else b - a


# The hero rows (R-UPG-10): name, ranks, open level, engine upgrade ("" none).
# The row number is the index: c_UPG_DOUBLE_JUMP to c_UPG_GUARDIAN_ANGEL.
HERO_ROWS = (
    ("Double Jump", 3, 3, ""),
    ("Dash", 3, 3, ""),
    ("Damage Reduction", 7, 5, "SCOBAUpgArmor"),
    ("Ability Energy Cost Reduction", 7, 5, "SCOBAUpgEnergy"),
    ("Ammunition", 21, 5, "SCOBAUpgAmmo"),
    ("Stun Grenades", 5, 11, "SCOBAUpgGrenadeStun"),
    ("Explosive Grenades", 5, 13, "SCOBAUpgGrenadeBlast"),
    ("Burning Grenades", 5, 15, "SCOBAUpgGrenadeBurn"),
    ("Guardian Angel", 1, 30, ""),
)
ROW_DOUBLE_JUMP, ROW_DASH, ROW_ARMOR, ROW_ENERGY, ROW_AMMO = 0, 1, 2, 3, 4
ROW_STUN, ROW_BLAST, ROW_BURN, ROW_ANGEL = 5, 6, 7, 8
COST_STEP = 100  # c_UPG_COST_STEP (R-UPG-12)
# Ammunition: rank r costs round(100 x 1.25^(r - 1)) (operator 2026-12-09).
AMMO_BASE = 100
AMMO_GROWTH = Fraction(5, 4)
ALL_HERO_COST = 298067  # every hero rank, one resource (O-UPG-20)
COMMANDER = "ToshSCOBA"  # c_UPG_COMMANDER (R-UPG-13)
OTHER_BODY = "KerriganSCOBA"

# gf_UpgCheck results (core/upgrades.galaxy).
OK, NO_ROW, NO_PLAYER, MAX, LEVEL, POOR = 0, 1, 2, 3, 4, 5
WHY_POOR = "Not enough minerals or gas"  # c_UPG_WHY_POOR
WHY_MAX = "All ranks bought"  # c_UPG_WHY_MAX
WHY_LEVEL = "Requires hero level "  # c_UPG_WHY_LEVEL
WHY_COLOR = "FF4040"  # c_UPG_WHY_COLOR: the reason, red in the hover

# The card (R-UPG-4): a command card of icon buttons.
CARD_COLS = 5  # c_UPG_COLS
CARD_ROWS = 3  # c_UPG_CARD_ROWS
SLOTS = CARD_COLS * CARD_ROWS  # c_UPG_SLOTS


def same_image(got: BankValue | None, want: BankValue | None) -> bool:
    """Two texture paths name one file. The engine may give back another case or slash."""

    def norm(path: BankValue) -> str:
        return str(path).replace("/", "\\").lower()

    return bool(got) and bool(want) and got is not None and want is not None and norm(got) == norm(want)


# The keys of one upgrade state (gf_UgState).
STATE_KEYS = (
    "Minerals",
    "Vespene",
    "Level",
    "Ranks",
    "RanksOn",
    "TechArmor",
    "TechEnergy",
    "TechAmmo",
    "TechStun",
    "TechBlast",
    "TechBurn",
    "Last",
    "Buys",
    "TechMissing",
)
TICK_MS = 62.5  # one game loop


def ammo_cost(rank: int) -> int:
    """Ammunition rank `rank`: 100 x 1.25^(rank - 1), rounded half up, exact."""
    return int(AMMO_BASE * AMMO_GROWTH ** (rank - 1) + Fraction(1, 2))


def hero_cost(row: int, rank: int) -> int:
    """R-UPG-12: open level x 100 x 2^(rank - 1), minerals and gas each.
    Ammunition has its own curve (ammo_cost)."""
    if row == ROW_AMMO:
        return ammo_cost(rank)
    return HERO_ROWS[row][2] * COST_STEP << (rank - 1)


RANK_SEP = "."  # gf_UgWord: between the rows of a rank list


def ranks_word(ranks: dict[int, int]) -> str:
    """The rank of each hero row as gf_UgState writes it: one number a row, "." between."""
    return RANK_SEP.join(str(ranks.get(row, 0)) for row in range(len(HERO_ROWS)))


def words(checks: Checks, s: str, tag: str, key: str) -> list[str]:
    """A banked string of words. A missing value gives no word."""
    value = checks.value(s, tag, key)
    return [] if value is None else str(value).split()


WHOLE_RE = re.compile(r"[+-]?\d+")
NUMBER_RE = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)")


def numbers(checks: Checks, s: str, tag: str, key: str) -> list[int]:
    """A banked string of whole numbers. A word that is none gives no list."""
    found = words(checks, s, tag, key)
    if not all(WHOLE_RE.fullmatch(word) for word in found):
        return []
    return [int(word) for word in found]


def number(checks: Checks, s: str, tag: str, key: str) -> float | None:
    """A banked number, also one banked as text ("1.75"). Missing or no number: None."""
    value = checks.value(s, tag, key)
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = value.strip()
    if not NUMBER_RE.fullmatch(text):
        return None
    return float(text)


NEAR_SLACK = 0.01  # a fixed value read back from data or text


def near(checks: Checks, s: str, tag: str, key: str, want: float) -> None:
    """A banked number within NEAR_SLACK of `want`."""
    got = number(checks, s, tag, key)
    ok = got is not None and abs(got - want) <= NEAR_SLACK
    checks.report(s, f"{tag} {key}", ok, f"got={got} want={want}+-{NEAR_SLACK}")


def state_raw(checks: Checks, s: str, tags: tuple[str, ...]) -> None:
    """Raw: every upgrade state of a scenario."""
    for tag in tags:
        print(f"{s} raw {tag}: " + " ".join(f"{key}={checks.value(s, tag, key)}" for key in STATE_KEYS))


def raw_keys(checks: Checks, s: str, tag: str, keys: tuple[str, ...]) -> None:
    """Raw: the named values of one tag."""
    print(f"{s} raw {tag}: " + " ".join(f"{key}={checks.value(s, tag, key)}" for key in keys))
