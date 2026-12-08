"""The heaviest calls of build steps profiled with SC2_BUILD_PROFILE=1 (make build-profile-report).

make build-profile-report ARGS="<step> ..."   e.g. validate-models validate-flora
--top N                                       calls a step (default 25), by cumulative time
"""

from __future__ import annotations

import argparse
import pstats
import sys

import workpaths

from .__main__ import PROFILE


class NoProfile(SystemExit):
    def __init__(self, step: str) -> None:
        super().__init__(f"no profile of the step {step}: build with SC2_BUILD_PROFILE=1 first")


def report(steps: list[str], top: int) -> None:
    folder = workpaths.path("SC2_OUT") / PROFILE
    for step in steps:
        found = folder / f"{step}.prof"
        if not found.is_file():
            raise NoProfile(step)
        print(f"== {step}")
        pstats.Stats(str(found), stream=sys.stdout).sort_stats("cumulative").print_stats(top)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m mapbuild.profile_report", description=__doc__)
    parser.add_argument("steps", nargs="+", help="step files of $SC2_OUT/build-profile, without .prof")
    parser.add_argument("--top", type=int, default=25)
    args = parser.parse_args(argv)
    report(args.steps, args.top)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
