"""Jump takeoff burst, clip time scales and landing recovery (R-JUMP-22),
and the water splashes (R-JUMP-8, group water)."""

from __future__ import annotations

import re

from project_root import project_root
from testkit.checks import Checks

from .bank_checks import _report

ROOT = project_root()
# Strafe and backpedal walk clips vs the stock walk rate (operator 2026-11-16).
STRAFE_RATE = 1.25
# Landing clip (c_JUMP_LAND_TIME) and the speed burst of a walk jump (BehaviorData SCOBAJumpBurst).
LAND_MS = 250
JUMP_CORE = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "core" / "jump.galaxy"
BEHAVIOR_DATA = ROOT / "src" / "SCOBA.SC2Map" / "Base.SC2Data" / "GameData" / "BehaviorData.xml"
SPEED_TOL100 = 2  # speed property back at the end, x100
CLIPS = 3  # Start, Air, End
SCALE_TOL100 = 4  # clip time scale, x100
STEP_ROWS = 12  # sampled loops after the press
FIRST_ROWS = 3  # loops of the push-off
LATE_ROWS = (8, 12)  # loops in the air, after the burst
PUSH_FACTOR = 1.2  # push-off step over the walk step
AIR_FACTOR = 1.1  # most air step over the walk step ...
AIR_SLACK1000 = 3  # ... plus this
LAND_TOL_MS = 70
RATE_KEYS = (
    "pressSpeed100",
    "burstSpeed100",
    "endSpeed100",
    "burstCount",
    "endBurstCount",
    "bursts",
    "startScale100",
    "landScale100",
    "pressStock100",
    "pressStep1000",
    "landMs",
    "doneMs",
)


def burst_speeds() -> tuple[float | None, float | None]:
    """SCOBAJumpBurst MoveSpeedMultiplier in the data, and c_JUMP_BURST_SPEED in the script."""
    data = re.search(
        r'<CBehaviorBuff id="SCOBAJumpBurst">.*?MoveSpeedMultiplier="([0-9.]+)"',
        BEHAVIOR_DATA.read_text(encoding="utf-8"),
        re.DOTALL,
    )
    script = re.search(r"const fixed c_JUMP_BURST_SPEED = ([0-9.]+);", JUMP_CORE.read_text(encoding="utf-8"))
    return (float(data.group(1)) if data else None, float(script.group(1)) if script else None)


def _ints(checks: Checks, section: str, key: str, sep: str | None) -> list[int]:
    """Whole numbers of a text value split on sep; none when it is missing (the checks fail on too few)."""
    text = checks.need_text(section, "", key)
    return [] if text is None else [int(x) for x in text.split(sep) if x]


def check_rates(checks: Checks, section: str, walk: bool, aim: bool = False) -> None:
    """R-JUMP-22: takeoff burst, clip time scales, and a short landing.

    Walk jump: the burst raises the engine move speed at the press and is
    gone at the end; Start plays at the walk clip rate with the burst, End
    at the walk clip rate; Air at 1. Stand jump (negative): no burst, all 1."""
    checks.raw(section, "", RATE_KEYS)
    scales = _ints(checks, section, "scaleLog", ";")
    steps = _ints(checks, section, "steps", None)
    print(f"{section} rates: scaleLog={scales} steps={steps}")
    checks.eq(section, "", "bursts", 1 if walk else 0)
    checks.eq(section, "", "burstCount", 1 if walk else 0)
    checks.eq(section, "", "endBurstCount", 0)
    # The engine speed property does not show the burst buff (jump/20261117-014046:
    # 310 at press and during the burst); engine travel below proves the burst.
    # The property is only asserted unchanged; raw values are reported.
    speeds = checks.nums(section, [("", "pressSpeed100"), ("", "endSpeed100")])
    ok = speeds is not None and abs(speeds[1] - speeds[0]) <= SPEED_TOL100
    _report(checks, f"{section} move speed property is back at the end", ok, f"press,end={speeds}")
    data_burst, script_burst = burst_speeds()
    _report(
        checks,
        f"{section} burst speed in script matches the data",
        data_burst is not None and data_burst == script_burst,
        f"data={data_burst} script={script_burst}",
    )
    _scales(checks, section, scales, data_burst if walk else None, aim)
    if walk:
        _push_off(checks, section, steps)
    _landing(checks, section)


def _scales(checks: Checks, section: str, scales: list[int], burst: float | None, aim: bool) -> None:
    """Clip time scales Start, Air, End: all 100 without a burst (a stand
    jump); with one, Start at the walk rate times the burst, End at the walk rate."""
    want: list[float] = [100.0, 100.0, 100.0]
    if burst is not None:
        stock = checks.need_num(section, "", "pressStock100")
        if stock is None:
            _report(checks, f"{section} clip time scales Start, Air, End", False, "pressStock100 missing")
            return
        rate = stock * (STRAFE_RATE if aim else 1.0)
        want = [rate * burst, 100.0, rate]
    ok = len(scales) >= CLIPS and all(
        abs(got - exp) <= SCALE_TOL100 for got, exp in zip(scales[:CLIPS], want, strict=True)
    )
    _report(
        checks,
        f"{section} clip time scales Start, Air, End",
        ok,
        f"scales={scales[:CLIPS]} want={[round(x) for x in want]}",
    )


def _push_off(checks: Checks, section: str, steps: list[int]) -> None:
    """Engine position: the first loops after the press are faster than
    the walk before it; the last sampled loops are not."""
    before = checks.need_num(section, "", "pressStep1000")
    enough = before is not None and len(steps) >= STEP_ROWS
    first, late = steps[:FIRST_ROWS], steps[LATE_ROWS[0] : LATE_ROWS[1]]
    ok = enough and before is not None and max(first) >= PUSH_FACTOR * before
    _report(checks, f"{section} hero moves faster at the push-off", ok, f"before={before} first={first}")
    ok = enough and before is not None and max(late) <= AIR_FACTOR * before + AIR_SLACK1000
    _report(checks, f"{section} burst is over in the air", ok, f"before={before} later={late}")


def _landing(checks: Checks, section: str) -> None:
    """Landing recovery: the End clip length over its time scale."""
    got = checks.nums(section, [("", "landMs"), ("", "doneMs"), ("", "landScale100")])
    if got is None or got[0] < 0 or got[1] < 0 or not got[2]:
        _report(checks, f"{section} landing recovery is short", False, f"land,done,scale={got}")
        return
    land, done, scale = got
    took = done - land
    want_ms = LAND_MS * 100.0 / scale
    ok = want_ms - LAND_TOL_MS <= took <= want_ms + LAND_TOL_MS
    _report(checks, f"{section} landing recovery is short", ok, f"took={took}ms want={want_ms}")


# --- group water (REQ-JUMP R-JUMP-8, operator 2026-12-16: water variants
# as the footfalls; one splash at the start, one per leg at the touchdown).
# Harness: testkit/galaxy/jump.galaxy gf_JtWater. The counts are the actor
# creates the script sends; that the splashes show is an operator check.

WATER_RAW = (
    "found",
    "wet",
    "depth100",
    "pressOk",
    "startSplashesAtPress",
    "splashesAtPress",
    "starts",
    "thumps",
    "thumpsWet",
    "splashes",
    "startSplashes",
    "ripples",
    "thumpActor",
)


def check_water(checks: Checks) -> None:
    s = "jump_water"
    checks.raw(s, "", WATER_RAW)
    checks.true(s, "", "found")
    checks.true(s, "", "wet")
    checks.true(s, "", "pressOk")
    # The start splash comes with the press, before the touchdown.
    checks.eq(s, "", "startSplashesAtPress", 1)
    checks.eq(s, "", "splashesAtPress", 1)
    checks.eq(s, "", "starts", 1)
    checks.eq(s, "", "thumps", 1)
    checks.eq(s, "", "thumpsWet", 1)
    # One at the start, two at the touchdown (one per leg), one ripple.
    checks.eq(s, "", "startSplashes", 1)
    checks.eq(s, "", "splashes", 3)
    checks.eq(s, "", "ripples", 1)
    # Negative: no dust in water.
    checks.false(s, "", "thumpActor")


def check_dry(checks: Checks) -> None:
    """Negative: the same jump on dry ground makes dust and no splash."""
    s = "jump_dry"
    checks.raw(s, "", WATER_RAW)
    checks.true(s, "", "found")
    checks.false(s, "", "wet")
    checks.true(s, "", "pressOk")
    checks.eq(s, "", "starts", 1)
    checks.eq(s, "", "thumps", 1)
    checks.eq(s, "", "thumpsWet", 0)
    checks.eq(s, "", "splashes", 0)
    checks.eq(s, "", "startSplashes", 0)
    checks.eq(s, "", "ripples", 0)
    checks.true(s, "", "thumpActor")
