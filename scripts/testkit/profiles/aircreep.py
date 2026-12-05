"""Air creep profile (REQ-AIR-CREEP): Mutalisks vs Wraiths.

Groups: timer (the live map-start schedule), wave, route, fight, ground,
cap. Engine reads only. Size (actor scale 5) has no engine getter: operator
check; a host test reads it from the data. Speed and weapon range: the host
test reads them from the data.
"""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict

import workpaths
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .aircreep_timer import BALANCE_STEP, TERRAN_PER_DIR, ZERG_MAX_PER_DIR, ZERG_MIN_PER_DIR, check_timer
from .bank_checks import _report
from .registry import PROFILE_BANKS, profile_output

ROOT = project_root()
GROUPS = ("timer", "wave", "route", "fight", "ground", "cap", "balance")
X_RADIUS = 16.0  # X Top / X Bottom region radius (src 8, built x2)
HEIGHT = 72.0
HEIGHT_TOL = 2.0
SPACING = 6.0  # c_AIR_CREEP_SPACING, slot to formation centre
# Spawn to home structure: the second formation centre is 3 x SPACING to the
# side; its farthest slot is 24 away. Slack 5.
HOME_TOL = 29.0
# Two targets of one formation: opposite octagon slots are 2 x SPACING
# apart. Slack for the engine moving an order point.
FORMATION_SPAN = 2.0 * SPACING + 1.0
CAP = 32


class Side(BaseModel):
    """One air creep side: unit type, owner and its one weapon."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    type: str
    owner: int
    weapon: str


SIDES = {
    "zerg": Side(type="SCOBAMutalisk", owner=4, weapon="SCOBAAirGlaive"),
    "terran": Side(type="SCOBAWraith", owner=1, weapon="SCOBAWraithA"),
}


class UnknownGroup(SystemExit):
    """SC2_TEST_GROUP names no aircreep group."""

    def __init__(self, group: str) -> None:
        super().__init__(f"unknown aircreep group: {group}; choose all or one of {', '.join(GROUPS)}")


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def _num(checks: Checks, s: str, key: str) -> float | None:
    raw = checks.num(s, "", key)
    return None if raw is None else int(raw) / 100.0


def _in_x(checks: Checks, s: str, tag: str, which: str) -> bool:
    d = _num(checks, s, f"{tag}{which}100")
    return d is not None and d <= X_RADIUS


def _raw(checks: Checks, s: str, tag: str) -> None:
    keys = (
        "Type",
        "Owner",
        "At100",
        "Height100",
        "Life100",
        "LifeMax100",
        "Orders",
        "Weapons",
        "Weapon1",
        "Weapon2",
        "O0Abil",
        "O0Cmd",
        "O0Top100",
        "O0Bottom100",
        "O0Center100",
        "O1Abil",
        "O1Cmd",
        "O1Top100",
        "O1Bottom100",
    )
    checks.raw(s, tag, keys)


def _hits(checks: Checks, s: str) -> None:
    checks.raw(s, "", ("creepHits", "otherHits", "hitSources"))


# --- wave -------------------------------------------------------------------
def _check_wave_unit(checks: Checks, s: str, tag: str, side: str) -> None:
    want = SIDES[side]
    checks.true(s, tag, "Valid")
    checks.eq(s, tag, "Type", want.type)
    checks.eq(s, tag, "Owner", want.owner)
    home = _num(checks, s, f"{tag}Home100")
    _report(checks, f"{s} {tag} at home", home is not None and home <= HOME_TOL, f"dist={home}")
    # Negative: no stock weapon left once the unit is handed out.
    checks.eq(s, tag, "Weapons", 1)
    checks.eq(s, tag, "Weapon1", want.weapon)
    # First order: attack-move into one X; then patrol (move, command 1) to the other.
    checks.eq(s, tag, "O0Abil", "attack")
    checks.eq(s, tag, "O1Abil", "move")
    checks.eq(s, tag, "O1Cmd", 1)
    top_first = _in_x(checks, s, tag, "O0Top")
    bottom_first = _in_x(checks, s, tag, "O0Bottom")
    _report(
        checks,
        f"{s} {tag} first X is Top or Bottom",
        top_first != bottom_first,
        f"top={top_first} bottom={bottom_first}",
    )
    second_ok = _in_x(checks, s, tag, "O1Bottom") if top_first else _in_x(checks, s, tag, "O1Top")
    _report(checks, f"{s} {tag} patrol to the other X", second_ok, f"topFirst={top_first}")
    # Negative: never X Center.
    for o in ("O0", "O1"):
        c = _num(checks, s, f"{tag}{o}Center100")
        _report(checks, f"{s} {tag} negative: {o} not at X Center", c is not None and c > X_RADIUS, f"dist={c}")


def _xy(checks: Checks, s: str, tag: str, key: str) -> tuple[float, float] | None:
    raw = checks.text(s, tag, key)
    if not isinstance(raw, str) or "," not in raw:
        return None
    x, y = raw.split(",", 1)
    return int(x) / 100.0, int(y) / 100.0


def _span(points: list[tuple[float, float] | None]) -> float | None:
    if any(p is None for p in points):
        return None
    pts = [p for p in points if p is not None]
    return max((((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a in pts for b in pts), default=0.0)


def check_sizes(checks: Checks) -> None:
    s = "ac_sizes"
    keys = (
        "draws",
        "zergMin",
        "zergMax",
        "zergMean100",
        "zergN4",
        "zergN5",
        "zergN6",
        "terranMin",
        "terranMax",
        "terranMean100",
    )
    checks.raw(s, "", keys)
    checks.eq(s, "", "terranMin", TERRAN_PER_DIR)
    checks.eq(s, "", "terranMax", TERRAN_PER_DIR)
    # Zerg: 4..6. Negative: never 3 or 7. All three sizes drawn; mean near 5
    # (600 draws of a uniform 4..6: sd of the mean 0.033; window 5 +- 0.2).
    checks.eq(s, "", "zergMin", ZERG_MIN_PER_DIR)
    checks.eq(s, "", "zergMax", ZERG_MAX_PER_DIR)
    for n in range(ZERG_MIN_PER_DIR, ZERG_MAX_PER_DIR + 1):
        checks.gt(s, "", f"zergN{n}", 0)
    checks.between(s, "", "zergMean100", 480, 520)


def check_wave(checks: Checks) -> None:
    check_sizes(checks)
    for side in ("zerg", "terran"):
        s = f"ac_wave_{side}"
        checks.raw(s, "", ("home100", "made", "units", "armTicks", "before", "after", "otherSide"))
        made = checks.whole(s, "", "made")
        if made is None:
            _report(checks, f"{s} made read", False, "made=None")
            continue
        tags = [f"u{i}" for i in range(1, made + 1)]
        lates = [f"late{i}" for i in range(1, made + 1)]
        for tag in tags + lates:
            _raw(checks, s, tag)
        if side == "terran":
            checks.eq(s, "", "made", 2 * TERRAN_PER_DIR)
        else:
            checks.between(s, "", "made", 2 * ZERG_MIN_PER_DIR, 2 * ZERG_MAX_PER_DIR)
        checks.eq(s, "", "units", made)
        # The stock weapons went before the wait ran out (16 ticks).
        checks.lt(s, "", "armTicks", 16)
        checks.eq(s, "", "before", 0)
        checks.eq(s, "", "after", made)
        # Negative: a wave of one side makes none of the other.
        checks.eq(s, "", "otherSide", 0)
        # Birth (operator 2026-11-20): every Mutalisk starts its Birth clip
        # and the engine reports a clip in that slot. Negative: no Wraith does.
        checks.raw(s, "", ("births", "birthLen100"))
        if side == "zerg":
            checks.eq(s, "", "births", made)
            checks.gt(s, "", "birthLen100", 0)
        else:
            checks.eq(s, "", "births", 0)
            checks.at_most(s, "", "birthLen100", 0)
        for tag in tags:
            _check_wave_unit(checks, s, tag, side)
        # Formations: one per X, sized per side; each flies to one spot.
        top = [t for t in tags if _in_x(checks, s, t, "O0Top")]
        bottom = [t for t in tags if _in_x(checks, s, t, "O0Bottom")]
        lo, hi = (TERRAN_PER_DIR, TERRAN_PER_DIR) if side == "terran" else (ZERG_MIN_PER_DIR, ZERG_MAX_PER_DIR)
        for name, group in (("Top", top), ("Bottom", bottom)):
            _report(
                checks, f"{s} formation to X {name} size", lo <= len(group) <= hi, f"n={len(group)} want={lo}..{hi}"
            )
            span = _span([_xy(checks, s, t, "O0At100") for t in group])
            _report(
                checks,
                f"{s} formation to X {name} first targets together",
                span is not None and span <= FORMATION_SPAN,
                f"span={span} max={FORMATION_SPAN}",
            )
            span2 = _span([_xy(checks, s, t, "O1At100") for t in group])
            _report(
                checks,
                f"{s} formation to X {name} patrol targets together",
                span2 is not None and span2 <= FORMATION_SPAN,
                f"span={span2} max={FORMATION_SPAN}",
            )
            # Negative: formation members do not share one point.
            pts = [_xy(checks, s, t, "O0At100") for t in group]
            distinct = len({p for p in pts if p is not None}) == len(group)
            _report(checks, f"{s} formation to X {name} negative: no shared slot", distinct, f"points={pts}")
        for tag in lates:
            h = _num(checks, s, f"{tag}Height100")
            _report(
                checks,
                f"{s} {tag} height",
                h is not None and abs(h - HEIGHT) <= HEIGHT_TOL,
                f"height={h} want={HEIGHT}",
            )
            # One weapon, the air-only SCOBA weapon; no ground weapon (negative).
            checks.eq(s, tag, "Weapons", 1)
            checks.eq(s, tag, "Weapon1", SIDES[side].weapon)
            checks.eq(s, tag, "Weapon2", "")


# --- route ------------------------------------------------------------------
def check_route(checks: Checks) -> None:
    for side, first, second in (("zerg", "Top", "Bottom"), ("terran", "Bottom", "Top")):
        s = f"ac_route_{side}"
        for tag in ("t0", "p0", "p2", "p6"):
            _raw(checks, s, tag)
        checks.raw(s, "", ("patrolMs", "p2First100", "p6First100"))
        checks.eq(s, "t0", "O0Abil", "attack")
        checks.eq(s, "t0", "Weapons", 1)
        _report(checks, f"{s} first leg to X {first}", _in_x(checks, s, "t0", f"O0{first}"), "")
        # Negative: the first leg does not go to the other X.
        _report(checks, f"{s} negative: first leg not to X {second}", not _in_x(checks, s, "t0", f"O0{second}"), "")
        checks.gt(s, "", "patrolMs", 0)
        # Patrol starts on arrival: one order left, move command 1, to the other X.
        checks.eq(s, "p0", "Orders", 1)
        checks.eq(s, "p0", "O0Abil", "move")
        checks.eq(s, "p0", "O0Cmd", 1)
        _report(checks, f"{s} patrol to X {second}", _in_x(checks, s, "p0", f"O0{second}"), "")
        d = _num(checks, s, f"p0{first}100")
        _report(checks, f"{s} patrol starts at X {first}", d is not None and d <= X_RADIUS + 2.0, f"dist={d}")
        # The X trigger does not send it down a lane (negative): it keeps its patrol.
        checks.false(s, "p0", "Attacking")
    # The loop: near the far end it turns back to the first X, still patrolling.
    s = "ac_route_zerg"
    checks.eq(s, "p6", "O0Abil", "move")
    checks.eq(s, "p6", "O0Cmd", 1)
    checks.eq(s, "p6", "Orders", 1)
    d2 = _num(checks, s, "p2First100")
    d6 = _num(checks, s, "p6First100")
    # Net progress toward the first X: the engine patrols slowly near the
    # turn (2.5 in 8 s, 20261129-231x); a unit still outbound grows d.
    _report(
        checks,
        f"{s} patrol turns back to X Top",
        d2 is not None and d6 is not None and d6 < d2 - 1.0,
        f"d2={d2} d6={d6}",
    )


# --- fight ------------------------------------------------------------------
def check_fight(checks: Checks) -> None:
    s = "ac_fight"
    for tag in ("m0", "w0", "m1", "w1"):
        _raw(checks, s, tag)
    checks.raw(s, "", ("crowd", "crowdTypes"))
    _hits(checks, s)
    checks.eq(s, "", "crowd", 0)
    # Engine damage events between the two: both directions together.
    checks.gt(s, "", "creepHits", 1)
    for tag in ("m", "w"):
        checks.eq(s, tag + "0", "Weapons", 1)
        start = checks.num(s, tag + "0", "Life100")
        checks.eq(s, tag + "0", "Life100", checks.value(s, tag + "0", "LifeMax100"))
        end = checks.num(s, tag + "1", "Life100")
        alive = checks.value(s, tag + "1", "Alive")
        hurt = start is not None and (alive is False or (end is not None and end < start))
        _report(checks, f"{s} {tag} hurt in the fight", hurt, f"start={start} end={end} alive={alive}")


# --- ground -----------------------------------------------------------------
def check_ground(checks: Checks) -> None:
    for name in ("wraith", "muta"):
        s = f"ac_ground_{name}"
        for tag in ("c0", "c1"):
            _raw(checks, s, tag)
        keys = (
            "crowd",
            "crowdTypes",
            "crowdEnd",
            "crowdEndTypes",
            "groundType",
            "airType",
            "groundLife0",
            "groundLife1",
            "airLife0",
            "airLife1",
            "groundAlive",
            "airAlive",
        )
        checks.raw(s, "", keys)
        _hits(checks, s)
        checks.eq(s, "", "crowd", 0)
        checks.eq(s, "", "crowdEnd", 0)
        checks.eq(s, "c0", "Weapons", 1)
        checks.gt(s, "", "groundLife0", 0)
        checks.gt(s, "", "airLife0", 0)
        # Negative: no damage event from the air creep on the ground unit or
        # on the other air unit. Other sources (lane spore cannons) are raw.
        checks.eq(s, "", "creepHits", 0)
        checks.true(s, "", "groundAlive")
        checks.true(s, "", "airAlive")
        checks.false(s, "c1", "Attacking")
    s = "ac_ground_bc"
    _raw(checks, s, "c1")
    _hits(checks, s)
    checks.eq(s, "", "creepHits", 0)
    checks.raw(s, "", ("placedBcs", "crowd", "crowdTypes", "bcValid", "bcOwner", "bcLife0", "bcLife1"))
    checks.eq(s, "", "crowd", 0)
    checks.true(s, "", "bcValid")
    checks.gt(s, "", "bcLife0", 0)
    checks.false(s, "c1", "Attacking")


# --- cap --------------------------------------------------------------------
CAP_KEYS = ("preset", "made1", "after1", "made2", "after2")


def check_cap(checks: Checks) -> None:
    s = "ac_cap_zerg"
    checks.raw(s, "", CAP_KEYS)
    checks.eq(s, "", "preset", CAP - 1)
    checks.eq(s, "", "made1", 1)
    checks.eq(s, "", "after1", CAP)
    # Negative: no unit past the cap.
    checks.eq(s, "", "made2", 0)
    checks.eq(s, "", "after2", CAP)
    s = "ac_cap_terran"
    checks.raw(s, "", CAP_KEYS)
    checks.eq(s, "", "preset", CAP)
    checks.eq(s, "", "made1", 0)
    checks.eq(s, "", "after1", CAP)


# --- balance ----------------------------------------------------------------
BALANCE_CASES = {
    # case: (own preset, enemy preset, expected step per formation)
    "behind": (2, 10, BALANCE_STEP),
    "ahead": (10, 2, -BALANCE_STEP),
    "equal": (5, 5, 0),
}


def check_balance(checks: Checks) -> None:
    for side in ("zerg", "terran"):
        base = (TERRAN_PER_DIR, TERRAN_PER_DIR) if side == "terran" else (ZERG_MIN_PER_DIR, ZERG_MAX_PER_DIR)
        for case, (own, enemy, step) in BALANCE_CASES.items():
            s = f"ac_bal_{side}_{case}"
            keys = (
                "presetOwn",
                "presetEnemy",
                "sawOwn",
                "sawEnemy",
                "balance",
                "sizeA",
                "sizeB",
                "made",
                "afterOwn",
                "afterEnemy",
            )
            checks.raw(s, "", keys)
            checks.eq(s, "", "presetOwn", own)
            checks.eq(s, "", "presetEnemy", enemy)
            # The wave read the counts before it made a unit.
            checks.eq(s, "", "sawOwn", own)
            checks.eq(s, "", "sawEnemy", enemy)
            checks.eq(s, "", "balance", step)
            for key in ("sizeA", "sizeB"):
                checks.between(s, "", key, base[0] + step, base[1] + step)
            # Negatives: ahead never above the base size, behind never below.
            if step < 0:
                for key in ("sizeA", "sizeB"):
                    checks.lt(s, "", key, base[1] + 1)
            if step > 0:
                for key in ("sizeA", "sizeB"):
                    checks.gt(s, "", key, base[0] - 1)
            sizes = checks.nums(s, [("", "sizeA"), ("", "sizeB")])
            made = checks.need_num(s, "", "made")
            if sizes is None or made is None:
                _report(checks, f"{s} sizes and made read", False, f"sizes={sizes} made={made}")
                continue
            checks.eq(s, "", "made", sum(sizes))
            checks.eq(s, "", "afterOwn", own + made)
            # Negative: a wave of one side makes none of the other.
            checks.eq(s, "", "afterEnemy", enemy)


CHECKS = {
    "timer": check_timer,
    "wave": check_wave,
    "route": check_route,
    "fight": check_fight,
    "ground": check_ground,
    "cap": check_cap,
    "balance": check_balance,
}


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="aircreep",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("aircreep"),
        bank_names=PROFILE_BANKS["aircreep"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "aircreep.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "aircreep_cases.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/aircreep/common",
            "scripts/test/aircreep/aircreep",
            "scripts/test/aircreep/aircreep_cases",
        ),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_AirCreepTest_Init();"),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.eq("ac_end", "", "RealClicks", 0)
    group = selected_group()
    print(f"group: {group}")
    for name in GROUPS:
        if group in ("all", name):
            CHECKS[name](checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="aircreep",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("aircreep"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["aircreep"],
        ready_section="ac_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
