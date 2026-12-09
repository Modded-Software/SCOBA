"""The solid doodads of the crush table (flora/crush.py): trees and rocks,
shaken by footfalls, never crushed (operator 2026-12-08)."""

import re
import unittest

from flora.crush import BUCKET, GRID, galaxy, solids


def doodad(ident: int, kind: str, x: float, y: float, rotation: float = 0.0) -> str:
    return f'<ObjectDoodad Id="{ident}" Position="{x},{y},9.5" Rotation="{rotation}" Scale="1,1,1" Type="{kind}"/>'


def scaled(text: str, scale: float) -> str:
    return text.replace('Scale="1,1,1"', f'Scale="{scale},{scale},{scale}"')


OBJECTS = "".join(
    (
        doodad(5, "ZerusTreeScobaBorder", 20.5, 30.0, 1.5708),
        scaled(doodad(3, "ZerusRockLargeScobaRim", 2.0, 2.0), 2.0),  # rocks: not damped
        scaled(doodad(9, "ZerusTreeFpe66afa8d22", 100.0, 4.0), 2.5),  # a large tree shakes less
        doodad(4, "ZerusRockLarge", 3.0, 2.5),
        # Negatives: excluded by the operator, or flora (crushed, not solid).
        doodad(10, "RockWaterfall", 5.0, 5.0),
        doodad(11, "ZerusWaterfall", 5.0, 6.0),
        doodad(12, "RainEmitterLarge", 5.0, 7.0),
        doodad(13, "FogMist", 5.0, 8.0),
        doodad(14, "ZerusTarPit", 5.0, 9.0),
        doodad(15, "ZerusLavaGroundSpire", 5.0, 10.0),
        doodad(16, "ZerusBrambles", 5.0, 11.0),
    )
)


class SolidsTest(unittest.TestCase):
    def test_trees_and_rocks_with_id_place_and_yaw(self) -> None:
        self.assertEqual(
            solids(OBJECTS),
            [(2.0, 2.0, 3, 0.0, 1.0), (3.0, 2.5, 4, 0.0, 1.0), (20.5, 30.0, 5, 90.0, 1.0), (100.0, 4.0, 9, 0.0, 0.4)],
        )

    def test_waterfalls_emitters_pits_lava_and_flora_are_not_solid(self) -> None:
        self.assertFalse({10, 11, 12, 13, 14, 15, 16} & {s[2] for s in solids(OBJECTS)})

    def test_the_table_lists_them_by_bucket_apart_from_the_plants(self) -> None:
        text = galaxy([], solid=solids(OBJECTS))
        self.assertIn("const int c_SOLID_COUNT = 4;", text)
        self.assertIn("const int c_CRUSH_COUNT = 0;", text)
        # Bucket order (y x GRID + x): rocks (bucket 0), tree 9 (12), tree 5 (98).
        self.assertIn("gv_solidYaw[3] = 90.00; gv_solidDamp[3] = 1.000;", text)
        self.assertIn("gv_solidDamp[2] = 0.400;", text)  # tree 9, scale 2.5
        spans = {
            int(b): (int(s), int(n))
            for b, s, n in re.findall(r"gv_solidStart\[(\d+)\] = (\d+); gv_solidLen\[\d+\] = (\d+);", text)
        }
        self.assertEqual(spans[0], (0, 2))  # both rocks in the first bucket
        self.assertEqual(spans[int(4.0 // BUCKET) * GRID + int(100.0 // BUCKET)], (2, 1))
        self.assertEqual(spans[int(30.0 // BUCKET) * GRID + int(20.5 // BUCKET)], (3, 1))
        self.assertEqual(sum(n for _s, n in spans.values()), 4)

    def test_no_solids_still_compiles(self) -> None:
        text = galaxy([])
        self.assertIn("const int c_SOLID_COUNT = 0;", text)
        self.assertIn("fixed[1] gv_solidX;", text)


if __name__ == "__main__":
    unittest.main()
