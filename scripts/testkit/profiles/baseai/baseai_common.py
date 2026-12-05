"""baseai profile: keys, constants and report helpers shared by the group checks."""

from __future__ import annotations

from mapgen import player_slots
from testkit.checks import Checks

PLAYER_TYPE_COMPUTER = 2  # c_playerTypeComputer
PLAYER_STATUS_ACTIVE = 1  # c_playerStatusActive
WORKERS = 12
# R-BASE-13 (operator 2026-12-05): the Terran side plays Easy, the Zerg
# side Cheater Insane (core/base_ai c_BASE_AI_DIFFICULTY_ALLY, _ENEMY).
DIFFICULTY_ALLY = 2  # c_skirEasy
DIFFICULTY_ENEMY = 10  # c_skirChInsane
TERRAN_SIDE = frozenset(
    player for seat, owner, race in player_slots.LANES.values() if race == "Terr" for player in (seat, owner)
)


def difficulty_of(player: int) -> int:
    """The AI difficulty of a lane player: Easy on the Terran side, else Cheater Insane."""
    return DIFFICULTY_ALLY if player in TERRAN_SIDE else DIFFICULTY_ENEMY


# The Terran owner also holds its two placed Supply Depots, 8 each (R-BASE-29).
PLACED_DEPOTS = 2
SNAP_KEYS = (
    "Workers",
    "Minerals",
    "Vespene",
    "MinCollected",
    "GasCollected",
    "SupplyUsed",
    "SupplyMade",
    "Structures",
    "Army",
    "StructureTypes",
    "ArmyTypes",
    "Spread100",
    "WorkerOrders",
    "Difficulty",
    "TownState",
    "Supply",
    "SupplyLow",
    "AllWorkerOrders",
    "BuildOrder",
    "PlaceDepotLow",
    "PlaceDepotStd",
    "PlaceRax",
    "PlaceDepotNear",
    "DepotAllowed",
)


def _raw(checks: Checks, s: str, prefix: str, keys: tuple[str, ...]) -> None:
    print(f"{s} raw {prefix}: " + " ".join(f"{k}={checks.value(s, prefix, k)}" for k in keys))


def _ok(checks: Checks, s: str, name: str, ok: bool, detail: str) -> None:
    """One worked-out result, printed and recorded in the summary."""
    checks.report(s, name, ok, detail)
