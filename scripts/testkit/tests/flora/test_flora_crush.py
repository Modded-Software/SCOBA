import math
import re
import unittest

import numpy as np

from flora import config
from flora.crush import (
    BUCKET,
    CRUSH_KINDS,
    DATA_FILE,
    GRID,
    SINK_MARGIN,
    SIZE_REF,
    Crushable,
    bucket,
    effect_size,
    galaxy,
    sink_depth,
    table,
    water_spans,
)
from flora.terrain import Terrain
from project_root import project_root

TOLERANCE = 1e-3  # float slack on a written height
WET_ROW = 2  # the row strip() floods
SHORE_X = 4  # the shallow shore cell of that row


class CrushTableTest(unittest.TestCase):
    PLANTS: tuple[Crushable, ...] = (
        ("ZerusTallGrassCluster", 100.5, 20.25, 3.5, 1.0, 11),
        ("ZerusRocks", 10.0, 10.0, 3.0, 1.0, 12),  # not generated flora
        ("ZerusPlant", 3.0, 4.0, 3.25, 0.5, 13),
        ("ZerusBrambles", 7.9, 1.0, 4.0, 2.0, 14),
    )

    def test_only_crush_kinds_in_bucket_order(self) -> None:
        rows = table(self.PLANTS)
        self.assertEqual(len(rows), 3)
        self.assertEqual([r[0] for r in rows], sorted(r[0] for r in rows))
        self.assertEqual(
            sorted(CRUSH_KINDS[r[1]] for r in rows), ["ZerusBrambles", "ZerusPlant", "ZerusTallGrassCluster"]
        )
        self.assertEqual(sorted(r[4] for r in rows), [3.25, 3.5, 4.0])
        # The doodad id goes with its plant.
        self.assertEqual(sorted(r[6] for r in rows), [11, 13, 14])

    def test_bucket_index(self) -> None:
        self.assertEqual(bucket(0.0, 0.0), 0)
        self.assertEqual(bucket(BUCKET + 0.1, 0.0), 1)
        self.assertEqual(bucket(0.0, BUCKET + 0.1), GRID)
        self.assertEqual(bucket(999.0, 999.0), GRID * GRID - 1)  # clamped

    def test_galaxy_buckets_cover_every_row(self) -> None:
        text = galaxy(self.PLANTS)
        self.assertIn("const int c_CRUSH_COUNT = 3;", text)
        spans = [
            (int(s), int(n)) for s, n in re.findall(r"gv_crushStart\[\d+\] = (\d+); gv_crushLen\[\d+\] = (\d+);", text)
        ]
        covered = sorted(i for s, n in spans for i in range(s, s + n))
        self.assertEqual(covered, [0, 1, 2])
        # Negative case: the non-crushable plant is not in the table.
        self.assertNotIn("10.000", text)
        self.assertNotIn("gv_crushId[3]", text)
        self.assertIn("gv_crushZ", text)
        self.assertIn("= 3.250;", text)

    def test_galaxy_writes_the_doodad_facing_in_degrees(self) -> None:
        text = galaxy(self.PLANTS, yaws={11: math.pi / 2})
        self.assertIn("fixed[3] gv_crushYaw;", text)
        self.assertEqual(sorted(re.findall(r"gv_crushYaw\[\d+\] = ([-\d.]+);", text)), ["0.00", "0.00", "90.00"])
        # Negative case: no facing given, every row faces 0.
        self.assertNotIn("90.00", galaxy(self.PLANTS))

    def test_sink_depth_is_model_height_times_scale(self) -> None:
        heights = {"ZerusBrambles": 4.5}
        self.assertAlmostEqual(sink_depth("ZerusBrambles", 2.0, heights), 9.0 + SINK_MARGIN)
        self.assertIn(f"= {9.0 + SINK_MARGIN:.3f};", galaxy(self.PLANTS, heights=heights))
        # Negative case: an unmeasured family sinks past every measured one.
        self.assertGreater(sink_depth("ZerusPlant", 1.0, heights), 4.5)

    def test_effect_size_follows_scale_and_kind(self) -> None:
        grass = config.FAMILIES["ZerusTallGrassCluster"].spacing
        self.assertAlmostEqual(effect_size("ZerusTallGrassCluster", 0.5), round(0.5 * grass / SIZE_REF, 3))
        # Negative case: a bigger doodad of the same kind never gets a smaller cloud.
        self.assertGreater(effect_size("ZerusTallGrassCluster", 1.0), effect_size("ZerusTallGrassCluster", 0.5))
        self.assertIn("gv_crushS", galaxy(self.PLANTS))

    def test_empty_stub_compiles_shape(self) -> None:
        text = galaxy([])
        self.assertIn("const int c_CRUSH_COUNT = 0;", text)
        self.assertIn("fixed[1] gv_crushX;", text)
        self.assertIn("void gf_CrushLoad () {", text)

    def test_src_holds_the_empty_table(self) -> None:
        # The build writes the real table; src/ holds what `make src-empty-tables` writes.
        have = (project_root() / "src" / "SCOBA.SC2Map" / DATA_FILE).read_text(encoding="utf-8")
        self.assertEqual(have, galaxy([]))


def strip(n: int) -> tuple[Terrain, float]:
    """One water rectangle over row 2, x 1..5, with a shallow shore cell at x 4; and its surface."""
    height = np.full((n, n), 5.0)
    lift = config.GROUND_LIFT
    surface = 5.0 + lift + 1.0  # 1.0 above the visible ground
    depth = np.full((n, n), -np.inf)
    depth[WET_ROW, 1:6] = surface - height[WET_ROW, 1:6]
    height[WET_ROW, SHORE_X] = 5.0 + 0.95  # shore: surface only 0.05 above the visible ground
    depth[WET_ROW, SHORE_X] = surface - height[WET_ROW, SHORE_X]
    flat = np.zeros((n, n))
    terrain = Terrain(
        height=height,
        slope=flat,
        downhill=flat,
        relief=flat,
        pathable=np.ones((n, n), dtype=bool),
        depth=depth,
        water_level=surface,
    )
    return terrain, surface


class WaterSpanTest(unittest.TestCase):
    def test_spans_hold_wet_cells_only(self) -> None:
        terrain, surface = strip(8)
        spans = water_spans(terrain)
        self.assertEqual([(y, x0, x1) for y, x0, x1, _z, _d in spans], [(2, 1, 4), (2, 5, 6)])
        self.assertTrue(all(abs(z - surface) < TOLERANCE for *_r, z, _d in spans))
        # Visible depth: surface over the visible ground (1.0 by construction).
        self.assertTrue(all(abs(d - 1.0) < TOLERANCE for *_r, d in spans))
        # Negative cases: the shallow shore cell and cells outside the rect are dry.
        self.assertFalse(any(x0 <= SHORE_X < x1 for _y, x0, x1, _z, _d in spans))
        self.assertFalse(any(y != WET_ROW for y, *_r in spans))

    def test_galaxy_rows_index_their_spans(self) -> None:
        terrain, _ = strip(8)
        text = galaxy([], water_spans(terrain))
        self.assertIn("const int c_WATER_SPANS = 2;", text)
        self.assertIn("gv_waterRowFirst[2] = 0; gv_waterRowCount[2] = 2;", text)
        self.assertNotIn("gv_waterRowCount[3]", text)
        self.assertIn("gv_waterD[0] = 1.000;", text)


if __name__ == "__main__":
    unittest.main()
