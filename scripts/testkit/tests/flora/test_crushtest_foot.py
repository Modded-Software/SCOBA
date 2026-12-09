"""The foot group of the crushtest profile: its measure and its arrangement."""

from __future__ import annotations

import math
import os
import unittest
from unittest import mock

from footfall.fx import FOOTFALL_UNITS, SMALL, FootStep, foot_point
from testkit.bank import BankData, BankValue
from testkit.checks import Checks
from testkit.profiles import crushtest
from testkit.profiles.crushtest import targets_galaxy
from testkit.profiles.crushtest_foot import (
    FOOT_REACH_MAX,
    FOOT_SIDE_MIN,
    FOOT_TICKS,
    FOOT_TICKS_MIN,
    IDLE_WALKERS,
    MODEL_SIDE_MIN,
    FootWalker,
    built_path,
    built_walkers,
    check_foot,
    feet_at_own_places,
    feet_on_model_sides,
    foot_walkers,
    path_length,
    reach_limit,
    side_floors,
    side_of_path,
    size_prefix,
)
from testkit.profiles.crushtest_pace import TICKS_MOST
from testkit.profiles.crushtest_strip import (
    FOOT_BACK,
    FOOT_BLOCKED_MAX,
    FOOT_HALF,
    FOOT_SPAWN_OFF,
    FOOT_STRIP,
    FOOT_WALK,
    STRIP,
    check_strip,
    foot_strips,
    inside_strip,
)

STEP = 0.25  # the fake walker's way per tick
SLOPE = 0.08  # its path is not along x: run crushtest/20261208-160153 walked this way
LAG = 3  # ticks a dust actor is behind the walker when sampled
FALLS_BEFORE = 5  # footfalls of the slot before the walk (an earlier unit in it)
NO_SLOT = -1
NAME_FEET = "feet stand beside the walked path, on both sides"
NAME_MODEL = "every foot lands on its side of the model"
NAME_WALK = "walked on inside the strip"
NAME_SAMPLED = "sampled for more than one walk cycle"
NAME_MADE = "made near the strip's spawn point"
NAME_STRIP = "the engine found an open dry strip"
LARGE_RADIUS = 6.0  # the Thor and the Ultralisk under unit scale (run crushtest/20261208-170653)
# The thirteen unit types of the rows, then Marine, Roach, SiegeTank and Predator.
WALKERS = 17
LADDER = ("Goliath", "Queen", "Thor", "ThorAP", "Ultralisk", "Ravager", "LurkerMP", "SwarmHostMP", "VikingAssault")
# The map's hand-scaled walkers, by their scale patches (operator 2026-12-09).
PLAYING: tuple[str, ...] = (*LADDER, "Brakk", "Mitosaurus", "MitosaurusB", "MitosaurusC")
# Run crushtest/20261208-160153, Goliath: x0 y0, tick 1, tick 48, and three of its dusts.
RUN_PATH = [(66.5, 19.5), (67.745, 19.6), (79.4492, 20.541)]
RUN_DUSTS = [(67.23, 19.56), (69.27, 19.72), (73.28, 20.05)]
ON_PATH = 0.02
MODEL_OFF = 0.4  # the fake model: feet this far from its middle line


def model_side(foot: int, off: float) -> float:
    """The fake rigs: even feet (from 0) on the left."""
    return off if foot % 2 == 0 else -off


# A fake footfall report: no built map is read.
STEPS = {
    spec.unit: [
        FootStep(bone=bone, point=foot_point(i), times=(0.1,), side=model_side(i, MODEL_OFF))
        for i, bone in enumerate(spec.feet)
    ]
    for spec in FOOTFALL_UNITS
}


def walker(name: str) -> FootWalker:
    return next(w for w in foot_walkers(STEPS) if w.kind == name)


def path(step: float = STEP, slope: float = SLOPE, ticks: int = FOOT_TICKS) -> list[tuple[float, float]]:
    return [(100.0 + step * t, 50.0 + slope * step * t) for t in range(ticks + 1)]


def beside(spot: tuple[float, float], side: float, slope: float = SLOPE) -> tuple[float, float]:
    """`side` to the left of a walk along (1, slope) through `spot`."""
    length = math.hypot(1.0, slope)
    return spot[0] - side * slope / length, spot[1] + side / length


def text(actor: str, spot: tuple[float, float]) -> str:
    return f"[1450    1] CActorModel[{actor}]  B[P {spot[0]:.2f} {spot[1]:.2f} 24.17]  Host[0x14120002 Goliath]"


def bank(
    w: FootWalker,
    sides: list[float],
    walked: list[tuple[float, float]] | None = None,
    layer2: bool | None = None,
    radius: float = 1.0,
) -> BankData:
    """A banked walk of `w`; the dust of foot n stands `sides[n - 1]` beside the path (no sides: no actors).

    `layer2`: whether the second sound layer shows; None: as the walker's size has it.
    The ticks banked are those of the path walked.
    """
    spots = path() if walked is None else walked
    ticks = len(spots) - 1
    second = w.layers > 1 if layer2 is None else layer2
    section: dict[str, BankValue] = {"feet": w.feet, "inWater": False, "slot": 0, "groundLast": 1, "facing": 0.0}
    section["ticks"], section["speed"], section["radius"] = ticks, 2.0, radius
    for t, (x, y) in enumerate(spots):
        section[f"x{t}"], section[f"y{t}"] = x, y
    # Footfall clock (crushtest_footstep): a slot only with a row; per foot one footfall at each new dust.
    falls = FALLS_BEFORE if w.plays else NO_SLOT
    section["fallsStill"], section["falls0"] = falls, falls
    per_foot = [0] * w.feet
    for t in range(1, ticks + 1):
        shown = bool(sides) and t > LAG
        for foot in range(1, w.feet + 1):
            dust = text(f"{w.own}Dust{foot}", beside(spots[t - LAG], sides[foot - 1])) if shown else ""
            section[f"d{foot}_{t}"] = dust
            if shown and w.plays:
                falls += 1
                per_foot[foot - 1] += 1
                place = beside(spots[t - LAG], sides[foot - 1])
                section[f"px{t}"], section[f"py{t}"] = place
                section[f"cx{foot}_{t}"], section[f"cy{foot}_{t}"] = place
            section[f"cf{foot}_{t}"] = per_foot[foot - 1]
        section[f"f{t}"] = falls
        section[f"s{t}"] = f"[1451    1] CActorSound[{w.own}Sound1]" if shown else ""
        section[f"l{t}"] = f"[1452    1] CActorSound[{w.own}Sound1Layer2]" if shown and second else ""
        section[f"w{t}"] = ""
        section[f"o{t}"] = ""
    # Footprints (gf_CtPrints): one per footfall of a medium or large walker; one clip, cleared at the stop.
    section["fallsWalk"] = falls
    made = falls - FALLS_BEFORE if w.plays else 0
    printed = w.plays and w.own != size_prefix(SMALL)
    clip = 1 if w.plays else 0
    counts = {"prints": made if printed else 0, "printsWet": 0, "printsSmall": 0 if printed else made}
    for key, rise in {**counts, "clipStarts": clip}.items():
        section[f"{key}0"], section[f"{key}1"], section[f"{key}2"] = 0, rise, rise
    section["clipStops0"], section["clipStops1"], section["clipStops2"] = 0, 0, clip
    # The engine took the first strip named, and the walker was made on its spawn point.
    strip: dict[str, BankValue] = {"named": 1, "used": 0, "x0": spots[0][0], "y0": spots[0][1], "cut0": False}
    strip.update({"blocked0": 0, "wet0": 0, "usedBlocked": 0, "cells": 0})
    return {w.section: section, STRIP: strip}


def failed(data: BankData, w: FootWalker) -> list[str]:
    checks = Checks(data)
    check_foot(checks, w, check_strip(checks))
    return [result.key for result in checks.results if result.status == "FAIL"]


def feet_sides(w: FootWalker, off: float) -> list[float]:
    """Half the feet `off` to the left, half to the right: the sides of the fake model."""
    return [model_side(foot, off) for foot in range(w.feet)]


class SideOfPathTest(unittest.TestCase):
    def test_left_is_positive_right_is_negative(self) -> None:
        east = [(0.0, 0.0), (10.0, 0.0)]
        self.assertAlmostEqual(side_of_path(east, (4.0, 0.5)), 0.5)
        self.assertAlmostEqual(side_of_path(east, (4.0, -0.5)), -0.5)
        self.assertAlmostEqual(side_of_path(east, (4.0, 0.0)), 0.0)

    def test_measured_against_the_nearest_part_of_a_bent_path(self) -> None:
        bent = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0)]
        self.assertAlmostEqual(side_of_path(bent, (9.0, 5.0)), 1.0)  # left of the leg going north
        self.assertAlmostEqual(side_of_path(bent, (5.0, -1.0)), -1.0)  # right of the leg going east

    def test_a_spot_behind_the_start_keeps_its_distance(self) -> None:
        self.assertAlmostEqual(abs(side_of_path([(0.0, 0.0), (10.0, 0.0)], (-3.0, 4.0))), 5.0)

    def test_a_walker_that_stood_still_adds_no_path(self) -> None:
        stood = [(0.0, 0.0), (0.0, 0.0), (10.0, 0.0)]
        self.assertAlmostEqual(side_of_path(stood, (4.0, 0.5)), 0.5)

    def test_run_20261208_160153_goliath_dust_was_on_the_path(self) -> None:
        # Ref_Hardpoint 21 and up: no engine name, so every dust played at the unit origin.
        sides = [side_of_path(RUN_PATH, dust) for dust in RUN_DUSTS]
        for side in sides:
            self.assertLess(abs(side), ON_PATH)
        self.assertFalse(feet_at_own_places(sides[:2], max(abs(s) for s in sides)))


class FeetAtOwnPlacesTest(unittest.TestCase):
    def test_feet_on_both_sides_pass(self) -> None:
        self.assertTrue(feet_at_own_places([0.5, -0.5], 0.6))
        self.assertTrue(feet_at_own_places([1.2, 0.9, 1.1, -1.2, -0.9, -1.1], 1.5))

    def test_negative_cases(self) -> None:
        self.assertFalse(feet_at_own_places([0.0, 0.0], 0.1))  # all at the unit origin
        self.assertFalse(feet_at_own_places([0.5, 0.0], 0.6))  # one foot at the origin
        self.assertFalse(feet_at_own_places([0.5, 0.6], 0.7))  # every foot on one side
        self.assertFalse(feet_at_own_places([0.5, -0.5], 6.5))  # an effect far off
        self.assertFalse(feet_at_own_places([FOOT_SIDE_MIN / 2, -FOOT_SIDE_MIN / 2], 0.1))
        self.assertFalse(feet_at_own_places([], 0.0))

    def test_a_narrow_model_holds_each_foot_to_half_its_own_side(self) -> None:
        # The Predator of crushtest/20261209-162210: model sides and the dust's.
        model = (0.1, -0.1, 0.06, -0.09)
        floors = side_floors(model, 4)
        self.assertTrue(feet_at_own_places([0.1, -0.11, 0.06, -0.09], 0.11, floors=floors))
        # Negative: a foot at the origin, or under half its model side, still fails.
        self.assertFalse(feet_at_own_places([0.1, -0.11, 0.0, -0.09], 0.11, floors=floors))
        self.assertFalse(feet_at_own_places([0.1, -0.11, 0.02, -0.09], 0.11, floors=floors))
        self.assertEqual(side_floors((), 2), [FOOT_SIDE_MIN, FOOT_SIDE_MIN])  # no model sides: the fixed floor


class FeetOnModelSidesTest(unittest.TestCase):
    def test_the_same_sides_pass_whatever_the_scale(self) -> None:
        self.assertTrue(feet_on_model_sides([0.86, -0.68], (0.3, -0.3)))
        self.assertTrue(feet_on_model_sides([1.2, -0.7, 1.5, 1.3, -0.7, -0.9], (0.5, -0.5, 0.6, 0.4, -0.4, -0.6)))

    def test_negative_cases(self) -> None:
        self.assertFalse(feet_on_model_sides([-0.86, 0.68], (0.3, -0.3)))  # two attach points swapped
        self.assertFalse(feet_on_model_sides([0.86, 0.68], (0.3, -0.3)))  # both effects at one foot
        self.assertFalse(feet_on_model_sides([0.86], (0.3, -0.3)))  # a foot without a measure
        self.assertFalse(feet_on_model_sides([0.86, -0.68], ()))  # no model sides at all
        self.assertFalse(feet_on_model_sides([0.0, -0.68], (0.3, -0.3)))  # an effect on the path

    def test_a_foot_on_the_models_middle_line_has_no_side(self) -> None:
        middle = MODEL_SIDE_MIN / 2
        self.assertTrue(feet_on_model_sides([0.5, -0.5, -0.2], (0.3, -0.3, middle)))
        self.assertTrue(feet_on_model_sides([0.5, -0.5, 0.2], (0.3, -0.3, middle)))


class WalkersTest(unittest.TestCase):
    def test_every_unit_type_of_every_row_walks_then_the_idle_ones(self) -> None:
        walkers = foot_walkers(STEPS)
        self.assertEqual([w.kind for w in walkers], [*PLAYING, *IDLE_WALKERS])
        self.assertEqual(len(walkers), WALKERS)
        self.assertEqual(len({w.section for w in walkers}), WALKERS)
        self.assertEqual([w.kind for w in walkers if not w.plays], ["Marine", "Roach", "SiegeTank", "Predator"])

    def test_the_thor_in_both_modes_is_one_row(self) -> None:
        thor, mode = walker("Thor"), walker("ThorAP")
        self.assertEqual((mode.own, mode.feet, mode.sides, mode.layers), (thor.own, thor.feet, thor.sides, thor.layers))
        self.assertEqual(mode.section, "footThorAP")

    def test_only_the_large_size_has_a_second_sound_layer(self) -> None:
        layered = {w.kind for w in foot_walkers(STEPS) if w.layers > 1}
        self.assertEqual(layered, {"Thor", "ThorAP", "Ultralisk"})

    def test_a_row_missing_from_the_report_is_an_error(self) -> None:
        # Negative: no check is skipped for a unit the build did not measure.
        with self.assertRaises(KeyError):
            foot_walkers({unit: feet for unit, feet in STEPS.items() if unit != "Ravager"})

    def test_the_sides_are_the_reports(self) -> None:
        self.assertEqual(walker("Queen").sides, tuple(model_side(i, MODEL_OFF) for i in range(6)))


class CheckFootTest(unittest.TestCase):
    def test_feet_beside_a_slanted_path_pass(self) -> None:
        for name in PLAYING:
            w = walker(name)
            self.assertEqual(failed(bank(w, feet_sides(w, 0.5)), w), [], name)

    def test_dust_at_the_unit_origin_fails_the_place_checks(self) -> None:
        # The first run's fault: every actor shows, each on the walked path.
        for name in PLAYING:
            w = walker(name)
            self.assertEqual(failed(bank(w, [0.0] * w.feet), w), [NAME_FEET, NAME_MODEL], name)

    def test_one_foot_at_the_origin_fails(self) -> None:
        w = walker("Queen")
        sides = feet_sides(w, 0.5)
        sides[3] = 0.0
        self.assertIn(NAME_FEET, failed(bank(w, sides), w))

    def test_swapped_feet_fail_only_the_model_check(self) -> None:
        # Negative: every foot beside the path, but left and right exchanged.
        for name in PLAYING:
            w = walker(name)
            self.assertEqual(failed(bank(w, feet_sides(w, -0.5)), w), [NAME_MODEL], name)

    def test_the_second_sound_layer_is_the_large_sizes_alone(self) -> None:
        thor, goliath = walker("Thor"), walker("Goliath")
        name = f"foot 1 second sound layer {thor.own}Sound1Layer2"
        self.assertEqual(failed(bank(thor, feet_sides(thor, 0.5), layer2=False), thor), [name])
        # Negative: a medium walker that shows one fails.
        name = f"foot 1 second sound layer {goliath.own}Sound1Layer2"
        self.assertEqual(failed(bank(goliath, feet_sides(goliath, 0.5), layer2=True), goliath), [name])

    def test_a_walker_without_a_row_shows_nothing(self) -> None:
        for kind in IDLE_WALKERS:
            idle = walker(kind)
            self.assertEqual(failed(bank(idle, []), idle), [], kind)
            # Negative: one that shows a foot actor fails.
            self.assertTrue(failed(bank(idle, feet_sides(idle, 0.5)), idle), kind)

    def test_a_walker_that_shows_no_dust_fails(self) -> None:
        w = walker("Goliath")
        got = failed(bank(w, []), w)
        self.assertIn(f"foot 1 dust actor {w.own}Dust1", got)
        self.assertIn(NAME_FEET, got)

    def test_a_walker_off_the_strip_fails_the_walk_check(self) -> None:
        w = walker("Goliath")
        wide = [(x, 50.0 + (FOOT_HALF + 0.5 if t else 0.0)) for t, (x, _y) in enumerate(path(slope=0.0))]
        self.assertIn(NAME_WALK, failed(bank(w, feet_sides(w, 0.5), wide), w))
        arrived = path(step=FOOT_WALK / (FOOT_TICKS - 8), slope=0.0)
        self.assertIn(NAME_WALK, failed(bank(w, feet_sides(w, 0.5), arrived), w))
        still = [(100.0, 50.0)] * (FOOT_TICKS + 1)
        self.assertIn(NAME_WALK, failed(bank(w, feet_sides(w, 0.5), still), w))

    def test_a_fast_walker_is_sampled_for_fewer_ticks(self) -> None:
        # The Ultralisk under unit scale: 12 ticks at 23 a second, feet 4.5 beside the path.
        w = walker("Ultralisk")
        short = path(step=2.9, ticks=FOOT_TICKS_MIN)
        self.assertEqual(failed(bank(w, feet_sides(w, 4.5), short, radius=LARGE_RADIUS), w), [])

    def test_too_few_ticks_fail(self) -> None:
        w = walker("Goliath")
        few = path(ticks=FOOT_TICKS_MIN - 1)
        self.assertEqual(failed(bank(w, feet_sides(w, 0.5), few), w), [NAME_SAMPLED])
        # Negative: a walk that banked no tick count shows nothing and fails.
        data = bank(w, feet_sides(w, 0.5))
        del data[w.section]["ticks"]
        got = failed(data, w)
        self.assertIn(NAME_SAMPLED, got)
        self.assertIn(NAME_WALK, got)

    def test_the_reach_allowed_grows_with_the_walkers_radius(self) -> None:
        self.assertEqual(reach_limit(1.0), FOOT_REACH_MAX)
        self.assertEqual(reach_limit(LARGE_RADIUS), 9.0)
        w = walker("Ultralisk")
        # Run crushtest/20261208-170653: its feet stood 4.1 to 7.2 beside the path.
        self.assertEqual(failed(bank(w, feet_sides(w, 7.2), radius=LARGE_RADIUS), w), [])
        # Negative: the same reach on a walker of radius 1 fails, and so does 9.5 on the large one.
        self.assertEqual(failed(bank(w, feet_sides(w, 7.2)), w), [NAME_FEET])
        self.assertEqual(failed(bank(w, feet_sides(w, 9.5), radius=LARGE_RADIUS), w), [NAME_FEET])


class EngineStripTest(unittest.TestCase):
    """The strip the engine picked, and the walker made on it (run crushtest/20261208-171616)."""

    def test_a_walker_made_beside_the_strip_fails(self) -> None:
        # That run's Goliath: the strip at 24.5 24.5, the walker made at 42.6 32.9.
        w = walker("Goliath")
        data = bank(w, feet_sides(w, 0.5))
        data[STRIP]["x0"], data[STRIP]["y0"] = 100.0 - 18.1, 50.0 - 8.4
        self.assertEqual(failed(data, w), [NAME_MADE, NAME_WALK])
        # At the edge of what is allowed it passes: a small blocker beside the spot moved it.
        data[STRIP]["x0"], data[STRIP]["y0"] = 100.0 - FOOT_SPAWN_OFF, 50.0
        self.assertEqual(failed(data, w), [])

    def test_no_open_strip_fails(self) -> None:
        w = walker("Goliath")
        data = bank(w, feet_sides(w, 0.5))
        data[STRIP]["used"] = -1
        del data[STRIP]["usedBlocked"]
        got = failed(data, w)
        self.assertEqual(got[0], NAME_STRIP)
        self.assertIn(NAME_MADE, got)
        self.assertIn(NAME_WALK, got)
        # Negative: nothing banked about the strip fails too.
        del data[STRIP]
        self.assertEqual(failed(data, w)[0], NAME_STRIP)

    def test_the_strip_used_is_the_one_the_engine_named(self) -> None:
        w = walker("Goliath")
        data = bank(w, feet_sides(w, 0.5))
        # Two candidates cut, then the one used: 3 of its cells are not passable.
        data[STRIP] = {"named": 3, "used": 2, "cut0": True, "cut1": True, "cut2": False, "usedBlocked": 3}
        data[STRIP].update({"x0": 24.5, "y0": 24.5, "x1": 44.5, "y1": 24.5, "x2": 100.0, "y2": 50.0})
        data[STRIP].update({"cells": 1, "cellX0": 110.0, "cellY0": 57.0})
        self.assertEqual(check_strip(Checks(data)), (100.0, 50.0))
        self.assertEqual(failed(data, w), [])

    def test_a_strip_with_too_many_closed_cells_fails(self) -> None:
        w = walker("Goliath")
        data = bank(w, feet_sides(w, 0.5))
        data[STRIP]["usedBlocked"] = FOOT_BLOCKED_MAX
        self.assertEqual(failed(data, w), [])
        data[STRIP]["usedBlocked"] = FOOT_BLOCKED_MAX + 1
        self.assertEqual(failed(data, w)[0], NAME_STRIP)

    def test_a_walker_that_goes_round_a_blocker_stays_inside(self) -> None:
        w = walker("Goliath")
        # Up to the strip's half width off its line and back: inside. One more row: outside.
        bent = [(x, 50.0 + min(t, FOOT_TICKS - t) * FOOT_HALF / 24) for t, (x, _y) in enumerate(path(slope=0.0))]
        self.assertEqual(failed(bank(w, feet_sides(w, 0.5), bent), w), [])
        self.assertTrue(inside_strip(bent, (100.0, 50.0)))
        self.assertFalse(inside_strip(bent, (100.0, 49.0)))  # negative: a row off
        self.assertFalse(inside_strip([(100.0 - FOOT_BACK - 0.5, 50.0)], (100.0, 50.0)))  # behind the strip
        self.assertFalse(inside_strip([(100.0 + FOOT_STRIP + 0.5, 50.0)], (100.0, 50.0)))  # past its end
        self.assertAlmostEqual(path_length([(0.0, 0.0), (3.0, 4.0), (3.0, 5.0)]), 6.0)

    def test_the_script_asks_the_engine_and_banks_every_answer(self) -> None:
        source = (crushtest.ROOT / "scripts" / "testkit" / "galaxy" / "crushtest.galaxy").read_text(encoding="utf-8")
        self.assertIn("if (!PointPathingPassable(lv_p)) {", source)
        self.assertIn("if (gf_QuakeInWater(lv_p)) {", source)
        self.assertIn('BankValueSetFromFlag(gv_dbgBank, "footStrip", "cut" + lv_k, !lv_whole);', source)
        self.assertIn('BankValueSetFromInt(gv_dbgBank, "footStrip", "used", gv_ctStripUsed);', source)
        self.assertIn('BankValueSetFromInt(gv_dbgBank, "footStrip", "usedBlocked", gv_ctStripBest);', source)
        self.assertIn("int gv_ctStripUsed = -1;", source)
        # Run crushtest/20261208-172633 banked only the yes or no: now the counts and the first cells too.
        for key in ("blocked", "blockedX", "blockedY", "wet", "wetX", "wetY"):
            self.assertIn(f'"footStrip", "{key}" + lv_k, ', source)
        # The best strip is used: only a better one counts once one is found.
        self.assertIn("lv_most = gv_ctStripBest - 1;", source)
        self.assertIn("if (gv_ctStripBlocked > lp_most) {", source)


class ArrangementTest(unittest.TestCase):
    """On the built map (rebuilt before the host tests)."""

    def test_the_strip_is_longer_than_the_walk(self) -> None:
        self.assertGreater(FOOT_STRIP, FOOT_WALK)

    def test_one_strip_for_all_walkers_picked_by_the_engine(self) -> None:
        # Walkers run one after another; each is removed before the next is made.
        spawns = foot_strips(built_path())
        self.assertGreater(len(spawns), 1)  # more than one for the engine to choose from
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "foot"}):
            galaxy, _picked = targets_galaxy()
        tries = [line.strip() for line in galaxy.splitlines() if "gf_CtStripTry(" in line]
        self.assertEqual(len(tries), len(spawns))
        box = f"{FOOT_BACK}, {FOOT_STRIP}, {FOOT_HALF}"
        first = f"gf_CtStripTry(0, {spawns[0][0]:.3f}, {spawns[0][1]:.3f}, {box}, {FOOT_BLOCKED_MAX});"
        self.assertEqual(tries[0], first)
        self.assertIn(f"    gf_CtStripDone({len(spawns)}, {box});\n    if (gv_ctStripFound) {{\n", galaxy)
        self.assertLess(galaxy.index("gf_CtStripDone("), galaxy.index("gf_CtFoot("))
        places = {tuple(line.split(", ")[5:7]) for line in galaxy.splitlines() if "gf_CtFoot(" in line}
        self.assertEqual(places, {("gv_ctStripX", "gv_ctStripY")})
        source = (crushtest.ROOT / "scripts" / "testkit" / "galaxy" / "crushtest.galaxy").read_text(encoding="utf-8")
        self.assertRegex(source, r"UnitRemove\(lv_u\);\s+BankSave\(gv_dbgBank\);\s+\}\s+bool gt_CrushTest_Func")

    def test_the_foot_group_orders_each_walk(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "foot"}):
            galaxy, picked = targets_galaxy()
        self.assertEqual(picked, [])  # negative: no crush targets in the foot group
        calls = [line.strip() for line in galaxy.splitlines() if "gf_CtFoot(" in line]
        self.assertEqual(len(calls), WALKERS)
        first = 'gf_CtFoot("footGoliath", "Goliath", "ScobaFootMedium", "ScobaFootSmall", 2, '
        self.assertTrue(calls[0].startswith(first), calls[0])
        self.assertIn('gf_CtFoot("footThorAP", "ThorAP", "ScobaFootLarge", "ScobaFootSmall", 2, ', galaxy)
        self.assertIn('gf_CtFoot("footSiegeTank", "SiegeTank", "ScobaFootSmall", "ScobaFootMedium", 2, ', galaxy)
        walkers, _found = built_walkers()
        for call, w in zip(calls, walkers, strict=True):
            self.assertTrue(call.endswith(f", {FOOT_WALK:.1f}, {w.ticks});"), call)
        self.assertNotIn("gf_CtWalk(", galaxy)

    def test_a_slow_stepper_of_the_built_map_is_sampled_longer(self) -> None:
        ticks = {w.kind: w.ticks for w in built_walkers()[0]}
        # The Thor (x6, stock speed) lands a foot every 6 s by the law: more than the 48 ticks of 6 s.
        self.assertGreater(ticks["Thor"], FOOT_TICKS)
        self.assertEqual(ticks["ThorAP"], ticks["Thor"])
        self.assertGreater(ticks["Ultralisk"], FOOT_TICKS)
        self.assertLessEqual(max(ticks.values()), TICKS_MOST)
        # Negative: a walker that plays nothing keeps the 48; none is sampled shorter.
        for kind in IDLE_WALKERS:
            self.assertEqual(ticks[kind], FOOT_TICKS, kind)
        self.assertGreaterEqual(min(ticks.values()), FOOT_TICKS)

    def test_the_built_maps_report_measures_every_row(self) -> None:
        for w in foot_walkers():
            if w.plays:
                self.assertEqual(len(w.sides), w.feet, w.kind)
                # Feet on both sides of the model, as the first check wants them in the game.
                self.assertLess(min(w.sides), 0.0, w.kind)
                self.assertGreater(max(w.sides), 0.0, w.kind)

    def test_every_row_lists_its_left_foot_first(self) -> None:
        # Left is side +; the Predator and Mitosaurus rows had it the other way (fixed 2026-12-09).
        for w in foot_walkers():
            if w.plays:
                self.assertGreater(w.sides[0], 0.0, w.kind)

    def test_brakks_walk_is_measured_from_its_anims_file(self) -> None:
        # PrimalZerg_RequiredAnims.m3a, Cover Walk 0..1333 ms (stock Brakk applies Cover): each foot lands once.
        brakk = next(w for w in foot_walkers() if w.kind == "Brakk")
        self.assertAlmostEqual(brakk.clip_s, 1.333, places=3)
        self.assertEqual(brakk.contacts, (1, 1, 1, 1))
        self.assertEqual(next(s.clip for s in FOOTFALL_UNITS if s.unit == "Brakk"), "Cover Walk")

    def test_the_probe_banks_the_second_sound_layer(self) -> None:
        source = (crushtest.ROOT / "scripts" / "testkit" / "galaxy" / "crushtest.galaxy").read_text(encoding="utf-8")
        self.assertIn('"l" + lv_k, gf_CtText(ActorFromScope(lv_sc, lp_own + "Sound1Layer2"))', source)

    def test_the_probe_banks_a_clock_place_only_where_a_footfall_came(self) -> None:
        # Bank size cap (crushtest/20261209-162210): the profile reads cx/cy only where cf rose.
        source = (crushtest.ROOT / "scripts" / "testkit" / "galaxy" / "crushtest.galaxy").read_text(encoding="utf-8")
        self.assertIn("(gv_stepFootFalls[lv_slot][lv_f - 1] != gv_ctFootWas[lv_f - 1])", source)

    def test_the_probe_banks_no_null_actor_text(self) -> None:
        # A null text banks a key without a Value (crushtest/20261209-161447): every write goes through gf_CtText.
        source = (crushtest.ROOT / "scripts" / "testkit" / "galaxy" / "crushtest.galaxy").read_text(encoding="utf-8")
        self.assertEqual(source.count("ActorGetText("), 1)  # the one inside gf_CtText
        self.assertIn("if (lv_t == null) {", source)

    def test_the_probe_takes_the_walk_length(self) -> None:
        source = (crushtest.ROOT / "scripts" / "testkit" / "galaxy" / "crushtest.galaxy").read_text(encoding="utf-8")
        self.assertIn("fixed lp_x, fixed lp_y, fixed lp_walk, int lp_most)", source)
        self.assertNotIn("c_CT_FOOT_WALK", source)
        # Negative: the most ticks are the walker's own, no constant of the script.
        self.assertNotIn("c_CT_FOOT_TICKS", source)
