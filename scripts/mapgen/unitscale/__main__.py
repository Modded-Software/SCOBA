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

import workpaths
from hdtex.sc2.casc import Casc
from hitvolumes.resolve import STACK
from project_root import project_root

from . import config
from .entries import Plan
from .links import Data
from .plan import make_plan
from .report import text as report_text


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
    rules = config.rules(json.loads(profiles_text))
    # First pass collects the death model files, the second locates them.
    files: list[str] = []

    def collect(path: str) -> str | None:
        files.append(path)
        return path

    make_plan(data, rules, collect, profiles_text)
    where = locator(files)
    return make_plan(data, rules, where.get, profiles_text)


def plan_json(plan: Plan) -> str:
    return json.dumps(plan.model_dump(), indent=1, sort_keys=True) + "\n"


def read_plan(path: Path | None = None) -> Plan:
    return Plan.model_validate_json((config.PLAN if path is None else path).read_text(encoding="utf-8"))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail when the committed plan is stale")
    parser.add_argument("--report", type=Path, help="also write the report to this file")
    args = parser.parse_args(argv)
    plan = build_plan()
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
