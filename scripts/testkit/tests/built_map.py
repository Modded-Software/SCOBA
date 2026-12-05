"""Skip a host test when the built map is absent, asked when the test runs (SPEC-PATHS).

A test function takes `@needs_built(*parts)`. A test class that needs the
map for all its tests, its own setUpClass too, is a `BuiltMapCase` and names
the paths in `BUILT`.
"""

import functools
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import ClassVar

import workpaths

REASON = "needs the built map (scripts/playtest.sh build)"


class NotBuilt(unittest.SkipTest):
    def __init__(self, path: Path) -> None:
        super().__init__(f"{REASON}: {path} is absent")


def _require(parts: tuple[str, ...]) -> None:
    path = workpaths.path("SC2_BUILT_MAP").joinpath(*parts)
    if not path.exists():
        raise NotBuilt(path)


def needs_built[**P, R](*parts: str) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Decorate a test: skip it unless SC2_BUILT_MAP/<parts> exists."""

    def decorate(target: Callable[P, R]) -> Callable[P, R]:
        @functools.wraps(target)
        def run(*args: P.args, **kwargs: P.kwargs) -> R:
            _require(parts)
            return target(*args, **kwargs)

        return run

    return decorate


class BuiltMapCase(unittest.TestCase):
    """A test class whose every test needs the built map. Each entry of `BUILT` names a path below
    SC2_BUILT_MAP that must exist; the map folder itself when empty. Checked before the class's own setUpClass."""

    BUILT: ClassVar[tuple[tuple[str, ...], ...]] = ((),)

    @classmethod
    def setUpClass(cls) -> None:
        for parts in cls.BUILT:
            _require(parts)
        super().setUpClass()
