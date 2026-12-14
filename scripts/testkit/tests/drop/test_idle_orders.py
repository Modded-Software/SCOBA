"""Host tests for the idle-unit supervisor (systems/idle/idle_orders, operator
2026-12-11): the wiring and constants, and the `idle` group checks of the
herodrop profile on rows a correct game banks and on each fault."""

from __future__ import annotations

import unittest

from project_root import project_root
from testkit import galaxy_source
from testkit.bank import BankSection
from testkit.profiles import herodrop
from testkit.profiles.herodrop_parts.herodrop_idle import check_idle
from testkit.tests.upgrades.checkrun import failed, run

ROOT = project_root()
APP = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app"
TICK = 1.0  # c_IDLE_ORDERS_TICK, game seconds


def advance_rows() -> BankSection:
    return {
        "t0Order": "none",
        "stepOrder": "attack",
        "stepDelta": 1,
        "scanned": 1,
        "m2t0Order": "none",
        "m2tickOrder": "attack",
        "tickOrder": "attack",
        "m2moved100": 150,
        "idleOrders": 2,
    }


def skip_rows() -> BankSection:
    return {
        "medicListed": True,
        "squadListed": True,
        "busy0": "move",
        "busy1": "move",
        "medic0": "none",
        "medic1": "none",
        "squad0": "none",
        "squad1": "none",
        "hero0": "none",
        "hero1": "none",
        "delta": 0,
    }


def data() -> dict[str, BankSection]:
    return {"idle_advance": advance_rows(), "idle_skip": skip_rows()}


class GroupTests(unittest.TestCase):
    def test_correct_rows_pass(self) -> None:
        self.assertEqual(failed(run(check_idle, data())), [])

    def test_the_profile_has_the_group(self) -> None:
        self.assertIn("idle", herodrop.GROUPS)

    def test_an_idle_unit_that_gets_no_order_fails(self) -> None:
        d = data()
        d["idle_advance"]["stepOrder"] = "none"
        self.assertIn("stepOrder", failed(run(check_idle, d)))

    def test_a_real_tick_that_orders_nothing_fails(self) -> None:
        d = data()
        d["idle_advance"]["m2tickOrder"] = "none"
        self.assertIn("m2tickOrder", failed(run(check_idle, d)))

    def test_a_busy_unit_that_is_retasked_fails(self) -> None:
        d = data()
        d["idle_skip"]["busy1"] = "attack"
        self.assertIn("busy1", failed(run(check_idle, d)))

    def test_a_wave_medic_that_gets_an_order_fails(self) -> None:
        d = data()
        d["idle_skip"]["medic1"] = "attack"
        self.assertIn("medic1", failed(run(check_idle, d)))

    def test_a_squad_unit_that_gets_an_order_fails(self) -> None:
        d = data()
        d["idle_skip"]["squad1"] = "attack"
        self.assertIn("squad1", failed(run(check_idle, d)))

    def test_any_advance_order_in_the_skip_scene_fails(self) -> None:
        d = data()
        d["idle_skip"]["delta"] = 1
        self.assertIn("delta", failed(run(check_idle, d)))


class SourceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.module = galaxy_source.read(APP / "systems" / "idle" / "idle_orders.galaxy")

    def test_the_tick_is_one_game_second(self) -> None:
        self.assertEqual(float(galaxy_source.constant(self.module, "fixed", "c_IDLE_ORDERS_TICK")), TICK)
        self.assertIn("TriggerAddEventTimePeriodic(gt_IdleOrdersTick, c_IDLE_ORDERS_TICK, c_timeGame);", self.module)

    def test_included_after_lanegates_and_squad_and_started(self) -> None:
        main = galaxy_source.read(APP / "main.galaxy")
        idle = main.index('include "scripts/app/systems/idle/idle_orders"')
        # Galaxy needs a declaration before use: gf_GateFromX (lanegates) and
        # gf_SquadInList / gf_SquadHired (squad) must come first.
        self.assertLess(main.index('include "scripts/app/systems/lanegates"'), idle)
        self.assertLess(main.index('include "scripts/app/systems/squad/squad"'), idle)
        self.assertIn("    gt_IdleOrdersTick_Init();\n", main)

    def test_the_tick_scans_every_seat(self) -> None:
        tick = galaxy_source.body(self.module, "void gf_IdleOrdersTickAll (")
        self.assertIn("c_ROSTER_LANES", tick)
        self.assertIn("gf_IdleOrdersStep(gf_RosterSeat(lv_lane));", tick)

    def test_units_with_their_own_behavior_are_skipped(self) -> None:
        step = galaxy_source.body(self.module, "void gf_IdleOrdersStep (")
        for name in (
            "gf_GateControlled",
            "gf_WaveMedicIs",
            "gf_AirCreepIs",
            "gf_BaseAiUnitIsAi",
            "gf_HireIsHired",
            "gf_SquadInList",
        ):
            self.assertIn(name, step)

    def test_only_an_idle_unit_is_ordered(self) -> None:
        step = galaxy_source.body(self.module, "void gf_IdleOrdersStep (")
        self.assertIn("if (UnitOrderCount(lv_u) > 0) {", step)

    def test_the_order_is_the_lane_advance(self) -> None:
        step = galaxy_source.body(self.module, "void gf_IdleOrdersStep (")
        # The roster lane (1..6) is mapped to its gate lane (1..3) first, so
        # the gate lookup stays in bounds (the lane-gates overflow fix).
        self.assertIn("lv_lane = gf_GateLaneOf(gf_RosterLaneOf(lp_player));", step)
        self.assertIn("gf_GateFromX(lv_u, lv_lane);", step)


if __name__ == "__main__":
    unittest.main()
