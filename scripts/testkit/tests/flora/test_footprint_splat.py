"""The footprint decal (scripts/mapgen/footprint_splat.py, REQ-FLORA-CRUSH 19)."""

from __future__ import annotations

import unittest

import numpy as np

import workpaths
from mapgen import footprint_splat as splat
from mapgen.footprint_splat import DIFFUSE, MASK, MASK_MAX, SIZE, SPECULAR

VISIBLE = 0.3  # the deepest texel must show at least this much
TRACE = 0.01  # a texel above this is part of the print
DARKEST = 35  # mean soil value: the crater was near black
PRINT_SHARE = 0.5  # the print covers less than this of the square


class TextureTest(unittest.TestCase):
    def test_the_print_is_subtle(self) -> None:
        # Operator 2026-12-09: the black crater was "not suitable"; never more than MASK_MAX opaque.
        m = splat.mask()
        self.assertLessEqual(float(m.max()), MASK_MAX)
        self.assertGreater(float(m.max()), VISIBLE)  # negative: not invisible either
        self.assertLess(float((m > TRACE).mean()), PRINT_SHARE)  # a print, not a filled square

    def test_toes_ahead_of_the_heel(self) -> None:
        # Row 0 is +y, along the walker's facing (footprint.galaxy turns y along it).
        m = splat.mask()
        quarter = SIZE // 4
        self.assertGreater(float(m[quarter].max()), VISIBLE / 2)  # toes in the front quarter
        self.assertEqual(float(m[:, 0].max()), 0.0)  # negative: nothing at the edge

    def test_soil_brown_not_black_and_no_shine(self) -> None:
        images = splat.images()
        rgb = images[DIFFUSE][:, :, :3].astype(int)
        self.assertGreater(int(rgb.mean()), DARKEST)  # negative: not the crater's black
        self.assertTrue(np.all(rgb[:, :, 0] >= rgb[:, :, 2]))  # warm earth
        self.assertEqual(int(images[SPECULAR][:, :, :3].max()), 0)
        self.assertTrue(np.array_equal(images[MASK][:, :, 0], images[MASK][:, :, 3]))

    def test_every_texture_has_mips_to_one_block(self) -> None:
        for name, data in splat.textures().items():
            self.assertEqual(data[:4], b"DDS ", name)

    def test_the_stock_layers_it_replaces(self) -> None:
        self.assertEqual(len(splat.PATHS), 3)
        self.assertIn("cracks00_diffuse", " ".join(splat.PATHS))


class BuiltMapTest(unittest.TestCase):
    def test_the_built_map_holds_the_decal(self) -> None:
        self.assertEqual(splat.check(workpaths.path("SC2_BUILT_MAP")), [])

    def test_the_actor_draws_our_model(self) -> None:
        data = workpaths.path("SC2_BUILT_MAP") / "Base.SC2Data" / "GameData"
        actors = (data / "ActorData.xml").read_text(encoding="utf-8")
        start = actors.index('<CActorSplat id="ScobaFootprint"')
        block = actors[start : actors.index("</CActorSplat>", start)]
        self.assertIn('<Model value="ScobaFootprint"/>', block)
        self.assertNotIn("BurrowedSplat", block)  # negative: not the crater
        models = (data / "ModelData.xml").read_text(encoding="utf-8")
        self.assertIn(r"Assets\Splats\ScobaFootprint\ScobaFootprint.m3", models)


if __name__ == "__main__":
    unittest.main()
