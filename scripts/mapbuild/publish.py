"""The lock of a build and the publish layer (SPEC-BUILD 3.2).

One build at a time owns the staging folder (R-BLD-13). The publish swaps
the staged map into $SC2_BUILT_MAP; until then the last built map stays as
it was (R-BLD-14).
"""

from __future__ import annotations

import fcntl
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import workpaths

from . import reports
from .pipeline import BuildContext

STAGING = ".build-tmp"
OLD = ".build-old"
LOCK = ".build.lock"
TIMES = "build-times.json"


class BuildRunning(RuntimeError):
    def __init__(self) -> None:
        super().__init__("another build is running")


def staging() -> Path:
    return workpaths.path("SC2_OUT") / STAGING


@contextmanager
def build_lock() -> Iterator[None]:
    """Hold the build lock; fail at once when another build holds it."""
    out = workpaths.path("SC2_OUT")
    with (out / LOCK).open("w") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise BuildRunning from error
        yield


def swap_in(ctx: BuildContext) -> None:
    """The staged map and its reports become $SC2_BUILT_MAP and its reports; the ones before go."""
    final = workpaths.path("SC2_BUILT_MAP")
    old = workpaths.path("SC2_OUT") / OLD
    if old.exists():
        shutil.rmtree(old)
    if final.exists():
        final.rename(old)
    ctx.map_dir.rename(final)
    reports.move(ctx.map_dir, final)
    ctx.map_dir = final
    if old.exists():
        shutil.rmtree(old)


def record_stamp(ctx: BuildContext) -> None:
    """The stamp of the published map, for playtest.sh and the test runs."""
    workpaths.path("SC2_BUILD_STAMP").write_text(ctx.stamp + "\n", encoding="utf-8")
