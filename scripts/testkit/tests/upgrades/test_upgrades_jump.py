"""Host tests for the upgrades profile, group `jump`: its checks pass on the
rows a correct game banks and fail on each fault (R-UPG-13, 16, 45 to 49)."""

from __future__ import annotations

import re
import unittest

from testkit import galaxy_source
from testkit.bank import BankSection
from testkit.checks import Checks
from testkit.profiles.upgrades import spec as upgrades
from testkit.profiles.upgrades import upgrades_jump as jump
from testkit.profiles.upgrades.upgrades_base import COMMANDER, OTHER_BODY
from testkit.tests.upgrades.checkrun import SectionCase, failed, run, tagged

HARNESS = upgrades.HARNESS / "upgrades" / "upgrades_jump.galaxy"


def flight(jumps: int, presses: int = 5, peak: int | None = None) -> BankSection:
    """One gf_UgjFlight row: `jumps` air jumps allowed, `presses` presses in the air."""
    peak = 58 + 40 * jumps if peak is None else peak
    return {
        "PressOk": True,
        "AirGiven": jumps,
        "CrouchOk": False,
        "CrouchLeft": jumps,
        "Sent": presses,
        "Ok": jumps,
        "OkAt": "6:55 " * jumps,
        "Starts": 1,
        "AirStarts": jumps,
        "Rejects": 1 + presses - jumps,
        "AirLeft": 0,
        "Peak100": peak,
        "CamMax100": peak,
        "CamEnd100": 0,
        "EndH100": 0,
        "EndPhase": 0,
        "Thumps": 1,
        "Swooshes": 1 + jumps,
        "AirLoops": 12 + 8 * jumps,
        "Loops": 20 + 8 * jumps,
        "Raw": "0 10 30 ",
    }


def air_rows() -> BankSection:
    return tagged({f"r{rank}": flight(rank) for rank in range(4)}, peak100=jump.PEAK)


def again_rows() -> BankSection:
    return tagged({"a": flight(1, presses=2), "b": flight(1, presses=2)})


def body_rows() -> BankSection:
    return tagged({"k": flight(0, presses=3)}, bodyType=OTHER_BODY, backType=COMMANDER, rankOf=3, rankOn=0)


def snap(phase: int, base: int, clip: str, replays: int, ago: int) -> BankSection:
    """One gf_UgjClipSnap row. The stand rule holds while the base is the idle one."""
    return {
        "Phase": phase,
        "Base": base,
        "Clip": clip,
        "Replays": replays,
        "AirStand": base == jump.LOWER_IDLE,
        "RiseAgo1000": ago,
        "H100": 50,
    }


WALK_RISE = "Jump,Start,Walk,Forward,02,Leg"
WALK_AIR = "Jump,Walk,Leg"


def clip_rows() -> BankSection:
    """A correct jump_clip section: a walk jump, two air jumps, one refused, the
    landing. The walk jump's air clip and the landing base follow the gait of
    their loop; the rows give the stand ones a game banked (run 20261205-122655)."""
    rise, air, land = jump.JUMP_RISE, jump.JUMP_AIR, jump.JUMP_LAND
    idle, walk = jump.LOWER_IDLE, jump.LOWER_WALK
    rows = {
        "ground": snap(rise, walk, WALK_RISE, 0, 0),
        "walkAir": snap(air, idle, jump.STAND_AIR, 0, 187) | {"AirStand": False},
        "air1": snap(rise, idle, jump.STAND_RISE, 1, 0),
        "air1Air": snap(air, idle, jump.STAND_AIR, 1, 300),
        "air2": snap(rise, idle, jump.STAND_RISE, 2, 0),
        "air3": snap(rise, idle, jump.STAND_RISE, 2, 63),
        "land": snap(land, walk, WALK_AIR, 2, 900),
    }
    log = f"{WALK_RISE};{WALK_AIR};{jump.STAND_RISE};{jump.STAND_AIR};{jump.STAND_RISE};{jump.STAND_AIR};"
    return tagged(rows, walking=True, pressOk=True, air1Ok=True, air2Ok=True, air3Ok=False, log=log)


class JumpAirTests(SectionCase):
    section = "jump_air"

    def check(self, checks: Checks) -> None:
        jump.check_air(checks)

    def rows(self) -> BankSection:
        return air_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(60)

    def test_the_flight_keys_are_the_harness_keys(self) -> None:
        body = galaxy_source.body(galaxy_source.read(HARNESS), "void gf_UgjFlight (")
        self.assertEqual(tuple(re.findall(r'lp_t \+ "(\w+)"', body)), jump.FLIGHT_KEYS)
        self.assertEqual(set(flight(1)), set(jump.FLIGHT_KEYS))

    def test_an_air_jump_at_rank_zero_fails(self) -> None:
        # Negative (R-JUMP-4).
        got = self.fails(**{"r0" + key: value for key, value in flight(1).items()})
        self.assertIn("r0AirGiven", got)
        self.assertIn("r0AirStarts", got)

    def test_one_air_jump_too_many_fails(self) -> None:
        got = self.fails(r2Ok=3, r2AirStarts=3)
        self.assertIn("r2Ok", got)
        self.assertIn("r2AirStarts", got)

    def test_a_rank_with_no_air_jump_fails(self) -> None:
        got = self.fails(r3Ok=0, r3AirStarts=0, r3Peak100=58, r3CamMax100=58)
        self.assertIn("r3Ok", got)
        self.assertIn("rank 3 flies higher than rank 2", got)

    def test_an_air_jump_in_the_crouch_fails(self) -> None:
        self.assertEqual(self.fails(r1CrouchOk=True), ["r1CrouchOk"])

    def test_no_press_past_the_count_proves_nothing(self) -> None:
        self.assertIn("r3Sent", self.fails(r3Sent=3))

    def test_two_thumps_fail(self) -> None:
        self.assertEqual(self.fails(r2Thumps=2), ["r2Thumps"])

    def test_a_missing_or_extra_swoosh_fails(self) -> None:
        # R-UPG-57: one per jump and air jump; a refused press makes none.
        self.assertEqual(self.fails(r2Swooshes=2), ["r2Swooshes"])
        self.assertEqual(self.fails(r1Swooshes=5), ["r1Swooshes"])

    def test_a_hero_left_in_the_air_fails(self) -> None:
        self.assertEqual(self.fails(r3EndH100=120), ["r3EndH100"])
        self.assertEqual(self.fails(r3EndPhase=2), ["r3EndPhase"])

    def test_a_camera_that_stays_down_fails(self) -> None:
        self.assertEqual(self.fails(r3CamMax100=60), ["r3 the camera carries the height"])

    def test_a_camera_left_up_fails(self) -> None:
        self.assertEqual(self.fails(r1CamEnd100=40), ["r1CamEnd100"])


class JumpAgainTests(SectionCase):
    section = "jump_again"

    def check(self, checks: Checks) -> None:
        jump.check_again(checks)

    def rows(self) -> BankSection:
        return again_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(30)

    def test_no_air_jump_in_the_second_flight_fails(self) -> None:
        got = self.fails(bAirGiven=0, bOk=0, bAirStarts=0)
        self.assertEqual(got[:3], ["bAirGiven", "bOk", "bAirStarts"])

    def test_an_air_jump_kept_over_the_touchdown_fails(self) -> None:
        self.assertIn("bAirGiven", self.fails(bAirGiven=2))


class JumpBodyTests(SectionCase):
    section = "jump_body"

    def check(self, checks: Checks) -> None:
        jump.check_body(checks)

    def rows(self) -> BankSection:
        return body_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(18)

    def test_an_air_jump_on_kerrigan_fails(self) -> None:
        got = self.fails(**{"k" + key: value for key, value in flight(1, presses=3).items()})
        self.assertIn("kAirStarts", got)
        self.assertIn("kPeak100", got)

    def test_a_rank_lost_on_the_switch_fails(self) -> None:
        self.assertEqual(self.fails(rankOf=0), ["rankOf"])

    def test_a_rank_that_acts_on_kerrigan_fails(self) -> None:
        self.assertEqual(self.fails(rankOn=3), ["rankOn"])

    def test_no_switch_proves_nothing(self) -> None:
        self.assertEqual(self.fails(bodyType=COMMANDER), ["bodyType"])


class JumpClipTests(SectionCase):
    section = "jump_clip"

    def check(self, checks: Checks) -> None:
        jump.check_clip(checks)

    def rows(self) -> BankSection:
        return clip_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(30)

    def test_the_clip_keys_are_the_harness_keys(self) -> None:
        body = galaxy_source.body(galaxy_source.read(HARNESS), "void gf_UgjClipSnap (")
        self.assertEqual(tuple(re.findall(r'lp_t \+ "(\w+)"', body)), jump.CLIP_KEYS)

    def test_an_air_jump_that_keeps_the_walk_clip_fails(self) -> None:
        # Negative (R-UPG-49): the old fault, the air jump left the clip as it was.
        got = self.fails(air1Phase=jump.JUMP_AIR, air1Base=jump.LOWER_WALK, air1Clip=WALK_AIR, air1AirStand=False)
        self.assertEqual(got, ["air1Phase", "air1Base", "air1Clip", "air1AirStand"])

    def test_a_takeoff_not_from_its_start_fails(self) -> None:
        self.assertEqual(self.fails(air2RiseAgo1000=200), ["air2RiseAgo1000"])

    def test_a_missed_replay_fails(self) -> None:
        self.assertEqual(self.fails(air2Replays=1), ["air2Replays"])

    def test_the_walk_air_clip_after_an_air_jump_fails(self) -> None:
        got = self.fails(air1AirBase=jump.LOWER_WALK, air1AirClip=WALK_AIR)
        self.assertEqual(got, ["air1AirBase", "air1AirClip"])

    def test_a_refused_press_that_restarts_fails(self) -> None:
        # Negative: no air jump left, yet the clip starts over.
        got = self.fails(air3Ok=True, air3Replays=3, air3RiseAgo1000=0)
        self.assertEqual(got, ["air3Ok", "air3Replays", "air3RiseAgo1000"])

    def test_a_stand_rule_kept_after_landing_fails(self) -> None:
        self.assertEqual(self.fails(landAirStand=True), ["landAirStand"])

    def test_a_stand_takeoff_on_the_ground_fails(self) -> None:
        # Negative: the setup must take off on the walk, or the stand clips change nothing.
        got = self.fails(groundBase=jump.LOWER_IDLE, groundClip=jump.STAND_RISE)
        self.assertEqual(got, ["groundBase", "the jump took off on the walk clip"])

    def test_a_third_takeoff_in_the_log_fails(self) -> None:
        log = clip_rows()["log"]
        self.assertEqual(self.fails(log=f"{log}{jump.STAND_RISE};"), ["two stand takeoffs in the clip log"])

    def test_no_walk_jump_proves_nothing(self) -> None:
        self.assertEqual(self.fails(walking=False), ["walking"])


class JumpGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self) -> None:
        data = {"jump_air": air_rows(), "jump_again": again_rows(), "jump_body": body_rows(), "jump_clip": clip_rows()}
        checks = run(jump.check_jump, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row.section for row in checks.results}, set(data))

    def test_the_peak_is_the_maps(self) -> None:
        core = galaxy_source.read(upgrades.ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "core" / "jump.galaxy")
        self.assertEqual(round(float(galaxy_source.constant(core, "fixed", "c_JUMP_PEAK")) * 100), jump.PEAK)


if __name__ == "__main__":
    unittest.main()
