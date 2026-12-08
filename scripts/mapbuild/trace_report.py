"""The build trace as a table (make build-trace-report): per step, what it writes, what it reads, and from whom.

Reads the `$SC2_OUT/build-trace.json` of the last build (mapbuild/trace.py).
`--deps` prints, per step, the earlier steps whose output it reads.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter

import workpaths

from .trace import FILE

ASSET_DEPTH = 3  # map:Assets/<kind>/<group>: model and texture files are grouped


def _group(name: str) -> str:
    """map:Assets/... grouped by folder; outside files by their top folders."""
    kind, _, path = name.partition(":")
    parts = path.split("/")
    if kind == "map" and parts[0] == "Assets" and len(parts) > ASSET_DEPTH:
        return f"map:{'/'.join(parts[:ASSET_DEPTH])}/*"
    if kind == "out":
        return f"out:{'/'.join(parts[:6])}"
    return name


def _counted(names: list[str]) -> list[str]:
    counts = Counter(_group(name) for name in names)
    return [f"{group}" if count == 1 else f"{group} ({count})" for group, count in sorted(counts.items())]


def report(record: dict[str, dict[str, list[str]]], deps: bool) -> list[str]:
    lines: list[str] = []
    writer: dict[str, str] = {}
    for step, access in record.items():
        written = access["writes"] + access["removes"]
        if deps:
            needs = Counter(writer[name] for name in access["reads"] if name in writer)
            told = ", ".join(f"{need} ({count})" for need, count in sorted(needs.items()))
            lines.append(f"{step} <- {told or '(source only)'}")
        else:
            lines.append(f"== {step}")
            lines += [f"  W {item}" for item in _counted(written)]
            lines += [f"  R {item}" for item in _counted(access["reads"])]
            lines += [f"  L {item}" for item in _counted(access["lists"])]
        for name in written:
            writer[name] = step
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m mapbuild.trace_report", description=__doc__)
    parser.add_argument("--deps", action="store_true", help="per step, the earlier steps it reads from")
    args = parser.parse_args(argv)
    record = json.loads((workpaths.path("SC2_OUT") / FILE).read_text(encoding="utf-8"))
    print("\n".join(report(record, args.deps)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
