"""Host tests for mapgen.hurt_textures: the blood, crack and arc textures of
the damage indicators (REQ-DAMAGE-FX R-HURT-9). How they look on the screen
is an operator check (O-HURT-3, O-HURT-4)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from hdtex.core import bc3, dds
from mapgen import hurt_textures as ht
from mapgen.texels import resize_rgba
from project_root import project_root

SOLID_MIN = 200  # an alpha at or above this counts as solid
TEXTURES = 2 * ht.STAGES + 1
# DXT5 alpha: 8 levels a block. Over 0..255 half a step is 255 / 14.
DXT5_ALPHA_STEP = 19


def centre_mean(px: np.ndarray) -> float:
    h, w = px.shape[:2]
    return float(px[h // 3 : 2 * h // 3, w // 3 : 2 * w // 3, 3].mean())


class SourceTest(unittest.TestCase):
    def test_blood_sources_are_the_downloaded_overlays(self) -> None:
        for i in range(ht.STAGES):
            self.assertEqual(ht.blood_source(i).shape, (1080, 1920, 4), i)

    def test_crack_sources_are_the_downloaded_photos(self) -> None:
        for i in range(ht.STAGES):
            self.assertEqual(ht.crack_source(i).shape[2], 3, i)
            self.assertGreaterEqual(ht.crack_source(i).shape[0], 2000, i)

    def test_another_file_is_refused(self) -> None:
        # Negative: a swapped source must not be built into the map.
        ht.blood_source.cache_clear()
        try:
            with mock.patch.dict(ht.BLOOD_SHA256, {ht.BLOOD_SOURCES[0]: "0" * 64}), self.assertRaises(ht.SourceChanged):
                ht.blood_source(0)
        finally:
            ht.blood_source.cache_clear()

    def test_a_missing_crack_original_names_its_store(self) -> None:
        # Negative: the originals live outside the repository; a build
        # without them stops and says where they belong.
        ht.crack_source.cache_clear()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                gone = Path(tmp) / ht.CRACK_FILES[0]
                patcher = mock.patch.object(ht, "crack_path", return_value=gone)
                with patcher, self.assertRaises(ht.MissingCrackSource) as caught:
                    ht.crack_source(0)
                self.assertIn(str(gone), str(caught.exception))
        finally:
            ht.crack_source.cache_clear()

    def test_the_source_note_names_every_file_and_hash(self) -> None:
        note = (project_root() / "assets" / "ui" / "hurt-sources.txt").read_text(encoding="utf-8")
        for path, digest in ht.BLOOD_SHA256.items():
            self.assertIn(path.name, note)
            self.assertIn(digest, note)
        for name, digest in ht.CRACK_SHA256.items():
            self.assertIn(name, note)
            self.assertIn(digest, note)
        self.assertIn("CC0 1.0", note)
        self.assertIn(ht.CRACK_STORE, note)
        self.assertIn("may not be redistributed", note)


class KeyTest(unittest.TestCase):
    def test_the_background_goes_clear_and_the_lines_stay(self) -> None:
        rgb = np.full((8, 8, 3), 128, dtype=np.uint8)
        rgb[2, :] = 40  # a dark crack
        rgb[5, :] = 230  # a light crack
        px = ht.key_crack(rgb)
        self.assertEqual(int(px[0, 0, 3]), 0)
        self.assertGreaterEqual(int(px[2, 0, 3]), SOLID_MIN)
        self.assertGreaterEqual(int(px[5, 0, 3]), SOLID_MIN)
        # The lines keep their own colour, dark and light.
        self.assertLess(int(px[2, 0, 0]), 60)
        self.assertGreater(int(px[5, 0, 0]), 200)

    def test_a_black_background_keys_the_same_way(self) -> None:
        rgb = np.zeros((8, 8, 3), dtype=np.uint8)
        rgb[3, :] = 255
        px = ht.key_crack(rgb)
        self.assertEqual(int(px[0, 0, 3]), 0)
        self.assertEqual(int(px[3, 0, 3]), 255)

    def test_place_moves_the_impact_to_its_screen_share(self) -> None:
        px = np.zeros((100, 100, 4), dtype=np.uint8)
        px[50, 50, 3] = 255
        got = ht.place(px, (0.30, 0.22))
        self.assertEqual(int(got[22, 30, 3]), 255)
        self.assertEqual(int(got[50, 50, 3]), 0)


class StageTest(unittest.TestCase):
    def test_each_stage_is_full_screen_and_has_a_solid_part(self) -> None:
        for make in (ht.blood, ht.crack):
            for i in range(ht.STAGES):
                px = make(i)
                self.assertEqual(px.shape, (ht.SIZE, ht.SIZE, 4), (make.__name__, i))
                self.assertGreaterEqual(int(px[:, :, 3].max()), SOLID_MIN, (make.__name__, i))

    def test_the_middle_of_the_view_stays_readable(self) -> None:
        # The blood overlays are clear in the middle; the crack impacts sit
        # off it (CRACK_AT), so the centre third stays mostly clear.
        for make in (ht.blood, ht.crack):
            for i in range(ht.STAGES):
                self.assertLess(centre_mean(make(i)), 60.0, (make.__name__, i))

    def test_blood_is_dark_red_and_cracks_are_neutral(self) -> None:
        for i in range(ht.STAGES):
            px = ht.blood(i).astype(np.int64)
            solid = px[:, :, 3] >= SOLID_MIN
            r, g, b = (px[:, :, c][solid].mean() for c in range(3))
            # Dark maroon as the game's own blood, not the bright download.
            self.assertGreater(r, 40)
            self.assertLess(r, 130)
            self.assertLess(max(g, b), 40)
            px = ht.crack(i).astype(np.int64)
            solid = px[:, :, 3] >= SOLID_MIN
            r, g, b = (px[:, :, c][solid].mean() for c in range(3))
            self.assertLess(max(r, g, b) - min(r, g, b), 40)

    def test_the_blood_gain_darkens_only_the_colour(self) -> None:
        self.assertEqual(ht.BLOOD_GAIN, 0.45)
        src = resize_rgba(ht.blood_source(0), ht.SIZE, ht.SIZE, "hurt blood").astype(np.float64)
        got = ht.blood(0).astype(np.int64)
        want = np.rint(src[..., :3] * ht.BLOOD_GAIN).astype(np.int64)
        np.testing.assert_array_equal(got[..., :3], want)
        np.testing.assert_array_equal(got[..., 3], src[..., 3].astype(np.int64))

    def test_the_stages_of_a_set_differ(self) -> None:
        for make in (ht.blood, ht.crack):
            self.assertEqual(len({make(i).tobytes() for i in range(ht.STAGES)}), ht.STAGES)

    def test_no_fourth_stage(self) -> None:
        with self.assertRaises(ht.NoSuchStage):
            ht.blood(ht.STAGES)
        with self.assertRaises(ht.NoSuchStage):
            ht.crack(-1)


class ArcTest(unittest.TestCase):
    def setUp(self) -> None:
        self.alpha = ht.arc()[:, :, 3].astype(np.int64)
        self.mid = ht.ARC_SIZE // 2

    def test_it_is_white(self) -> None:
        self.assertTrue((ht.arc()[:, :, :3] == ht.WHITE).all())

    def test_the_ring_peaks_at_its_radius_above_the_centre(self) -> None:
        column = self.alpha[: self.mid, self.mid]
        peak = int(column.argmax())
        want = (ht.ARC_SIZE - 1) / 2.0 * (1.0 - ht.ARC_RADIUS)
        self.assertAlmostEqual(peak, want, delta=2.0)
        self.assertGreaterEqual(int(column.max()), 250)

    def test_nothing_below_the_centre_or_at_the_edge(self) -> None:
        # Negative: a full ring would name no direction.
        self.assertEqual(int(self.alpha[self.mid :, :].max()), 0)
        border = np.concatenate([self.alpha[0, :], self.alpha[-1, :], self.alpha[:, 0], self.alpha[:, -1]])
        self.assertEqual(int(border.max()), 0)

    def test_it_ends_at_its_half_angle(self) -> None:
        _r, dx, dy = ht._radius(ht.ARC_SIZE)
        off_top = np.abs(np.degrees(np.arctan2(dx, dy)))
        self.assertEqual(int(self.alpha[off_top >= ht.ARC_HALF_ANGLE].max()), 0)
        self.assertGreater(int(self.alpha[off_top < ht.ARC_HALF_ANGLE / 2.0].max()), 200)

    def test_left_and_right_are_the_same(self) -> None:
        self.assertTrue((self.alpha == self.alpha[:, ::-1]).all())

    def test_the_edges_are_blurred(self) -> None:
        # A hard ring would have few alpha levels; a blurred one has many.
        self.assertGreater(len(np.unique(self.alpha)), 100)


class TextureTest(unittest.TestCase):
    def test_every_texture_is_one_dxt5_level(self) -> None:
        made = ht.textures()
        self.assertEqual(len(made), TEXTURES)
        for name, data in made.items():
            parsed = dds.parse(data)
            side = ht.ARC_SIZE if name == ht.ARC_NAME else ht.SIZE
            self.assertEqual((parsed.format, parsed.width, parsed.height), ("DXT5", side, side), name)
            self.assertEqual(len(parsed.levels), 1, name)

    def test_what_the_game_decodes_is_the_arc(self) -> None:
        parsed = dds.parse(ht.textures()[ht.ARC_NAME])
        got = bc3.decode(parsed.level_bytes(0), parsed.width, parsed.height).astype(np.int64)
        want = ht.arc().astype(np.int64)
        err = np.abs(got[:, :, 3] - want[:, :, 3])
        self.assertLessEqual(int(err.max()), DXT5_ALPHA_STEP)
        self.assertLess(float(err.mean()), 2.0)
        # Negative: the clear lower half stayed clear.
        self.assertEqual(int(got[ht.ARC_SIZE // 2 + 4 :, :, 3].max()), 0)

    def test_they_are_the_same_each_time(self) -> None:
        first = dict(ht.textures())
        ht.textures.cache_clear()
        self.assertEqual(ht.textures(), first)

    def test_asset_names_match_the_paths(self) -> None:
        for name in ht.textures():
            self.assertEqual(ht.asset(name).replace("\\", "/"), name.as_posix())
            self.assertNotIn("/", ht.asset(name))


class MapTest(unittest.TestCase):
    def test_apply_then_check_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ht.apply(root)
            self.assertEqual(ht.check(root), [])

    def test_missing_textures_are_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            problems = ht.check(Path(tmp))
            self.assertEqual(len(problems), TEXTURES)
            self.assertTrue(all("missing" in p for p in problems))

    def test_another_texture_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ht.apply(root)
            path = root / ht.crack_name(0)
            data = bytearray(path.read_bytes())
            data[-1] ^= 0xFF
            path.write_bytes(bytes(data))
            problems = ht.check(root)
            self.assertEqual(len(problems), 1)
            self.assertIn("is not the texture", problems[0])


if __name__ == "__main__":
    unittest.main()
