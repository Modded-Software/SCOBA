"""Map defense test (REQ-DEFENSES): the Sunken Colony and the Spore Cannon
replace the placed crawlers and carry their former tune; the Queen and both
crawlers are back to stock. The Infestor is a ladder Zerg unit: unit scale
multiplies its life, energy, cost and supply by its supply, 2 (R-USC-40 to
43, operator 2026-12-08).

Stock values below are read from the Void Story stack (scripts/hitvolumes/
resolve.py STACK), highest layer that sets the field:
- Infestor, InfestorBurrowed LifeMax 90 (void campaign); Infestor
  EnergyMax 200 (liberty mod); cost 100 minerals, 150 vespene, food -2.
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
from testkit.bank import BankData, BankValue
from testkit.checks import CheckResult, Checks, verdict
from testkit.map_builder import TestMapSpec
from testkit.profiles.registry import PROFILE_BANKS, profile_output
from testkit.runner import TestContext, TestRunSpec

ROOT = project_root()
GROUPS = ("stats", "sunken", "spore", "turrets")
PLACED_SUNKEN = 12
PLACED_CANNON = 14
TUNED_LIFE = 2000
SUNKEN_HIT = 50  # Marine: armor 0
SUNKEN_PERIOD_MS = 1200
STOCK: dict[str, dict[str, BankValue]] = {
    "SpineCrawler": {"LifeMax": 300, "Weapon1": "ImpalerTentacle", "Weapon1Range100": 700},
    "SporeCrawler": {"LifeMax": 400, "Weapon1": "AcidSpew", "Weapon1Range100": 700},
}
INFESTOR_FACTOR = 2  # its stock supply (R-USC-41)
SCALED: dict[str, dict[str, BankValue]] = {
    "Infestor": {"LifeMax": 90 * INFESTOR_FACTOR, "EnergyMax": 200 * INFESTOR_FACTOR},
    "InfestorBurrowed": {"LifeMax": 90 * INFESTOR_FACTOR},
}
# Catalog text, compared as numbers.
SCALED_COST = {
    unit: {"Minerals": 100 * INFESTOR_FACTOR, "Vespene": 150 * INFESTOR_FACTOR, "Food": -2 * INFESTOR_FACTOR}
    for unit in ("Infestor", "InfestorBurrowed")
}
STOCK_PERIOD_MS = {"SpineCrawler": 1850, "SporeCrawler": 861}
# R-DEF-07: armor 4 times and cost 10 times the values before the change
# (operator 2026-12-14, doubled twice): AutoTurret 3 / 100, PerditionTurret
# 5 / 150, SunkenColony 2 / 75, SporeCannon 1 / 100, all gas 0.
DEFENSE_ARMOR = {"AutoTurret": 12, "PerditionTurret": 20, "SunkenColony": 8, "SporeCannon": 4}
DEFENSE_MINERALS = {"AutoTurret": 1000, "PerditionTurret": 1500, "SunkenColony": 750, "SporeCannon": 1000}
PERIOD_TOL = 0.1  # a stock weapon period within 10 %
QUEEN_WEAPONS = {"AcidSpines", "Talons", "TalonsMissile"}
SCALE_TOL = 1e-6
SUNKEN_GAP_MS = (900, 1600)  # median gap between Sunken hits
SPORE_HIT = (40, 45)  # SporeCrawlerU on a Mutalisk, armor 0 to 2
SPORE_GAP_MS = (3000, 5000)  # median gap between Spore Cannon hits


class UnknownGroup(SystemExit):
    def __init__(self, group: str) -> None:
        super().__init__(f"unknown defenses group: {group}; choose all or one of {', '.join(GROUPS)}")


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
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


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def hits(log: str) -> list[tuple[int, int]]:
    """The "ms:amount " log of gf_DefWatch as (ms, amount) pairs."""
    out: list[tuple[int, int]] = []
    for item in log.split():
        ms, amount = item.split(":")
        out.append((int(ms), int(amount)))
    return out


def _hits(checks: Checks, s: str, key: str) -> list[tuple[int, int]]:
    """The banked hit log; a missing log is a FAIL and gives no hits."""
    log = checks.need_text(s, "", key)
    return [] if log is None else hits(log)


def gaps(pairs: list[tuple[int, int]]) -> list[int]:
    return [b[0] - a[0] for a, b in itertools.pairwise(pairs)]


def is_unit_scale(text: BankValue | None) -> bool:
    """An actor Scale as the catalog reads it ("1.000000", "1,1,1"). Unset (None or "") is the stock scale 1."""
    if text is None or text == "":
        return True
    try:
        return all(abs(float(part) - 1.0) < SCALE_TOL for part in str(text).split(","))
    except ValueError:
        return False


def _record(checks: Checks, result: CheckResult) -> None:
    print(result.line())
    checks.add(result)


def _number(checks: Checks, s: str, unit: str, key: str, want: int) -> None:
    """A catalog text field read as a number ("200", "-4.000000")."""
    text = checks.value(s, unit, key)
    try:
        got: float | None = float(str(text))
    except ValueError:
        got = None
    ok = got is not None and abs(got - want) < SCALE_TOL
    _record(checks, CheckResult(section=s, tag=unit, key=key, got=str(text), want=str(want), status=verdict(ok)))


def check_placed(checks: Checks) -> None:
    s = "placed"
    print(f"{s} raw: {checks.data.get(s, {})}")
    checks.eq(s, "", "SunkenColony", PLACED_SUNKEN)
    checks.eq(s, "", "SporeCannon", PLACED_CANNON)
    # Negative cases: no crawler is left on the map.
    checks.eq(s, "", "SpineCrawler", 0)
    checks.eq(s, "", "SporeCrawler", 0)


def check_stats(checks: Checks) -> None:
    s = "stats"
    print(f"{s} raw: {checks.data.get(s, {})}")
    checks.true(s, "", "spot")
    for unit, want in STOCK.items():
        for key, value in want.items():
            checks.eq(s, unit, key, value)
    # Negative case for the scale: a stock 90 life would fail here.
    for unit, want in SCALED.items():
        for key, value in want.items():
            checks.eq(s, unit, key, value)
    for unit, costs in SCALED_COST.items():
        for key, number in costs.items():
            _number(checks, s, unit, key, number)
    for unit, period in STOCK_PERIOD_MS.items():
        low, high = int(period * (1 - PERIOD_TOL)), int(period * (1 + PERIOD_TOL))
        checks.between(s, unit, "Weapon1PeriodMs", low, high)
        checks.eq(s, unit, "WeaponCount", 1)
    count = checks.whole(s, "Queen", "WeaponCount")
    got = set() if count is None else {checks.value(s, "Queen", f"Weapon{i}") for i in range(1, count + 1)}
    _record(
        checks,
        CheckResult(
            section=s,
            tag="",
            key="QueenWeapons",
            got=str(sorted(str(g) for g in got)),
            want=str(sorted(QUEEN_WEAPONS)),
            status=verdict(got == QUEEN_WEAPONS),
        ),
    )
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
    # Operator 2026-12-16: Auto Turret 3x the stock 6, Perdition 2x the stock 4.
    checks.eq(s, "AutoTurret", "Weapon1Range100", 1800)
    checks.eq(s, "PerditionTurret", "Weapon1Range100", 800)
    # R-DEF-07: the four defenses carry 2x armor and 10 times cost. The
    # values (3/5/2/1 armor, 100/150/75/100 minerals) would fail here.
    for unit, armor in DEFENSE_ARMOR.items():
        checks.eq(s, unit, "Armor", armor)
        _number(checks, s, unit, "LifeArmor", armor)
        _number(checks, s, unit, "Minerals", DEFENSE_MINERALS[unit])
        _number(checks, s, unit, "Vespene", 0)
    # The SporeCannon carries no custom actor scale.
    scale = checks.value(s, "SporeCannon", "ActorScale")
    _record(
        checks,
        CheckResult(
            section=s,
            tag="",
            key="SporeCannonActorScale",
            got=str(scale),
            want="stock (unset or 1)",
            status=verdict(is_unit_scale(scale)),
        ),
    )


def check_sunken(checks: Checks) -> None:
    s = "sunken"
    print(f"{s} raw: {checks.data.get(s, {})}")
    checks.true(s, "", "spot")
    ground = _hits(checks, s, "groundLog")
    amounts = sorted({a for _ms, a in ground})
    _record(
        checks,
        CheckResult(
            section=s,
            tag="",
            key="groundAmounts",
            got=str(amounts),
            want=f"[{SUNKEN_HIT}]",
            status=verdict(amounts == [SUNKEN_HIT]),
        ),
    )
    # 9 s at 1.2 s: about 7 shots; the stock 2.1 s gives at most 5.
    checks.between(s, "", "groundHits", 6, 9)
    step = gaps(ground)
    median = statistics.median(step) if step else None
    _record(
        checks,
        CheckResult(
            section=s,
            tag="",
            key="groundGapMedianMs",
            got=str(median),
            want=f"{SUNKEN_GAP_MS[0]}..{SUNKEN_GAP_MS[1]}",
            status=verdict(median is not None and SUNKEN_GAP_MS[0] <= median <= SUNKEN_GAP_MS[1]),
        ),
    )
    # Negative case: no shot at an air unit.
    checks.eq(s, "", "airHits", 0)
    checks.eq(s, "", "airLost", 0)


def check_spore(checks: Checks) -> None:
    s = "spore"
    print(f"{s} raw: {checks.data.get(s, {})}")
    checks.true(s, "", "spot")
    # Range 20, past the stock crawler 7. 14 s at period 4: 2 to 4 hits.
    checks.between(s, "", "airHits", 2, 4)
    air = _hits(checks, s, "airLog")
    amounts = sorted({a for _ms, a in air})
    # SporeCrawlerU on a Mutalisk (Biological): 15 + 30 less armor. Raw
    # amounts are printed above; the window allows armor 0 to 2.
    _record(
        checks,
        CheckResult(
            section=s,
            tag="",
            key="airAmounts",
            got=str(amounts),
            want=f"each {SPORE_HIT[0]}..{SPORE_HIT[1]}",
            status=verdict(bool(amounts) and all(SPORE_HIT[0] <= a <= SPORE_HIT[1] for a in amounts)),
        ),
    )
    step = gaps(air)
    median = statistics.median(step) if step else None
    _record(
        checks,
        CheckResult(
            section=s,
            tag="",
            key="airGapMedianMs",
            got=str(median),
            want=f"{SPORE_GAP_MS[0]}..{SPORE_GAP_MS[1]}",
            status=verdict(median is not None and SPORE_GAP_MS[0] <= median <= SPORE_GAP_MS[1]),
        ),
    )
    # The same cannon at 5, inside the stock crawler range: 9 s, 2 to 3 hits.
    checks.between(s, "", "airNearHits", 2, 3)
    # Negative case: no shot at a ground unit.
    checks.eq(s, "", "groundHits", 0)
    checks.eq(s, "", "groundLost", 0)
    # Control: the stock Spore Crawler hits at 5 and never at 20.
    checks.gt(s, "", "crawlerNearHits", 1)
    checks.eq(s, "", "crawlerFarHits", 0)


def check_turrets(checks: Checks) -> None:
    """Operator 2026-12-16: Auto Turret range 18 (3x), Perdition Turret 8
    (2x), the burrowed one rises within 8. A stunned Marine inside takes
    hits; outside none (negative)."""
    s = "turrets"
    print(f"{s} raw: {checks.data.get(s, {})}")
    checks.raw(s, "", ("flameScaleMax", "spreadLast", "spreadRadius", "unburrowRange"))
    checks.true(s, "", "spot")
    # 6 s at period 1: about 6 shots at 15, past the stock 6.
    checks.gt(s, "", "autoInHits", 2)
    checks.eq(s, "", "autoOutHits", 0)
    checks.eq(s, "", "autoOutLost", 0)
    # 6 s at period 1 at 7, past the stock 4.
    checks.gt(s, "", "perdInHits", 1)
    checks.eq(s, "", "perdOutHits", 0)
    checks.eq(s, "", "perdOutLost", 0)
    # Burrowed: rises and burns at 7; stays down at 11.
    checks.gt(s, "", "burInHits", 0)
    checks.eq(s, "", "burInTypeAfter", "PerditionTurret")
    checks.eq(s, "", "burOutHits", 0)
    checks.eq(s, "", "burOutTypeAfter", "PerditionTurretUnderground")


CHECKS = {"stats": check_stats, "sunken": check_sunken, "spore": check_spore, "turrets": check_turrets}


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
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
