"""Host tests on how the damage indicators (REQ-DAMAGE-FX) sit in the map:
the layout frames the script hooks up, the textures they name, the include
order (Galaxy needs a definition before its use), the hooks in the quake
tick and the DOF. The build compiles no Galaxy: these read the text. What
the game does is the `hurt` profile's."""

from __future__ import annotations

import re
import unittest
import xml.etree.ElementTree as ET

from mapgen import hurt_textures
from project_root import project_root
from testkit import galaxy_source
from testkit.tests.xmlread import attr, child, val

ROOT = project_root()
SRC_MAP = ROOT / "src" / "SCOBA.SC2Map"
APP = SRC_MAP / "scripts" / "app"
LAYOUTS = SRC_MAP / "Base.SC2Data" / "UI" / "Layout"
LAYOUT = LAYOUTS / "Custom" / "ScobaHurt.SC2Layout"
PRIORITY = 300


def overlay() -> str:
    return galaxy_source.read(APP / "ui" / "hurt_overlay.galaxy")


def text_of(name: str) -> str:
    """A Galaxy string constant of the overlay, as the game reads it."""
    return galaxy_source.constant(overlay(), "string", name).replace("\\\\", "\\")


def game_ui() -> ET.Element:
    return child(ET.parse(LAYOUT).getroot(), "Frame[@name='GameUI']")


def includes() -> list[str]:
    main = galaxy_source.read(APP / "main.galaxy")
    return [line.split('"')[1] for line in main.splitlines() if line.startswith("include ")]


class LayoutTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = ET.parse(LAYOUT).getroot()
        self.template = child(self.root, "Frame[@name='HurtStageTemplate']")
        prefix = text_of("c_HURT_STAGE_FRAME")
        self.splats = [f for f in game_ui().findall("Frame") if attr(f, "name").startswith(prefix)]
        self.arc = child(game_ui(), f"Frame[@name='{text_of('c_HURT_ARC_FRAME')}']")

    def test_the_index_includes_the_layout(self) -> None:
        index = ET.parse(LAYOUTS / "DescIndex.SC2Layout").getroot()
        paths = [attr(el, "path") for el in index.findall("Include")]
        self.assertIn("UI/Layout/Custom/ScobaHurt.SC2Layout", paths)

    def test_one_frame_for_each_stage_the_script_hooks_up(self) -> None:
        count = int(galaxy_source.constant(overlay(), "int", "c_HURT_STAGES"))
        names = [attr(f, "name") for f in self.splats]
        self.assertEqual(names, [f"{text_of('c_HURT_STAGE_FRAME')}{i}" for i in range(count)])
        self.assertEqual(count, hurt_textures.STAGES)
        hookup = galaxy_source.body(overlay(), "void gf_HurtOverlayHookup () {")
        self.assertIn("c_HURT_STAGE_FRAME + IntToString(lv_i)", hookup)
        self.assertIn("DialogControlHookupStandard(c_triggerControlTypeImage, c_HURT_ARC_FRAME)", hookup)

    def test_the_frames_name_built_textures(self) -> None:
        self.assertEqual(val(self.template, "Texture"), hurt_textures.asset(hurt_textures.blood_name(0)))
        self.assertEqual(val(self.arc, "Texture"), hurt_textures.asset(hurt_textures.ARC_NAME))
        built = {hurt_textures.asset(name) for name in hurt_textures.textures()}
        for i in range(hurt_textures.STAGES):
            self.assertIn(f"{text_of('c_HURT_BLOOD_IMAGE')}{i}.dds", built)
            self.assertIn(f"{text_of('c_HURT_CRACK_IMAGE')}{i}.dds", built)
        image = galaxy_source.body(overlay(), "string gf_HurtStageImage (int lp_set, int lp_i) {")
        self.assertIn('c_HURT_CRACK_IMAGE + IntToString(lp_i) + ".dds"', image)
        self.assertIn('c_HURT_BLOOD_IMAGE + IntToString(lp_i) + ".dds"', image)

    def test_every_stage_uses_the_template(self) -> None:
        for frame in self.splats:
            self.assertEqual(attr(frame, "template"), "ScobaHurt/HurtStageTemplate", attr(frame, "name"))
            self.assertEqual(attr(frame, "type"), "Image")

    def test_hidden_until_the_script_shows_them(self) -> None:
        # Negative: a frame shown from the start would cover a healthy screen.
        for frame in (self.template, self.arc):
            self.assertEqual(val(frame, "Visible"), "false", attr(frame, "name"))
        hookup = galaxy_source.body(overlay(), "void gf_HurtOverlayHookup () {")
        self.assertEqual(hookup.count("PlayerGroupAll(), false);"), 2)

    def test_they_take_no_mouse(self) -> None:
        # Negative: an overlay that takes clicks would block the game under it.
        for frame in (self.template, self.arc):
            self.assertEqual(val(frame, "AcceptsMouse"), "false", attr(frame, "name"))

    def test_they_draw_under_the_panels(self) -> None:
        for frame in (self.template, self.arc):
            self.assertEqual(int(val(frame, "RenderPriority")), PRIORITY, attr(frame, "name"))
        # Under every other frame of the map's own layouts (the minimap border is the lowest).
        others = [
            int(attr(el, "val"))
            for path in sorted((LAYOUTS / "Custom").glob("*.SC2Layout"))
            if path != LAYOUT
            for el in ET.parse(path).getroot().iter("RenderPriority")
        ]
        self.assertGreater(min(others), PRIORITY)

    def test_the_arc_is_centred_and_red(self) -> None:
        side = int(val(self.arc, "Width"))
        self.assertEqual(int(val(self.arc, "Height")), side)
        for anchor in self.arc.findall("Anchor"):
            self.assertEqual(attr(anchor, "pos"), "Mid")
            self.assertEqual(int(attr(anchor, "offset")), -side // 2)
        red, green, blue = (int(part) for part in val(self.arc, "Color").split(","))
        self.assertGreater(red, 4 * max(green, blue))

    def test_the_stages_fill_the_screen(self) -> None:
        # Full screen: anchored to all four sides, no size of their own, so
        # the square texture is stretched back to the screen aspect.
        for frame in self.splats:
            anchors = {(attr(a, "side"), attr(a, "pos")): int(attr(a, "offset")) for a in frame.findall("Anchor")}
            self.assertEqual(
                anchors,
                {("Top", "Min"): 0, ("Left", "Min"): 0, ("Bottom", "Max"): 0, ("Right", "Max"): 0},
                attr(frame, "name"),
            )
            self.assertIsNone(frame.find("Width"), attr(frame, "name"))
            self.assertIsNone(frame.find("Height"), attr(frame, "name"))


class IncludeOrderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.order = includes()

    def _before(self, first: str, second: str) -> None:
        at = self.order.index
        self.assertLess(at(f"scripts/app/{first}"), at(f"scripts/app/{second}"), (first, second))

    def test_the_state_comes_before_its_users(self) -> None:
        for user in ("systems/quake", "systems/camera/dof", "ui/hurt_overlay"):
            self._before("systems/hurt", user)

    def test_what_the_state_and_the_overlay_use_comes_first(self) -> None:
        for used in ("core/constants", "core/globals", "core/scene", "header"):
            self._before(used, "systems/hurt")
        self._before("ui/dialog_helpers", "ui/hurt_overlay")
        header = galaxy_source.read(APP / "header.galaxy")
        scene = galaxy_source.read(APP / "core" / "scene.galaxy")
        self.assertIn("bool gf_SceneActive (int lp_player);", header)
        self.assertIn("fixed gf_AnimYawDelta (fixed lp_from, fixed lp_to);", header)
        self.assertIn("bool gf_CineOn (int lp_player);", scene)

    def test_both_triggers_are_started(self) -> None:
        main = galaxy_source.read(APP / "main.galaxy")
        self.assertEqual(main.count("gt_Hurt_Init();"), 1)
        self.assertEqual(main.count("gt_HurtOverlay_Init();"), 1)
        # Before the intro init, which turns off triggers created above it.
        self.assertLess(main.index("gt_HurtOverlay_Init();"), main.index("gt_Intro_Init();"))


class HookTest(unittest.TestCase):
    def test_the_quake_tick_adds_the_shake_after_its_own_caps(self) -> None:
        quake = galaxy_source.read(APP / "systems" / "quake.galaxy")
        tick = galaxy_source.body(quake, "bool gt_QuakeTick_Func (bool testConds, bool runActions) {")
        height = "gv_quakeHeight[lv_p] += gf_HurtShakeHeight(lv_p, lv_t);"
        roll = "gv_quakeRoll[lv_p] += gf_HurtShakeRoll(lv_p, lv_t);"
        self.assertEqual(tick.count(height), 1)
        self.assertEqual(tick.count(roll), 1)
        self.assertLess(tick.index("c_QUAKE_IMP_ROLL_MAX, gv_quakeRoll[lv_p]"), tick.index(height))
        # Before the value is judged and written to the camera.
        self.assertLess(tick.index(roll), tick.index("lv_shake = "))

    def test_only_a_hit_on_a_players_own_hero_outside_a_scene_counts(self) -> None:
        state = galaxy_source.read(APP / "systems" / "hurt.galaxy")
        body = galaxy_source.body(state, "bool gt_HurtDamaged_Func (bool testConds, bool runActions) {")
        self.assertIn("gv_tPSUNIT[lv_player] != lv_victim", body)
        self.assertLess(body.index("gf_SceneActive(lv_player)"), body.index("gf_HurtHit("))
        self.assertIn("EventUnitDamageSourceUnit()", body)
        hit = galaxy_source.body(state, "void gf_HurtHit (int lp_player, fixed lp_damage, unit lp_source) {")
        # Negative: a small hit leaves before any state is written.
        self.assertLess(hit.index("gv_hurtSkips[lp_player] += 1;"), hit.index("gv_hurtAmp[lp_player] ="))
        self.assertIn("UnitIsValid(lp_source) && lp_source != lv_hero", hit)

    def test_the_dof_adds_the_low_health_blur(self) -> None:
        dof = galaxy_source.read(APP / "systems" / "camera" / "dof.galaxy")
        body = galaxy_source.body(dof, "void gf_CameraDofApply (int lp_player) {")
        self.assertIn("lv_h = gf_HurtShare(lp_player);", body)
        near = "lv_k = lv_k + (c_CAM_DOF_HURT_NEAR - lv_k) * lv_h;"
        far = "lv_kf = lv_kf + MaxF(c_CAM_DOF_HURT_FAR - lv_kf, 0.0) * lv_h;"
        # The near blur only outside the aim and cinematic mode; the far blur always.
        self.assertRegex(body, r"if \(!lv_aim && !lv_cine\) \{\s+" + re.escape(near) + r"\s+\}\s+" + re.escape(far))
        # After the aim cut of the far blur, before the values are stored.
        self.assertLess(body.index("lv_kf = 0.0;"), body.index(far))
        self.assertLess(body.index(far), body.index("gv_cameraDofFar[lp_player] = lv_kf;"))

    def test_low_health_blur_is_stronger_than_any_zoom(self) -> None:
        constants = galaxy_source.read(APP / "core" / "constants.galaxy")
        self.assertGreater(float(galaxy_source.constant(constants, "fixed", "c_CAM_DOF_HURT_FAR")), 1.0)
        self.assertGreater(float(galaxy_source.constant(constants, "fixed", "c_CAM_DOF_K_MAX")), 1.0)

    def test_low_health_near_is_stronger_far_weaker_and_the_near_fade_stays_valid(self) -> None:
        constants = galaxy_source.read(APP / "core" / "constants.galaxy")

        def value(name: str) -> float:
            return float(galaxy_source.constant(constants, "fixed", name))

        # Operator 2026-12-09: more near blur than the zoom cap, less far blur than the old 4.0.
        self.assertGreater(value("c_CAM_DOF_HURT_NEAR"), value("c_CAM_DOF_K_MAX"))
        self.assertLess(value("c_CAM_DOF_HURT_FAR"), 4.0)
        # Negative: at h = 1 the near fade end must not pass its start.
        end = 1.0 - (1.0 - value("c_CAM_DOF_NEAR_REACH")) * value("c_CAM_DOF_HURT_NEAR")
        self.assertGreater(end, value("c_CAM_DOF_HURT_NEAR_START_FRAC"))

    def test_the_overlay_is_clear_in_a_scene_in_cinematic_mode_and_with_no_hero(self) -> None:
        body = galaxy_source.body(overlay(), "void gf_HurtOverlayApply (int lp_player) {")
        self.assertIn("if (!UnitIsAlive(lv_hero) || gf_SceneActive(lp_player) || gf_CineOn(lp_player)) {", body)
        clear = body.split("gf_CineOn(lp_player)) {", 1)[1].split("}", 1)[0]
        self.assertIn("gf_HurtStagesApply(lp_player, 0.0, c_HURT_SET_NONE);", clear)
        self.assertIn("gf_HurtArcApply(lp_player, 0);", clear)
        self.assertIn("return;", clear)

    def test_cracks_are_for_a_hero_that_is_mechanical_only(self) -> None:
        body = galaxy_source.body(overlay(), "int gf_HurtSetOf (unit lp_hero) {")
        self.assertIn("c_unitAttributeMechanical) && !UnitTypeTestAttribute(lv_type, c_unitAttributeBiological)", body)
        self.assertLess(body.index("return c_HURT_SET_CRACK;"), body.index("return c_HURT_SET_BLOOD;"))

    def test_blood_hands_over_and_cracks_add_up(self) -> None:
        body = galaxy_source.body(overlay(), "int gf_HurtStageAlphaAt (fixed lp_h, int lp_i, int lp_set) {")
        self.assertIn("if (lp_set == c_HURT_SET_BLOOD && lp_i < c_HURT_STAGES - 1) {", body)
        self.assertIn("lv_out = 1.0 - gf_HurtStageIn(lp_h, lp_i + 1);", body)
        self.assertIn("gf_HurtStageIn(lp_h, lp_i) * lv_out * IntToFixed(c_HURT_STAGE_ALPHA)", body)


if __name__ == "__main__":
    unittest.main()
