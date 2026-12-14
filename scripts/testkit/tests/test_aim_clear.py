"""Host tests for the line-of-fire clear (systems/aim_clear, operator
2026-12-11): the wiring and constants, and the `clear` group checks of the
tps profile on rows a correct game banks and on each fault."""

from __future__ import annotations

import unittest
from pathlib import Path

from testkit import galaxy_source
from testkit.bank import BankSection
from testkit.profiles import tps
from testkit.profiles.tps_parts.tps_clear import CORRIDOR, STEP, check_clear
from testkit.tests.upgrades.checkrun import failed, run, tagged

ROOT = Path(__file__).resolve().parents[3]
APP = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app"


def case_rows(side: int, p1: int) -> BankSection:
    return tagged(
        {
            "t0": {"Perp100": 30, "Order": "none", "Side": 0, "Steps": 0, "LastIsAlly": False, "Lat100": 0},
            "tcall": {"Perp100": 30, "Order": "move", "Side": side, "Steps": 1, "LastIsAlly": True, "Lat100": 0},
            "t1": {"Perp100": p1, "Order": "move", "Side": side, "Steps": 1, "LastIsAlly": True, "Lat100": 0},
        },
        angle=0,
        tries=1,
    )


def live_rows() -> BankSection:
    return {
        "angle": 0,
        "tries": 1,
        "t0Perp100": 30,
        "t1Perp100": 280,
        "t0OffPerp100": 300,
        "t1OffPerp100": 300,
        "t0Steps": 0,
        "t1Steps": 4,
        "offLastIsAlly": False,
    }


def fire_rows() -> BankSection:
    return {
        "perp0_100": 0,
        "perp1_100": -250,
        "steps0": 0,
        "steps1": 3,
        "allyAlive": True,
        "aimActive": True,
        "tpsPressed": True,
        "crossType": "Marine",
    }


def resume_rows() -> BankSection:
    return tagged(
        {
            "t0": {"Perp100": 30, "Order": "attack", "Orders": 1, "Side": 0, "Steps": 0},
            "tcall": {"Perp100": 30, "Order": "move", "Orders": 2, "Side": 1, "Steps": 1},
            "t1": {"Perp100": 280, "Order": "attack", "Orders": 1, "Side": 1, "Steps": 1},
        },
        angle=0,
        tries=1,
    )


def data() -> dict[str, BankSection]:
    return {
        "clear_left": case_rows(-1, -220),
        "clear_right": case_rows(1, 280),
        "clear_still": case_rows(1, 280),
        "clear_live": live_rows(),
        "clear_fire": fire_rows(),
        "clear_resume": resume_rows(),
    }


class GroupTests(unittest.TestCase):
    def test_correct_rows_pass(self) -> None:
        checks = run(check_clear, data())
        self.assertEqual(failed(checks), [])

    def test_the_profile_has_the_group(self) -> None:
        self.assertIn("clear", tps.GROUPS)
        self.assertIn("tpsclear", tps.HARNESS)

    def test_a_wrong_side_fails(self) -> None:
        d = data()
        d["clear_left"]["tcallSide"] = 1
        self.assertIn("tcallSide", failed(run(check_clear, d)))

    def test_a_friendly_that_does_not_move_fails(self) -> None:
        d = data()
        d["clear_left"]["t1Perp100"] = 30
        self.assertIn("t0->t1Perp100", failed(run(check_clear, d)))

    def test_a_scene_with_no_open_ground_fails(self) -> None:
        d = data()
        d["clear_left"]["tries"] = 0
        self.assertIn("tries", failed(run(check_clear, d)))

    def test_an_off_line_friendly_that_moves_fails(self) -> None:
        d = data()
        d["clear_live"]["t1OffPerp100"] = 600
        self.assertIn("off-line friendly stays", failed(run(check_clear, d)))

    def test_an_in_line_friendly_that_stays_fails(self) -> None:
        d = data()
        d["clear_live"]["t1Perp100"] = 30
        self.assertIn("in-line friendly clears the corridor", failed(run(check_clear, d)))

    def test_a_real_shot_that_does_not_sidestep_fails(self) -> None:
        d = data()
        d["clear_fire"]["perp1_100"] = 0
        d["clear_fire"]["steps1"] = 0
        got = failed(run(check_clear, d))
        self.assertIn("fire sidesteps the friendly", got)
        self.assertIn("friendly clears the aim line", got)

    def test_a_friendly_that_forgets_its_order_fails(self) -> None:
        d = data()
        d["clear_resume"]["t1Order"] = "none"
        d["clear_resume"]["tcallOrders"] = 1
        got = failed(run(check_clear, d))
        self.assertIn("t1Order", got)
        self.assertIn("tcallOrders", got)


class SourceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.module = galaxy_source.read(APP / "systems" / "targeting" / "aim_clear.galaxy")

    def test_constants_match_the_checks(self) -> None:
        self.assertEqual(float(galaxy_source.constant(self.module, "fixed", "c_AIM_CLEAR_STEP")), STEP)
        self.assertEqual(float(galaxy_source.constant(self.module, "fixed", "c_AIM_CLEAR_CORRIDOR")), CORRIDOR)

    def test_included_after_aim_shooting_and_started(self) -> None:
        main = galaxy_source.read(APP / "main.galaxy")
        self.assertLess(
            main.index('include "scripts/app/systems/aim_shooting"'),
            main.index('include "scripts/app/systems/targeting/aim_clear"'),
        )
        self.assertIn("    gt_AimClearTick_Init();\n", main)

    def test_firing_needs_the_fire_button_or_an_attack_order(self) -> None:
        firing = galaxy_source.body(self.module, "bool gf_AimClearFiring (")
        self.assertIn("gv_tpsPressed[lp_player]", firing)
        self.assertIn('UnitOrderHasAbil(lv_hero, "attack")', firing)
        # The gate no longer needs the UI target: shooting a friendly never
        # sets it (operator 2026-12-11).
        self.assertNotIn("gv_unitTarget", firing)

    def test_the_line_of_fire_comes_from_the_aim_not_the_ui_target(self) -> None:
        target = galaxy_source.body(self.module, "unit gf_AimClearTarget (")
        self.assertIn("gf_AimUnitAtCrosshair(lp_player, false)", target)
        self.assertIn("gv_tpsShotTarget[lp_player]", target)
        self.assertIn("gf_TpsProxyPlace(lp_player)", target)
        step = galaxy_source.body(self.module, "void gf_AimClearStep (")
        self.assertIn("lv_target = gf_AimClearTarget(lp_player);", step)

    def test_the_side_is_opposite_the_hero_lateral_movement(self) -> None:
        step = galaxy_source.body(self.module, "void gf_AimClearStep (")
        # The left normal of the aim vector, and the hero's speed along it.
        self.assertIn("lv_nx = 0.0 - lv_uy;", step)
        self.assertIn("lv_lat = lv_vx * lv_nx + lv_vy * lv_ny;", step)
        # A moving hero: the side opposite its lateral speed.
        self.assertIn("if (AbsF(lv_lat) > c_AIM_CLEAR_VEL_EPS) {", step)
        self.assertIn("lv_side = -1;", step)
        # A still hero: the friendly's own side.
        self.assertIn("if (lv_perp < 0.0) {", step)

    def test_only_friendlies_in_the_corridor_sidestep(self) -> None:
        step = galaxy_source.body(self.module, "void gf_AimClearStep (")
        self.assertIn("lv_along < 0.0 || lv_along > lv_len || AbsF(lv_perp) > c_AIM_CLEAR_CORRIDOR", step)
        self.assertIn("c_targetFilterStructure", step)
        self.assertIn("c_targetFilterAir", step)
        self.assertIn("if (lv_f == lv_hero) {", step)
        # A sidestep is a move order, off the aim vector by the step.
        self.assertIn('OrderTargetingPoint(AbilityCommand("move", 0), lv_dest)', step)
        self.assertIn("c_AIM_CLEAR_STEP", step)

    def test_an_impassable_sidestep_tries_the_other_side(self) -> None:
        step = galaxy_source.body(self.module, "void gf_AimClearStep (")
        self.assertIn("if (!PointPathingPassable(lv_dest)) {", step)
        self.assertIn("lv_side = 0 - lv_side;", step)

    def test_the_sidestep_keeps_the_units_order(self) -> None:
        step = galaxy_source.body(self.module, "void gf_AimClearStep (")
        # The order before the sidestep is captured and queued after it.
        self.assertIn("lv_prev = UnitOrder(lv_f, 0);", step)
        self.assertIn("UnitIssueOrder(lv_f, lv_prev, c_orderQueueAddToEnd);", step)
        # A unit already on the sidestep move is left to finish.
        self.assertIn('if (lv_abil == "move") {', step)

    def test_no_unit_group_loop(self) -> None:
        code = [line.split("//")[0] for line in self.module.splitlines()]
        self.assertFalse([line for line in code if "UnitGroupLoop" in line or "PickEachUnit" in line])


if __name__ == "__main__":
    unittest.main()
