"""Host tests on the letterbox bars (REQ-CINEMATIC R-CINE-5, R-CINE-10;
REQ-INTRO R-INTRO-23). The engine has no height getter on a hooked layout
frame, so the height is read from the layout file here."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from project_root import project_root
from testkit.tests.textmatch import must_search
from testkit.tests.xmlread import attr, child, val

LAYOUT = "src/SCOBA.SC2Map/Base.SC2Data/UI/Layout/Custom/ScobaCine.SC2Layout"
SCENE = "src/SCOBA.SC2Map/scripts/app/core/scene.galaxy"
UI_H = 1200
UI_W = 1920


class NoConstant(AssertionError):
    def __init__(self, name: str) -> None:
        super().__init__(f"no layout constant {name}")


def layout() -> ET.Element:
    path = project_root() / LAYOUT
    return ET.fromstring(path.read_text(encoding="utf-8"))


def constant(root: ET.Element, name: str) -> str:
    for c in root.iter("Constant"):
        if c.get("name") == name:
            return attr(c, "val")
    raise NoConstant(name)


class BarTest(unittest.TestCase):
    def test_height_is_120_for_16_by_8(self) -> None:
        root = layout()
        h = int(constant(root, "ScobaCineBarH"))
        self.assertEqual(h, 120)
        self.assertEqual(int(constant(root, "ScobaCineBarHNegative")), -h)
        # 16:10 screen (1920 x 1200 UI units) minus two bars: 16:8.
        self.assertEqual((UI_H - 2 * h) * 8, UI_W * 8 // 2)
        self.assertNotEqual(h, 60)  # the old 16:9 bar

    def test_both_bars_use_the_constant(self) -> None:
        root = layout()
        bars = [f for f in root.iter("Frame") if f.get("name") in ("ScobaCineTop", "ScobaCineBottom")]
        self.assertEqual(len(bars), 2)
        for bar in bars:
            self.assertEqual(val(bar, "Height"), "#ScobaCineBarH")
            self.assertEqual(val(bar, "Color"), "0,0,0")
            self.assertEqual(val(bar, "AcceptsMouse"), "false")
            self.assertEqual(val(bar, "Visible"), "false")

    def test_slides_run_the_bar_height_in_0_4_s(self) -> None:
        root = layout()
        for bar in root.iter("Frame"):
            if bar.get("name") not in ("ScobaCineTop", "ScobaCineBottom"):
                continue
            anims = {a.get("name"): a for a in bar.findall("Animation")}
            self.assertEqual(set(anims), {"In", "Out"})
            for anim in anims.values():
                keys = child(anim, "Controller").findall("Key")
                self.assertEqual([k.get("time") for k in keys], ["0.0", "0.4"])
                vals = {k.get("value") for k in keys}
                self.assertIn("0", vals)
                self.assertEqual(len(vals), 2)
                self.assertTrue(vals & {"#ScobaCineBarH", "#ScobaCineBarHNegative"})

    def test_prompt_draws_above_the_bars(self) -> None:
        # The prompt is a layout frame beside the bars, in the same parent.
        # A script dialog item never sorted over them (operator 2026-11-30).
        game_ui = child(layout(), "Frame")
        kids = {f.get("name"): f for f in game_ui.findall("Frame")}
        self.assertEqual(set(kids), {"ScobaCineTop", "ScobaCineBottom", "ScobaCinePrompt"})
        bar = max(int(val(kids[n], "RenderPriority")) for n in ("ScobaCineTop", "ScobaCineBottom"))
        prompt = kids["ScobaCinePrompt"]
        self.assertEqual(prompt.get("type"), "Label")
        self.assertGreater(int(val(prompt, "RenderPriority")), bar)
        self.assertEqual(val(prompt, "Visible"), "false")
        text = (project_root() / "src/SCOBA.SC2Map/scripts/app/systems/intro.galaxy").read_text(encoding="utf-8")
        self.assertIn('DialogControlHookupStandard(c_triggerControlTypeLabel, "ScobaCinePrompt")', text)
        self.assertNotIn("libNtve_gf_CreateDialogItemLabel(gv_introPrompt", text)

    def test_script_constant_matches_the_layout(self) -> None:
        h = int(constant(layout(), "ScobaCineBarH"))
        text = (project_root() / SCENE).read_text(encoding="utf-8")
        m = must_search(r"const int c_CINE_BAR_H = (\d+);", text)
        self.assertEqual(int(m.group(1)), h)


if __name__ == "__main__":
    unittest.main()
