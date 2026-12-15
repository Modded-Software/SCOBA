"""Host tests of the map build pipeline (REQ-BUILD, SPEC-BUILD 3).

The steps here are stand-ins: the tests measure what the pipeline does
around them. The dialog's copy of the layers is tested by
launchui/tests/markers_test.js.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mapbuild import profile_report
from mapbuild.__main__ import PROFILE
from mapbuild.layers import ASSETS, FINISH, GENERATORS, PIPELINE, STOCK_ENTRIES
from mapbuild.pipeline import (
    BuildContext,
    DuplicateName,
    Layer,
    Pipeline,
    Step,
    StepTime,
    UnknownLayer,
    switched_off,
    write_times,
)

ORDER = ("source", "terrain", "data", "assets", "world", "finish", "package", "validate", "publish")


def _ctx() -> BuildContext:
    return BuildContext(Path("src"), Path("map"))


def _run(pipeline: Pipeline) -> tuple[list[StepTime], list[str]]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        times = pipeline.run(_ctx())
    return times, out.getvalue().splitlines()


class SwitchTests(unittest.TestCase):
    def test_on_unless_set_to_1(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SC2_NO_X", None)
            self.assertFalse(switched_off("X"))
            os.environ["SC2_NO_X"] = "0"
            self.assertFalse(switched_off("X"))
            os.environ["SC2_NO_X"] = "1"
            self.assertTrue(switched_off("X"))

    def test_a_switched_step_is_skipped_and_recorded(self) -> None:
        ran: list[str] = []
        layer = Layer(
            "a",
            "A",
            (
                Step("off", lambda _ctx: ran.append("off"), switch="X"),
                Step("on", lambda _ctx: ran.append("on"), switch="Y"),
            ),
        )
        with mock.patch.dict(os.environ, {"SC2_NO_X": "1"}, clear=False):
            os.environ.pop("SC2_NO_Y", None)
            times, lines = _run(Pipeline((layer,)))
        self.assertEqual(ran, ["on"])
        self.assertEqual([(t.step, t.skipped) for t in times], [("off", True), ("on", False)])
        self.assertIn("  a/off: skipped (SC2_NO_X=1)", lines)

    def test_engine_ground_switch_is_the_one_validate_reads(self) -> None:
        (step,) = [step for step in FINISH.steps if step.name == "engine ground"]
        self.assertEqual(step.switch, "SYNC_HEIGHT")
        text = (Path(__file__).parents[2] / "mapbuild" / "validate.py").read_text(encoding="utf-8")
        self.assertIn('switched_off("SYNC_HEIGHT")', text)


class RunTests(unittest.TestCase):
    def test_markers_then_step_times_in_order(self) -> None:
        pipeline = Pipeline(
            (
                Layer("a", "First", (Step("one", lambda _ctx: None),)),
                Layer("b", "Second", (Step("two", lambda _ctx: None),)),
            )
        )
        times, lines = _run(pipeline)
        self.assertEqual(lines[0], "layer a: First")
        self.assertRegex(lines[1], r"^  a/one: \d+\.\d\d s$")
        self.assertEqual(lines[2], "layer b: Second")
        self.assertRegex(lines[3], r"^  b/two: \d+\.\d\d s$")
        self.assertEqual([(t.layer, t.step) for t in times], [("a", "one"), ("b", "two")])

    def test_a_failing_step_names_itself_and_stops_the_build(self) -> None:
        ran: list[str] = []

        def boom(_ctx: BuildContext) -> None:
            raise RuntimeError

        pipeline = Pipeline(
            (
                Layer("a", "A", (Step("one", boom),)),
                Layer("b", "B", (Step("two", lambda _ctx: ran.append("two")),)),
            )
        )
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(RuntimeError):
            pipeline.run(_ctx())
        self.assertIn("ERROR: the build failed in a/one", out.getvalue().splitlines())
        # Negative: nothing after the failed step runs.
        self.assertEqual(ran, [])
        self.assertNotIn("layer b: B", out.getvalue())

    def test_a_clean_exit_is_no_failure(self) -> None:
        def done(_ctx: BuildContext) -> None:
            raise SystemExit(0)

        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
            Pipeline((Layer("a", "A", (Step("one", done),)),)).run(_ctx())
        self.assertNotIn("ERROR", out.getvalue())

    def test_times_file(self) -> None:
        times = [StepTime("a", "one", 1.0, False), StepTime("a", "two", 0.5, False), StepTime("b", "x", 0.0, True)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "build-times.json"
            write_times(path, times, 1.6)
            record = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(record["total"], 1.6)
        self.assertEqual(record["layers"], {"a": 1.5, "b": 0.0})
        self.assertEqual(record["steps"][2], {"layer": "b", "step": "x", "seconds": 0.0, "skipped": True})


class ProfileReportTests(unittest.TestCase):
    def test_a_profiled_step_is_reported_and_a_missing_one_stops(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / PROFILE
            folder.mkdir()
            pipeline = Pipeline((Layer("a", "A", (Step("one step", lambda _ctx: None),)),))
            with contextlib.redirect_stdout(io.StringIO()):
                pipeline.run(_ctx(), folder)
            out = io.StringIO()
            with (
                mock.patch("mapbuild.profile_report.workpaths.path", return_value=Path(tmp)),
                contextlib.redirect_stdout(out),
            ):
                profile_report.report(["a-one-step"], 5)
                self.assertIn("== a-one-step", out.getvalue())
                # Negative: a step with no profile file is no empty report.
                with self.assertRaises(profile_report.NoProfile):
                    profile_report.report(["a-missing"], 5)


class ShapeTests(unittest.TestCase):
    def test_duplicate_names_are_refused(self) -> None:
        step = Step("one", lambda _ctx: None)
        with self.assertRaises(DuplicateName):
            Pipeline((Layer("a", "A", (step,)), Layer("a", "B", (step,))))
        with self.assertRaises(DuplicateName):
            Pipeline((Layer("a", "A", (step, step)),))

    def test_the_build_order(self) -> None:
        self.assertEqual(PIPELINE.ids, ORDER)

    def test_stock_models_come_before_their_generators(self) -> None:
        # R-BLD-20: one extraction, before the first generator reads it.
        names = [step.name for step in ASSETS.steps]
        first_generator = min(names.index(name) for name in ("hero rigs", "slow deaths", "back faces"))
        self.assertLess(names.index("stock models"), first_generator)
        self.assertEqual(len(GENERATORS), 6)
        for entry in STOCK_ENTRIES:
            # Casc paths: lower case, backslashes. Another spelling is a missing key.
            self.assertEqual(entry, entry.lower(), entry)
            self.assertNotIn("/", entry)
            self.assertTrue(entry.endswith((".m3", ".m3a")), entry)

    def test_stage_stops_after_finish(self) -> None:
        self.assertEqual(PIPELINE.through("finish").ids, ORDER[: ORDER.index("finish") + 1])
        with self.assertRaises(UnknownLayer):
            PIPELINE.through("expand")


if __name__ == "__main__":
    unittest.main()
