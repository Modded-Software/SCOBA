"""Host tests for the upgrades profile, group `jump`: its checks pass on the
rows a correct game banks and fail on each fault (R-UPG-13, 16, 45 to 48)."""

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


class JumpGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self) -> None:
        data = {"jump_air": air_rows(), "jump_again": again_rows(), "jump_body": body_rows()}
        checks = run(jump.check_jump, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row.section for row in checks.results}, set(data))

    def test_the_peak_is_the_maps(self) -> None:
        core = galaxy_source.read(upgrades.ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "core" / "jump.galaxy")
        self.assertEqual(round(float(galaxy_source.constant(core, "fixed", "c_JUMP_PEAK")) * 100), jump.PEAK)


if __name__ == "__main__":
    unittest.main()
