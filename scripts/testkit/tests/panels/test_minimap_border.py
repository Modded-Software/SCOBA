"""Host tests for mapgen.minimap_border and its layout frame: the SC2 panel
border around the minimap with a hollow centre (REQ-UI-PANELS R-UI-14,
SPEC-UI-PANELS section 10). How the border looks is the operator's (O-UI-8)."""

from __future__ import annotations

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from hdtex.core import bc3, dds
from mapgen import minimap_border
from project_root import project_root

ROOT = project_root()
LAYOUT = ROOT / "src" / "SCOBA.SC2Map" / "Base.SC2Data" / "UI" / "Layout" / "Custom" / "ScobaMinimap.SC2Layout"
PANEL_PRIORITY = 512  # the minimap panel's own render priority
EDGE = 6  # px the border stands outside the panel
PANEL_PX = 300  # the minimap panel a side
TERRAIN_PX = 270  # the minimap terrain a side, 90% of the panel
INSET = 15  # px the terrain is inset to centre it
OPAQUE = 255  # the metal outline's alpha


class SourceTest(unittest.TestCase):
    def test_source_is_rgba32(self) -> None:
        info = dds.describe((ROOT / minimap_border.SOURCE).read_bytes())
        self.assertEqual(info.format, "RGBA32")
        rgba = minimap_border.source_rgba()
        self.assertEqual(rgba.shape, (info.height, info.width, 4))

    def test_the_fill_band_is_only_the_dark_green_backing(self) -> None:
        # The separator: the metal is opaque (255), the backing is the
        # semi-transparent dark green in the band. No metal colour in the band.
        rgba = minimap_border.source_rgba()
        fill = minimap_border.fill_mask(rgba)
        self.assertGreater(int(fill.sum()), 0)
        rgb = rgba[:, :, :3][fill]
        self.assertLessEqual(int(rgb.max()), 80)  # dark, not the bright metal
        self.assertTrue(bool((rgba[:, :, 3][~fill] != 0).any()))  # metal/margin remain


class PixelsTest(unittest.TestCase):
    def test_the_whole_fill_band_is_cleared(self) -> None:
        src = minimap_border.source_rgba()
        px = minimap_border.pixels()
        fill = minimap_border.fill_mask(src)
        self.assertEqual(int(px[:, :, 3][fill].max()), 0)

    def test_every_other_pixel_is_the_source(self) -> None:
        src = minimap_border.source_rgba()
        px = minimap_border.pixels()
        fill = minimap_border.fill_mask(src)
        self.assertTrue(bool((px[~fill] == src[~fill]).all()))


class TextureTest(unittest.TestCase):
    def test_it_is_one_dxt5_level_at_the_source_size(self) -> None:
        src = minimap_border.source_rgba()
        parsed = dds.parse(minimap_border.texture())
        self.assertEqual((parsed.format, parsed.width, parsed.height), ("DXT5", src.shape[1], src.shape[0]))
        self.assertEqual(len(parsed.levels), 1)

    def test_the_game_decodes_a_hollow_centre(self) -> None:
        src = minimap_border.source_rgba()
        parsed = dds.parse(minimap_border.texture())
        got = bc3.decode(parsed.level_bytes(0), parsed.width, parsed.height)
        fill = minimap_border.fill_mask(src)
        # Negative: the whole backing the engine would stretch must stay clear.
        self.assertEqual(int(got[:, :, 3][fill].max()), 0)

    def test_the_metal_outline_survives_the_encode(self) -> None:
        src = minimap_border.source_rgba()
        parsed = dds.parse(minimap_border.texture())
        got = bc3.decode(parsed.level_bytes(0), parsed.width, parsed.height)
        metal = src[:, :, 3] == OPAQUE
        self.assertGreaterEqual(float(got[:, :, 3][metal].mean()), 250.0)


class MapTest(unittest.TestCase):
    def test_apply_then_check_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            minimap_border.apply(root)
            self.assertEqual(minimap_border.check(root), [])

    def test_missing_texture_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            problems = minimap_border.check(Path(tmp))
            self.assertEqual(len(problems), 1)
            self.assertIn("missing", problems[0])

    def test_another_texture_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            minimap_border.apply(root)
            path = root / minimap_border.TEXTURE
            data = bytearray(path.read_bytes())
            data[-1] ^= 0xFF
            path.write_bytes(bytes(data))
            self.assertIn("is not the texture", minimap_border.check(root)[0])

    def test_asset_name_matches_path(self) -> None:
        self.assertEqual(minimap_border.ASSET.replace("\\", "/"), minimap_border.TEXTURE.as_posix())


class LayoutTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tree = ET.parse(LAYOUT).getroot()
        self.border = self.frame("ScobaMinimapBorder")

    def frame(self, name: str) -> ET.Element:
        for frame in self.tree.iter("Frame"):
            if frame.get("name") == name:
                return frame
        self.fail(f"the layout has no frame {name}")

    def val(self, frame: ET.Element, field: str) -> str:
        found = frame.find(field)
        value = None if found is None else found.get("val")
        if value is None:
            self.fail(f"the frame {frame.get('name')} has no {field} val")
        return value

    def test_it_uses_the_hollow_texture_as_a_border(self) -> None:
        self.assertEqual(self.val(self.border, "Texture"), minimap_border.ASSET)
        self.assertEqual(self.val(self.border, "TextureType"), "Border")
        self.assertEqual(self.val(self.border, "Tiled"), "true")

    def test_it_sits_behind_the_panel(self) -> None:
        # A lower render priority than the panel, so the map draws over it.
        self.assertLess(int(self.val(self.border, "RenderPriority")), PANEL_PRIORITY)

    def test_it_takes_no_mouse(self) -> None:
        self.assertEqual(self.val(self.border, "AcceptsMouse"), "false")

    def test_it_is_a_sibling_of_the_panel_not_a_child(self) -> None:
        panel = self.frame("GameUI/UIContainer/ConsoleUIContainer/MinimapPanel")
        self.assertIsNone(panel.find(".//Frame[@name='ScobaMinimapBorder']"))
        container = self.frame("GameUI/UIContainer/ConsoleUIContainer")
        self.assertIsNotNone(container.find("Frame[@name='ScobaMinimapBorder']"))

    def test_it_stands_edge_px_outside_the_panel(self) -> None:
        anchors = {a.get("side"): a for a in self.border.findall("Anchor")}
        for side in ("Top", "Left", "Bottom", "Right"):
            anchor = anchors[side]
            self.assertEqual(anchor.get("relative"), "$parent/MinimapPanel")
            want = -EDGE if side in ("Top", "Left") else EDGE
            self.assertEqual(int(anchor.get("offset", "0")), want)
            self.assertEqual(anchor.get("pos"), "Min" if side in ("Top", "Left") else "Max")

    def test_the_terrain_is_90_percent_centred_in_the_panel(self) -> None:
        panel = self.frame("GameUI/UIContainer/ConsoleUIContainer/MinimapPanel")
        minimap = self.frame("Minimap")
        self.assertIs(panel.find("Frame[@name='Minimap']"), minimap)
        self.assertEqual(self.val(minimap, "Width"), str(TERRAIN_PX))
        self.assertEqual(self.val(minimap, "Height"), str(TERRAIN_PX))
        self.assertEqual(int(self.val(panel, "Width")), PANEL_PX)
        anchors = {a.get("side"): int(a.get("offset", "0")) for a in minimap.findall("Anchor")}
        self.assertEqual(anchors["Top"], INSET)
        self.assertEqual(anchors["Left"], INSET)
        self.assertEqual(anchors["Bottom"], -INSET)
        self.assertEqual(anchors["Right"], -INSET)


if __name__ == "__main__":
    unittest.main()
