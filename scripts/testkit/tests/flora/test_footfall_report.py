"""The footfall report beside the built map: measured feet and walk clip lengths (footfall/fx.py)."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

import workpaths
from footfall.fx import REPORT, FootStep, read_clips, read_report, report_text
from mapbuild import reports

FEET = {
    "Thor": [
        FootStep(bone="Left", point="Ref_Hardpoint 19", times=(1.14,), side=0.848),
        FootStep(bone="Right", point="Ref_Hardpoint 18", times=(0.17,), side=-0.876),
    ],
    "Ravager": [FootStep(bone="Front", point="Ref_Hardpoint 19", times=(0.8, 1.63), side=0.6)],
}
CLIPS = {"Thor": 2.0, "Ravager": 1.667}


class ReportTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(dir=workpaths.path("SC2_WORK")))
        self.addCleanup(shutil.rmtree, self.root)
        self.map = self.root / "m.SC2Map"
        self.map.mkdir()
        reports.write(self.map, REPORT, report_text(FEET, CLIPS))

    def test_feet_and_clip_lengths_read_back(self) -> None:
        self.assertEqual(read_report(self.map), FEET)
        self.assertEqual(read_clips(self.map), CLIPS)

    def test_the_report_is_not_in_the_map(self) -> None:
        # Negative: it is a build report, never a shipped file.
        self.assertFalse((self.map / REPORT).exists())

    def test_a_report_without_clip_lengths_is_refused(self) -> None:
        # Negative: a report of an older build has no clip lengths; the pace check must not run blind.
        text = report_text(FEET, CLIPS).replace('"clips"', '"old"')
        reports.write(self.map, REPORT, text)
        with self.assertRaises(KeyError):
            read_clips(self.map)


if __name__ == "__main__":
    unittest.main()
