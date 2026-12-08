"""Unit scale test (REQ-UNIT-SCALE). Written; run only on the operator's word (O-USC-6).

stats: every value the plan writes for a unit, its actor Scale and walk
pace, and its weapons, read back from the engine catalogs. Negative: a
field the plan leaves (building sight and armor, O-USC-2) keeps the stock
stack plus the map.

supply: R-USC-49, gf_BaseAiSupplySet called directly; limit and supply made
300 for players 1 to 15. Negative: none left at 200.

acquire: R-USC-14 / O-USC-7. Whether the scaled weapon acquires and hits a
target past its stock range is unconfirmed; the raw order, target, range and
distance are banked so a failure shows what the engine did.

How the buildings look (AC-USC-1 to 3, A1, A2) is an operator check.
"""

from __future__ import annotations

import os
from pathlib import Path

import workpaths
from mapgen.unitscale import config
from mapgen.unitscale.entries import Entry, Plan
from project_root import project_root
from skillsheet.stack import load
from testkit.bank import BankData, BankValue
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.profiles.registry import PROFILE_BANKS, profile_output
from testkit.runner import TestContext, TestRunSpec

ROOT = project_root()
PROFILE = "unitscale"
GROUPS = ("stats", "acquire", "supply")
UNIT_FIELDS = {"LifeMax", "EnergyMax", "Food", "Radius", "Footprint", "PlacementFootprint"}
# Ladder units also scale these (R-USC-43); a unit without one in the plan keeps the stock value.
SCALED_OR_KEPT = ("Sight", "LifeArmor", "Speed", "Height")
ACTOR_FIELDS = {"Scale", "WalkAnimMoveSpeed"}
COST_KEYS = {"Minerals": "CostMinerals", "Vespene": "CostVespene"}
WEAPON_FIELDS = {"Range", "MinScanRange"}
SUPPLY_MAX = 300  # c_SUPPLY_MAX, systems/base/base_ai (R-USC-49)
OLD_SUPPLY_MAX = 200
TOL = 1e-3
# Scaled ranges x 100 (stock 7 and 6, weapon x3).
RANGE100 = {"turret": 2100, "fort": 1800}
SHOTS = ("Near", "Mid", "Far")
RAW = ("Weapon", "Acquired", "FirstMs", "Amounts", "Dist100", "GunRadius100", "TargetRadius100")


class UnknownGroup(SystemExit):
    def __init__(self, group: str) -> None:
        super().__init__(f"unknown unitscale group: {group}; choose all or one of {', '.join(GROUPS)}")


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def read_plan() -> Plan:
    return Plan.model_validate_json(config.PLAN.read_text(encoding="utf-8"))


def weapons(plan: Plan) -> list[str]:
    return sorted({e.id for e in plan.entries if e.catalog == "weapon"})


def map_spec() -> TestMapSpec:
    galaxy = ROOT / "scripts" / "testkit" / "galaxy"
    plan = read_plan()
    units = " ".join(plan.units)
    return TestMapSpec(
        profile=PROFILE,
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output(PROFILE),
        bank_names=PROFILE_BANKS[PROFILE],
        galaxy_files=(galaxy / "common.galaxy", galaxy / "unitscale" / "unitscale.galaxy"),
        galaxy_includes=("scripts/test/unitscale/common", "scripts/test/unitscale/unitscale"),
        init_calls=(
            f'gv_dbgGroup = "{selected_group()}";',
            f'gv_uscUnits = "{units}";',
            f'gv_uscWeapons = "{" ".join(weapons(plan))}";',
            "gt_UscTest_Init();",
        ),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def same(got: BankValue | None, want: str) -> bool:
    """Catalog text against the plan value: numbers (and number lists) within TOL, else text."""
    if got is None:
        return False
    try:
        a = [float(p) for p in str(got).split(",")]
        b = [float(p) for p in want.split(",")]
    except ValueError:
        return str(got) == want
    return len(a) == len(b) and all(abs(x - y) < TOL for x, y in zip(a, b, strict=True))


def wanted(plan: Plan) -> dict[str, str]:
    """Bank key -> the plan value, for each field the harness reads."""
    out: dict[str, str] = {}
    units = set(plan.units)
    for entry in plan.entries:
        out.update(_entry_keys(entry, units))
    return out


def _entry_keys(entry: Entry, units: set[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for f in entry.fields:
        value = f.attr("value")
        if value is None:
            continue
        if entry.cls == "CUnit" and entry.id in units:
            if f.tag in UNIT_FIELDS or f.tag in SCALED_OR_KEPT:
                out[entry.id + f.tag] = value
            elif f.tag == "CostResource" and f.attr("index") in COST_KEYS:
                out[entry.id + COST_KEYS[f.attr("index") or ""]] = value
        elif (entry.catalog == "actor" and entry.id in units and f.tag in ACTOR_FIELDS) or (
            entry.catalog == "weapon" and f.tag in WEAPON_FIELDS
        ):
            out[entry.id + f.tag] = value
    return out


def check_stats(checks: Checks, plan: Plan) -> None:
    s = "stats"
    checks.true(s, "", "done")
    want = wanted(plan)
    for key, value in sorted(want.items()):
        got = checks.value(s, "", key)
        checks.report(s, key, same(got, value), f"got={got} want={value}")
    # Negative: a field the plan leaves keeps the stock stack plus the map
    # (O-USC-2 for the buildings; a ladder unit's zero armor, a ground unit's height).
    stack = load(workpaths.path("SC2RES") / "extract", ROOT / "src" / "SCOBA.SC2Map", "unit")
    for unit in plan.units:
        for field in SCALED_OR_KEPT:
            if unit + field in want:
                continue
            stock = stack.first(unit, field)
            got = checks.value(s, "", unit + field)
            if stock is None:
                checks.raw(s, "", [unit + field])
                continue
            checks.report(s, f"{unit}{field} kept", same(got, stock), f"got={got} stock={stock}")


def check_supply(checks: Checks) -> None:
    """R-USC-49: every player 1 to 15 has the limit and the supply made 300."""
    s = "supply"
    checks.true(s, "", "done")
    players = checks.whole(s, "", "players")
    checks.eq(s, "", "players", 15)
    for p in range(1, (players or 0) + 1):
        checks.raw(s, "", [f"p{p}Limit", f"p{p}Made"])
        checks.eq(s, "", f"p{p}Limit", SUPPLY_MAX)
        checks.eq(s, "", f"p{p}Made", SUPPLY_MAX)
    # Negative: no player is left at the old 200.
    old = [p for p in range(1, (players or 0) + 1) if checks.whole(s, "", f"p{p}Limit") == OLD_SUPPLY_MAX]
    checks.report(s, "no player at 200", old == [], f"players={old}")


def check_acquire(checks: Checks) -> None:
    s = "acquire"
    for gun, range100 in RANGE100.items():
        for shot in SHOTS:
            tag = gun + shot
            checks.true(s, tag, "Spot")
            checks.raw(s, tag, RAW)
            checks.eq(s, tag, "Range100", range100)
            checks.true(s, tag, "GunAlive")
        # Control: inside the stock range.
        checks.gt(s, gun + "Near", "Hits", 0)
        # The probe (R-USC-14): past the stock range, inside the scaled one.
        checks.gt(s, gun + "Mid", "Hits", 0)
        checks.true(s, gun + "Mid", "Acquired")
        # Negative: past the scaled range, no hit.
        checks.eq(s, gun + "Far", "Hits", 0)


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    group = selected_group()
    if group in ("all", "stats"):
        check_stats(checks, read_plan())
    if group in ("all", "acquire"):
        check_acquire(checks)
    if group in ("all", "supply"):
        check_supply(checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile=PROFILE,
        map_name="SCOBA.SC2Map",
        map_source=profile_output(PROFILE),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS[PROFILE],
        ready_section="meta",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
