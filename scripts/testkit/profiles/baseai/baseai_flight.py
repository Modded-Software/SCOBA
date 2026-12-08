"""baseai flight group: the Alt+3 / Alt+4 test units (operator 2026-12-07:
a stock SCV and a stock Viking as squad units in TPS that hold no squad
seat, nothing else special), the flight climb on the Viking, and the
flight checks the macro group shares. Scenarios in
scripts/testkit/galaxy/baseai/baseai_flight.galaxy."""

from __future__ import annotations

from testkit.checks import Checks

from .baseai_common import _ok
from .baseai_feel import check_feel_extra

FLIGHT_STEP_100 = 400  # c_FLIGHT_RATE 4 per s, held 1 s
FLIGHT_TOL_100 = 100  # one tick each end (0.0625 s x 8 = 0.5) plus blend
TRACE_SAMPLES = 4  # samples of a hold trace
CAM_TOL_100 = 2  # camera height = base + flight, rounding
REPEAT_TOL_100 = 50  # climb with key repeat against the rate
VISTA_OVERLORDS = 2  # SCOBAVistaOverlord in Objects
SCV = "SCV"  # c_TEST_SCV_TYPE
VIKING = "VikingFighter"  # c_TEST_VIKING_TYPE
TAKE_RAW = (
    "Valid",
    "Type",
    "Owner",
    "Hired",
    "Slot",
    "Bench",
    "SquadCount",
    "Bound",
    "Limited",
    "Tps",
    "TpsBehavior",
    "Direct",
    "HeroKept",
    "Invulnerable",
    "Hidden",
    "Paused",
)


def check_take(checks: Checks, s: str, k: str, unit_type: str) -> None:
    """One Alt+3 / Alt+4 take: a live hired unit of player 1, no squad seat
    or bench place, bound in TPS like a squad member, the hero kept."""
    checks.raw(s, k, TAKE_RAW)
    checks.true(s, k, "Valid")
    checks.eq(s, k, "Type", unit_type)
    checks.eq(s, k, "Owner", 1)
    checks.true(s, k, "Hired")
    # Negative: no squad seat, no bench place, the squad count unchanged.
    checks.eq(s, k, "Slot", -1)
    checks.eq(s, k, "Bench", -1)
    checks.eq(s, k, "SquadCount", 0)
    checks.true(s, k, "Bound")
    checks.true(s, k, "Limited")
    checks.true(s, k, "Tps")
    checks.eq(s, k, "TpsBehavior", 1)
    checks.eq(s, k, "Direct", 1)
    checks.true(s, k, "HeroKept")
    # Negative: no special handling of the old test bodies.
    checks.false(s, k, "Invulnerable")
    checks.false(s, k, "Hidden")
    checks.false(s, k, "Paused")


def check_takes(checks: Checks, s: str) -> None:
    check_take(checks, s, "scv", SCV)
    checks.eq(s, "", "scvMade", 1)
    check_take(checks, s, "vik", VIKING)
    checks.eq(s, "", "vikMade", 1)
    # The SCV left: released like a squad member.
    checks.eq(s, "", "scvLeftTps", 0)
    checks.eq(s, "", "scvLeftDirect", 0)
    # Negative: a second Alt+4 makes no second Viking.
    check_take(checks, s, "vik2", VIKING)
    checks.true(s, "", "vik2Same")
    checks.eq(s, "", "vik2Made", 1)
    checks.true(s, "", "restoreHero")
    checks.false(s, "", "restoreLimited")
    # Death of the controlled unit: the hero is back; no seat death counted.
    checks.true(s, "", "deathHero")
    checks.false(s, "", "deathLimited")
    checks.eq(s, "", "deathSeatDeaths", 0)
    check_take(checks, s, "vik3", VIKING)
    checks.true(s, "", "vik3New")


ALT_RAW = ("Hero", "Active", "Limited", "UnitTps", "UnitDirect", "UnitAlive", "UnitSlot")


def check_alt_back(checks: Checks, s: str) -> None:
    """Alt+1 / Alt+2 on a test unit: the hero comes back, then the switch
    runs; every switch and Ctrl+C keep the mode (operator 2026-12-07)."""
    for k in ("alt1", "alt2"):
        checks.raw(s, k, ALT_RAW)
        checks.true(s, k, "Hero")
        checks.true(s, k, "Active")
        checks.false(s, k, "Limited")
        # Negative: the test unit is let go, alive, without a seat.
        checks.eq(s, k, "UnitTps", 0)
        checks.eq(s, k, "UnitDirect", 0)
        checks.true(s, k, "UnitAlive")
        checks.eq(s, k, "UnitSlot", -1)
    checks.true(s, "", "alt1Tps")
    checks.true(s, "", "alt2Tps")
    checks.true(s, "", "alt2BackTosh")
    checks.true(s, "", "alt2BackTps")
    checks.true(s, "", "pncRestoreHero")
    checks.true(s, "", "pncBackTosh")
    # Negative: Point & Click is never turned into TPS.
    checks.false(s, "", "pncRestoreTps")
    checks.false(s, "", "pncAlt2Tps")


def _trace(checks: Checks, s: str, key: str) -> list[int] | None:
    """A banked trace of heights (times 100); a missing trace fails."""
    raw = checks.need_text(s, "", key)
    if raw is None:
        return None
    trace = [int(v) for v in raw.split()]
    print(f"{s} raw {key}: {trace}")
    return trace


def _flight_heights(checks: Checks, s: str) -> None:
    """Climb and descend by one flight step each."""
    got = checks.nums(s, [("fly0", "H100"), ("flyUp", "H100"), ("flyDown", "H100")])
    if got is None:
        _ok(checks, s, "climb and descend", False, "a height is missing")
        return
    h0, up, down = got
    _ok(checks, s, "climb", abs(up - h0 - FLIGHT_STEP_100) <= FLIGHT_TOL_100, f"h0={h0} up={up}")
    _ok(checks, s, "descend", abs(up - down - FLIGHT_STEP_100) <= FLIGHT_TOL_100, f"up={up} down={down}")


def _flight_camera(checks: Checks, s: str) -> None:
    """The camera follows the flight height; the engine height matches it; no jump."""
    base = checks.need_num(s, "", "camBase100")
    for t in ("flyUp", "flyDown"):
        got = checks.nums(s, [(t, "Cam100"), (t, "Flight100"), (t, "H100")])
        if base is None or got is None:
            _ok(checks, s, f"{t} camera and engine height", False, f"base={base} cam, flight, engine={got}")
        else:
            cam, flight, engine = got
            ok = abs(cam - base - flight) <= CAM_TOL_100
            _ok(checks, s, f"{t} camera = base + flight", ok, f"cam={cam} base={base} flight={flight}")
            ok = abs(engine - flight) <= FLIGHT_TOL_100
            _ok(checks, s, f"{t} engine height = flight", ok, f"engine={engine} flight={flight}")
        # Negative: no jump on the flyer.
        checks.eq(s, t, "JumpPhase", checks.value(s, "fly0", "JumpPhase"))


def check_flight(checks: Checks, s: str) -> None:
    """Flight (systems/flight) on the Alt+4 Viking: climb, descend, camera follows, no jump."""
    for t in ("fly0", "flyUp", "flyDown"):
        checks.raw(s, t, ("H100", "Flight100", "Cam100", "FlightIs", "JumpPhase"))
    checks.raw(s, "", ("traceUp", "traceDown"))
    # Negative: no drift while no key is held.
    for t in ("traceHoldUp", "traceHoldDown"):
        v = _trace(checks, s, t)
        if v is not None:
            ok = len(v) == TRACE_SAMPLES and max(v) - min(v) <= FLIGHT_TOL_100
            _ok(checks, s, f"{t} holds", ok, f"{t}={v}")
    checks.true(s, "fly0", "FlightIs")
    _flight_heights(checks, s)
    _flight_camera(checks, s)


def _vista(checks: Checks, s: str) -> None:
    """The two vista Overlords: special type, player 8, height 64; no stock
    Overlord (it is tech-blocked and would give supply)."""
    checks.raw(s, "", ("vistaCount", "vistaStock", "vistaOwnerHeight"))
    checks.eq(s, "", "vistaCount", VISTA_OVERLORDS)
    checks.eq(s, "", "vistaStock", 0)
    vista = checks.need_text(s, "", "vistaOwnerHeight")
    if vista is not None:
        ok = vista.split() == ["8@6400"] * VISTA_OVERLORDS
        _ok(checks, s, "vista Overlords player 8 at height 64", ok, f"at={vista}")


def check_flight_group(checks: Checks) -> None:
    """The Alt+3 / Alt+4 test units, the flight climb, the vista Overlords and the feel extras."""
    s = "ba_flight"
    checks.raw(s, "", ("switchWaitTicks", "activeBefore"))
    check_take(checks, s, "up", VIKING)
    check_takes(checks, s)
    check_alt_back(checks, s)
    _vista(checks, s)
    check_flight(checks, s)
    # Key repeat (release+press every tick) must not slow the climb.
    rep = checks.num(s, "", "repeatClimb100")
    _ok(
        checks,
        s,
        "climb with key repeat = rate",
        rep is not None and abs(rep - FLIGHT_STEP_100) <= REPEAT_TOL_100,
        f"climb100={rep} want={FLIGHT_STEP_100}",
    )
    check_feel_extra(checks, s)
