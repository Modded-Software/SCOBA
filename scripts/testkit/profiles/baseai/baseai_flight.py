"""baseai flight group: the Alt+4 regular unit (speed, PNC only, flight
height), and the flight checks the macro group shares. Scenarios in
scripts/testkit/galaxy/baseai/baseai_flight.galaxy."""

from __future__ import annotations

from itertools import pairwise

from testkit.checks import Checks

from .baseai_common import _ok
from .baseai_feel import check_feel_extra
from .baseai_viking import check_right_hold, check_side_keys, check_viking_form, check_viking_morph

FLIGHT_STEP_100 = 400  # c_FLIGHT_RATE 4 per s, held 1 s
FLIGHT_TOL_100 = 100  # one tick each end (0.0625 s x 8 = 0.5) plus blend
TRACE_SAMPLES = 4  # samples of a hold trace
CAM_TOL_100 = 2  # camera height = base + flight, rounding
REPEAT_TOL_100 = 50  # climb with key repeat against the rate
CHASE_MOVED_MIN_100 = 500  # a ground right click moves the regular unit at least this far
PATH_STEPS = 8  # 0.25 s steps of a path sample
STEP_S = 0.25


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
            # The engine height matches the tracked flight height.
            ok = abs(engine - flight) <= FLIGHT_TOL_100
            _ok(checks, s, f"{t} engine height = flight", ok, f"engine={engine} flight={flight}")
        # Negative: no jump on the flyer.
        checks.eq(s, t, "JumpPhase", checks.value(s, "fly0", "JumpPhase"))


def check_flight(checks: Checks, s: str) -> None:
    """Wraith flight (systems/flight): climb, descend, camera follows, no jump."""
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


SPEED_TOL = 0.10  # +-10 % of the reference ground speed
HEIGHT_KEYS = (
    ("mA", "Blend", "After"),
    ("mB", "Blend", "After"),
    ("mC", "Climb", "After"),
    ("mD", "Climb", "After"),
    ("mE", "Blend", "After"),
    ("mF", "Blend", "After"),
)
SPEED_KEYS = (
    "speedData100",
    "speedProp100",
    "speedNormal100",
    "speedTosh100",
    "speedW100",
    "speedMouse100",
    "speedFree100",
)


VISTA_OVERLORDS = 2  # SCOBAVistaOverlord in Objects


def _regular(checks: Checks, s: str) -> None:
    """Regular unit: PNC only, TPS refused, a ground right click moves it."""
    checks.true(s, "", "wraithActive")
    # Regular unit: PNC only. TPS on is refused (operator 2026-11-18).
    checks.eq(s, "", "wraithTps", False)
    checks.eq(s, "", "backTps", False)
    checks.eq(s, "", "tpsBehavior", 0)
    checks.raw(s, "", ("tpsOnOrder", "tpsRefused"))
    check_right_hold(checks, s)
    check_side_keys(checks, s)
    checks.eq(s, "", "chaseStand0", 0)  # regular unit: Chase always Move
    checks.eq(s, "", "chaseStand1", 0)
    moved = checks.num(s, "", "chaseMoved100")
    _ok(
        checks,
        s,
        "ground right click moves the regular unit",
        moved is not None and moved > CHASE_MOVED_MIN_100,
        f"moved100={moved} refused={checks.value(s, '', 'chaseRefused')} move={checks.value(s, '', 'chaseMoveOrder')}",
    )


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


def _paths(checks: Checks, s: str, prop: float) -> None:
    """Negative: no slow step (a stop between move orders). Each 0.25 s step at least 90 % of full speed."""
    checks.eq(s, "", "freeTps", False)
    floor = (1 - SPEED_TOL) * prop * STEP_S
    for t in ("W", "M", "F"):
        checks.raw(s, t, ("Move", "Cur100", "Path"))
        path = checks.need_text(s, t, "Path")
        if path is None:
            continue
        pts = [tuple(int(c) for c in p.split(",")) for p in path.replace("|", " ").split()]
        steps = [round(((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5) for a, b in pairwise(pts)]
        ok = len(steps) == PATH_STEPS and min(steps) >= floor
        _ok(checks, s, f"{t} no slow step", ok, f"steps100={steps} floor={floor:.0f}")


def _speeds(checks: Checks, s: str) -> None:
    """The controlled unit moves at its own speed by keys, mouse and free cursor; not at Tosh's."""
    checks.raw(s, "", (*SPEED_KEYS, "camYaw", "mouseForward", "forward"))
    got = checks.nums(s, [("", k) for k in SPEED_KEYS])
    if got is None:
        _ok(checks, s, "speed values", False, "a speed value is missing")
        return
    v = dict(zip(SPEED_KEYS, got, strict=True))
    _paths(checks, s, v["speedProp100"])
    # Reference: the controlled unit's own speed (engine property), which
    # is its data speed (no speed behavior on the Wraith).
    ref = v["speedProp100"]
    _ok(
        checks,
        s,
        "speed property = unit data speed",
        ref > 0 and abs(ref - v["speedData100"]) <= SPEED_TOL * ref,
        f"prop={ref} data={v['speedData100']}",
    )
    for k in ("speedW100", "speedMouse100", "speedFree100"):
        _ok(checks, s, f"{k} = Wraith speed", ref > 0 and abs(v[k] - ref) <= SPEED_TOL * ref, f"{k}={v[k]} ref={ref}")
        # Negative: not the hero's (Tosh) speed.
        _ok(
            checks,
            s,
            f"{k} not Tosh speed",
            abs(v[k] - v["speedTosh100"]) > SPEED_TOL * ref,
            f"{k}={v[k]} tosh={v['speedTosh100']}",
        )


def check_flight_group(checks: Checks) -> None:
    """Viking speed through WASD and LMB+RMB, and the raw height methods."""
    s = "ba_flight"
    _regular(checks, s)
    check_viking_form(checks, s, "vikStart")
    check_viking_form(checks, s, "vikEnd")
    _vista(checks, s)
    check_viking_morph(checks, s)
    check_feel_extra(checks, s)
    _speeds(checks, s)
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
    for m, a, b in HEIGHT_KEYS:
        checks.raw(s, m, ("Start100", "Stop100", a, b))
