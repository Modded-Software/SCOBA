"""Host tests for the upgrades profile, group `dash`: its checks pass on the
rows a correct game banks and fail on each fault (R-UPG-13, 50 to 57)."""

from __future__ import annotations

import re
import unittest
from typing import NamedTuple

from testkit import galaxy_source
from testkit.bank import BankSection
from testkit.checks import Checks
from testkit.profiles.upgrades import spec as upgrades
from testkit.profiles.upgrades import upgrades_dash as dash
from testkit.profiles.upgrades.upgrades_base import COMMANDER, OTHER_BODY
from testkit.tests.upgrades.checkrun import SectionCase, failed, run, tagged

HARNESS = upgrades.HARNESS / "upgrades" / "upgrades_dash.galaxy"
MAP_DASH = upgrades.ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "systems" / "upgrades" / "dash.galaxy"
OPEN = {"openFound": True, "openFromAnchor100": 400}


class Dashed(NamedTuple):
    """What the harness banks for one watched dash; the defaults are a
    correct rank 1 dash forward on the ground."""

    clip: str = dash.CLIP["fwd"]
    starts: int = 1
    refused: int = 0
    cooling: int = 0
    swooshes: int = 1
    high: int = 22  # the arc's top seen, x 100


FORWARD = Dashed()


def dashed(way: int, want: Dashed = FORWARD) -> BankSection:
    """One watched dash that ran its whole way."""
    return {
        "OnAtOnce": True,
        "LowerAtOnce": True,
        "LegsGap": 0,
        "LegsLate": 0,
        "Clip": want.clip,
        "Starts": want.starts,
        "Refused": want.refused,
        "Cooling": want.cooling,
        "Swooshes": want.swooshes,
        "Blocked": 0,
        "Steps": dash.STEPS,
        "LastDist100": way,
        "Moved100": way + 5,
        "Off100": 40,
        "OnLoops": 3,
        "OnEnd": False,
        "LowerEnd": False,
        "High100": want.high,
        "EndH100": 0,
        "Alive": True,
        "Facing100": 20,
        "Turn100": 50,
    }


def strafed(tag: str) -> BankSection:
    """A rank 1 dash in strafe movement: the body kept facing W's way."""
    return {**dashed(dash.DIST[1], Dashed(dash.CLIP[tag])), "Turn100": dash.TURN[tag] - 50, "StrafeAtPress": True}


def none(refused: int = 0) -> BankSection:
    """One watched press that started no dash."""
    return {
        "OnAtOnce": False,
        "LowerAtOnce": False,
        "LegsGap": 0,
        "LegsLate": 0,
        "Clip": "",
        "Starts": 0,
        "Refused": refused,
        "Cooling": 0,
        "Swooshes": 0,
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
        "Facing100": 0,
        "Turn100": 0,
    }


def ranks_rows() -> BankSection:
    rows = {f"r{rank}": dashed(way) for rank, way in dash.DIST.items()}
    for tag in ("back", "left", "right"):
        rows[tag] = dashed(dash.DIST[1])
        rows["s" + tag.capitalize()] = strafed(tag)
    return tagged(rows, time1000=250, **OPEN, **{f"want{rank}": way for rank, way in dash.DIST.items()})


def order_rows() -> BankSection:
    rows = {"keyFirst": dashed(dash.DIST[1]), "diag": dashed(dash.DIST[1]), "sDiag": strafed("diag")}
    return tagged(rows, **OPEN)


def not_rows() -> BankSection:
    return tagged(
        {"keyOnly": none(), "shiftOnly": none(), "rank0": none(refused=1)},
        shiftOnlyDowns=1,
        keyRepeatStarts=1,
        shiftRepeatStarts=1,
        shiftRepeatDowns=1,
        **OPEN,
    )


def chain_rows() -> BankSection:
    return tagged(
        {
            "a": dashed(dash.DIST[1]),
            "b": dashed(dash.DIST[1], Dashed(starts=2)),
            "late": dashed(dash.DIST[1], Dashed(starts=2, cooling=2, swooshes=2)),
        },
        onAtChain=True,
        duringStarts=1,
        duringCooling=1,
        duringDist100=dash.DIST[1] - 4,
        duringOff100=120,
        earlyStarts=1,
        earlyCooling=2,
        earlyOn=False,
        **OPEN,
    )


def wall_rows() -> BankSection:
    wall = {**dashed(150), "OnAtOnce": False, "Blocked": 1, "Steps": 1, "Moved100": 150}
    return tagged(
        {"wall": wall, "open": dashed(dash.DIST[3])},
        wallFreeBefore=True,
        wallMade=True,
        wallFree=False,
        toWall100=150,
        **OPEN,
    )


def air_rows() -> BankSection:
    air = {**none(refused=1), "Swooshes": 1, "High100": 55, "LegsGap": 0}
    return tagged(
        {"air": air, "landed": dashed(dash.DIST[1], Dashed(refused=1, swooshes=2))},
        jumpOk=True,
        airborne=True,
        pressH100=48,
        jumpOwns=True,
        thumps=1,
        jumpPhase=0,
        **OPEN,
    )


def body_rows() -> BankSection:
    return tagged(
        {"k": none(refused=1)},
        onBefore=True,
        lowerBefore=True,
        onAfter=False,
        lowerAfter=False,
        stepsAfter=1,
        stepsLater=1,
        kerriganMoved100=0,
        bodyType=OTHER_BODY,
        backType=COMMANDER,
        **OPEN,
    )


class DashRanksTests(SectionCase):
    section = "dash_ranks"

    def check(self, checks: Checks) -> None:
        dash.check_ranks(checks)

    def rows(self) -> BankSection:
        return ranks_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(100)

    def test_the_dash_keys_are_the_harness_keys(self) -> None:
        text = galaxy_source.read(HARNESS)
        keys = re.findall(r'lp_t \+ "(\w+)"', galaxy_source.body(text, "void gf_UgdWatch ("))
        keys += re.findall(r'lp_t \+ "(\w+)"', galaxy_source.body(text, "void gf_UgdBank ("))
        self.assertEqual(sorted(keys), sorted(dash.KEYS))
        self.assertEqual(set(dashed(400)) - {"Facing100"}, set(dash.KEYS))

    def test_the_values_are_the_maps(self) -> None:
        text = galaxy_source.read(MAP_DASH)
        for rank, way in dash.DIST.items():
            self.assertEqual(round(float(galaxy_source.constant(text, "fixed", f"c_DASH_DIST_{rank}")) * 100), way)
        time = float(galaxy_source.constant(text, "fixed", "c_DASH_TIME"))
        tick = float(galaxy_source.constant(text, "fixed", "c_DASH_TICK"))
        self.assertEqual(round(time / tick), dash.STEPS)
        # The arc's top lies in the window; a loop's sample a quarter way in, too.
        arc = round(float(galaxy_source.constant(text, "fixed", "c_DASH_ARC")) * 100)
        self.assertGreaterEqual(arc * 3 // 4, dash.ARC_LOW)
        self.assertLessEqual(arc, dash.ARC_HIGH)
        self.assertGreater(dash.ARC_LOW, dash.FLAT)
        # The harness waits past the cooldown before a fresh dash, and the
        # late press lies past it while the early one lies in it.
        cooldown = float(galaxy_source.constant(text, "fixed", "c_DASH_COOLDOWN"))
        self.assertEqual(cooldown, 0.5)
        loops = int(galaxy_source.constant(galaxy_source.read(HARNESS), "int", "c_UGD_LOOPS"))
        self.assertGreater(loops * tick, time + cooldown)
        self.assertNotIn("gv_dashChains", text)

    def test_no_arc_fails(self) -> None:
        self.assertEqual(self.fails(r1High100=0), ["r1High100"])
        self.assertEqual(self.fails(sLeftHigh100=60), ["sLeftHigh100"])

    def test_a_missing_or_second_swoosh_fails(self) -> None:
        # R-UPG-57: one swoosh a dash.
        self.assertEqual(self.fails(r2Swooshes=0), ["r2Swooshes"])
        self.assertEqual(self.fails(r3Swooshes=2), ["r3Swooshes"])

    def test_the_clips_are_the_maps(self) -> None:
        text = galaxy_source.read(MAP_DASH)
        head = galaxy_source.constant(text, "string", "c_DASH_CLIP_HEAD").strip('"')
        tail = galaxy_source.constant(text, "string", "c_DASH_CLIP_TAIL").strip('"')
        for clip in dash.CLIP.values():
            self.assertTrue(clip.startswith(head) and clip.endswith(tail), clip)

    def test_a_press_with_no_dash_fails(self) -> None:
        got = self.fails(**{"r1" + key: value for key, value in none().items()})
        self.assertIn("r1Starts", got)
        self.assertIn("r1Moved100", got)

    def test_a_rank_that_goes_no_farther_fails(self) -> None:
        got = self.fails(r3Moved100=455, r3LastDist100=450)
        self.assertIn("r3Moved100", got)
        self.assertIn("rank 3 dashes farther than rank 2", got)

    def test_a_dash_the_wrong_way_fails(self) -> None:
        self.assertEqual(self.fails(leftOff100=-9000), ["leftOff100"])

    def test_a_dash_through_the_walk_fails(self) -> None:
        # R-UPG-51: the legs hold the swing clip.
        self.assertEqual(self.fails(r2LowerAtOnce=False), ["r2LowerAtOnce"])
        self.assertEqual(self.fails(r2LegsGap=1), ["r2LegsGap"])

    def test_legs_left_trailing_after_the_dash_fail(self) -> None:
        # Negative (operator 2026-12-05): the feet dangle while he stands.
        self.assertEqual(self.fails(r1LegsLate=6), ["r1LegsLate"])
        self.assertEqual(self.fails(sBackLegsLate=1), ["sBackLegsLate"])

    def test_the_wrong_swing_clip_fails(self) -> None:
        self.assertEqual(self.fails(sLeftClip=dash.CLIP["right"]), ["sLeftClip"])

    def test_a_swing_of_the_key_not_of_the_body_fails(self) -> None:
        # Negative (R-UPG-51): free movement turned the body; the key's clip is wrong.
        self.assertEqual(self.fails(backClip=dash.CLIP["back"]), ["backClip"])

    def test_no_strafe_at_the_press_proves_nothing(self) -> None:
        self.assertEqual(self.fails(sLeftStrafeAtPress=False), ["sLeftStrafeAtPress"])

    def test_a_strafe_body_that_turned_proves_nothing(self) -> None:
        got = self.fails(sBackTurn100=0)
        self.assertEqual(got, ["sBack the way relative to the body"])

    def test_a_free_body_that_did_not_turn_fails(self) -> None:
        got = self.fails(leftTurn100=9000)
        self.assertEqual(got, ["left the way relative to the body"])

    def test_the_turn_wraps_round_the_circle(self) -> None:
        self.assertEqual(self.fails(sBackTurn100=-17950), [])

    def test_a_hero_facing_away_proves_nothing(self) -> None:
        self.assertEqual(self.fails(backFacing100=9000), ["backFacing100"])
        self.assertEqual(self.fails(sRightFacing100=9000), ["sRightFacing100"])

    def test_a_dash_that_never_ends_fails(self) -> None:
        self.assertEqual(self.fails(r1OnEnd=True, r1LowerEnd=True), ["r1OnEnd", "r1LowerEnd"])

    def test_a_dash_left_in_the_air_fails(self) -> None:
        self.assertEqual(self.fails(backEndH100=30), ["backEndH100"])

    def test_no_open_ground_fails(self) -> None:
        self.assertEqual(self.fails(openFound=False), ["openFound"])


class DashOrderTests(SectionCase):
    section = "dash_order"

    def check(self, checks: Checks) -> None:
        dash.check_order(checks)

    def rows(self) -> BankSection:
        return order_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(30)

    def test_shift_after_the_key_with_no_dash_fails(self) -> None:
        self.assertIn("keyFirstStarts", self.fails(**{"keyFirst" + k: v for k, v in none().items()}))

    def test_a_diagonal_along_one_key_fails(self) -> None:
        self.assertEqual(self.fails(diagOff100=-4500), ["diagOff100"])
        got = self.fails(sDiagOff100=-4500, sDiagTurn100=0, sDiagClip=dash.CLIP["fwd"])
        self.assertEqual(got, ["sDiagOff100", "sDiag the way relative to the body", "sDiagClip"])


class DashNotTests(SectionCase):
    section = "dash_not"

    def check(self, checks: Checks) -> None:
        dash.check_not(checks)

    def rows(self) -> BankSection:
        return not_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(27)

    def test_a_key_alone_that_dashes_fails(self) -> None:
        got = self.fails(**{"keyOnly" + key: value for key, value in dashed(800).items()})
        self.assertIn("keyOnlyStarts", got)
        self.assertIn("keyOnlyMoved100", got)

    def test_shift_alone_that_dashes_fails(self) -> None:
        self.assertIn("shiftOnlyStarts", self.fails(shiftOnlyStarts=1))

    def test_a_repeat_that_dashes_again_fails(self) -> None:
        self.assertEqual(self.fails(keyRepeatStarts=3), ["keyRepeatStarts"])
        self.assertEqual(self.fails(shiftRepeatStarts=2, shiftRepeatDowns=3), ["shiftRepeatStarts", "shiftRepeatDowns"])

    def test_a_dash_at_rank_zero_fails(self) -> None:
        got = self.fails(**{"rank0" + key: value for key, value in dashed(400).items()})
        self.assertIn("rank0Starts", got)
        self.assertIn("rank0Refused", got)


class DashChainTests(SectionCase):
    section = "dash_chain"

    def check(self, checks: Checks) -> None:
        dash.check_chain(checks)

    def rows(self) -> BankSection:
        return chain_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(49)

    def test_a_press_in_the_dash_that_starts_one_fails(self) -> None:
        # Negative: no chain (operator 2026-12-05).
        got = self.fails(duringStarts=2, duringCooling=0)
        self.assertEqual(got, ["duringStarts", "duringCooling"])

    def test_a_press_that_turns_the_dash_fails(self) -> None:
        self.assertEqual(self.fails(duringOff100=9000), ["duringOff100"])
        self.assertEqual(self.fails(duringDist100=200), ["duringDist100"])

    def test_a_dash_in_the_cooldown_fails(self) -> None:
        got = self.fails(earlyStarts=2, earlyCooling=1, earlyOn=True)
        self.assertEqual(got, ["earlyStarts", "earlyCooling", "earlyOn"])

    def test_no_dash_after_the_cooldown_fails(self) -> None:
        got = self.fails(**{"late" + key: value for key, value in none().items()})
        self.assertIn("lateStarts", got)
        self.assertIn("lateMoved100", got)

    def test_a_dash_at_once_after_one_proves_nothing(self) -> None:
        # The harness's own waits put "b" past the cooldown.
        got = self.fails(**{"b" + key: value for key, value in none().items()})
        self.assertIn("bStarts", got)

    def test_a_press_after_the_dash_proves_nothing(self) -> None:
        self.assertEqual(self.fails(onAtChain=False), ["onAtChain"])


class DashWallTests(SectionCase):
    section = "dash_wall"

    def check(self, checks: Checks) -> None:
        dash.check_wall(checks)

    def rows(self) -> BankSection:
        return wall_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(24)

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
        self.passes(22)

    def test_a_dash_in_the_jump_fails(self) -> None:
        # Negative (operator 2026-12-05): no dash in the air.
        got = self.fails(**{"air" + key: value for key, value in dashed(400, Dashed(high=55)).items()})
        self.assertIn("airStarts", got)
        self.assertIn("airRefused", got)
        self.assertIn("airMoved100", got)

    def test_a_swoosh_for_the_refused_press_fails(self) -> None:
        self.assertEqual(self.fails(airSwooshes=2), ["airSwooshes"])

    def test_a_jump_that_drops_fails(self) -> None:
        self.assertEqual(self.fails(airHigh100=0), ["airHigh100"])

    def test_no_dash_after_the_landing_fails(self) -> None:
        got = self.fails(**{"landed" + key: value for key, value in none(refused=1).items()})
        self.assertIn("landedStarts", got)

    def test_a_landed_dash_with_no_arc_fails(self) -> None:
        self.assertEqual(self.fails(landedHigh100=0), ["landedHigh100"])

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
        self.passes(15)

    def test_a_dash_that_goes_on_after_the_switch_fails(self) -> None:
        self.assertEqual(self.fails(onAfter=True), ["onAfter"])
        self.assertEqual(self.fails(lowerAfter=True), ["lowerAfter"])
        self.assertEqual(self.fails(stepsLater=4), ["stepsLater"])

    def test_kerrigan_carried_by_the_dash_fails(self) -> None:
        self.assertEqual(self.fails(kerriganMoved100=600), ["kerriganMoved100"])

    def test_a_dash_on_kerrigan_fails(self) -> None:
        self.assertIn("kStarts", self.fails(**{"k" + key: value for key, value in dashed(800).items()}))

    def test_no_dash_before_the_switch_proves_nothing(self) -> None:
        self.assertEqual(self.fails(onBefore=False, lowerBefore=False), ["onBefore", "lowerBefore"])


class DashGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self) -> None:
        data = {
            "dash_ranks": ranks_rows(),
            "dash_order": order_rows(),
            "dash_not": not_rows(),
            "dash_chain": chain_rows(),
            "dash_wall": wall_rows(),
            "dash_air": air_rows(),
            "dash_body": body_rows(),
        }
        checks = run(dash.check_dash, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row.section for row in checks.results}, set(data))


if __name__ == "__main__":
    unittest.main()
