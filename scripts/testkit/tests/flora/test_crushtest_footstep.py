"""The footfall clock checks (testkit/profiles/crushtest_footstep.py)."""

from __future__ import annotations

import math
import unittest

from testkit.bank import BankData, BankValue
from testkit.checks import Checks
from testkit.profiles import crushtest_footstep as fs


class FootstepHelpersTest(unittest.TestCase):
    def test_falls_fit_needs_every_seen_landing(self) -> None:
        self.assertTrue(fs.falls_fit(4, 4, 2))
        self.assertFalse(fs.falls_fit(3, 4, 2))  # the clock missed one

    def test_falls_fit_needs_one_at_least(self) -> None:
        self.assertFalse(fs.falls_fit(0, 0, 2))

    def test_falls_fit_rejects_flicker(self) -> None:
        self.assertFalse(fs.falls_fit(11, 4, 2))  # more than 2 x 4 + 2

    def test_place_gap_grows_with_radius(self) -> None:
        self.assertEqual(fs.place_gap(1.0), fs.PLACE_GAP)
        self.assertEqual(fs.place_gap(6.0), 3.0)

    def test_a_dust_is_new_when_first_shown_or_moved(self) -> None:
        seen = [(2, (1.0, 0.0)), (3, (1.0, 0.0)), (5, (2.0, 0.0)), (6, (2.0, 0.0))]
        self.assertEqual(fs.appearances(seen), [(2, (1.0, 0.0)), (5, (2.0, 0.0))])

    def test_a_landing_pairs_with_the_footfall_within_a_tick(self) -> None:
        clock = fs.FootClock(ticks=[3, 9], places={3: (1.0, 0.0), 9: (2.0, 0.0)})
        pairs = fs.match(1, clock, [(4, (1.0, 0.5)), (7, (2.0, 0.0))], ticks=10)
        self.assertEqual(pairs[0], fs.Pair(foot=1, dust_tick=4, clock_tick=3, gap=0.5))
        # Negative: two ticks off has no pair.
        self.assertEqual(pairs[1], fs.Pair(foot=1, dust_tick=7, clock_tick=None, gap=math.inf))

    def test_landings_at_the_edges_are_left_out(self) -> None:
        clock = fs.FootClock(ticks=[], places={})
        self.assertEqual(fs.match(1, clock, [(1, (0.0, 0.0)), (10, (0.0, 0.0))], ticks=10), [])


SECTION = "footGoliath"
TICKS = 5
# Foot 1 lands at ticks 2 and 4, foot 2 at tick 3 (the dust the probe sees).
DUST = [[(2, (11.0, 5.0)), (3, (11.0, 5.0)), (4, (13.0, 5.0))], [(3, (12.0, 3.0)), (4, (12.0, 3.0))]]
FOOT1 = {2: (11.0, 5.0), 4: (13.0, 5.0)}
FOOT2 = {3: (12.0, 3.0)}


def bank(
    still: int = 5,
    totals: tuple[int, ...] = (5, 5, 6, 7, 8, 8),
    foot1: dict[int, tuple[float, float]] | None = None,
    foot2: dict[int, tuple[float, float]] | None = None,
) -> BankData:
    """Ticks 1 to 5: slot totals (from falls0), and per foot the clock's footfall ticks and places."""
    section: dict[str, BankValue] = {"fallsStill": still, "falls0": totals[0]}
    for t in range(1, TICKS + 1):
        section[f"f{t}"] = totals[t]
    for f, fired in ((1, FOOT1 if foot1 is None else foot1), (2, FOOT2 if foot2 is None else foot2)):
        count, place = 0, (0.0, 0.0)
        for t in range(1, TICKS + 1):
            if t in fired:
                count, place = count + 1, fired[t]
            section[f"cf{f}_{t}"], section[f"cx{f}_{t}"], section[f"cy{f}_{t}"] = count, place[0], place[1]
    return {SECTION: section}


def failed(data: BankData, plays: bool = True) -> list[str]:
    checks = Checks(data)
    w = fs.Stepper(section=SECTION, plays=plays, feet=2, ticks=TICKS, radius=1.0)
    fs.check_footstep(checks, w, DUST)
    return [r.key for r in checks.results if r.status == "FAIL"]


class CheckFootstepTest(unittest.TestCase):
    def test_a_clock_on_the_dust_passes(self) -> None:
        self.assertEqual(failed(bank()), [])

    def test_a_footfall_while_standing_fails(self) -> None:
        self.assertEqual(failed(bank(still=4)), ["standing still: no footfall"])

    def test_a_missed_landing_fails(self) -> None:
        self.assertEqual(failed(bank(totals=(5, 5, 6, 6, 7, 7))), ["footfall clock sees the landings"])

    def test_a_late_footfall_fails(self) -> None:
        # Foot 2 fires two ticks after its dust.
        got = failed(bank(foot2={5: (12.0, 3.0)}))
        self.assertEqual(got, ["footfall clock on time at each dust landing"])

    def test_a_place_off_the_dust_fails(self) -> None:
        got = failed(bank(foot1={2: (20.0, 5.0), 4: (13.0, 5.0)}))
        self.assertEqual(got, ["footfall place at the foot's dust"])

    def test_no_slot_for_a_walker_with_a_row_fails(self) -> None:
        self.assertEqual(failed(bank(still=-1, totals=(-1,) * 6)), ["footfall clock banked"])

    def test_a_unit_without_a_row_has_no_clock(self) -> None:
        self.assertEqual(failed(bank(still=-1, totals=(-1,) * 6), plays=False), [])
        self.assertEqual(failed(bank(), plays=False), ["no footfall clock for a unit without a row"])


def print_bank(prints: int = 6, small: int = 0, wet: int = 0, starts: int = 1, stops: int = 1) -> BankData:
    """A walk of 6 footfalls: counters before (0), after the walk (1), after the stop (2)."""
    section: dict[str, BankValue] = {"falls0": 5, "fallsWalk": 11}
    rises = {"prints": prints, "printsWet": wet, "printsSmall": small, "clipStarts": starts}
    for key, rise in rises.items():
        section[f"{key}0"], section[f"{key}1"], section[f"{key}2"] = 0, rise, rise
    section["clipStops0"], section["clipStops1"], section["clipStops2"] = 0, 0, stops
    return {SECTION: section}


def print_failed(data: BankData, printed: bool = True, plays: bool = True) -> list[str]:
    checks = Checks(data)
    fs.check_prints(checks, fs.Stepper(section=SECTION, plays=plays, feet=2, ticks=TICKS, radius=1.0, printed=printed))
    return [r.key for r in checks.results if r.status == "FAIL"]


PRINT_EVERY = "a footprint at every footfall on dry ground"
PRINT_SMALL = "no footprint for a small walker"
CLIP = "the clock drives the walk clip and clears it at the stop"


class CheckPrintsTest(unittest.TestCase):
    def test_a_print_per_footfall_passes(self) -> None:
        self.assertEqual(print_failed(print_bank()), [])

    def test_a_missed_print_fails(self) -> None:
        self.assertEqual(print_failed(print_bank(prints=5)), [PRINT_EVERY])

    def test_a_print_skipped_as_wet_on_dry_ground_fails(self) -> None:
        self.assertEqual(print_failed(print_bank(prints=5, wet=1)), [PRINT_EVERY])

    def test_a_small_walker_leaves_none(self) -> None:
        self.assertEqual(print_failed(print_bank(prints=0, small=6), printed=False), [])
        self.assertEqual(print_failed(print_bank(prints=6), printed=False), [PRINT_SMALL])  # negative

    def test_a_clip_left_playing_after_the_stop_fails(self) -> None:
        self.assertEqual(print_failed(print_bank(stops=0)), [CLIP])

    def test_no_driven_clip_fails(self) -> None:
        self.assertEqual(print_failed(print_bank(starts=0, stops=0)), [CLIP])

    def test_a_unit_without_a_row_has_neither(self) -> None:
        none = "no footprint and no driven clip without a row"
        self.assertEqual(print_failed(print_bank(prints=0, starts=0, stops=0), plays=False), [])
        self.assertEqual(print_failed(print_bank(), plays=False), [none])


if __name__ == "__main__":
    unittest.main()
