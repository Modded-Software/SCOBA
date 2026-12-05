"""Host tests on what cinematic mode shows (REQ-CINEMATIC R-CINE-11 to 13):
the pixel crosshair layout and its check, the crosshair colours, the one
writer of the target bar, the near DOF branch. What the engine draws is the
`cinematic` profile's and the operator's (O-CINE-1 to 3)."""

from __future__ import annotations

import re
import shutil
import tempfile
import unittest
from pathlib import Path

from mapgen import cine_dot
from mapgen.checks import tps_overlay as overlay
from testkit import galaxy_source
from testkit.tests.textmatch import NothingToEdit, must_search

ROOT = Path(__file__).resolve().parents[4]
SRC_MAP = ROOT / "src" / "SCOBA.SC2Map"
APP = SRC_MAP / "scripts" / "app"
# A yellow crosshair colour: red and green at least this bright, blue at most this.
YELLOW_LEAST = 80.0
YELLOW_BLUE_MOST = 30.0
# Arm0's Top and Left anchors as the layout holds them, and the same with the Top offset 1.
ARM0_ANCHORS = (
    '<Anchor side="Top" relative="$parent" pos="Min" offset="0"/>\n'
    '                <Anchor side="Left" relative="$parent" pos="Min" offset="4"/>'
)
ARM0_ANCHORS_NEAR = (
    '<Anchor side="Top" relative="$parent" pos="Min" offset="1"/>\n'
    '                <Anchor side="Left" relative="$parent" pos="Min" offset="4"/>'
)

type Colour = tuple[float, float, float]


def _copy(tmp: str) -> Path:
    root = Path(tmp) / "map"
    (root / overlay.LAYOUT).parent.mkdir(parents=True)
    shutil.copyfile(SRC_MAP / overlay.LAYOUT, root / overlay.LAYOUT)
    return root


def _edit(root: Path, old: str, new: str) -> None:
    path = root / overlay.LAYOUT
    text = path.read_text(encoding="utf-8")
    if text.count(old) < 1:
        raise NothingToEdit("layout", old)
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def _script() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted(APP.rglob("*.galaxy")))


class PixelCrosshairLayoutTest(unittest.TestCase):
    def test_source_layout_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            overlay.check_cine_crosshair(_copy(tmp))

    def test_arm_at_another_distance_fails(self) -> None:
        # Negative: Arm0 a space of 1 from the centre dot, not 2.
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            _edit(root, ARM0_ANCHORS, ARM0_ANCHORS_NEAR)
            with self.assertRaises(SystemExit):
                overlay.check_cine_crosshair(root)

    def test_dot_of_one_unit_fails(self) -> None:
        # Negative: the 1 x 1 frame that was not drawn at 1080 (operator 2026-12-01).
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            _edit(root, '<Width val="2"/>\n        <Height val="2"/>', '<Width val="1"/>\n        <Height val="1"/>')
            with self.assertRaises(SystemExit):
                overlay.check_cine_crosshair(root)

    def test_dot_with_no_disc_texture_fails(self) -> None:
        # Negative: a plain colour is a square, not a round dot.
        for old, new in (
            (f'<Texture val="{cine_dot.ASSET}"/>', '<TextureType val="None"/>'),
            (f'<Texture val="{cine_dot.ASSET}"/>', '<Texture val="Assets\\Textures\\white.dds"/>'),
            ('<Color val="255,255,255"/>', '<TextureType val="None"/>\n        <Color val="255,255,255"/>'),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                root = _copy(tmp)
                _edit(root, old, new)
                with self.assertRaises(SystemExit):
                    overlay.check_cine_crosshair(root)

    def test_centre_dot_off_the_middle_fails(self) -> None:
        # Negative: the frame one unit wider puts the centre dot off the screen centre.
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            _edit(root, '<Width val="10"/>', '<Width val="11"/>')
            with self.assertRaises(SystemExit):
                overlay.check_cine_crosshair(root)

    def test_missing_arm_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            _edit(root, 'name="Arm3"', 'name="Other"')
            with self.assertRaises(SystemExit):
                overlay.check_cine_crosshair(root)

    def test_centre_of_another_colour_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            _edit(root, f'<Color val="{overlay.CINE_DOT_COLOR}"/>', '<Color val="255,0,0"/>')
            with self.assertRaises(SystemExit):
                overlay.check_cine_crosshair(root)

    def test_pixel_that_takes_the_mouse_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            _edit(
                root,
                '<Color val="255,255,255"/>\n        <AcceptsMouse val="false"/>',
                '<Color val="255,255,255"/>\n        <AcceptsMouse val="true"/>',
            )
            with self.assertRaises(SystemExit):
                overlay.check_cine_crosshair(root)

    def test_frame_shown_from_the_start_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            _edit(
                root,
                '<Height val="10"/>\n            <AcceptsMouse val="false"/>\n            <Visible val="false"/>',
                '<Height val="10"/>\n            <AcceptsMouse val="false"/>\n            <Visible val="true"/>',
            )
            with self.assertRaises(SystemExit):
                overlay.check_cine_crosshair(root)


class PixelCrosshairScriptTest(unittest.TestCase):
    def test_script_states_the_layout(self) -> None:
        overlay.check_cine_script(_script())

    def test_other_gap_fails(self) -> None:
        text = _script().replace(f"c_CINE_RETICLE_GAP = {overlay.CINE_GAP};", "c_CINE_RETICLE_GAP = 3;")
        with self.assertRaises(SystemExit):
            overlay.check_cine_script(text)

    def test_other_dot_size_fails(self) -> None:
        text = _script().replace(f"c_CINE_RETICLE_DOT = {overlay.CINE_SIZE};", "c_CINE_RETICLE_DOT = 1;")
        with self.assertRaises(SystemExit):
            overlay.check_cine_script(text)

    def test_a_dot_and_a_space_are_a_pixel_at_least_on_a_small_screen(self) -> None:
        # One UI unit is taken as height / 1200 pixel (not measured in a game; the
        # 1080 report fits it). Down to 600 high a frame of 2 is one pixel or more.
        for height in (600, 768, 1080, 1200, 1440, 2160):
            self.assertGreaterEqual(overlay.CINE_SIZE * height / 1200.0, 1.0, height)
            self.assertGreaterEqual(overlay.CINE_GAP * height / 1200.0, 1.0, height)
        # Negative: the 1 x 1 frame of before is under a pixel at 1080.
        self.assertLess(1 * 1080 / 1200.0, 1.0)

    def test_regular_crosshair_is_off_in_the_mode_and_the_pixel_one_on(self) -> None:
        text = (APP / "systems" / "aim.galaxy").read_text(encoding="utf-8")
        self.assertIn(
            "lv_visible = gf_TpsActive(lv_player) && !gv_mOUSEMIDDLE[lv_player] && !gv_cineOn[lv_player];", text
        )
        self.assertIn("lv_cine = gf_TpsActive(lv_player) && !gv_mOUSEMIDDLE[lv_player] && gv_cineOn[lv_player];", text)
        self.assertIn("gf_CineReticleShow(lv_player, lv_cine);", text)
        # A scene (input held) hides it.
        self.assertRegex(text, r"if \(gf_InputHeld\(lv_player\)\) \{\s+gf_CineReticleShow\(lv_player, false\);")


class ReticleColourTest(unittest.TestCase):
    """The colours of the regular crosshair and of the arm dots (R-TPS-23 to 26)."""

    def setUp(self) -> None:
        text = galaxy_source.read(APP / "systems" / "aim.galaxy")
        body = galaxy_source.body(text, "color gf_ReticleColor (int lp_kind) {")
        found = re.findall(r"lp_kind == (c_RETICLE_\w+)\) \{\s+return Color\(([0-9.]+), ([0-9.]+), ([0-9.]+)\);", body)
        self.colours: dict[str, Colour] = {kind: (float(r), float(g), float(b)) for kind, r, g, b in found}
        red, green, blue = re.findall(r"return Color\(([0-9.]+), ([0-9.]+), ([0-9.]+)\);", body)[-1]
        self.colours["c_RETICLE_NORMAL"] = (float(red), float(green), float(blue))

    def test_every_kind_has_a_colour(self) -> None:
        self.assertEqual(
            set(self.colours), {"c_RETICLE_NORMAL", "c_RETICLE_ENEMY", "c_RETICLE_ENEMY_FAR", "c_RETICLE_FRIENDLY"}
        )

    def test_out_of_range_is_dark_green(self) -> None:
        red, green, blue = self.colours["c_RETICLE_ENEMY_FAR"]
        self.assertGreater(green, 2 * red)
        self.assertGreater(green, 2 * blue)
        # Dark: under half of the in-range green, and still seen.
        self.assertLess(green, self.colours["c_RETICLE_ENEMY"][1] / 2)
        self.assertGreaterEqual(green, 25.0)

    def test_out_of_range_is_not_gray_and_not_yellow(self) -> None:
        # Negative (operator 2026-12-01): gray was the old colour; yellow is a friendly unit's.
        red, green, blue = self.colours["c_RETICLE_ENEMY_FAR"]
        self.assertFalse(red == green == blue)
        self.assertLess(red, green / 2)
        self.assertNotEqual(self.colours["c_RETICLE_ENEMY_FAR"], self.colours["c_RETICLE_FRIENDLY"])

    def test_only_a_friendly_unit_is_yellow(self) -> None:
        def yellow(colour: Colour) -> bool:
            red, green, blue = colour
            return red >= YELLOW_LEAST and green >= YELLOW_LEAST and blue <= YELLOW_BLUE_MOST

        self.assertTrue(yellow(self.colours["c_RETICLE_FRIENDLY"]))
        for kind in ("c_RETICLE_NORMAL", "c_RETICLE_ENEMY", "c_RETICLE_ENEMY_FAR"):
            self.assertFalse(yellow(self.colours[kind]), kind)

    def test_the_arm_dots_take_these_colours(self) -> None:
        text = galaxy_source.read(APP / "systems" / "aim.galaxy")
        body = galaxy_source.body(text, "void gf_CineReticleTint (int lp_player, int lp_kind) {")
        self.assertIn("gf_ReticleColor(lp_kind)", body)
        # Negative: the tint has no colour of its own.
        self.assertNotIn("Color(", body.replace("gf_ReticleColor(", "").replace("libNtve_gf_SetDialogItemColor(", ""))


class TargetBarTest(unittest.TestCase):
    def test_one_writer_of_the_target_bar(self) -> None:
        apply = (APP / "ui" / "boss_bar.galaxy").read_text(encoding="utf-8")
        body = apply.split("void gf_TargetBarApply (int lp_player) {", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("gv_targetBarShown[lp_player] = lv_target && !gf_CineOn(lp_player);", body)
        self.assertIn("libNtve_gf_ShowHideBossBar(gv_targetBarShown[lp_player], lv_bar);", body)
        # Negative: the target code shows and hides no bar of its own.
        target = (APP / "systems" / "targeting" / "ui_target.galaxy").read_text(encoding="utf-8")
        clicks = (APP / "systems" / "targeting.galaxy").read_text(encoding="utf-8")
        for text in (target, clicks):
            self.assertNotIn("libNtve_gf_ShowHideBossBar(", text)
            self.assertNotIn("libNtve_gf_MoveBossBar(", text)
        self.assertEqual(target.count("gf_TargetBarApply(lp_player);"), 2)
        self.assertNotIn("gf_TargetBarApply(", clicks)

    def test_the_mode_applies_the_bar_on_and_off(self) -> None:
        scene = (APP / "systems" / "scene.galaxy").read_text(encoding="utf-8")
        body = scene.split("void gf_CineSet (int lp_player, bool lp_on) {", 1)[1].split("\n}\n", 1)[0]
        self.assertLess(body.index("gf_TargetBarApply(lp_player);"), body.index("if (lp_on) {"))


class CineDofTest(unittest.TestCase):
    def setUp(self) -> None:
        self.text = (APP / "systems" / "camera" / "dof.galaxy").read_text(encoding="utf-8")
        self.constants = (APP / "core" / "constants.galaxy").read_text(encoding="utf-8")

    def _constant(self, name: str) -> float:
        match = must_search(rf"const fixed {name} = ([0-9.]+);", self.constants)
        return float(match.group(1))

    def test_near_strength_is_the_aim_strength(self) -> None:
        self.assertIn("lv_cine = gf_CineOn(lp_player) && !lv_aim;", self.text)
        self.assertRegex(self.text, r"if \(lv_cine\) \{\s+lv_k = 1\.0;\s+\}")
        # Negative: the far DOF is not cut, as it is while aiming.
        self.assertNotRegex(self.text, r"if \(lv_cine\) \{\s+lv_k = 1\.0;\s+lv_kf")

    def test_falloffs_keep_the_aim_share_of_the_arm(self) -> None:
        self.assertIn("lv_d * c_CAM_DOF_AIM_NEAR_START / c_CAM_DOF_AIM_FOCUS", self.text)
        self.assertIn("lv_d * c_CAM_DOF_AIM_NEAR_END / c_CAM_DOF_AIM_FOCUS", self.text)
        focus = self._constant("c_CAM_DOF_AIM_FOCUS")
        self.assertAlmostEqual(self._constant("c_CAM_DOF_AIM_NEAR_START") / focus, 0.1)
        self.assertAlmostEqual(self._constant("c_CAM_DOF_AIM_NEAR_END") / focus, 0.9)

    def test_a_scene_is_left_alone(self) -> None:
        apply = self.text.split("void gf_CameraDofApply (int lp_player) {", 1)[1]
        self.assertLess(apply.index("gf_SceneActive(lp_player)"), apply.index("lv_cine ="))


if __name__ == "__main__":
    unittest.main()
