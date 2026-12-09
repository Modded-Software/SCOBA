"""The walk strip of the crushtest foot group: its candidates, and the ticks a walker is sampled on it."""

from __future__ import annotations

import math
import unittest

import numpy as np

from testkit.profiles import crushtest
from testkit.profiles.crushtest_foot import FOOT_TICKS, FOOT_TICKS_MIN
from testkit.profiles.crushtest_pace import TICKS_MOST
from testkit.profiles.crushtest_strip import (
    FOOT_BACK,
    FOOT_CANDIDATE_GAP,
    FOOT_HALF,
    FOOT_MARGINS,
    FOOT_STRIP,
    FOOT_WALK,
    NoStrip,
    candidates,
    open_boxes,
    strip_spawns,
)

LARGE_RADIUS = 6.0  # the Thor and the Ultralisk under unit scale (run crushtest/20261208-170653)


def ticks_sampled(speed: float, walk: float, most: int = FOOT_TICKS) -> int:
    """gf_CtFootTicks, as the script works it out."""
    ticks = most if speed <= 0.0 else int((walk - 4.0) / speed / 0.125) - 4
    return max(1, min(ticks, most))


class TicksTest(unittest.TestCase):
    """The speeds banked in run crushtest/20261208-171616 (the Ultralisk's 23.0273 is the fastest)."""

    def test_no_walker_reaches_the_walks_end_while_sampled(self) -> None:
        for speed in (2.0, 2.8984, 5.496, 6.75, 8.7734, 10.7226, 11.25, 11.5156, 17.7186, 23.0273):
            ticks = ticks_sampled(speed, FOOT_WALK)
            self.assertLess(speed * (0.5 + 0.125 * ticks), FOOT_WALK, speed)
            self.assertGreaterEqual(ticks, FOOT_TICKS_MIN, speed)

    def test_a_slow_walker_keeps_all_ticks_a_fast_one_fewer(self) -> None:
        self.assertEqual(ticks_sampled(2.0, FOOT_WALK), FOOT_TICKS)
        self.assertEqual(ticks_sampled(17.7186, FOOT_WALK), 17)
        self.assertEqual(ticks_sampled(23.0273, FOOT_WALK), FOOT_TICKS_MIN)
        self.assertEqual(ticks_sampled(0.0, FOOT_WALK), FOOT_TICKS)
        self.assertEqual(ticks_sampled(1000.0, FOOT_WALK), 1)

    def test_a_slow_stepper_is_sampled_longer_and_still_not_to_the_walks_end(self) -> None:
        # The Thor at its stock speed (R-USC-43): asked the most ticks, it keeps them all (45.9 of 52 walked).
        self.assertEqual(ticks_sampled(1.875, FOOT_WALK, TICKS_MOST), TICKS_MOST)
        # Negative: a faster walker asked as long is cut short of the walk's end.
        for speed in (2.25, 2.9531, 3.8391, 17.7186):
            ticks = ticks_sampled(speed, FOOT_WALK, TICKS_MOST)
            self.assertLess(speed * (0.5 + 0.125 * ticks), FOOT_WALK, speed)
        self.assertLess(ticks_sampled(2.9531, FOOT_WALK, TICKS_MOST), TICKS_MOST)

    def test_the_script_has_the_same_rule(self) -> None:
        source = (crushtest.ROOT / "scripts" / "testkit" / "galaxy" / "crushtest.galaxy").read_text(encoding="utf-8")
        self.assertIn("int gf_CtFootTicks (fixed lp_speed, fixed lp_walk, int lp_most) {", source)
        self.assertIn("    int lv_n = lp_most;", source)
        self.assertIn("    if (lv_n > lp_most) {\n        lv_n = lp_most;\n    }", source)
        self.assertIn("lv_n = gf_CtFootTicks(lv_speed, lp_walk, lp_most);", source)
        # Negative: no fixed cap is left in the script.
        self.assertNotIn("c_CT_FOOT_TICKS", source)
        self.assertIn("const fixed c_CT_FOOT_EVERY = 0.125;", source)
        self.assertIn("const int c_CT_FOOT_LEAD = 4;", source)
        self.assertIn("const fixed c_CT_FOOT_SHORT = 4.0;", source)
        rule = "lv_n = FixedToInt((lp_walk - c_CT_FOOT_SHORT) / lp_speed / c_CT_FOOT_EVERY) - c_CT_FOOT_LEAD;"
        self.assertIn(rule, source)
        self.assertIn("for (lv_t = 1; lv_t <= lv_n; lv_t += 1) {", source)
        self.assertIn('BankValueSetFromInt(gv_dbgBank, lp_s, "ticks", lv_n);', source)


def cells(rows: int, columns: int) -> np.ndarray:
    return np.ones((rows, columns), dtype=bool)


class StripTest(unittest.TestCase):
    WIDE, HIGH = FOOT_BACK + FOOT_STRIP + 1, 2 * FOOT_HALF + 1

    def test_open_boxes_finds_only_boxes_that_are_all_open(self) -> None:
        grid = cells(4, 5)
        grid[1, 2] = False
        found = open_boxes(grid, 2, 2)
        self.assertEqual(found.shape, (3, 4))
        self.assertTrue(found[2, 0])
        self.assertTrue(found[0, 3])
        for by, bx in ((0, 1), (0, 2), (1, 1), (1, 2)):  # negative: every box over the closed cell
            self.assertFalse(found[by, bx])

    def test_the_spawn_stands_inside_the_first_strip(self) -> None:
        grid = cells(self.HIGH + 3, self.WIDE + 5)
        self.assertEqual(strip_spawns(grid), [(FOOT_BACK + 0.5, FOOT_HALF + 0.5)])
        grid[0, 0] = False  # the first box is not open: the next one along the row
        self.assertEqual(strip_spawns(grid), [(FOOT_BACK + 1.5, FOOT_HALF + 0.5)])

    def test_candidates_are_spread_and_capped(self) -> None:
        gap = int(FOOT_CANDIDATE_GAP)
        grid = cells(self.HIGH + 2 * gap, self.WIDE + 2 * gap)
        found = strip_spawns(grid)
        self.assertEqual(found[0], (FOOT_BACK + 0.5, FOOT_HALF + 0.5))
        self.assertEqual(found[1], (FOOT_BACK + gap + 0.5, FOOT_HALF + 0.5))  # the next one along the row
        self.assertGreater(len(found), 3)  # and further rows
        for i, (ax, ay) in enumerate(found):
            for bx, by in found[i + 1 :]:
                self.assertGreaterEqual(math.hypot(ax - bx, ay - by), FOOT_CANDIDATE_GAP)
        self.assertEqual(strip_spawns(grid, count=2), found[:2])

    def test_negative_no_strip(self) -> None:
        grid = cells(self.HIGH, self.WIDE)
        grid[FOOT_HALF, FOOT_BACK + 30] = False  # one wet cell on the walk line
        self.assertEqual(strip_spawns(grid), [])
        self.assertEqual(strip_spawns(cells(self.HIGH - 1, self.WIDE)), [])
        with self.assertRaises(NoStrip):
            candidates([grid, cells(self.HIGH - 1, self.WIDE)])

    def test_candidates_come_from_the_strictest_tier_first(self) -> None:
        gap = int(FOOT_CANDIDATE_GAP)
        loose = cells(self.HIGH, self.WIDE + 2 * gap)  # three strips along one row
        strict = loose.copy()
        strict[0, 0] = False  # the strict reading loses the first of them
        first = (FOOT_BACK + 0.5, FOOT_HALF + 0.5)
        found = candidates([strict, loose])
        self.assertEqual(found[0], (FOOT_BACK + 1.5, FOOT_HALF + 0.5))
        self.assertNotIn(first, found)  # negative: too near a strict one to be named again
        self.assertEqual(candidates([strict, loose], count=1), found[:1])
        # A tier with no strip adds none; the next tier's are named.
        closed = np.zeros_like(loose)
        self.assertEqual(candidates([closed, loose])[0], first)

    def test_strips_with_open_cells_around_them_are_named_first(self) -> None:
        # Runs crushtest/20261208-172633 and 173025: strips at the border of the open cells were closed in the game.
        widest = max(FOOT_MARGINS)
        self.assertEqual(FOOT_MARGINS[0], widest)
        self.assertEqual(FOOT_MARGINS[-1], 0)
        grid = cells(self.HIGH + 2 * widest, self.WIDE + 2 * widest)
        inside = (FOOT_BACK + widest + 0.5, FOOT_HALF + widest + 0.5)
        self.assertEqual(candidates([grid])[0], inside)
        self.assertEqual(strip_spawns(grid, margin=widest), [inside])
        # Negative: one closed cell at the border leaves no strip with the widest margin around it.
        grid[0, 0] = False
        self.assertEqual(strip_spawns(grid, margin=widest), [])
        self.assertEqual(candidates([grid])[0], (FOOT_BACK + widest + 0.5, FOOT_HALF + widest - 0.5))

    def test_the_strip_fits_the_widest_walker(self) -> None:
        self.assertGreater(FOOT_HALF, LARGE_RADIUS)
        self.assertGreater(FOOT_BACK, LARGE_RADIUS)


if __name__ == "__main__":
    unittest.main()
