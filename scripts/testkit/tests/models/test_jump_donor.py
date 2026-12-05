"""Host tests of the source-clip jump bake (jumpanim.donor, R-JUMP-23):
timing, weights, the per-bone mix, the body rise removal, and the script
config that picks the clips."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from character_anim_assets import AIM_DIRECTIONS
from heroanim.rig import HEROES
from jumpanim.bake import AIR, CROUCH_MS, END, JUMP_BASES, JUMP_HEROES, START, TOUCHDOWN_MS
from jumpanim.donor import DONOR_HEROES, END_EASE_MS, WALK_WEIGHT, mix_pose, remove_lift, source_ms, source_weight
from jumpanim.kin import Pose, quat_tuple, vec_tuple
from testkit.tests.rigfake import Loc, Rot

ROOT = Path(__file__).resolve().parents[4]
APP = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app"
CUT = 1058


class TimingTests(unittest.TestCase):
    def test_source_holds_frame_zero_through_the_crouch(self) -> None:
        for ms in (0, 60, CROUCH_MS):
            self.assertEqual(source_ms(START, ms, CUT), 0.0)

    def test_source_reaches_the_cut_at_touchdown(self) -> None:
        air_ms = TOUCHDOWN_MS - START.length_ms
        self.assertAlmostEqual(source_ms(AIR, air_ms, CUT), CUT, places=6)
        # Negative: it never runs past the cut (the dive is not used).
        self.assertEqual(source_ms(AIR, AIR.length_ms, CUT), CUT)
        self.assertEqual(source_ms(END, 0, CUT), CUT)

    def test_source_time_rises_through_the_flight(self) -> None:
        times = [source_ms(START, ms, CUT) for ms in range(CROUCH_MS, START.length_ms + 1, 10)]
        times += [source_ms(AIR, ms, CUT) for ms in range(0, int(TOUCHDOWN_MS) - START.length_ms, 10)]
        self.assertEqual(times, sorted(times))
        self.assertGreater(times[-1], times[0])


class WeightTests(unittest.TestCase):
    def test_eases_in_over_the_crouch_and_out_over_end(self) -> None:
        self.assertEqual(source_weight(START, 0, WALK_WEIGHT), 0.0)
        self.assertAlmostEqual(source_weight(START, CROUCH_MS, WALK_WEIGHT), WALK_WEIGHT)
        self.assertEqual(source_weight(AIR, 100, WALK_WEIGHT), WALK_WEIGHT)
        self.assertAlmostEqual(source_weight(END, 0, 1.0), 1.0)
        self.assertEqual(source_weight(END, END.length_ms, 1.0), 0.0)

    def test_end_eases_out_in_half_the_clip(self) -> None:
        self.assertLess(END_EASE_MS, END.length_ms)
        self.assertEqual(source_weight(END, END_EASE_MS, 1.0), 0.0)
        # Negative: still easing just before it.
        self.assertGreater(source_weight(END, END_EASE_MS - 20, 1.0), 0.0)

    def test_walk_weight_is_a_real_mix(self) -> None:
        self.assertGreater(WALK_WEIGHT, 0.0)
        self.assertLess(WALK_WEIGHT, 1.0)


class MixTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ids = {1, 2}
        self.base = Pose({1: Loc(0.0, 0.0, 0.0)}, {2: Rot(0.0, 0.0, 0.0, 1.0)})
        self.source = Pose({1: Loc(1.0, 2.0, 4.0)}, {2: Rot(0.0, 0.0, 0.70710678, 0.70710678)})

    def test_weight_zero_is_the_base_and_one_is_the_source(self) -> None:
        low = mix_pose(self.base, self.source, self.ids, 0.0)
        high = mix_pose(self.base, self.source, self.ids, 1.0)
        self.assertEqual(vec_tuple(low.locations[1]), (0.0, 0.0, 0.0))
        self.assertAlmostEqual(low.rotations[2].w, 1.0)
        self.assertEqual(vec_tuple(high.locations[1]), (1.0, 2.0, 4.0))
        self.assertAlmostEqual(high.rotations[2].z, 0.70710678, places=6)

    def test_half_weight_is_halfway(self) -> None:
        half = mix_pose(self.base, self.source, self.ids, 0.5)
        self.assertEqual(vec_tuple(half.locations[1]), (0.5, 1.0, 2.0))
        x, y, z, w = quat_tuple(half.rotations[2])
        self.assertAlmostEqual((x**2 + y**2 + z**2 + w**2) ** 0.5, 1.0)
        self.assertGreater(z, 0.0)
        self.assertLess(z, 0.70710678)

    def test_tracks_outside_the_ids_are_left_out(self) -> None:
        only = mix_pose(self.base, self.source, {1}, 0.5)
        self.assertEqual(list(only.locations), [1])
        self.assertEqual(only.rotations, {})

    def test_remove_lift_moves_only_the_top_bone_down(self) -> None:
        pose = Pose({1: Loc(0.1, 0.2, 1.0)}, {2: Rot(0.0, 0.0, 0.0, 1.0)})
        remove_lift(pose, 1, 0.85)
        self.assertAlmostEqual(pose.locations[1].z, 0.15)
        self.assertEqual((pose.locations[1].x, pose.locations[1].y), (0.1, 0.2))
        self.assertEqual(pose.rotations[2].w, 1.0)


class ConfigTests(unittest.TestCase):
    def test_kerrigan_uses_her_burrow_clip(self) -> None:
        donor = DONOR_HEROES["kerrigan"]
        self.assertEqual(donor.source, "Burrow 01")
        self.assertIn("kerrigan", HEROES)
        # Negative: no hero gets both bakes.
        self.assertFalse(set(DONOR_HEROES) & set(JUMP_HEROES))

    def test_walk_directions_match_the_walk_bases(self) -> None:
        names = sorted("Walk " + name for name, _, _ in AIM_DIRECTIONS)
        self.assertEqual(names, sorted(base.token for base in JUMP_BASES if base.walk))

    def test_script_configures_both_heroes_and_her_cycle(self) -> None:
        text = (APP / "systems" / "jump.galaxy").read_text(encoding="utf-8")
        found = re.findall(r'gf_JumpConfigClip\((c_ANIM_HERO_\w+), c_JUMP_\w+, "([^"]+)"\)', text)
        by_hero: dict[str, list[str]] = {}
        for hero, prefix in found:
            by_hero.setdefault(hero, []).append(prefix)
        self.assertEqual(sorted(by_hero), ["c_ANIM_HERO_KERRIGAN", "c_ANIM_HERO_TOSH"])
        self.assertEqual(sorted(by_hero["c_ANIM_HERO_KERRIGAN"]), sorted(by_hero["c_ANIM_HERO_TOSH"]))
        self.assertIn("gv_jumpGaitCycle[c_ANIM_HERO_KERRIGAN] = c_JUMP_GAIT_CYCLE_KERRIGAN;", text)
        core = (APP / "core" / "jump.galaxy").read_text(encoding="utf-8")
        self.assertIn("const fixed c_JUMP_GAIT_CYCLE_KERRIGAN = 1.0;", core)
        # The gait reads the cycle of the hero's own profile.
        gait = (APP / "systems" / "jump" / "gait.galaxy").read_text(encoding="utf-8")
        self.assertIn("/ gv_jumpGaitCycle[gf_AnimHeroProfile(lv_hero)];", gait)
        self.assertIn("* gv_jumpGaitCycle[gf_AnimHeroProfile(lp_hero)];", gait)
        # Negative: no jump file reads Tosh's cycle for every hero.
        for path in [APP / "systems" / "jump.galaxy", *sorted((APP / "systems" / "jump").glob("*.galaxy"))]:
            part = path.read_text(encoding="utf-8")
            self.assertNotIn("/ c_JUMP_GAIT_CYCLE;", part, path.name)
            self.assertNotIn("* c_JUMP_GAIT_CYCLE;", part, path.name)


if __name__ == "__main__":
    unittest.main()
