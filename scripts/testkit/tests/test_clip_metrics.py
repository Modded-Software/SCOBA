from __future__ import annotations

import unittest
from pathlib import Path

import workpaths
from m3dump.dump_m3_clip_metrics import frame_rows, map_models, model_type
from testkit.tests.built_map import BuiltMapCase

STAND_LEFT_MS = 1000
WALK_MS = 1000


def map_path() -> Path:
    return workpaths.path("SC2_BUILT_MAP")


class ClipMetricsTests(BuiltMapCase):
    def test_models_have_frame_metrics(self) -> None:
        models = map_models(map_path())
        self.assertGreaterEqual(len(models), 2)
        types = {model_type(path) for path in models}
        self.assertIn("Tosh", types)
        self.assertIn("Kerrigan", types)

    def test_arbitrary_clip_frames(self) -> None:
        models = {model_type(path): path for path in map_models(map_path())}
        tosh = frame_rows(models["Tosh"])
        kerrigan = frame_rows(models["Kerrigan"])
        self.assertEqual(tosh["Stand Left"]["dur"], STAND_LEFT_MS)
        self.assertEqual(kerrigan["Walk"]["dur"], WALK_MS)
        self.assertIn("Attack", tosh)
        self.assertIn("Attack Arm Alternate", tosh)
        self.assertIn("Spell Arm Alternate", tosh)
        self.assertIn("Stand Work", tosh)
        self.assertIn("Attack Arm Alternate", kerrigan)
        self.assertIn("Spell Arm Alternate", kerrigan)
        self.assertIn("Stand Work", kerrigan)
        self.assertGreater(tosh["Walk"]["fc"], 0)
        self.assertGreater(kerrigan["Stand"]["fc"], 0)
        self.assertNotEqual(tosh["Stand"]["fc"], kerrigan["Stand"]["fc"])

    def test_clip_name_uses_sequence_spelling(self) -> None:
        models = {model_type(path): path for path in map_models(map_path())}
        rows = frame_rows(models["Tosh"])
        self.assertIn("Stand Left", rows)
        self.assertNotIn("Stand,Left", rows)


if __name__ == "__main__":
    unittest.main()
