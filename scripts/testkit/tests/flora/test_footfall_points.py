"""The foot points table (footfall/points.py): where each foot lands, in
game units, for the footfall clock (systems/footfall/footstep.galaxy, operator
2026-12-08: crush around each footfall location)."""

from __future__ import annotations

import re
import unittest

from footfall import points
from project_root import project_root


class RowTest(unittest.TestCase):
    def test_scale_turns_model_units_into_game_units(self) -> None:
        r = points.row("Thor", "ScobaFootLarge", [(1.0, 0.5)], 2.0)
        self.assertEqual(r.places, ((2.0, -1.0),))

    def test_ahead_is_negative_model_y(self) -> None:
        # The model walks toward -y: a foot at along -1 lands ahead.
        r = points.row("Goliath", "ScobaFootMedium", [(0.0, -1.0)], 1.0)
        self.assertGreater(r.places[0][1], 0.0)

    def test_left_stays_left(self) -> None:
        r = points.row("Goliath", "ScobaFootMedium", [(0.7, 0.0), (-0.7, 0.0)], 1.0)
        self.assertGreater(r.places[0][0], 0.0)
        self.assertLess(r.places[1][0], 0.0)


class GalaxyTest(unittest.TestCase):
    def test_rows_and_feet_are_written(self) -> None:
        rows = [
            points.row("Goliath", "ScobaFootMedium", [(0.5, 0.0), (-0.5, 0.0)], 1.0),
            points.row("Queen", "ScobaFootSmall", [(0.1, 0.2)] * 6, 1.0),
        ]
        text = points.galaxy(rows)
        self.assertIn("const int c_FOOT_TYPES = 2;", text)
        self.assertIn("const int c_FOOT_MAX = 6;", text)
        self.assertIn('gv_footType[1] = "Queen"; gv_footPrefix[1] = "ScobaFootSmall";', text)
        self.assertIn("gv_footCount[0] = 2;", text)
        self.assertIn("gv_footLeft[0][1] = -0.500;", text)
        self.assertEqual(len(re.findall(r"gv_footLeft\[1\]\[\d\]", text)), 6)

    def test_empty_table_still_compiles_its_arrays(self) -> None:
        text = points.galaxy([])
        self.assertIn("const int c_FOOT_TYPES = 0;", text)
        self.assertIn("fixed[1][1] gv_footLeft;", text)

    def test_the_walk_clock_is_written(self) -> None:
        walk = points.Walk(times=((0.41,), (0.03, 0.9)), clip=1.2, pace_k=2.5)
        text = points.galaxy([points.row("Goliath", "ScobaFootMedium", [(0.5, 0.0), (-0.5, 0.0)], 1.0, walk)])
        self.assertIn("const int c_FOOT_LANDINGS = 2;", text)
        self.assertIn("gv_footClip[0] = 1.2000; gv_footPaceK[0] = 2.5000;", text)
        self.assertIn("gv_footTimeCount[0][1] = 2;", text)
        self.assertIn("gv_footTime[0][1][1] = 0.9000;", text)
        self.assertIn("fixed[1][2][2] gv_footTime;", text)

    def test_a_row_without_a_walk_has_no_clock(self) -> None:
        # Negative: clip 0 and no landings; the script skips such a row.
        text = points.galaxy([points.row("Goliath", "ScobaFootMedium", [(0.5, 0.0)], 1.0)])
        self.assertIn("gv_footClip[0] = 0.0000; gv_footPaceK[0] = 0.0000;", text)
        self.assertNotIn("gv_footTimeCount", text.split("void gf_FootPointsLoad")[1])

    def test_src_holds_the_empty_table(self) -> None:
        path = project_root() / "src" / "SCOBA.SC2Map" / points.DATA_FILE
        self.assertEqual(path.read_text(encoding="utf-8"), points.galaxy([]))


if __name__ == "__main__":
    unittest.main()
