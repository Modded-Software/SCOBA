"""Host tests for mapgen.zone_flag: the flag texture of the zone markers on
the minimap (REQ-ZONES R-ZONE-10). How a flag looks is the operator's
(OC-ZONE-1)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np

from hdtex.core import bc3, dds
from mapgen import zone_flag

OPAQUE = 255  # alpha of a solid pixel
WHITE_MIN = 240  # each colour channel at or above this counts as white


class SourceTest(unittest.TestCase):
    def test_source_is_rgba_square(self) -> None:
        rgba = zone_flag.source()
        self.assertEqual(rgba.shape[2], 4)
        self.assertEqual(rgba.shape[0], rgba.shape[1])

    def test_source_has_clear_and_solid_parts(self) -> None:
        # Negative: a fully opaque image would draw a square, not a flag.
        alpha = zone_flag.source()[:, :, 3]
        self.assertEqual(int(alpha.min()), 0)
        self.assertEqual(int(alpha.max()), OPAQUE)

    def test_cloth_is_white(self) -> None:
        # The tint is the colour: the cloth must be white to take it.
        rgba = zone_flag.source().astype(np.int64)
        solid = rgba[rgba[:, :, 3] == OPAQUE]
        bright = solid[solid[:, :3].min(axis=1) >= WHITE_MIN]
        self.assertGreater(len(bright), len(solid) // 3)


class PixelsTest(unittest.TestCase):
    def test_size(self) -> None:
        self.assertEqual(zone_flag.pixels().shape, (zone_flag.SIZE, zone_flag.SIZE, 4))

    def test_alpha_share_is_the_sources(self) -> None:
        src = zone_flag.source()[:, :, 3].astype(np.float64).mean()
        out = zone_flag.pixels()[:, :, 3].astype(np.float64).mean()
        self.assertAlmostEqual(out, src, delta=1.0)

    def test_no_dark_fringe(self) -> None:
        # A texel half covered by white cloth stays white, not grey.
        rgba = np.zeros((128, 128, 4), dtype=np.uint8)
        rgba[:, :1, :] = 255
        px = zone_flag.pixels(rgba)
        self.assertEqual(px[0, 0, :3].tolist(), [255, 255, 255])
        self.assertLess(int(px[0, 0, 3]), 255)

    def test_odd_size_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            zone_flag.pixels(np.zeros((100, 100, 4), dtype=np.uint8))


class TextureTest(unittest.TestCase):
    def test_it_is_one_dxt5_level(self) -> None:
        parsed = dds.parse(zone_flag.texture())
        self.assertEqual((parsed.format, parsed.width, parsed.height), ("DXT5", zone_flag.SIZE, zone_flag.SIZE))
        self.assertEqual(len(parsed.levels), 1)

    def test_what_the_game_decodes_is_the_flag(self) -> None:
        parsed = dds.parse(zone_flag.texture())
        got = bc3.decode(parsed.level_bytes(0), parsed.width, parsed.height).astype(np.int64)
        want = zone_flag.pixels().astype(np.int64)
        err = np.abs(got[:, :, 3] - want[:, :, 3])
        # DXT5 alpha: 8 levels a block. Over 0..255 half a step is 255 / 14.
        self.assertLessEqual(int(err.max()), 19)
        self.assertLess(float(err.mean()), 2.0)
        # Negative: the clear corners stayed clear.
        self.assertEqual(int(got[0, 0, 3]), int(want[0, 0, 3]))

    def test_it_is_the_same_each_time(self) -> None:
        self.assertEqual(zone_flag.texture(), zone_flag.texture())


class MapTest(unittest.TestCase):
    def test_apply_then_check_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            zone_flag.apply(root)
            self.assertEqual(zone_flag.check(root), [])

    def test_missing_texture_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            problems = zone_flag.check(Path(tmp))
            self.assertEqual(len(problems), 1)
            self.assertIn("missing", problems[0])

    def test_another_texture_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            zone_flag.apply(root)
            path = root / zone_flag.TEXTURE
            data = bytearray(path.read_bytes())
            data[-1] ^= 0xFF
            path.write_bytes(bytes(data))
            self.assertIn("is not the texture", zone_flag.check(root)[0])

    def test_asset_name_matches_path(self) -> None:
        self.assertEqual(zone_flag.ASSET.replace("\\", "/"), zone_flag.TEXTURE.as_posix())


if __name__ == "__main__":
    unittest.main()
