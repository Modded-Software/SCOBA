"""baseai group `depots`: the seat Supply Depots (R-BASE-39,
systems/base/seat_depots). Harness: testkit/galaxy/baseai/baseai_depots.galaxy.

Engine state: the alive SupplyDepot units per seat, their life and positions,
the distance to the lane owner's placed depots. Script state: the made count."""

from __future__ import annotations

from testkit.checks import Checks

S = "ba_depots"
PER_SEAT = 2
SEATS = (1, 2, 3, 4, 5, 6)
# A seat depot stands within 8 cells of an owner depot (gap 4 plus the
# engine's placement shift); no two 4x4 depots closer than 4 (overlap).
NEAR_MAX100 = 800
GAP_MIN100 = 399
KEYS = ("Played", "Count", "Made", "FullLife", "AiCount", "Far100", "Gap100", "At")


def _raw(checks: Checks) -> None:
    v = checks.value
    print(f"{S} raw: initWait={v(S, '', 'initWait')}")
    for k in ("init", "again"):
        for p in SEATS:
            print(f"{S} raw {k} P{p}: " + " ".join(f"{key}={v(S, k, f'P{p}{key}')}" for key in KEYS))


def _has(checks: Checks, k: str, p: int) -> None:
    checks.eq(S, k, f"P{p}Count", PER_SEAT)
    checks.eq(S, k, f"P{p}Made", PER_SEAT)
    checks.eq(S, k, f"P{p}FullLife", PER_SEAT)
    checks.eq(S, k, f"P{p}AiCount", PER_SEAT)
    checks.lt(S, k, f"P{p}Far100", NEAR_MAX100)
    checks.gt(S, k, f"P{p}Gap100", GAP_MIN100)


def _none(checks: Checks, k: str, p: int) -> None:
    checks.eq(S, k, f"P{p}Count", 0)
    checks.eq(S, k, f"P{p}Made", 0)


def check_depots(checks: Checks) -> None:
    _raw(checks)
    checks.lt(S, "", "initWait", 20)
    # Map init, one client: seat 1 played, two depots near its owner's.
    checks.eq(S, "init", "P1Played", 1)
    _has(checks, "init", 1)
    # Negative: unplayed Terran seats and the Zerg seats get none.
    for p in (2, 3, 4, 5, 6):
        _none(checks, "init", p)
    # Seat 2 played, the init again: seat 2 gets two; seat 1 no doubles.
    checks.eq(S, "again", "P2Played", 1)
    _has(checks, "again", 1)
    _has(checks, "again", 2)
    for p in (3, 4, 5, 6):
        _none(checks, "again", p)
