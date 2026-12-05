"""baseai flight group: the Alt+4 Viking checks (form, morphs, right hold,
A / D). Split out of baseai.py (512-line limit)."""

from __future__ import annotations

from testkit.checks import Checks

from .baseai_common import _ok

VIKING_TYPE = "SCOBAVikingHero"  # c_HERO_VIKING_TYPE, flight mode
VIKING_LANDED = "SCOBAVikingHeroAssault"  # hero ground form (SCOBAHeroAssaultMode)
STOCK_FIGHTER = "VikingFighter"  # stock forms: must not appear on the hero
STOCK_LANDED = "VikingAssault"
VIKING_SPEED_100 = 1200  # UnitData SCOBAVikingHero Speed 12 (2026-11-18)
MORPH_KEYS = ("Order", "Type", "AssaultMorph", "FighterMorph", "Speed100", "Height100", "Abils")
GROUND_TOL_100 = 50  # a landed Viking stands within this of the ground
WALK_MIN_100 = 300  # a landed walk covers more than this
IMPACT_WAIT_100 = (100, 300)  # landing impact after this many 1/100 s
HERO_SIDE_MIN_100 = 100  # a hero on A moves more than this
RIGHT_HOLD_MIN_100 = 100  # a right hold + W moves the unit more than this
CAM_YAW_AWAY_MIN = 45  # right hold travel stays this far off the camera yaw
SIDE_ANGLE = 90  # A moves left of the camera yaw


def check_viking_form(checks: Checks, s: str, key: str) -> None:
    """The Alt+4 hero is the Viking in flight mode, not landed, not a Wraith."""
    checks.raw(s, "", tuple(key + k for k in ("Type", "Mover", "Height100")))
    checks.eq(s, "", key + "Type", VIKING_TYPE)
    checks.eq(s, "", key + "Mover", "Fly")
    t = checks.text(s, "", key + "Type")
    _ok(
        checks,
        s,
        f"{key} not landed, not a Wraith",
        t not in (VIKING_LANDED, STOCK_LANDED, "SCOBAWraithHero", None),
        f"type={t}",
    )


def check_viking_morph(checks: Checks, s: str) -> None:
    """Land and lift through the hero morph pair. The transition-model probe
    (ActorFromScope by name) is raw only: run 20261118-130934 showed it True
    before any morph and on a stock Viking."""
    for m in ("pre", "stockPre", "land", "stockLand", "lift"):
        checks.raw(s, "", tuple(m + k for k in MORPH_KEYS))
    # Negative: the stock morphs are gone from both hero forms, read from the
    # unit's ability list. UnitAbilityCheck is raw only: it returned True for
    # the stock name while the list lacked it (run 20261118-142817).
    checks.raw(s, "", ("heroStockAbil", "landStockAbil"))
    for m, own, stock in (
        ("pre", "SCOBAHeroAssaultMode", "AssaultMode"),
        ("land", "SCOBAHeroFighterMode", "FighterMode"),
        ("lift", "SCOBAHeroAssaultMode", "AssaultMode"),
    ):
        text = checks.need_text(s, "", m + "Abils")
        if text is not None:
            abils = text.split()
            ok = own in abils and stock not in abils
            _ok(checks, s, f"{m}: hero morph, no stock {stock}", ok, f"abils={abils}")
    checks.true(s, "", "landOrder")
    checks.eq(s, "", "landType", VIKING_LANDED)
    checks.between(s, "", "landHeight100", -GROUND_TOL_100, GROUND_TOL_100)
    # Lift-off keeps the hero type and its air speed (operator 2026-11-18:
    # the stock FighterMode made a stock VikingFighter, speed 2.75).
    checks.true(s, "", "liftOrder")
    checks.eq(s, "", "liftType", VIKING_TYPE)
    checks.eq(s, "", "liftSpeed100", VIKING_SPEED_100)
    lift = checks.text(s, "", "liftType")
    _ok(checks, s, "lift: not a stock fighter", lift is not None and lift != STOCK_FIGHTER, f"type={lift}")
    # The stock Viking still lands with the stock morph.
    checks.eq(s, "", "stockLandType", STOCK_LANDED)
    # Landing after Space / Ctrl and over other terrain (baseai_land.galaxy;
    # operator report 2026-11-18: the landed model floats).
    # lfTerrain: x,y:marineZ/ground/air/point x100/cliff. lfStockTrace: the stock VikingFighter.
    checks.raw(s, "", ("lfTerrain", "lfStockTrace"))
    for k in LAND_KEYS:
        checks.raw(s, "", tuple(k + f for f in ("Ground100", "Pre100", "Probe100", "Rest100", "Type", "Final100")))
        # Trace: above100/prop100.
        checks.raw(s, "", (k + "Prop100", k + "Trace"))
        checks.eq(s, "", k + "Type", VIKING_LANDED)
        checks.between(s, "", k + "Final100", -GROUND_TOL_100, GROUND_TOL_100)
    check_stomp(checks, s)


LAND_KEYS = ("lfFlat0", "lfFlatUp", "lfMove", "lfDown")
STOMP_KEYS = ("Type", "Slot", "Moved100", "FxSent", "Shake10k", "Crushed")


def check_stomp(checks: Checks, s: str) -> None:
    """Stomp config (systems/stomp) on the hero Viking (operator 2026-11-18:
    the Goliath's thump, effects, shake and doodad crushing). Flying: none.
    Landed, defaults: slot, fx switch on, shake, crush. Landed, all off by
    gf_StompConfig: none. The sound and effect look is an operator check."""
    checks.raw(s, "", ("stRow", "stLiftSlot"))
    for k in ("stFly", "stLand", "stOff"):
        checks.raw(s, "", tuple(k + f for f in STOMP_KEYS))
    # The row is configured: any row index, 0 included.
    checks.at_least(s, "", "stRow", 0)
    checks.eq(s, "", "stFlyType", VIKING_TYPE)
    checks.eq(s, "", "stFlySlot", -1)
    checks.eq(s, "", "stFlyFxSent", 0)
    checks.eq(s, "", "stFlyShake10k", 0)
    checks.eq(s, "", "stFlyCrushed", False)
    checks.eq(s, "", "stLandType", VIKING_LANDED)
    checks.at_least(s, "", "stLandSlot", 0)
    checks.gt(s, "", "stLandMoved100", WALK_MIN_100)
    checks.gt(s, "", "stLandFxSent", 0)
    checks.gt(s, "", "stLandShake10k", 0)
    checks.true(s, "", "stLandCrushed")
    checks.eq(s, "", "stOffType", VIKING_LANDED)
    checks.gt(s, "", "stOffMoved100", WALK_MIN_100)
    checks.eq(s, "", "stOffFxSent", 0)
    checks.eq(s, "", "stOffShake10k", 0)
    checks.eq(s, "", "stOffCrushed", False)
    checks.eq(s, "", "stLiftSlot", -1)
    check_feel(checks, s)


TURN_RATE = 90  # UnitData SCOBAVikingHeroAssault, degrees per second
TURN_05_MAX = 60  # 0.5 s at 90/s = 45, plus a start window
TURN_FAST_MIN = 150  # a stock-rate turn is (nearly) done in 0.5 s


def check_feel(checks: Checks, s: str) -> None:
    """Operator 2026-11-18: landed Viking turns slowly (also in place);
    landing has an impact and shake at touchdown."""
    for k in ("tnFly", "tnLand"):
        checks.raw(s, "", tuple(k + f for f in ("Order05", "Order3", "Script05", "Script3")))
    for f in ("Order05", "Script05"):
        checks.at_most(s, "", "tnLand" + f, TURN_05_MAX)
        checks.at_least(s, "", "tnLand" + f.replace("05", "3"), TURN_FAST_MIN)
        checks.at_least(s, "", "tnFly" + f, TURN_FAST_MIN)
    # Footfall dust / splash actors: baseai_feel.check_footfall.
    for k in ("imLand", "imLift", "imOff"):
        checks.raw(s, "", tuple(k + f for f in ("Fired", "Waited100", "Shake10k")))
    checks.eq(s, "", "imLandFired", 1)
    checks.between(s, "", "imLandWaited100", *IMPACT_WAIT_100)
    checks.gt(s, "", "imLandShake10k", 0)
    checks.eq(s, "", "imLiftFired", 0)
    checks.eq(s, "", "imLiftShake10k", 0)
    checks.eq(s, "", "imOffShake10k", 0)


SIDE_MOVE_MAX_100 = 50  # idle drift allowed, x100
SIDE_TURN_MAX = 10  # degrees
HERO_SIDE_TOL = 20  # degrees, travel vs camera yaw + 90 (turn-in at the start)


def check_side_keys(checks: Checks, s: str) -> None:
    """Regular unit: A / D do nothing (operator 2026-11-18). No flag, no
    move, no turn; the release does not stop a move order."""
    for k in ("sideA", "sideD"):
        checks.raw(s, "", tuple(k + f for f in ("Flag", "Moved100", "Turn", "MoveKept")))
        checks.eq(s, "", k + "Flag", False)
        checks.at_most(s, "", k + "Moved100", SIDE_MOVE_MAX_100)
        checks.at_most(s, "", k + "Turn", SIDE_TURN_MAX)
        checks.true(s, "", k + "MoveKept")
    # Positive control: a hero still moves on A, left of the camera yaw.
    keys = ("heroSideRegular", "heroSideYaw", "heroSideFlag", "heroSideDist100", "heroSideTravel", "heroSideEndFlag")
    checks.raw(s, "", keys)
    checks.eq(s, "", "heroSideRegular", False)
    checks.true(s, "", "heroSideFlag")
    checks.eq(s, "", "heroSideEndFlag", False)
    checks.gt(s, "", "heroSideDist100", HERO_SIDE_MIN_100)
    got = checks.nums(s, [("", "heroSideTravel"), ("", "heroSideYaw")])
    ok = got is not None and _angle_off(got[0], got[1] + SIDE_ANGLE) <= HERO_SIDE_TOL
    _ok(checks, s, "hero A: travel = camera yaw + 90", ok, f"travel, yaw={got}")


ANGLE_TOL = 10  # degrees, travel vs facing


def _angle_off(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


def check_right_hold(checks: Checks, s: str) -> None:
    """Regular unit, right hold + W: camera orbit only, no facing lock, the
    unit travels along and faces its own direction, not the camera yaw."""
    keys = (
        "rhFacing0",
        "rhFacingTrace",
        "rhCamYaw",
        "rhTravel",
        "rhFacing",
        "rhDist100",
        "rhStrafe",
        "rhRotateUnit",
        "rhRotateCamera",
        "rhNoTurn",
        "rhTps",
    )
    checks.raw(s, "", keys)
    checks.eq(s, "", "rhStrafe", False)
    checks.eq(s, "", "rhRotateUnit", False)
    checks.true(s, "", "rhRotateCamera")
    checks.eq(s, "", "rhNoTurn", 0)
    checks.eq(s, "", "rhTps", False)
    got = checks.nums(s, [("", k) for k in ("rhFacing0", "rhCamYaw", "rhTravel", "rhFacing", "rhDist100")])
    if got is None:
        _ok(checks, s, "right hold: unit moved", False, "facing, camera yaw, travel or distance missing")
        return
    facing0, cam_yaw, travel, facing, dist = got
    _ok(checks, s, "right hold: unit moved", dist > RIGHT_HOLD_MIN_100, f"dist100={dist}")
    # Travel along the facing. The start drift (one turn of ~12 at the W
    # press, runs 20261118-130934 / -132438) is raw: rhFacing0 vs trace.
    _ok(
        checks,
        s,
        "right hold: travel = own facing",
        _angle_off(facing, travel) <= ANGLE_TOL,
        f"travel={travel} facing0={facing0} facing={facing}",
    )
    # Negative: not along the camera yaw (the old facing lock / strafe).
    _ok(
        checks,
        s,
        "right hold: not camera yaw",
        _angle_off(travel, cam_yaw) > CAM_YAW_AWAY_MIN,
        f"travel={travel} camYaw={cam_yaw}",
    )
