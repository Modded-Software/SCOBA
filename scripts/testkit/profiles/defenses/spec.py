"""Map defense test (REQ-DEFENSES): the Sunken Colony and the Spore Cannon
replace the placed crawlers and carry their former tune; the Queen, the
Infestor and both crawlers are back to stock.

Stock values below are read from the Void Story stack (scripts/hitvolumes/
resolve.py STACK), highest layer that sets the field:
- Infestor, InfestorBurrowed LifeMax 90 (void campaign); Infestor
  EnergyMax 200 (liberty mod).
- SpineCrawler LifeMax 300; weapon ImpalerTentacle range 7, period 1.85
  (liberty mod, swarm mod).
- SporeCrawler LifeMax 400; weapon AcidSpew range 7, period 0.8608
  (liberty mod).
- Queen weapons AcidSpines, Talons (liberty mod), TalonsMissile (swarm mod).
- SporeCannon Footprint Footprint3x3Contour (liberty campaign).
- SporeCrawlerU 15, +30 Biological (liberty mod, void mod).

The stock Spore Cannon missile flies straight up and never hits (run
20261201-141533: 4 launches at the Mutalisk, 0 impacts). The cannon fires
the Spore Crawler shot instead, drawn 8x (operator 2026-12-01).

How the shots look and sound is an operator check.
"""

from __future__ import annotations

import itertools
import os
import statistics
from pathlib import Path

import workpaths
from project_root import project_root

from ...map_builder import TestMapSpec
from ...runner import TestRunSpec
from ..registry import PROFILE_BANKS, profile_output

ROOT = project_root()
GROUPS = ("stats", "sunken", "spore")
PLACED_SUNKEN = 12
PLACED_CANNON = 14
TUNED_LIFE = 2000
SUNKEN_HIT = 50  # Marine: armor 0
SUNKEN_PERIOD_MS = 1200
STOCK = {
    "Infestor": {"LifeMax": 90, "EnergyMax": 200},
    "InfestorBurrowed": {"LifeMax": 90},
    "SpineCrawler": {"LifeMax": 300, "Weapon1": "ImpalerTentacle", "Weapon1Range100": 700, "PeriodMs": 1850},
    "SporeCrawler": {"LifeMax": 400, "Weapon1": "AcidSpew", "Weapon1Range100": 700, "PeriodMs": 861},
}
QUEEN_WEAPONS = {"AcidSpines", "Talons", "TalonsMissile"}


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise SystemExit(f"unknown defenses group: {group}; choose all or one of {', '.join(GROUPS)}")
    return group


def map_spec() -> TestMapSpec:
    galaxy = ROOT / "scripts" / "testkit" / "galaxy"
    return TestMapSpec(
        profile="defenses",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("defenses"),
        bank_names=PROFILE_BANKS["defenses"],
        galaxy_files=(galaxy / "common.galaxy", galaxy / "defenses.galaxy"),
        galaxy_includes=("scripts/test/defenses/common", "scripts/test/defenses/defenses"),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_DefTest_Init();"),
    )


def on_ready(ctx, data: dict) -> None:
    return


def hits(log: str | None) -> list[tuple[int, int]]:
    """The "ms:amount " log of gf_DefWatch as (ms, amount) pairs."""
    out = []
    for item in (log or "").split():
        ms, amount = item.split(":")
        out.append((int(ms), int(amount)))
    return out


def gaps(pairs: list[tuple[int, int]]) -> list[int]:
    return [b[0] - a[0] for a, b in itertools.pairwise(pairs)]


def is_unit_scale(text) -> bool:
    """An actor Scale as the catalog reads it ("1.000000", "1,1,1"), or unset."""
    if text in (None, ""):
        return True
    try:
        return all(abs(float(part) - 1.0) < 1e-6 for part in str(text).split(","))
    except ValueError:
        return False


def _record(checks, section: str, key: str, ok: bool, got, want: str) -> None:
    status = "PASS" if ok else "FAIL"
    print(f"{section} {key}: got={got} want={want} {status}")
    checks.results.append({"section": section, "tag": "", "key": key, "got": str(got), "want": want, "status": status})
    if not ok:
        checks.failures += 1


def check_placed(checks) -> None:
    s = "placed"
    print(f"{s} raw: {checks.data.get(s, {})}")
    checks.eq(s, "", "SunkenColony", PLACED_SUNKEN)
    checks.eq(s, "", "SporeCannon", PLACED_CANNON)
    # Negative cases: no crawler is left on the map.
    checks.eq(s, "", "SpineCrawler", 0)
    checks.eq(s, "", "SporeCrawler", 0)


def check_stats(checks) -> None:
    s = "stats"
    print(f"{s} raw: {checks.data.get(s, {})}")
    checks.true(s, "", "spot")
    for unit, want in STOCK.items():
        for key, value in want.items():
            if key == "PeriodMs":
                checks.between(s, unit, "Weapon1PeriodMs", int(value * 0.9), int(value * 1.1))
            else:
                checks.eq(s, unit, key, value)
    for unit in ("SpineCrawler", "SporeCrawler"):
        checks.eq(s, unit, "WeaponCount", 1)
    count = checks.value(s, "Queen", "WeaponCount") or 0
    got = {checks.value(s, "Queen", f"Weapon{i}") for i in range(1, count + 1)}
    _record(checks, s, "QueenWeapons", got == QUEEN_WEAPONS, sorted(str(g) for g in got), str(sorted(QUEEN_WEAPONS)))
    checks.eq(s, "SunkenColony", "LifeMax", TUNED_LIFE)
    checks.eq(s, "SunkenColony", "Weapon1", "SunkenColony")
    checks.eq(s, "SunkenColony", "Weapon1Range100", 700)
    checks.between(s, "SunkenColony", "Weapon1PeriodMs", 1100, 1300)
    checks.eq(s, "SporeCannon", "LifeMax", TUNED_LIFE)
    checks.eq(s, "SporeCannon", "WeaponCount", 1)
    checks.eq(s, "SporeCannon", "Weapon1", "SporeCannon")
    checks.eq(s, "SporeCannon", "Weapon1Range100", 12800)
    checks.between(s, "SporeCannon", "Weapon1PeriodMs", 3600, 4400)
    checks.eq(s, "SporeCannon", "Footprint", "Footprint3x3Contour")
    # Negative case: the old 2x cannon scale is gone.
    scale = checks.value(s, "SporeCannon", "ActorScale")
    _record(checks, s, "SporeCannonActorScale", is_unit_scale(scale), scale, "stock (unset or 1)")


def check_sunken(checks) -> None:
    s = "sunken"
    print(f"{s} raw: {checks.data.get(s, {})}")
    checks.true(s, "", "spot")
    ground = hits(checks.value(s, "", "groundLog"))
    amounts = sorted({a for _ms, a in ground})
    _record(checks, s, "groundAmounts", amounts == [SUNKEN_HIT], amounts, f"[{SUNKEN_HIT}]")
    # 9 s at 1.2 s: about 7 shots; the stock 2.1 s gives at most 5.
    checks.between(s, "", "groundHits", 6, 9)
    step = gaps(ground)
    median = statistics.median(step) if step else None
    _record(checks, s, "groundGapMedianMs", median is not None and 900 <= median <= 1600, median, "900..1600")
    # Negative case: no shot at an air unit.
    checks.eq(s, "", "airHits", 0)
    checks.eq(s, "", "airLost", 0)


def check_spore(checks) -> None:
    s = "spore"
    print(f"{s} raw: {checks.data.get(s, {})}")
    checks.true(s, "", "spot")
    # Range 20, past the stock crawler 7. 14 s at period 4: 2 to 4 hits.
    checks.between(s, "", "airHits", 2, 4)
    air = hits(checks.value(s, "", "airLog"))
    amounts = sorted({a for _ms, a in air})
    # SporeCrawlerU on a Mutalisk (Biological): 15 + 30 less armor. Raw
    # amounts are printed above; the window allows armor 0 to 2.
    _record(checks, s, "airAmounts", bool(amounts) and all(40 <= a <= 45 for a in amounts), amounts, "each 40..45")
    step = gaps(air)
    median = statistics.median(step) if step else None
    _record(checks, s, "airGapMedianMs", median is not None and 3000 <= median <= 5000, median, "3000..5000")
    # The same cannon at 5, inside the stock crawler range: 9 s, 2 to 3 hits.
    checks.between(s, "", "airNearHits", 2, 3)
    # Negative case: no shot at a ground unit.
    checks.eq(s, "", "groundHits", 0)
    checks.eq(s, "", "groundLost", 0)
    # Control: the stock Spore Crawler hits at 5 and never at 20.
    checks.gt(s, "", "crawlerNearHits", 1)
    checks.eq(s, "", "crawlerFarHits", 0)


CHECKS = {"stats": check_stats, "sunken": check_sunken, "spore": check_spore}


def check(ctx, data: dict, checks) -> None:
    for error in ctx.errors:
        print(f"{error} FAIL")
        checks.failures += 1
    checks.eq("meta", "", "done", 1)
    checks.eq("meta", "", "realClicks", 0)
    check_placed(checks)
    group = selected_group()
    for name, fn in CHECKS.items():
        if group in ("all", name):
            fn(checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="defenses",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("defenses"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["defenses"],
        ready_section="meta",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
