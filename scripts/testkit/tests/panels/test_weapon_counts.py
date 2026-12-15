"""Host tests for the weapon ammo counters' look (REQ-WEAPONS R-WPN-1, 2;
operator 2026-12-14): loaded 48, / 32 and capacity 27, colour 9AFEBD, capacity only
bold, and visible even when the command button is disabled. How they read on
screen is an operator check."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from project_root import project_root

ROOT = project_root()
MAP = ROOT / "src" / "SCOBA.SC2Map" / "Base.SC2Data"
STYLES = MAP / "UI" / "FontStyles.SC2Style"
LAYOUT = MAP / "UI" / "Layout" / "Custom" / "ScobaWeapons.SC2Layout"
COLOR = "9AFEBD"  # hex RGB; the comma form is ARGB and inverted it


class WeaponCountCase(unittest.TestCase):
    def style(self, name: str) -> ET.Element:
        tree = ET.parse(STYLES).getroot()
        for s in tree.iter("Style"):
            if s.get("name") == name:
                return s
        self.fail(f"no style {name}")

    def frame(self, tree: ET.Element, name: str) -> ET.Element:
        for f in tree.iter("Frame"):
            if f.get("name") == name:
                return f
        self.fail(f"no frame {name}")

    def style_of(self, frame: ET.Element) -> str:
        s = frame.find("Style")
        if s is None:
            self.fail(f"frame {frame.get('name')} has no Style")
        return s.get("val", "")


class StyleTest(WeaponCountCase):
    def test_loaded_is_48_not_bold(self) -> None:
        s = self.style("SCOBAWeaponAmmo")
        self.assertEqual(s.get("height"), "48")
        self.assertNotIn("Bold", s.get("styleflags", ""))

    def test_slash_is_32_not_bold(self) -> None:
        s = self.style("SCOBAWeaponSlash")
        self.assertEqual(s.get("height"), "32")
        self.assertNotIn("Bold", s.get("styleflags", ""))

    def test_capacity_is_27_bold(self) -> None:
        s = self.style("SCOBAWeaponClip")
        self.assertEqual(s.get("height"), "27")
        self.assertIn("Bold", s.get("styleflags", ""))

    def test_all_are_the_reference_colour_and_stay_visible(self) -> None:
        # The stock disabledcolor is transparent: without overriding it the
        # numbers vanish on a disabled command button (operator 2026-12-14).
        for name in ("SCOBAWeaponAmmo", "SCOBAWeaponSlash", "SCOBAWeaponClip"):
            s = self.style(name)
            self.assertEqual(s.get("textcolor"), COLOR)
            self.assertEqual(s.get("disabledcolor"), COLOR)
            self.assertEqual(s.get("highlightcolor"), COLOR)

    def test_baselines_align_at_the_bottom(self) -> None:
        for name in ("SCOBAWeaponAmmo", "SCOBAWeaponSlash", "SCOBAWeaponClip"):
            self.assertEqual(self.style(name).get("vjustify"), "Bottom")

    def test_loaded_thin_capacity_heavy(self) -> None:
        # Regular face for the loaded number and slash, bold face for capacity.
        self.assertEqual(self.style("SCOBAWeaponAmmo").get("font"), "#FontStandard")
        self.assertEqual(self.style("SCOBAWeaponSlash").get("font"), "#FontStandard")
        self.assertEqual(self.style("SCOBAWeaponClip").get("font"), "#FontHeader")


class LayoutTest(WeaponCountCase):
    def setUp(self) -> None:
        self.tree = ET.parse(LAYOUT).getroot()

    def test_each_label_uses_its_style(self) -> None:
        self.assertEqual(self.style_of(self.frame(self.tree, "ScobaAmmoLabel")), "SCOBAWeaponAmmo")
        self.assertEqual(self.style_of(self.frame(self.tree, "ScobaSlashLabel")), "SCOBAWeaponSlash")
        self.assertEqual(self.style_of(self.frame(self.tree, "ScobaClipLabel")), "SCOBAWeaponClip")

    def test_the_numbers_read_as_one_line(self) -> None:
        # Loaded right-aligned up to the slash, capacity left-aligned after it.
        ammo = {a.get("side"): a for a in self.frame(self.tree, "ScobaAmmoLabel").findall("Anchor")}
        clip = {a.get("side"): a for a in self.frame(self.tree, "ScobaClipLabel").findall("Anchor")}
        self.assertEqual(ammo["Right"].get("offset"), "-8")
        self.assertEqual(clip["Left"].get("offset"), "12")
        self.assertEqual(self.style("SCOBAWeaponAmmo").get("hjustify"), "Right")
        self.assertEqual(self.style("SCOBAWeaponClip").get("hjustify"), "Left")

    def test_the_slash_zone_is_wide_enough_for_the_glyph(self) -> None:
        # A 24px zone truncated "/" to "..." (operator 2026-12-14).
        slash = {a.get("side"): a for a in self.frame(self.tree, "ScobaSlashLabel").findall("Anchor")}
        self.assertEqual(slash["Left"].get("offset"), "-16")
        self.assertEqual(slash["Right"].get("offset"), "16")

    def test_the_number_zones_fit_two_digits(self) -> None:
        # A 76px button minus the 16px slash gap left 60px: "30" at height 48
        # truncated to "..." (operator 2026-12-14). Both zones reach past the
        # button edge into the empty space above the card.
        ammo = {a.get("side"): a for a in self.frame(self.tree, "ScobaAmmoLabel").findall("Anchor")}
        clip = {a.get("side"): a for a in self.frame(self.tree, "ScobaClipLabel").findall("Anchor")}
        self.assertEqual(ammo["Left"].get("offset"), "-40")
        self.assertEqual(clip["Right"].get("offset"), "16")

    def test_labels_are_not_clipped_by_the_buttons(self) -> None:
        # A CommandButton clips its children: a label above it never drew
        # (operator 2026-12-14). They must hang off ConsoleUIContainer instead.
        container = self.frame(self.tree, "GameUI/UIContainer/ConsoleUIContainer")
        for name in ("ScobaAmmoLabel", "ScobaSlashLabel", "ScobaClipLabel"):
            self.assertIsNotNone(container.find(f"Frame[@name='{name}']"))
        for button in self.tree.iter("Frame"):
            if button.get("type") == "CommandButton":
                for name in ("ScobaAmmoLabel", "ScobaSlashLabel", "ScobaClipLabel"):
                    self.assertIsNone(button.find(f".//Frame[@name='{name}']"))


if __name__ == "__main__":
    unittest.main()
