"""Host tests for the hero rig bake helpers and their checks (operator
2026-11-22: Kerrigan's aim breathing, her own strafing; 2026-11-23: talons on F)."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from heroanim import breath
from heroanim.rig import FRAME_MS, HEROES
from heroanim.validate import MELEE_CONFIG, check_breath_script
from mapgen.checks.aim_shot import check_aim_shot_data
from testkit.tests.rigfake import FakeModel, still_bone
from walkanim.strafe import subtree

ROOT = Path(__file__).resolve().parents[4]
MAP = ROOT / "src" / "SCOBA.SC2Map"
PSI = "QueenOfBladesPsiBlast"


class Failed(Exception):
    pass


def fail(message: str) -> None:
    raise Failed(message)


def galaxy() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted((MAP / "scripts").rglob("*.galaxy")))


class BreathSamplingTest(unittest.TestCase):
    def test_loop_times_span_one_breath(self) -> None:
        times = breath.loop_times(4000)
        self.assertEqual(len(times), breath.BREATH_SAMPLES + 1)
        self.assertEqual((times[0], times[-1]), (0, 4000))
        self.assertEqual(times, sorted(set(times)))

    def test_swing_is_a_sine_about_the_pose_frame(self) -> None:
        quarter = breath.BREATH_SAMPLES // 4
        self.assertAlmostEqual(breath.source_ms(350.0, 4, 0), 350.0)
        self.assertAlmostEqual(breath.source_ms(350.0, 4, quarter), 350.0 + 4 * FRAME_MS)
        self.assertAlmostEqual(breath.source_ms(350.0, 4, 3 * quarter), 350.0 - 4 * FRAME_MS)

    def test_loop_closes_and_stays_inside_the_swing(self) -> None:
        self.assertAlmostEqual(breath.source_ms(350.0, 4, breath.BREATH_SAMPLES), breath.source_ms(350.0, 4, 0))
        for step in range(breath.BREATH_SAMPLES + 1):
            # Negative: never past the asked frames.
            self.assertLessEqual(abs(breath.source_ms(350.0, 4, step) - 350.0), 4 * FRAME_MS + 1e-9)


class RigTest(unittest.TestCase):
    def test_kerrigan_breathes_on_the_psi_blast_pose(self) -> None:
        rig = HEROES["kerrigan"]
        self.assertEqual((rig.aim_source, rig.breath_frames, rig.breath_ms), ("Spell", 4, 4000))
        self.assertEqual(rig.leg_roots, ("Dummy01", "Dummy02"))

    def test_kerrigan_swings_attack_01(self) -> None:
        # Operator 2026-11-23: the talons swing is Attack 01.
        self.assertEqual(HEROES["kerrigan"].melee_source, "Attack 01")
        self.assertEqual(HEROES["tosh"].melee_source, "")
        # Her back talons swing with it.
        self.assertEqual(HEROES["kerrigan"].melee_roots, ("Bone34", "Bone34(mirrored)"))
        self.assertTrue(set(HEROES["kerrigan"].melee_roots) <= set(HEROES["kerrigan"].lower_roots))

    def test_the_swing_clip_is_configured(self) -> None:
        text = galaxy()
        self.assertIn(MELEE_CONFIG, text)
        self.assertIn("const fixed c_ANIM_MELEE_CLIP_LENGTH = 2.0;", text)

    def test_tosh_is_unchanged(self) -> None:
        rig = HEROES["tosh"]
        self.assertEqual((rig.aim_source, rig.breath_frames, rig.breath_ms, rig.leg_roots), ("Attack", 0, 0, ()))

    def test_subtree_takes_the_roots_and_all_below(self) -> None:
        # Root > Pelvis > Thigh; Root > Link > FootRoot > Foot; Root > Spine.
        names = ["Root", "Pelvis", "Thigh", "Link", "FootRoot", "Foot", "Spine"]
        parents = [-1, 0, 1, 0, 3, 4, 0]
        pairs = zip(names, parents, strict=True)
        model = FakeModel([still_bone(name, 3 * index + 1, parent) for index, (name, parent) in enumerate(pairs)])
        self.assertEqual(subtree(model, ("Pelvis", "FootRoot")), ["Pelvis", "Thigh", "FootRoot", "Foot"])
        # Negative: the spine and the link above the foot root are not legs.
        self.assertNotIn("Spine", subtree(model, ("Pelvis", "FootRoot")))
        self.assertNotIn("Link", subtree(model, ("Pelvis", "FootRoot")))


class BreathScriptTest(unittest.TestCase):
    def test_script_periods_match_the_rigs(self) -> None:
        self.assertIn("KERRIGAN", check_breath_script(galaxy(), fail))

    def test_a_different_period_is_refused(self) -> None:
        text = galaxy().replace("c_ANIM_BREATH_KERRIGAN = 4.0;", "c_ANIM_BREATH_KERRIGAN = 3.0;")
        with self.assertRaises(Failed):
            check_breath_script(text, fail)

    def test_a_play_without_sync_is_refused(self) -> None:
        text = galaxy().replace("gf_AnimAimBreathSync(lp_player, lv_hero);", "")
        with self.assertRaises(Failed):
            check_breath_script(text, fail)

    def test_both_pitch_clip_plays_sync(self) -> None:
        text = (MAP / "scripts" / "app" / "systems" / "animation_aim.galaxy").read_text(encoding="utf-8")
        play = (
            "ActorSend(lv_actor, MakeMsgAnimPlay(c_ANIM_BRACKET_UPPER, lv_clip, c_animFlagPlayForever, 0.06, 0.06, "
            "c_animTimeDefault, c_animTimeVariantAsAutomatic));\n"
        )
        self.assertEqual(text.count(play), 2)
        self.assertEqual(text.count(play + "    gf_AnimAimBreathSync(lp_player, lv_hero);\n"), 2)


class KerriganWeaponDataTest(unittest.TestCase):
    def _copy(self, old: str, new: str, name: str) -> Path:
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root)
        shutil.copytree(MAP / "Base.SC2Data", root / "Base.SC2Data")
        shutil.copytree(MAP / "scripts", root / "scripts")
        path = root / "Base.SC2Data" / "GameData" / name
        text = path.read_text(encoding="utf-8")
        self.assertEqual(text.count(old), 1)
        path.write_text(text.replace(old, new), encoding="utf-8")
        return root

    def test_map_data_passes(self) -> None:
        check_aim_shot_data(MAP)

    def test_the_stock_talons_slot_is_refused(self) -> None:
        root = self._copy('<WeaponArray Link="RazorTalonsAuto"/>', '<WeaponArray Link="RazorTalons"/>', "UnitData.xml")
        with self.assertRaises(SystemExit):
            check_aim_shot_data(root)

    def test_a_missing_talons_twin_is_refused(self) -> None:
        root = self._copy('        <WeaponArray Link="RazorTalonsAuto"/>\n', "", "UnitData.xml")
        with self.assertRaises(SystemExit):
            check_aim_shot_data(root)

    def test_a_single_swing_hit_is_refused(self) -> None:
        root = self._copy(
            '<PeriodCount value="2"/>\n        <PeriodicEffectArray value="RazorTalonsDamage"/>',
            '<PeriodCount value="1"/>\n        <PeriodicEffectArray value="RazorTalonsDamage"/>',
            "EffectData.xml",
        )
        with self.assertRaises(SystemExit):
            check_aim_shot_data(root)

    def test_a_wide_swing_arc_is_refused(self) -> None:
        root = self._copy(
            '<WeaponArray Link="RazorTalonsAuto"/>', '<WeaponArray Link="RazorTalonsAuto"/>', "UnitData.xml"
        )
        path = root / "scripts" / "app" / "core" / "constants.galaxy"
        path.write_text(
            path.read_text(encoding="utf-8").replace("c_SCOBA_TALONS_ARC = 90.0;", "c_SCOBA_TALONS_ARC = 360.0;"),
            encoding="utf-8",
        )
        with self.assertRaises(SystemExit):
            check_aim_shot_data(root)

    def test_a_point_impact_is_refused(self) -> None:
        launch = '<CEffectSet id="SCOBAPsiBlastShot">'
        root = self._copy(
            launch,
            '<CEffectLaunchMissile id="PsiBlastLaunchMissile">'
            '<ImpactLocation Value="TargetUnitOrPoint"/></CEffectLaunchMissile>\n    ' + launch,
            "EffectData.xml",
        )
        with self.assertRaises(SystemExit):
            check_aim_shot_data(root)

    def test_a_launch_offset_is_refused(self) -> None:
        launch = '<CEffectSet id="SCOBAPsiBlastShot">'
        root = self._copy(
            launch,
            '<CEffectLaunchMissile id="PsiBlastLaunchMissile">'
            '<LaunchOffset value="0,0.5,0.87"/></CEffectLaunchMissile>\n    ' + launch,
            "EffectData.xml",
        )
        with self.assertRaises(SystemExit):
            check_aim_shot_data(root)

    def test_a_launch_effect_in_the_missile_is_refused(self) -> None:
        launch = '<CEffectSet id="SCOBAPsiBlastShot">'
        root = self._copy(
            launch,
            '<CEffectLaunchMissile id="PsiBlastLaunchMissile">'
            '<LaunchEffect value="SCOBAAttackCooldown10"/></CEffectLaunchMissile>\n    ' + launch,
            "EffectData.xml",
        )
        with self.assertRaises(SystemExit):
            check_aim_shot_data(root)

    def test_poison_nova_on_kerrigan_is_refused(self) -> None:
        slot = '<WeaponArray index="1" Link="QueenOfBladesPsiBlastAuto"/>'
        root = self._copy(slot, slot + '\n        <AbilArray Link="PoisonNova"/>', "UnitData.xml")
        with self.assertRaises(SystemExit):
            check_aim_shot_data(root)

    def test_a_minimum_range_is_refused(self) -> None:
        root = self._copy('<MinimumRange value="0"/>', '<MinimumRange value="2"/>', "WeaponData.xml")
        with self.assertRaises(SystemExit):
            check_aim_shot_data(root)

    def _script(self, root: Path, name: str, old: str, new: str) -> None:
        path = root / "scripts" / "app" / "systems" / name
        text = path.read_text(encoding="utf-8")
        self.assertEqual(text.count(old), 1)
        path.write_text(text.replace(old, new), encoding="utf-8")

    def test_f_on_the_order_key_is_refused(self) -> None:
        root = self._copy(
            '<WeaponArray Link="RazorTalonsAuto"/>', '<WeaponArray Link="RazorTalonsAuto"/>', "UnitData.xml"
        )
        key = "    TriggerAddEventKeyPressed(gt_OrderKey, c_playerAny, c_keyE,"
        self._script(root, "input.galaxy", key, key.replace("c_keyE", "c_keyF") + " c_keyModifierStateIgnore);\n" + key)
        with self.assertRaises(SystemExit):
            check_aim_shot_data(root)

    def test_a_kept_stock_talons_weapon_is_refused(self) -> None:
        root = self._copy(
            '<WeaponArray Link="RazorTalonsAuto"/>', '<WeaponArray Link="RazorTalonsAuto"/>', "UnitData.xml"
        )
        self._script(root, "hero_return.galaxy", "UnitWeaponRemove(lp_hero, c_SCOBA_WEAPON_TALONS);", "")
        with self.assertRaises(SystemExit):
            check_aim_shot_data(root)


if __name__ == "__main__":
    unittest.main()
