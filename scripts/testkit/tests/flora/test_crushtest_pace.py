"""The walk pace checks of the crushtest foot group and the engine's pace law (R-USC-44)."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from footfall.fx import FOOTFALL_UNITS
from mapgen.unitscale import pace as pace_mod
from mapgen.unitscale.pace import Pace
from skillsheet.stack import Stack
from testkit.bank import BankData, BankValue
from testkit.checks import Checks
from testkit.profiles import crushtest
from testkit.profiles.crushtest_foot import built_path
from testkit.profiles.crushtest_pace import (
    PACE_TOLERANCE,
    TICK_S,
    TICKS_LEAST,
    TICKS_MOST,
    Interval,
    Steps,
    check_steps,
    interval,
    landing_ticks,
    paces,
    speeds,
    step_ok,
    ticks_wanted,
)

NAME = "feet land at the engine's walk pace"
ACTORS = """<Catalog>
<CActorUnit default="1" id="Base"><Model value="##id##"/></CActorUnit>
<CActorUnit id="Thor" parent="Base"><WalkAnimMoveSpeed value="1.8671"/><Scale value="6,6,6"/></CActorUnit>
<CActorUnit id="Queen" parent="Base"><WalkAnimMoveSpeed value="1.7031"/><Scale value="2.5,2.5,2.5"/></CActorUnit>
<CActorUnit id="Egg" parent="Base"><WalkAnimMoveSpeed value="0"/></CActorUnit>
<CActorUnit id="Plain" parent="Base"><WalkAnimMoveSpeed value="2"/></CActorUnit>
<CActorUnit id="QueenActor" unitName="Queen"><Model value="##unitName##"/><WalkAnimMoveSpeed value="1.7"/></CActorUnit>
<CActorUnit id="Lost" parent="Base"><WalkAnimMoveSpeed value="2"/></CActorUnit>
<CActorUnit id="Slow" parent="Plain"><Model value="Plain"/>
<On Terms="UnitBirth" Send="AnimSetTimeScaleGlobal 0.500000"/>
<On Terms="UnitDeath" Send="AnimSetTimeScaleGlobal 0.125000"/>
</CActorUnit>
<CActorUnit id="DyingSlow" parent="Plain"><Model value="Plain"/>
<On Terms="UnitDeath" Send="AnimSetTimeScaleGlobal 0.125000"/></CActorUnit>
</Catalog>"""
MODELS = """<Catalog>
<CModel id="Thor"><ScaleMax value="0.5,0.5,0.5"/><ScaleMin value="0.5,0.5,0.5"/></CModel>
<CModel id="Queen"><ScaleMax value="0.8,0.8,0.8"/><ScaleMin value="0.8,0.8,0.8"/></CModel>
<CModel id="Plain"/>
</Catalog>"""
# Run crushtest/20261208-174406: speed in the game, clip length, seconds between the landings of one foot.
QUEEN_RUN = (4.5, 1.0, 1.5)
# The same run with the walk pace the tool wrote then: stock x 2.
QUEEN_OLD = Pace(actor="Queen", model="Queen", walk_speed=3.4062, actor_scale=2.5, model_low=0.8, model_high=0.8)


def stacks() -> tuple[Stack, Stack]:
    return Stack([ET.fromstring(ACTORS)], "CActor"), Stack([ET.fromstring(MODELS)], "CModel")


def thor() -> Pace:
    found = pace_mod.read(*stacks(), "Thor")
    assert found is not None
    return found


def failed(speed: float, pace: Pace | None, clip_s: float, contacts: list[int], landings: list[list[int]]) -> list[str]:
    section: dict[str, BankValue] = {"speed": speed}
    data: BankData = {"footX": section}
    checks = Checks(data)
    steps = Steps(clip_s=clip_s, contacts=tuple(contacts), landings=tuple(tuple(t) for t in landings))
    check_steps(checks, "footX", pace, steps)
    return [result.key for result in checks.results if result.status == "FAIL"]


class LawTest(unittest.TestCase):
    def test_the_inputs_come_from_the_actor_and_its_model(self) -> None:
        got = thor()
        self.assertEqual((got.model, got.walk_speed, got.actor_scale, got.model_scale), ("Thor", 1.8671, 6.0, 0.5))

    def test_the_birth_global_time_scale_slows_the_clip(self) -> None:
        # Predator: AnimSetTimeScaleGlobal 0.5 at birth (crushtest/20261209-162210: landings 1.05 s, not 0.52).
        got = pace_mod.read(*stacks(), "Slow")
        assert got is not None
        self.assertEqual(got.global_scale, 0.5)
        self.assertAlmostEqual(got.rate(4.0), 1.0)  # 4 x 0.5 / k 2
        # Negative: a death-only global scale and no event leave the walk at 1.
        for actor in ("DyingSlow", "Plain"):
            found = pace_mod.read(*stacks(), actor)
            assert found is not None
            self.assertEqual(found.global_scale, 1.0, actor)

    def test_a_missing_scale_is_one(self) -> None:
        got = pace_mod.read(*stacks(), "Plain")
        assert got is not None
        self.assertEqual((got.actor_scale, got.model_low, got.model_high), (1.0, 1.0, 1.0))

    def test_no_pace_without_an_actor_or_a_walk_value(self) -> None:
        # Negative.
        self.assertIsNone(pace_mod.read(*stacks(), "Nobody"))
        self.assertIsNone(pace_mod.read(*stacks(), "Egg"))

    def test_a_model_named_by_token_is_resolved(self) -> None:
        # Stock unit actors: Model `##unitName##`, the unit named on the entry.
        got = pace_mod.read(*stacks(), "QueenActor")
        assert got is not None
        self.assertEqual((got.model, got.model_scale), ("Queen", 0.8))

    def test_a_model_that_is_not_in_the_data_is_refused(self) -> None:
        # Negative: never a silent scale of 1.
        with self.assertRaises(pace_mod.NoModel):
            pace_mod.read(*stacks(), "Lost")

    def test_a_unit_scaled_with_its_speed_keeps_its_stock_rate(self) -> None:
        scaled = thor()
        stock = scaled.model_copy(update={"actor_scale": 1.0})
        self.assertAlmostEqual(scaled.rate(1.875 * 6), stock.rate(1.875))

    def test_the_law_gives_the_queen_of_run_174406(self) -> None:
        speed, clip_s, seen = QUEEN_RUN
        self.assertAlmostEqual(clip_s / QUEEN_OLD.rate(speed), seen, delta=0.03)

    def test_a_scaled_walk_value_slows_the_clip_by_the_factor(self) -> None:
        # The defect of 2026-12-08: WalkAnimMoveSpeed x 6 on a model scaled x 6.
        wrong = thor().model_copy(update={"walk_speed": 1.8671 * 6})
        self.assertAlmostEqual(thor().rate(11.25) / wrong.rate(11.25), 6.0)


class LandingTest(unittest.TestCase):
    def test_a_landing_is_a_dust_at_a_new_place(self) -> None:
        seen = [(3, (1.0, 1.0)), (4, (1.0, 1.0)), (5, (1.0, 1.0)), (6, (4.0, 1.0)), (7, (4.0, 1.0))]
        self.assertEqual(landing_ticks(seen), [3, 6])

    def test_a_dust_that_comes_back_at_the_same_place_is_a_landing(self) -> None:
        self.assertEqual(landing_ticks([(3, (1.0, 1.0)), (4, (1.0, 1.0)), (9, (1.0, 1.0))]), [3, 9])

    def test_a_dust_that_stays_is_one_landing(self) -> None:
        # Negative: the same place read a little off is not a second landing.
        self.assertEqual(landing_ticks([(3, (1.0, 1.0)), (4, (1.01, 0.99)), (5, (1.0, 1.0))]), [3])
        self.assertEqual(landing_ticks([]), [])

    def test_a_dust_already_there_at_the_first_tick_is_no_landing(self) -> None:
        # Negative: it landed before the sampling began, at a time not known.
        seen = [(1, (1.0, 1.0)), (2, (1.0, 1.0)), (9, (4.0, 1.0)), (17, (7.0, 1.0))]
        self.assertEqual(landing_ticks(seen), [9, 17])
        # It still holds its place: the same dust seen on is not a landing at tick 2.
        self.assertEqual(landing_ticks([(1, (1.0, 1.0)), (2, (1.0, 1.0))]), [])
        # A dust first seen at the second tick landed while sampled.
        self.assertEqual(landing_ticks([(2, (1.0, 1.0)), (3, (1.0, 1.0))]), [2])
        self.assertEqual(landing_ticks([(5, (1.0, 1.0)), (6, (1.0, 1.0))], first=5), [])

    def test_the_interval_is_the_mean_between_landings(self) -> None:
        self.assertEqual(interval([2, 10, 18]), Interval(seconds=8 * TICK_S, ticks=16))
        # Negative: one landing gives no interval.
        self.assertIsNone(interval([5]))
        self.assertIsNone(interval([]))


class StepsTest(unittest.TestCase):
    def test_feet_at_the_law_pace_pass(self) -> None:
        # Thor x6 at 11.25: rate 2.009, a 2 s clip every 0.996 s: 8 ticks.
        self.assertEqual(failed(11.25, thor(), 2.0, [1, 1], [[2, 10, 18, 26], [6, 14, 22]]), [])

    def test_two_landings_a_clip_come_twice_as_often(self) -> None:
        self.assertEqual(failed(11.25, thor(), 2.0, [2, 2], [[2, 6, 10, 14], [4, 8, 12]]), [])

    def test_feet_at_a_sixth_of_the_pace_fail(self) -> None:
        # Negative: run crushtest/20261208-174406, one landing of one foot in 30 ticks.
        self.assertEqual(failed(11.25, thor(), 2.0, [1, 1], [[], [21]]), [NAME])
        # Negative: both feet land, six times too far apart.
        self.assertEqual(failed(11.25, thor(), 2.0, [1, 1], [[2, 50], [26, 74]]), [NAME])

    def test_one_foot_off_the_pace_fails(self) -> None:
        # Negative.
        self.assertEqual(failed(11.25, thor(), 2.0, [1, 1], [[2, 10, 18], [6, 18, 30]]), [NAME])

    def test_nothing_to_hold_it_to_fails(self) -> None:
        # Negative: no pace, no clip length, no speed.
        self.assertEqual(failed(11.25, None, 2.0, [1], [[2, 10]]), [NAME])
        self.assertEqual(failed(11.25, thor(), 0.0, [1], [[2, 10]]), [NAME])
        self.assertEqual(failed(0.0, thor(), 2.0, [1], [[2, 10]]), [NAME])

    def test_one_tick_of_the_span_is_allowed(self) -> None:
        self.assertTrue(step_ok(Interval(seconds=9 * TICK_S, ticks=9), 8 * TICK_S))
        # Negative: over a long span the same reading is off the pace.
        far = (1 + PACE_TOLERANCE) * 1.1
        self.assertFalse(step_ok(Interval(seconds=far, ticks=400), 1.0))


class TicksWantedTest(unittest.TestCase):
    """How long a walker is sampled: three landings of its slowest foot."""

    def test_a_large_unit_at_stock_speed_is_sampled_longer(self) -> None:
        # Thor x6 at its stock 1.875 (R-USC-43): rate 0.335, a foot every 5.97 s, 17.9 s for three.
        self.assertEqual(ticks_wanted(thor(), 2.0, [1, 1], 1.875), 144)
        # Two landings a clip: half as long.
        self.assertEqual(ticks_wanted(thor(), 2.0, [2, 2], 1.875), 72)
        # The slowest foot counts.
        self.assertEqual(ticks_wanted(thor(), 2.0, [2, 1], 1.875), 144)

    def test_a_quick_stepper_keeps_the_least(self) -> None:
        # Negative: scaled with its speed the Thor lands a foot every second; 3 s are less than the 6 s.
        self.assertEqual(ticks_wanted(thor(), 2.0, [1, 1], 11.25), TICKS_LEAST)

    def test_it_is_capped(self) -> None:
        self.assertEqual(ticks_wanted(thor(), 2.0, [1, 1], 0.1), TICKS_MOST)

    def test_nothing_to_work_it_out_from_gives_the_least(self) -> None:
        # Negative: no pace, no clip, no feet, a foot that never lands, no speed.
        self.assertEqual(ticks_wanted(None, 2.0, [1], 1.875), TICKS_LEAST)
        self.assertEqual(ticks_wanted(thor(), 0.0, [1], 1.875), TICKS_LEAST)
        self.assertEqual(ticks_wanted(thor(), 2.0, [], 1.875), TICKS_LEAST)
        self.assertEqual(ticks_wanted(thor(), 2.0, [1, 0], 1.875), TICKS_LEAST)
        self.assertEqual(ticks_wanted(thor(), 2.0, [1], 0.0), TICKS_LEAST)

    def test_the_built_maps_ground_units_have_their_speed(self) -> None:
        got = speeds(built_path(), ["Thor", "VikingAssault", "Nobody"])
        self.assertEqual(got["Thor"], 3.75)  # the largest: twice stock 1.875 (operator 2026-12-09)
        self.assertEqual(got["VikingAssault"], 2.25)  # stock
        # Negative: a unit that is not in the data has no speed.
        self.assertEqual(got["Nobody"], 0.0)


class BuiltMapTest(unittest.TestCase):
    """The pace inputs of the footfall rows, read from the stock data and the built map."""

    def setUp(self) -> None:
        actors = sorted({spec.actor_ids[0] for spec in FOOTFALL_UNITS})
        self.found = paces(built_path(), actors)

    def test_every_row_has_a_pace_and_a_real_model(self) -> None:
        for actor, got in self.found.items():
            assert got is not None, actor
            # Negative: no token left in the model id (run crushtest/20261208-183111
            # read `##unitName##` and took every model scale for 1).
            self.assertNotIn("#", got.model, actor)
            self.assertGreater(got.walk_speed, 0.0, actor)

    def test_the_model_scales_are_read(self) -> None:
        goliath, queen = self.found["Goliath"], self.found["Queen"]
        assert goliath is not None
        assert queen is not None
        # Stock Goliath model 0.65; the map's hand 1.4 is gone (its x2.15 is the actor's, unit_patches.toml).
        self.assertEqual((goliath.model_low, goliath.model_high), (0.65, 0.65))
        self.assertAlmostEqual(goliath.actor_scale, 2.15)
        # Stock QueenBase: 0.8. It fits run crushtest/20261208-174406 (LawTest).
        self.assertEqual((queen.model_low, queen.model_high), (0.8, 0.8))

    def test_the_tool_wrote_no_walk_pace(self) -> None:
        # R-USC-44: a scaled actor reads the stock value. Thor stock 1.8671, scale 6.
        thor_now = self.found["Thor"]
        assert thor_now is not None
        self.assertEqual((thor_now.walk_speed, thor_now.actor_scale), (1.8671, 6.0))

    def test_the_probe_reads_no_clip_clock(self) -> None:
        # Negative: AnimLengthQueryByProps on the engine's walk raised a script
        # error and failed run crushtest/20261208-183111.
        source = (crushtest.ROOT / "scripts" / "testkit" / "galaxy" / "crushtest.galaxy").read_text(encoding="utf-8")
        self.assertNotIn("AnimLength", source)


if __name__ == "__main__":
    unittest.main()
