"""make unit-scale: write the plan from the profiles and the data stack.

usage: make unit-scale [ARGS="--check" | ARGS="--report <file>"]

--check fails when the committed plan differs from a fresh one. The stock
data comes from $SC2RES/extract (make game-res), the model files from the
game storage.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path, PureWindowsPath

from pydantic import JsonValue

import workpaths
from hdtex.sc2.casc import Casc
from hitvolumes.resolve import STACK
from project_root import project_root

from . import config
from .apply import hand_values
from .entries import Plan
from .links import Data
from .plan import make_plan
from .report import text as report_text
from .select import candidates, ladder_units


def layer_rank(path: str) -> int:
    """Stack position of a storage path; -1 when outside the stack."""
    lower = path.lower()
    for rank in range(len(STACK) - 1, -1, -1):
        if lower.startswith(STACK[rank].replace("/", "\\") + "\\"):
            return rank
    return -1


def locator(files: list[str]) -> dict[str, str | None]:
    """Model file -> its storage entry in the highest stack layer that has it."""
    casc = Casc()
    suffixes = sorted({"\\" + str(PureWindowsPath(f)).lower() for f in files})
    found = casc.find(suffixes)
    out: dict[str, str | None] = {}
    for f in files:
        suffix = "\\" + str(PureWindowsPath(f)).lower()
        ranked = sorted((layer_rank(p), p) for p in found if p.lower().endswith(suffix) and layer_rank(p) >= 0)
        out[f] = ranked[-1][1] if ranked else None
    return out


def build_plan() -> Plan:
    stock = workpaths.path("SC2RES") / "extract"
    src = project_root() / "src" / "SCOBA.SC2Map"
    data = Data.read(stock, src)
    profiles_text = config.PROFILES.read_text(encoding="utf-8")
    rules = config.rules(json.loads(profiles_text), data.unit, stock)
    # First pass collects the death model files, the second locates them.
    files: list[str] = []

    def collect(path: str) -> str | None:
        files.append(path)
        return path

    ladder = ladders(json.loads(profiles_text), stock)
    make_plan(data, rules, collect, profiles_text, ladder)
    where = locator(files)
    return make_plan(data, rules, where.get, profiles_text, ladder)


def ladders(profiles: dict[str, JsonValue], stock: Path) -> frozenset[str]:
    """Every ladder unit the selecting profiles read (R-USC-48)."""
    out: set[str] = set()
    bodies = profiles.get("profiles")
    for name, body in sorted(bodies.items() if isinstance(bodies, dict) else []):
        if isinstance(body, dict) and "select" in body:
            out |= ladder_units(stock, config.select_of(name, body["select"]))
    return frozenset(out)


def roster_text() -> str:
    """Every unit a selecting profile takes from the data: factor, air, and the rule's factor."""
    stock = workpaths.path("SC2RES") / "extract"
    src = project_root() / "src" / "SCOBA.SC2Map"
    data = Data.read(stock, src)
    profiles = json.loads(config.PROFILES.read_text(encoding="utf-8"))
    rules = config.rules(profiles, data.unit, stock)
    out: list[str] = []
    for name, body in sorted(profiles["profiles"].items()):
        if "select" not in body:
            continue
        sel = config.select_of(name, body["select"])
        out.append(f"profile {name}: unit supply-factor air rule-factor")
        for unit, f, air in candidates(data.unit, sel, ladder_units(stock, sel)):
            rule = rules.get(unit)
            out.append(f"  {unit} {f:g} {'air' if air else 'ground'} {rule.cost:g}" if rule else f"  {unit} {f:g} -")
    return "\n".join(out) + "\n"


def plan_json(plan: Plan) -> str:
    return json.dumps(plan.model_dump(), indent=1, sort_keys=True) + "\n"


def read_plan(path: Path | None = None) -> Plan:
    return Plan.model_validate_json((config.PLAN if path is None else path).read_text(encoding="utf-8"))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail when the committed plan is stale")
    parser.add_argument("--report", type=Path, help="also write the report to this file")
    parser.add_argument("--roster", type=Path, help="only write every selected unit and its factor to this file")
    parser.add_argument("--hand", type=Path, help="also write every src line that sets a field the plan owns")
    args = parser.parse_args(argv)
    if args.roster is not None:
        args.roster.write_text(roster_text(), encoding="utf-8")
        return 0
    plan = build_plan()
    if args.hand is not None:
        found = hand_values(project_root() / "src" / "SCOBA.SC2Map", plan)
        args.hand.write_text("".join(f"{line}\n" for line in found), encoding="utf-8")
    fresh = plan_json(plan)
    if args.report is not None:
        args.report.write_text(report_text(plan), encoding="utf-8")
    if args.check:
        old = config.PLAN.read_text(encoding="utf-8") if config.PLAN.is_file() else ""
        if old != fresh:
            print(f"{config.PLAN} is stale: run make unit-scale", file=sys.stderr)
            return 1
        print(f"{config.PLAN} is fresh")
        return 0
    config.PLAN.write_text(fresh, encoding="utf-8")
    print(f"{config.PLAN}: {len(plan.entries)} entries, {len(plan.footprints)} footprints, {len(plan.deaths)} deaths")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
