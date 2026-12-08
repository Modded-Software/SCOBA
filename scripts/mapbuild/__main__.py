"""The map build (REQ-BUILD, SPEC-BUILD): `uv run python -m mapbuild <command>`.

build             every layer into the staging folder, then publish it as
                  $SC2_BUILT_MAP, under the build lock
build --out DIR   every layer up to validate, into DIR; no publish
stage --out DIR   the layers up to finish, into DIR (make map-stage)
--profile         one cProfile file per step in $SC2_OUT/build-profile

scripts/playtest.sh and make start it; they source scripts/paths.sh first.
"""

from __future__ import annotations

import argparse
import io
import json
import logging
import shutil
import sys
import time
from pathlib import Path

import workpaths
from project_root import project_root

from . import publish, reports, trace
from .layers import PIPELINE
from .pipeline import BuildContext, Pipeline, say, summary, write_times

SOURCE = Path("src") / "SCOBA.SC2Map"
PROFILE = "build-profile"


def _profile_folder(wanted: bool) -> Path | None:
    if not wanted:
        return None
    folder = workpaths.path("SC2_OUT") / PROFILE
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir()
    return folder


def _run(pipeline: Pipeline, map_dir: Path, profile: bool) -> tuple[BuildContext, float]:
    ctx = BuildContext(project_root() / SOURCE, map_dir)
    # No trace or report of an earlier build stays to be read as this one's.
    (workpaths.path("SC2_OUT") / trace.FILE).unlink(missing_ok=True)
    reports.clear(map_dir)
    tracer = trace.start(map_dir, ctx.source)
    start = time.perf_counter()
    try:
        times = pipeline.run(ctx, _profile_folder(profile), tracer)
    finally:
        ctx.close()
        if tracer is not None:
            trace.stop(tracer)
            tracer.write(workpaths.path("SC2_OUT") / trace.FILE)
    total = time.perf_counter() - start
    # After the publish, ctx.map_dir is the built map: the record goes beside it.
    reports.write(ctx.map_dir, reports.STEPS, json.dumps(ctx.results, indent=1, sort_keys=True) + "\n")
    say(summary(times, total))
    if pipeline is PIPELINE:
        write_times(workpaths.path("SC2_OUT") / publish.TIMES, times, total)
    return ctx, total


def build(profile: bool) -> None:
    """The full build under the lock. A failure removes the staging folder; the built map stays."""
    with publish.build_lock():
        staging = publish.staging()
        try:
            ctx, _total = _run(PIPELINE, staging, profile)
        except BaseException:
            shutil.rmtree(staging, ignore_errors=True)
            raise
        say(f"OK: {ctx.map_dir}")


def parse(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m mapbuild", description="The SCOBA map build (SPEC-BUILD).")
    commands = parser.add_subparsers(dest="command", required=True)
    full = commands.add_parser("build", help="build the map and publish it, or build it into --out")
    full.add_argument("--out", type=Path, help="build into this folder up to validate; no publish")
    full.add_argument("--profile", action="store_true", help="one cProfile file per step")
    stage = commands.add_parser("stage", help="the layers up to finish, into --out")
    stage.add_argument("--out", type=Path, required=True)
    stage.add_argument("--profile", action="store_true", help="one cProfile file per step")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    # Line by line: the launch dialog follows the markers as they come (F17).
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(line_buffering=True)
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
    args = parse(argv)
    if args.command == "stage":
        _run(PIPELINE.through("finish"), args.out.resolve(), args.profile)
    elif args.out is not None:
        _run(PIPELINE.through("validate"), args.out.resolve(), args.profile)
    else:
        build(args.profile)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
