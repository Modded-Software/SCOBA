"""Host tests for mapgen.cine_dot: the disc texture of the cinematic
crosshair's dots (REQ-CINEMATIC R-CINE-12). How a dot looks on screen is the
operator's (O-CINE-1)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np

from hdtex.core import bc3, dds
from mapgen import cine_dot

ROOT = Path(__file__).resolve().parents[4]
LAYOUT = ROOT / "src" / "SCOBA.SC2Map" / "Base.SC2Data" / "UI" / "Layout" / "Custom" / "ScobaTps.SC2Layout"
WHITE = 255  # a full 8-bit channel


class DiscTest(unittest.TestCase):
    def test_alpha_is_a_disc(self) -> None:
        alpha = cine_dot.alpha()
        self.assertEqual(alpha.shape, (cine_dot.SIZE, cine_dot.SIZE))
        # The middle is full, an edge texel less, a corner texel least.
        self.assertEqual(int(alpha[1, 1]), 255)
        self.assertLess(int(alpha[0, 0]), int(alpha[0, 1]))
        self.assertLessEqual(int(alpha[0, 1]), int(alpha[1, 1]))

    def test_corner_is_cut_and_not_empty(self) -> None:
        # Negative: a square has full corners; an empty corner is a plus, not a disc.
        corner = int(cine_dot.alpha()[0, 0])
        self.assertLess(corner, 200)
        self.assertGreater(corner, 60)

    def test_alpha_is_the_same_from_every_side(self) -> None:
        alpha = cine_dot.alpha()
        self.assertTrue(np.array_equal(alpha, alpha[::-1, :]))
        self.assertTrue(np.array_equal(alpha, alpha[:, ::-1]))
        self.assertTrue(np.array_equal(alpha, alpha.T))

    def test_area_is_the_discs(self) -> None:
        # A disc that fills a square covers pi / 4 of it.
        share = float(cine_dot.alpha().astype(np.float64).sum()) / (255.0 * cine_dot.SIZE * cine_dot.SIZE)
        self.assertAlmostEqual(share, np.pi / 4.0, delta=0.02)

    def test_colour_is_white_everywhere(self) -> None:
        # The tint is the colour: a dark edge texel would darken a blended edge.
        self.assertTrue((cine_dot.pixels()[:, :, :3] == WHITE).all())


class TextureTest(unittest.TestCase):
    def test_it_is_one_dxt5_level(self) -> None:
        parsed = dds.parse(cine_dot.texture())
        self.assertEqual((parsed.format, parsed.width, parsed.height), ("DXT5", cine_dot.SIZE, cine_dot.SIZE))
        self.assertEqual(len(parsed.levels), 1)

    def test_what_the_game_decodes_is_the_disc(self) -> None:
        parsed = dds.parse(cine_dot.texture())
        got = bc3.decode(parsed.level_bytes(0), parsed.width, parsed.height).astype(np.int64)
        want = cine_dot.pixels().astype(np.int64)
        # The block format keeps the alpha to a few steps and the colour to 5-6-5 bits.
        self.assertLessEqual(int(np.abs(got[:, :, 3] - want[:, :, 3]).max()), 8)
        self.assertGreaterEqual(int(got[:, :, :3].min()), 247)
        # Negative: the corners did not come out full.
        self.assertLess(int(got[0, 0, 3]), 200)

    def test_it_is_the_same_each_time(self) -> None:
        self.assertEqual(cine_dot.texture(), cine_dot.texture())


class MapTest(unittest.TestCase):
    def test_apply_then_check_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cine_dot.apply(root)
            self.assertEqual((root / cine_dot.TEXTURE).read_bytes(), cine_dot.texture())
            self.assertEqual(cine_dot.check(root), [])

    def test_missing_texture_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            problems = cine_dot.check(Path(tmp))
            self.assertEqual(len(problems), 1)
            self.assertIn("missing", problems[0])

    def test_another_texture_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cine_dot.apply(root)
            path = root / cine_dot.TEXTURE
            data = bytearray(path.read_bytes())
            data[-1] ^= 0xFF
            path.write_bytes(bytes(data))
            problems = cine_dot.check(root)
            self.assertEqual(len(problems), 1)
            self.assertIn("is not the texture", problems[0])

    def test_the_layout_names_the_texture(self) -> None:
        text = LAYOUT.read_text(encoding="utf-8")
        self.assertIn(f'<Texture val="{cine_dot.ASSET}"/>', text)
        self.assertEqual(cine_dot.ASSET.replace("\\", "/"), cine_dot.TEXTURE.as_posix())


if __name__ == "__main__":
    unittest.main()
