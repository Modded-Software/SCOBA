"""Declared file access of the build steps (SPEC-BUILD 7, mapbuild/access.py).

The unit tests hold the checker to its rules. The built-map test holds the
last full build's trace ($SC2_OUT/build-trace.json) to the declarations in
mapbuild/layers.py: a step that touches a map or source file it does not
declare fails here.
"""

from __future__ import annotations

import json
import unittest

import workpaths
from mapbuild.access import step_problems, undeclared
from mapbuild.layers import PIPELINE
from mapbuild.pipeline import Layer, Pipeline, Step
from mapbuild.trace import FILE
from testkit.tests.built_map import BuiltMapCase

MANIFEST = "BuildManifest.txt"


def _step(reads: tuple[str, ...] = (), writes: tuple[str, ...] = ()) -> Step:
    return Step("s", lambda _ctx: None, reads=reads, writes=writes)


class CheckerTests(unittest.TestCase):
    def test_a_declared_read_and_write_pass(self) -> None:
        step = _step(reads=("map:Regions",), writes=("map:Objects",))
        access = {"reads": ["map:Regions", "map:Objects"], "writes": ["map:Objects"]}
        self.assertEqual(step_problems(step, access), [])

    def test_a_pattern_crosses_folders(self) -> None:
        step = _step(writes=("map:Assets/*",))
        self.assertEqual(step_problems(step, {"writes": ["map:Assets/Units/Zerg/Queen/Queen.m3"]}), [])

    def test_an_undeclared_read_is_reported(self) -> None:
        step = _step(writes=("map:Objects",))
        self.assertEqual(step_problems(step, {"reads": ["map:Regions"]}), ["R map:Regions"])

    def test_a_read_pattern_does_not_allow_a_write(self) -> None:
        # Negative: reading a file is no licence to change it.
        step = _step(reads=("map:Objects",))
        self.assertEqual(step_problems(step, {"writes": ["map:Objects"]}), ["W map:Objects"])

    def test_a_remove_is_a_write(self) -> None:
        step = _step(reads=("map:t3SyncHeightMap",))
        self.assertEqual(step_problems(step, {"removes": ["map:t3SyncHeightMap"]}), ["W map:t3SyncHeightMap"])

    def test_a_listing_is_a_read(self) -> None:
        self.assertEqual(step_problems(_step(), {"lists": ["src:."]}), ["R src:."])
        self.assertEqual(step_problems(_step(reads=("src:.",)), {"lists": ["src:."]}), [])

    def test_files_outside_the_map_and_source_are_not_checked(self) -> None:
        self.assertEqual(step_problems(_step(), {"reads": ["out:/cache/x.m3"], "writes": ["out:/tmp/y"]}), [])

    def test_a_traced_step_missing_from_the_pipeline_is_reported(self) -> None:
        pipeline = Pipeline((Layer("a", "A", (Step("one", lambda _ctx: None, reads=("map:x",)),)),))
        found = undeclared({"a/one": {"reads": ["map:x"]}, "a/gone": {"reads": []}}, pipeline)
        self.assertEqual(list(found), ["a/gone"])
        self.assertIn("no step of the pipeline", found["a/gone"][0])


class BuildTraceTest(BuiltMapCase):
    BUILT = ((MANIFEST,),)

    def test_the_last_build_touched_only_declared_files(self) -> None:
        path = workpaths.path("SC2_OUT") / FILE
        self.assertTrue(path.is_file(), f"{path}: no trace; the build traces unless SC2_BUILD_TRACE=0")
        manifest = workpaths.path("SC2_BUILT_MAP") / MANIFEST
        # The trace is the built map's: written after its publish.
        self.assertGreaterEqual(path.stat().st_mtime_ns, manifest.stat().st_mtime_ns)
        record = json.loads(path.read_text(encoding="utf-8"))
        last = f"{PIPELINE.layers[-1].id}/{PIPELINE.layers[-1].steps[-1].name}"
        self.assertIn(last, record, "the trace is of a partial build")
        found = undeclared(record, PIPELINE)
        self.assertEqual(found, {}, "\n".join(f"{step}: {p}" for step, items in found.items() for p in items))


if __name__ == "__main__":
    unittest.main()
