"""Host tests for the dash leg swing (jumpanim.fling, REQ-UPGRADES R-UPG-51):
the legs trail the dash and hold the trail to the clip's end, never swing
past the body, and stay inside their limits. No model is read."""

from __future__ import annotations

import math
import unittest

from animation_tokens import validate_animation_name
from jumpanim import fling
from jumpanim.ik import axis_turn
from jumpanim.kin import dot, rotate

DOWN = (0.0, 0.0, -1.0)
TIMES = range(0, fling.CLIP_MS + 1, 5)


class SwingTests(unittest.TestCase):
    def test_it_starts_on_the_base_pose(self) -> None:
        for _, delta in fling.FLING_DIRECTIONS:
            self.assertEqual(fling.swing_deg(delta, 0), 0.0)

    def test_the_clip_is_the_dash(self) -> None:
        self.assertEqual(fling.CLIP_MS, fling.DASH_MS)
        self.assertLess(fling.RISE_MS, fling.DASH_MS)

    def test_the_legs_trail_while_the_dash_runs(self) -> None:
        for _, delta in fling.FLING_DIRECTIONS:
            early = [fling.swing_deg(delta, ms) for ms in range(5, fling.CLIP_MS + 1, 5)]
            self.assertTrue(all(angle > 0.0 for angle in early), delta)

    def test_the_trail_holds_to_the_end(self) -> None:
        # Negative: no swing back, no swing past the body, no settle.
        for _, delta in fling.FLING_DIRECTIONS:
            held = {fling.swing_deg(delta, ms) for ms in TIMES if ms >= fling.RISE_MS}
            self.assertEqual(held, {fling.peak_deg(delta)}, delta)

    def test_the_trail_never_falls_while_it_rises(self) -> None:
        for _, delta in fling.FLING_DIRECTIONS:
            rise = [fling.swing_deg(delta, ms) for ms in range(0, fling.RISE_MS + 1)]
            self.assertEqual(rise, sorted(rise), delta)

    def test_the_trail_of_each_way(self) -> None:
        self.assertEqual(fling.peak_deg(0.0), fling.PEAK_FORWARD_DEG)
        self.assertEqual(fling.peak_deg(180.0), fling.PEAK_FORWARD_DEG)
        self.assertAlmostEqual(fling.peak_deg(90.0), fling.PEAK_SIDE_DEG)
        self.assertLess(fling.PEAK_SIDE_DEG, fling.PEAK_FORWARD_DEG)

    def test_every_angle_is_inside_the_limit(self) -> None:
        for _, delta in fling.FLING_DIRECTIONS:
            worst = max(abs(fling.swing_deg(delta, ms)) for ms in TIMES)
            self.assertLessEqual(worst, fling.LIMIT_DEG, delta)


class AxisTests(unittest.TestCase):
    def test_a_positive_turn_moves_the_foot_against_the_dash(self) -> None:
        for _, delta in fling.FLING_DIRECTIONS:
            foot = rotate(axis_turn(fling.swing_axis(delta), math.radians(30.0)), DOWN)
            self.assertLess(dot(foot, fling.dash_way(delta)), -0.4, delta)
            self.assertAlmostEqual(foot[2], -math.cos(math.radians(30.0)), places=6)

    def test_the_ways_are_left_of_the_facing(self) -> None:
        # The model faces -Y; its left is +X.
        forward = fling.dash_way(0.0)
        left = fling.dash_way(90.0)
        self.assertAlmostEqual(forward[1], -1.0)
        self.assertAlmostEqual(left[0], 1.0)


class NameTests(unittest.TestCase):
    def test_the_names_are_animation_names(self) -> None:
        self.assertEqual(len(fling.FLING_GROUPS), 8)
        for name in fling.FLING_GROUPS:
            validate_animation_name(name)
        self.assertEqual(fling.FLING_GROUPS[0], "Fling Forward Leg")
        self.assertEqual(fling.BASE_CLIP, "Jump Stand Leg")


if __name__ == "__main__":
    unittest.main()
