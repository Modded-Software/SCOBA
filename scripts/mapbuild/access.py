"""Declared file access of the build steps, held against the trace (SPEC-BUILD 7, R2/R5).

Every `Step` names the map and source files it reads and writes, as glob
patterns over the tracer's names (`map:Objects`, `src:*`, `rep:` for the
reports beside the map, mapbuild/reports.py). `*` matches
across `/`. A write pattern also covers reading, listing and removing the
file: a step that edits a document reads it first.

`undeclared(record, pipeline)` lists every traced access of a `map:`,
`src:` or `rep:` file that the step's patterns do not cover. Other files
(`out:`) are not checked: caches, the stock extraction and
the repository's data tables.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable, Mapping, Sequence
from fnmatch import fnmatchcase

import workpaths

from .layers import PIPELINE
from .pipeline import Pipeline, Step
from .trace import FILE

CHECKED = ("map:", "src:", "rep:")
READS = ("reads", "lists")
WRITES = ("writes", "removes")


def covered(name: str, patterns: Iterable[str]) -> bool:
    return any(fnmatchcase(name, pattern) for pattern in patterns)


def step_problems(step: Step, access: Mapping[str, Sequence[str]]) -> list[str]:
    """`R name` or `W name` for each checked access the step does not declare."""
    problems: list[str] = []
    for kind in (*READS, *WRITES):
        allowed = step.writes if kind in WRITES else (*step.reads, *step.writes)
        letter = "W" if kind in WRITES else "R"
        problems += [
            f"{letter} {name}"
            for name in access.get(kind, ())
            if name.startswith(CHECKED) and not covered(name, allowed)
        ]
    return sorted(set(problems))


def undeclared(record: Mapping[str, Mapping[str, Sequence[str]]], pipeline: Pipeline) -> dict[str, list[str]]:
    """Per traced step (`layer/step`), its undeclared accesses. Steps with none are left out."""
    steps = {f"{layer.id}/{step.name}": step for layer in pipeline.layers for step in layer.steps}
    out: dict[str, list[str]] = {}
    for name, access in record.items():
        step = steps.get(name)
        problems = [f"? {name} is no step of the pipeline"] if step is None else step_problems(step, access)
        if problems:
            out[name] = problems
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m mapbuild.access", description=__doc__)
    parser.parse_args(argv)
    record = json.loads((workpaths.path("SC2_OUT") / FILE).read_text(encoding="utf-8"))
    found = undeclared(record, PIPELINE)
    for step, problems in found.items():
        print(f"== {step}")
        print("\n".join(f"  {line}" for line in problems))
    print(f"undeclared: {sum(len(p) for p in found.values())} in {len(found)} steps")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
