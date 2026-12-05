"""Host tests for the upgrades profile, group `dash`: its checks pass on the
rows a correct game banks and fail on each fault (R-UPG-13, 50 to 55)."""

from __future__ import annotations

import re
import unittest

from testkit import galaxy_source
from testkit.bank import BankSection
from testkit.checks import Checks
from testkit.profiles.upgrades import spec as upgrades
from testkit.profiles.upgrades import upgrades_dash as dash
from testkit.profiles.upgrades.upgrades_base import COMMANDER, OTHER_BODY
from testkit.tests.upgrades.checkrun import SectionCase, failed, run, tagged

HARNESS = upgrades.HARNESS / "upgrades" / "upgrades_dash.galaxy"
MAP_DASH = upgrades.ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "systems" / "upgrades" / "dash.galaxy"


def dashed(way: int, starts: int = 1, refused: int = 0, legs: bool = True, high: int = 0) -> BankSection:
    """One watched dash that ran its whole way."""
    return {
        "OnAtOnce": True,
        "LowerAtOnce": legs,
        "Starts": starts,
        "Refused": refused,
        "Blocked": 0,
        "Steps": dash.STEPS,
        "LastDist100": way,
        "Moved100": way + 5,
        "Off100": 40,
        "OnLoops": 3,
        "OnEnd": False,
        "LowerEnd": False,
        "High100": high,
        "EndH100": 0,
        "Alive": True,
    }


def none(starts: int = 0, refused: int = 0) -> BankSection:
    """One watched double press that started no dash."""
    return {
        "OnAtOnce": False,
        "LowerAtOnce": False,
        "Starts": starts,
        "Refused": refused,
        "Blocked": 0,
        "Steps": 0,
        "LastDist100": -1,
        "Moved100": 6,
        "Off100": 0,
        "OnLoops": 0,
        "OnEnd": False,
        "LowerEnd": False,
        "High100": 0,
        "EndH100": 0,
        "Alive": True,
    }


def ranks_rows() -> BankSection:
    rows = {f"r{rank}": dashed(way) for rank, way in dash.DIST.items()}
    rows.update({tag: dashed(dash.DIST[1]) for tag in ("back", "left", "right")})
    return tagged(rows, anchorFree=True, time1000=250, **{f"want{rank}": way for rank, way in dash.DIST.items()})


def not_rows() -> BankSection:
    return tagged(
        {"single": none(), "slow": none(), "two": none(), "rank0": none(refused=1)}, heldStarts=0, heldRefused=0
    )


def cooldown_rows() -> BankSection:
    return tagged(
        {"a": dashed(dash.DIST[1]), "b": none(starts=1, refused=1), "c": dashed(dash.DIST[1], starts=2, refused=1)},
        cooldown1000=dash.COOLDOWN,
    )


def wall_rows() -> BankSection:
    wall = {**dashed(150), "OnAtOnce": False, "Blocked": 1, "Steps": 1, "Moved100": 150}
    return tagged(
        {"wall": wall, "open": dashed(dash.DIST[3])}, wallFreeBefore=True, wallMade=True, wallFree=False, toWall100=150
    )


def air_rows() -> BankSection:
    return tagged(
        {"air": dashed(dash.DIST[1], legs=False, high=55)},
        jumpOk=True,
        airborne=True,
        pressH100=48,
        jumpOwns=True,
        thumps=1,
        jumpPhase=0,
    )


def body_rows() -> BankSection:
    return tagged(
        {"k": none(refused=1)},
        onBefore=True,
        onAfter=False,
        lowerAfter=False,
        stepsAfter=1,
        stepsLater=1,
        kerriganMoved100=0,
        bodyType=OTHER_BODY,
        backType=COMMANDER,
    )


class DashRanksTests(SectionCase):
    section = "dash_ranks"

    def check(self, checks: Checks) -> None:
        dash.check_ranks(checks)

    def rows(self) -> BankSection:
        return ranks_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(70)

    def test_the_dash_keys_are_the_harness_keys(self) -> None:
        text = galaxy_source.read(HARNESS)
        keys = re.findall(r'lp_t \+ "(\w+)"', galaxy_source.body(text, "void gf_UgdWatch ("))
        keys += re.findall(r'lp_t \+ "(\w+)"', galaxy_source.body(text, "void gf_UgdBank ("))
        self.assertEqual(tuple(keys), dash.KEYS)
        self.assertEqual(set(dashed(400)), set(dash.KEYS))

    def test_the_values_are_the_maps(self) -> None:
        text = galaxy_source.read(MAP_DASH)
        for rank, way in dash.DIST.items():
            self.assertEqual(round(float(galaxy_source.constant(text, "fixed", f"c_DASH_DIST_{rank}")) * 100), way)
        self.assertEqual(round(float(galaxy_source.constant(text, "fixed", "c_DASH_COOLDOWN")) * 1000), dash.COOLDOWN)
        time = float(galaxy_source.constant(text, "fixed", "c_DASH_TIME"))
        tick = float(galaxy_source.constant(text, "fixed", "c_DASH_TICK"))
        self.assertEqual(round(time / tick), dash.STEPS)

    def test_a_double_press_with_no_dash_fails(self) -> None:
        got = self.fails(**{"r1" + key: value for key, value in none().items()})
        self.assertIn("r1Starts", got)
        self.assertIn("r1Moved100", got)

    def test_a_rank_that_goes_no_farther_fails(self) -> None:
        got = self.fails(r3Moved100=605, r3LastDist100=600)
        self.assertIn("r3Moved100", got)
        self.assertIn("rank 3 dashes farther than rank 2", got)

    def test_a_dash_the_wrong_way_fails(self) -> None:
        self.assertEqual(self.fails(leftOff100=-9000), ["leftOff100"])

    def test_a_dash_through_the_walk_fails(self) -> None:
        # R-UPG-51: the legs hold the air clip.
        self.assertEqual(self.fails(r2LowerAtOnce=False), ["r2LowerAtOnce"])

    def test_a_dash_that_never_ends_fails(self) -> None:
        self.assertEqual(self.fails(r1OnEnd=True, r1LowerEnd=True), ["r1OnEnd", "r1LowerEnd"])

    def test_a_dash_left_in_the_air_fails(self) -> None:
        self.assertEqual(self.fails(backEndH100=30), ["backEndH100"])


class DashNotTests(SectionCase):
    section = "dash_not"

    def check(self, checks: Checks) -> None:
        dash.check_not(checks)

    def rows(self) -> BankSection:
        return not_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(20)

    def test_one_press_that_dashes_fails(self) -> None:
        got = self.fails(**{"single" + key: value for key, value in dashed(800).items()})
        self.assertIn("singleStarts", got)
        self.assertIn("singleMoved100", got)

    def test_a_slow_double_press_that_dashes_fails(self) -> None:
        self.assertIn("slowStarts", self.fails(slowStarts=1))

    def test_a_held_key_that_dashes_fails(self) -> None:
        self.assertEqual(self.fails(heldStarts=1), ["heldStarts"])

    def test_two_keys_that_dash_fail(self) -> None:
        self.assertIn("twoOnAtOnce", self.fails(twoOnAtOnce=True))

    def test_a_dash_at_rank_zero_fails(self) -> None:
        got = self.fails(**{"rank0" + key: value for key, value in dashed(400).items()})
        self.assertIn("rank0Starts", got)
        self.assertIn("rank0Refused", got)


class DashCooldownTests(SectionCase):
    section = "dash_cooldown"

    def check(self, checks: Checks) -> None:
        dash.check_cooldown(checks)

    def rows(self) -> BankSection:
        return cooldown_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(25)

    def test_a_dash_inside_the_cooldown_fails(self) -> None:
        got = self.fails(**{"b" + key: value for key, value in dashed(400, starts=2).items()})
        self.assertIn("bStarts", got)
        self.assertIn("bMoved100", got)

    def test_no_dash_past_the_cooldown_fails(self) -> None:
        self.assertIn("cStarts", self.fails(**{"c" + key: value for key, value in none(1, 2).items()}))


class DashWallTests(SectionCase):
    section = "dash_wall"

    def check(self, checks: Checks) -> None:
        dash.check_wall(checks)

    def rows(self) -> BankSection:
        return wall_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(19)

    def test_a_dash_through_the_building_fails(self) -> None:
        got = self.fails(wallMoved100=800, wallBlocked=0)
        self.assertEqual(got, ["wallBlocked", "wallMoved100"])

    def test_a_dash_into_the_building_fails(self) -> None:
        self.assertEqual(self.fails(toWall100=60), ["toWall100"])

    def test_no_building_proves_nothing(self) -> None:
        self.assertEqual(self.fails(wallFree=True), ["wallFree"])
        self.assertEqual(self.fails(wallMade=False), ["wallMade"])

    def test_ground_that_was_never_free_proves_nothing(self) -> None:
        self.assertEqual(self.fails(wallFreeBefore=False), ["wallFreeBefore"])

    def test_a_short_dash_with_the_building_gone_fails(self) -> None:
        self.assertIn("openMoved100", self.fails(openMoved100=150))


class DashAirTests(SectionCase):
    section = "dash_air"

    def check(self, checks: Checks) -> None:
        dash.check_air(checks)

    def rows(self) -> BankSection:
        return air_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(18)

    def test_a_dash_that_drops_the_jump_fails(self) -> None:
        self.assertEqual(self.fails(airHigh100=0), ["airHigh100"])

    def test_a_dash_that_takes_the_jumps_legs_fails(self) -> None:
        self.assertEqual(self.fails(airLowerAtOnce=True), ["airLowerAtOnce"])

    def test_a_press_on_the_ground_proves_nothing(self) -> None:
        self.assertEqual(self.fails(airborne=False, pressH100=0), ["airborne", "pressH100"])

    def test_a_second_thump_fails(self) -> None:
        self.assertEqual(self.fails(thumps=2), ["thumps"])


class DashBodyTests(SectionCase):
    section = "dash_body"

    def check(self, checks: Checks) -> None:
        dash.check_body(checks)

    def rows(self) -> BankSection:
        return body_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(12)

    def test_a_dash_that_goes_on_after_the_switch_fails(self) -> None:
        self.assertEqual(self.fails(onAfter=True), ["onAfter"])
        self.assertEqual(self.fails(stepsLater=4), ["stepsLater"])

    def test_kerrigan_carried_by_the_dash_fails(self) -> None:
        self.assertEqual(self.fails(kerriganMoved100=600), ["kerriganMoved100"])

    def test_a_dash_on_kerrigan_fails(self) -> None:
        self.assertIn("kStarts", self.fails(**{"k" + key: value for key, value in dashed(800).items()}))

    def test_no_dash_before_the_switch_proves_nothing(self) -> None:
        self.assertEqual(self.fails(onBefore=False), ["onBefore"])


class DashGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self) -> None:
        data = {
            "dash_ranks": ranks_rows(),
            "dash_not": not_rows(),
            "dash_cooldown": cooldown_rows(),
            "dash_wall": wall_rows(),
            "dash_air": air_rows(),
            "dash_body": body_rows(),
        }
        checks = run(dash.check_dash, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row.section for row in checks.results}, set(data))


if __name__ == "__main__":
    unittest.main()
