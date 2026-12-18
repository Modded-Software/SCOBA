"""Host tests for the wave Medics (REQ-LANE-GATES 4): the `medic` group
checks of the herodrop profile on rows a correct game banks and on each
fault. The wiring, constants and heal data: test_wave_medic_source.py."""

from __future__ import annotations

import unittest

from testkit.bank import BankSection
from testkit.checks import Checks
from testkit.profiles import herodrop
from testkit.profiles.herodrop_parts import herodrop_medic as medic
from testkit.tests.upgrades.checkrun import SectionCase, failed, run, tagged


def snap(**edits: int | str | bool) -> BankSection:
    row: BankSection = {
        "Alive": True,
        "Order": "attack",
        "Home100": 3000,
        "Energy": 200,
        "Listed": 1,
        "Orders": 0,
        "HomeOrders": 0,
        "HurtFollows": 0,
        "Backs": 0,
        "HealOrders": 0,
        "PatrolMoves": 0,
        "TargetSwitches": 0,
    }
    row.update(edits)
    return row


def follow_rows() -> BankSection:
    return tagged(
        {
            "t0": {**snap(), "MarineDist100": 900, "MarineLife10": 450, "MarineLast": False},
            "t1": {**snap(Orders=9, PatrolMoves=2), "MarineDist100": 700, "MarineLife10": 450, "MarineLast": True},
        },
        friends0=0,
        lane=1,
        t0Ahead100=0,
        t1Ahead100=650,
        openTries=1,
        spotPassable=True,
    )


def hurt_rows() -> BankSection:
    def friends(whole: int, hurt: int, hurt_life: int, last: bool) -> BankSection:
        return {
            "WholeDist100": whole,
            "WholeLife10": 450,
            "HurtDist100": hurt,
            "HurtLife10": hurt_life,
            "HurtLast": last,
        }

    return tagged(
        {
            "t0": {**snap(), **friends(100, 700, 135, False)},
            "t1": {
                **snap(Orders=10, HurtFollows=10, HealOrders=2, TargetSwitches=1, Energy=185),
                **friends(800, 260, 400, True),
            },
        },
        friends0=0,
        hasWaveHeal=True,
        waveHealAuto=True,
        hasHeal=False,
    )


def alone_rows() -> BankSection:
    return tagged(
        {
            "t0": snap(Order="none", Home100=3000),
            "t1": snap(Order="move", Home100=2400, HomeOrders=1),
            "dead": snap(Alive=False, Listed=0, HomeOrders=1),
        },
        friends0=0,
        lane=1,
    )


def lane_rows() -> BankSection:
    return {
        "gateOrders": 1,
        "marineOrder": "attack",
        "medicOrder": "none",
        "medicListed": True,
        "marineListed": False,
        "toshHeal": True,
        "toshHealAuto": False,
        "toshWaveHeal": False,
    }


def back_rows() -> BankSection:
    steps: BankSection = {f"s{i}MedicEnemy100": 1200 - i * 30 for i in range(1, 6)}
    steps.update({f"s{i}Order": "move" for i in range(1, 6)})
    return tagged(
        {
            "t0": {**snap(), "MedicEnemy100": 1200, "MarineEnemy100": 800, "MedicMarine100": 900},
            "t1": {**snap(Orders=5, Backs=5), "MedicEnemy100": 1050, "MarineEnemy100": 800, "MedicMarine100": 250},
        },
        friends0=0,
        t0MedicEnemy100=1200,
        t0MarineEnemy100=800,
        **steps,
    )


def avoid_rows() -> BankSection:
    steps: BankSection = {}
    for i in range(1, 7):
        steps[f"s{i}MedicEnemy100"] = 1200 - i * 90
        steps[f"s{i}Life10"] = 135 + i * 45
        steps[f"s{i}Energy"] = 200 - i * 3
        steps[f"s{i}Order"] = "attack"
    return tagged(
        {
            "t0": {**snap(), "MedicEnemy100": 1200, "Life10": 135, "Energy": 200},
            "t1": {**snap(Orders=6, Backs=6, Energy=182), "MedicEnemy100": 660, "Life10": 405, "Energy": 182},
        },
        friends0=0,
        t0Life10=135,
        t0Energy=200,
        **steps,
    )


def spread_rows() -> BankSection:
    steps: BankSection = {}
    for i in range(1, 7):
        steps[f"s{i}M1A100"] = 500 - i * 40
        steps[f"s{i}M1B100"] = 700 + i * 25
        steps[f"s{i}M2A100"] = 700 + i * 25
        steps[f"s{i}M2B100"] = 500 - i * 40
    return {
        "friends0": 0,
        "t0ALife10": 135,
        "t0BLife10": 180,
        "t1M1A100": 260,
        "t1M1B100": 850,
        "t1M2A100": 850,
        "t1M2B100": 260,
        "t1ALife10": 400,
        "t1BLife10": 400,
        "t1M1M2100": 600,
        **steps,
    }


class FollowTests(SectionCase):
    section = medic.FOLLOW

    def check(self, checks: Checks) -> None:
        medic.check_follow(checks)

    def rows(self) -> BankSection:
        return follow_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(8)

    def test_a_medic_that_stays_ahead_fails(self) -> None:
        got = self.fails(t1Ahead100=0, t1MarineDist100=2000)
        self.assertIn("t1Ahead100", got)
        self.assertIn("t1MarineDist100", got)

    def test_a_medic_that_goes_home_with_a_friend_near_fails(self) -> None:
        self.assertEqual(self.fails(t1HomeOrders=3), ["t0->t1HomeOrders"])

    def test_a_scene_with_another_friend_fails(self) -> None:
        self.assertEqual(self.fails(friends0=1), ["friends0"])

    def test_a_scene_off_open_ground_fails(self) -> None:
        self.assertEqual(self.fails(openTries=0, spotPassable=False), ["openTries", "spotPassable"])


class HurtTests(SectionCase):
    section = medic.HURT

    def check(self, checks: Checks) -> None:
        medic.check_hurt(checks)

    def rows(self) -> BankSection:
        return hurt_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(11)

    def test_no_heal_fails(self) -> None:
        self.assertEqual(self.fails(t1HurtLife10=135), ["t0->t1HurtLife10"])

    def test_a_medic_at_the_whole_marine_fails(self) -> None:
        got = self.fails(t1HurtDist100=800, t1HurtLast=False, t1HurtFollows=0)
        self.assertEqual(got, ["t1HurtDist100", "t1HurtLast", "t0->t1HurtFollows"])

    def test_the_whole_marine_changing_fails(self) -> None:
        self.assertEqual(self.fails(t1WholeLife10=300), ["t0->t1WholeLife10"])

    def test_no_autocast_heal_fails(self) -> None:
        # The run before MedivacHeal: the hero `heal`, autocast off, no energy spent.
        got = self.fails(hasWaveHeal=False, waveHealAuto=False, hasHeal=True, t1Energy=200)
        self.assertEqual(got, ["hasWaveHeal", "waveHealAuto", "t0->t1Energy", "hasHeal"])


def cast_rows() -> BankSection:
    return {"issued": True, "t0Life10": 168, "t1Life10": 420, "t0Energy": 200, "t1Energy": 192}


class CastTests(SectionCase):
    section = medic.CAST

    def check(self, checks: Checks) -> None:
        medic.check_cast(checks)

    def rows(self) -> BankSection:
        return cast_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(3)

    def test_a_heal_that_heals_nothing_fails(self) -> None:
        # Run 20261210-031159: the order ran, life and energy stayed.
        self.assertEqual(self.fails(t1Life10=168, t1Energy=200), ["t0->t1Life10", "t0->t1Energy"])

    def test_a_refused_order_fails(self) -> None:
        self.assertEqual(self.fails(issued=False), ["issued"])


class AloneTests(SectionCase):
    section = medic.ALONE

    def check(self, checks: Checks) -> None:
        medic.check_alone(checks)

    def rows(self) -> BankSection:
        return alone_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(9)

    def test_a_medic_that_walks_on_fails(self) -> None:
        got = self.fails(t1Order="attack", t1Home100=3500)
        self.assertIn("t1Order", got)
        self.assertIn("t0->t1 closer to home", got)

    def test_a_follow_order_with_no_friend_fails(self) -> None:
        self.assertEqual(self.fails(t1Orders=2), ["t0->t1Orders"])

    def test_a_dead_medic_kept_on_the_list_fails(self) -> None:
        self.assertEqual(self.fails(deadListed=1), ["deadListed"])


class LaneTests(SectionCase):
    section = medic.LANE

    def check(self, checks: Checks) -> None:
        medic.check_lane(checks)

    def rows(self) -> BankSection:
        return lane_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(5)

    def test_a_lane_order_on_the_medic_fails(self) -> None:
        got = self.fails(medicOrder="attack", gateOrders=2)
        self.assertEqual(got, ["medicOrder no lane order", "gateOrders"])
        self.assertEqual(self.fails(medicOrder="move"), ["medicOrder no lane order"])

    def test_a_heal_order_is_no_lane_order(self) -> None:
        self.assertEqual(self.fails(medicOrder="MedivacHeal"), [])

    def test_a_medic_off_the_list_fails(self) -> None:
        self.assertEqual(self.fails(medicListed=False), ["medicListed"])

    def test_a_changed_hero_heal_fails(self) -> None:
        got = self.fails(toshHeal=False, toshHealAuto=True, toshWaveHeal=True)
        self.assertEqual(got, ["toshHeal", "toshHealAuto", "toshWaveHeal"])


class BackTests(SectionCase):
    section = medic.BACK

    def check(self, checks: Checks) -> None:
        medic.check_back(checks)

    def rows(self) -> BankSection:
        return back_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(6)

    def test_a_medic_in_front_of_the_marine_fails(self) -> None:
        # Closer to the enemy than the Marine: in the line of fire.
        self.assertEqual(self.fails(t1MedicEnemy100=700), ["t1 medic behind marine relative to enemy"])

    def test_no_enemy_aware_back_fails(self) -> None:
        self.assertEqual(self.fails(t1Backs=0), ["t0->t1Backs"])


class AvoidTests(SectionCase):
    section = medic.AVOID

    def check(self, checks: Checks) -> None:
        medic.check_avoid(checks)

    def rows(self) -> BankSection:
        return avoid_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(10)

    def test_a_medic_that_closes_on_the_enemy_fails(self) -> None:
        got = self.fails(s3MedicEnemy100=400)
        self.assertIn("s3MedicEnemy100", got)

    def test_no_heal_while_safe_fails(self) -> None:
        got = self.fails(t1Life10=135, t1Energy=200)
        self.assertEqual(got, ["t0->t1Life10", "t0->t1Energy"])


class SpreadTests(SectionCase):
    section = medic.SPREAD

    def check(self, checks: Checks) -> None:
        medic.check_spread(checks)

    def rows(self) -> BankSection:
        return spread_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(8)

    def test_both_medics_on_one_marine_fails(self) -> None:
        got = self.fails(t1M2A100=260, t1M2B100=850, t1M1M2100=100)
        self.assertIn("t1 medic2 by marine B", got)
        self.assertIn("t1M1M2100", got)

    def test_a_marine_left_unhealed_fails(self) -> None:
        self.assertEqual(self.fails(t1BLife10=180), ["t0->t1BLife10"])


def far_rows() -> BankSection:
    def friends(whole: int, hurt: int, hurt_life: int, last: bool) -> BankSection:
        return {
            "WholeDist100": whole,
            "WholeLife10": 450,
            "HurtDist100": hurt,
            "HurtLife10": hurt_life,
            "HurtLast": last,
        }

    return tagged(
        {
            "t0": {**snap(), **friends(300, 1200, 135, False)},
            "t1": {**snap(Orders=8, HurtFollows=12, HealOrders=1, TargetSwitches=1), **friends(900, 300, 400, True)},
        }
    )


def leash_rows() -> BankSection:
    return tagged(
        {
            "t0": {**snap(), "HurtDist100": 4000, "HurtLife10": 135, "HurtLast": False},
            "t1": {**snap(), "HurtDist100": 4000, "HurtLife10": 135, "HurtLast": False, "AnchorDist100": 700},
        }
    )


def start_rows() -> BankSection:
    return tagged(
        {
            "t0": {**snap(), "HurtDist100": 200, "HurtLife10": 135, "HurtLast": False},
            "t1": {
                **snap(Orders=4, HurtFollows=10, HealOrders=1, Energy=190),
                "HurtDist100": 250,
                "HurtLife10": 400,
                "HurtLast": True,
            },
        }
    )


class FarTests(SectionCase):
    section = medic.FAR

    def check(self, checks: Checks) -> None:
        medic.check_far(checks)

    def rows(self) -> BankSection:
        return far_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(5)

    def test_staying_by_the_whole_marine_fails(self) -> None:
        got = self.fails(t1HurtDist100=1000, t1HurtLast=False, t1HurtLife10=135)
        self.assertIn("t1HurtDist100", got)
        self.assertIn("t1HurtLast", got)
        self.assertIn("t0->t1HurtLife10", got)

    def test_healing_the_whole_marine_fails(self) -> None:
        self.assertEqual(self.fails(t1WholeLife10=400), ["t0->t1WholeLife10"])


class LeashTests(SectionCase):
    section = medic.LEASH

    def check(self, checks: Checks) -> None:
        medic.check_leash(checks)

    def rows(self) -> BankSection:
        return leash_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(3)

    def test_chasing_past_32_fails(self) -> None:
        got = self.fails(t1AnchorDist100=2000, t1HurtLife10=400, t1HurtFollows=3)
        self.assertIn("t1AnchorDist100", got)
        self.assertIn("t0->t1HurtLife10", got)
        self.assertIn("t0->t1HurtFollows", got)


class StartTests(SectionCase):
    section = medic.START

    def check(self, checks: Checks) -> None:
        medic.check_start(checks)

    def rows(self) -> BankSection:
        return start_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(4)

    def test_following_only_the_hero_fails(self) -> None:
        got = self.fails(t1HurtLife10=135, t1HealOrders=0, t1Energy=200, t1HurtDist100=800)
        self.assertIn("t0->t1HurtLife10", got)
        self.assertIn("t0->t1HealOrders", got)
        self.assertIn("t0->t1Energy", got)
        self.assertIn("t1HurtDist100", got)


class GroupTests(unittest.TestCase):
    def test_the_group_runs_every_scenario(self) -> None:
        data = {
            medic.FOLLOW: follow_rows(),
            medic.HURT: hurt_rows(),
            medic.CAST: cast_rows(),
            medic.ALONE: alone_rows(),
            medic.LANE: lane_rows(),
            medic.BACK: back_rows(),
            medic.AVOID: avoid_rows(),
            medic.SPREAD: spread_rows(),
            medic.FAR: far_rows(),
            medic.LEASH: leash_rows(),
            medic.START: start_rows(),
        }
        checks = run(medic.check_medic, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row.section for row in checks.results}, set(data))

    def test_the_profile_has_the_group(self) -> None:
        self.assertIn("medic", herodrop.GROUPS)


if __name__ == "__main__":
    unittest.main()
