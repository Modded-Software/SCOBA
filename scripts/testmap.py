"""Check, build and run test profiles. scripts/playtest.sh runs it.

check <profile>   exit 0 when the profile exists; before the map build
build <profile>   the profile's test map
run <profile>     its test; the case timeout is SC2_CASE_TIMEOUT, or the
                  profile's own (testkit/profiles/registry.py)
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import workpaths
from testkit.map_builder import build_instrumented_map
from testkit.profiles.profile_modules import profile_module
from testkit.profiles.registry import case_timeout
from testkit.runner import run_test


def build(profile: str, output: Path | None) -> int:
    module = profile_module(profile)
    spec = module.map_spec()
    if output is not None:
        spec = type(spec)(
            profile=spec.profile,
            source=spec.source,
            output=output,
            bank_names=spec.bank_names,
            galaxy_files=spec.galaxy_files,
            galaxy_includes=spec.galaxy_includes,
            init_calls=spec.init_calls,
            options=spec.options,
            patch=spec.patch,
        )
    path = build_instrumented_map(spec)
    print(path)
    return 0


def run(profile: str, launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> int:
    module = profile_module(profile)
    spec = module.run_spec(launch_timeout_s, case_timeout_s, run_root)
    return run_test(spec)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("check", "build", "run"))
    parser.add_argument("profile")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--launch-timeout", type=float, default=60.0)
    args = parser.parse_args()
    if args.action == "check":
        profile_module(args.profile)
        return 0
    if args.action == "build":
        return build(args.profile, args.out)
    given = os.environ.get("SC2_CASE_TIMEOUT")
    group = os.environ.get("SC2_TEST_GROUP", "all")
    case_timeout_s = float(given) if given else case_timeout(args.profile, group)
    print(f"running profile: {args.profile} (launch {args.launch_timeout:g}s, case {case_timeout_s:g}s)", flush=True)
    return run(args.profile, args.launch_timeout, case_timeout_s, workpaths.path("SC2_TEST_RUNS"))


if __name__ == "__main__":
    raise SystemExit(main())
