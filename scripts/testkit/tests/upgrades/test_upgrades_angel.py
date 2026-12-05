"""Host tests for the upgrades profile, group `angel`: its checks pass on
the rows a correct game banks and fail on each fault (R-UPG-13, 60 to 67)."""

from __future__ import annotations

import re
import unittest

from records import Frozen, replaced
from testkit import galaxy_source
from testkit.bank import BankSection, BankValue
from testkit.checks import Checks
from testkit.profiles.upgrades import spec as upgrades
from testkit.profiles.upgrades import upgrades_angel as angel
from testkit.profiles.upgrades.upgrades_base import COMMANDER, OTHER_BODY
from testkit.tests.upgrades.checkrun import SectionCase, failed, run, tagged

HARNESS = upgrades.HARNESS / "upgrades" / "upgrades_angel.galaxy"
APP = upgrades.ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app"
IDLE, WAIT, ANGEL = angel.IDLE, angel.WAIT, angel.ANGEL
# The Medivac of a snapshot: none made, flown by the player, on its way
# home, waiting at home, shot down.
NONE, FLOWN, AWAY, HOME, DOWN = "none", "flown", "away", "home", "down"


class At(Frozen):
    """Where a snapshot stands. `alive`: the hero body the seat plays; `tosh`: Tosh himself."""

    phase: int = IDLE
    med: str = NONE
    body: str = COMMANDER
    alive: bool = True
    tosh: bool = True


START = At()
DEAD = At(phase=WAIT, alive=False, tosh=False)
FLYING = At(phase=ANGEL, med=FLOWN, alive=False, tosh=False)
LOST = At(phase=WAIT, med=DOWN, alive=False, tosh=False)


def snap(at: At = START, /, **counts: BankValue) -> BankSection:
    """One gf_UgaSnap row; `counts` replace the row's values."""
    phase, med, body = at.phase, at.med, at.body
    flown = med == FLOWN
    there = med in (FLOWN, AWAY, HOME)
    row: BankSection = {
        "Phase": phase,
        "Pending": phase != IDLE,
        "Flown": flown,
        "PodNext": False,
        "Made": 0,
        "Starts": 0,
        "Drops": 0,
        "Refused": 0,
        "Lost": 0,
        "Failed": 0,
        "MedAlive": there,
        "MedType": angel.MEDIVAC if there else "",
        "MedOwner": 1 if there else 0,
        "MedBound": flown,
        "MedDirect": int(flown),
        "MedH100": angel.HEIGHT if there else 0,
        "MedEnergy": angel.ENERGY if there else 0,
        "MedSpeed100": angel.SPEED if there else 0,
        "MedMove": med == AWAY,
        "MedHome100": 0 if med == HOME else 900,
        "BoundType": angel.MEDIVAC if flown else body,
        "BoundAlive": flown or at.alive,
        "BoundDirect": 1,
        "BoundFollowed": True,
        "Flight": flown,
        "ToshAlive": at.tosh,
        "Pods": 0,
        "Landings": 0,
        "Returns": 0,
        "Blocked": 0,
        "Level": 1,
        "Medics": 1,
    }
    unknown = set(counts) - set(row)
    if unknown or set(row) != set(angel.SNAP_KEYS):
        raise AssertionError(unknown or set(row) ^ set(angel.SNAP_KEYS))
    row.update(counts)
    return row


def dead(**counts: BankValue) -> BankSection:
    return snap(DEAD, **counts)


def flying(**counts: BankValue) -> BankSection:
    return snap(FLYING, **counts)


def none_rows() -> BankSection:
    return tagged(
        {"dead": dead(), "start": dead(), "back": snap(Pods=1, Landings=1, Returns=1)},
        aimBefore=True,
        dashBefore=True,
        dashLegsBefore=True,
        aimAfter=False,
        dashAfter=False,
        dashLegsAfter=False,
        throws=0,
        started=False,
    )


def fly_rows() -> BankSection:
    after = {"Made": 1, "Starts": 1, "Drops": 1, "Refused": 1, "Returns": 1, "Blocked": 1, "Medics": 2}
    return tagged(
        {
            "t0": snap(),
            "dead": dead(),
            "fly": flying(Made=1, Starts=1),
            "switch": flying(Made=1, Starts=1, Blocked=1),
            "refuse": flying(Made=1, Starts=1, Blocked=1, Refused=1),
            "drop": snap(At(med=AWAY), **after),
            "home": snap(At(med=HOME), **after),
        },
        started=True,
        hasDrop=True,
        hasHeal=True,
        hasLoad=False,
        climb100=190,
        flown100=480,
        healEnergy0=200,
        healLife1000=45000,
        healEnergy1=185,
        wallFree=False,
        refuseOrdered=True,
        dropFree=True,
        dropOrdered=True,
        heroAt100=0,
        heroH100=0,
        medicAt100=200,
        medicAlive=True,
        heroHasDrop=False,
        orderHome100=0,
    )


def again_rows() -> BankSection:
    had = {"Made": 1, "Starts": 1, "Drops": 1}
    flew = {**had, "Starts": 2}
    lost = {**flew, "Lost": 1}
    return tagged(
        {
            "t0": snap(At(med=HOME), **had),
            "fly": flying(**flew),
            "lost": snap(LOST, PodNext=True, **lost),
            "lostStart": snap(LOST, **lost),
            "pod": snap(At(med=DOWN), Pods=1, Landings=1, **lost),
            "next": flying(Pods=1, Landings=1, **{**lost, "Made": 2, "Starts": 3}),
            "nextDrop": snap(At(med=AWAY), Pods=1, Landings=1, **{**lost, "Made": 2, "Starts": 3, "Drops": 2}),
        },
        started=True,
        lostStarted=False,
        nextStarted=True,
    )


def body_rows() -> BankSection:
    kerrigan = At(med=HOME, body=OTHER_BODY)
    kerrigan_dead = replaced(kerrigan, phase=WAIT, alive=False)
    return tagged(
        {
            "t0": snap(kerrigan, Made=2),
            "dead": snap(kerrigan_dead, Made=2),
            "start": snap(kerrigan_dead, Made=2),
            "back": snap(kerrigan, Pods=1, Landings=1, Made=2),
        },
        started=False,
        seat2Started=False,
        noSeatStarted=False,
        seat2Made=0,
        bodyType=OTHER_BODY,
        backType=OTHER_BODY,
    )


def over(tag: str, row: BankSection) -> BankSection:
    """A whole snapshot in place of the one under `tag`."""
    return {tag + key: value for key, value in row.items()}


class AngelValueTests(unittest.TestCase):
    def test_the_snapshot_keys_are_the_harness_keys(self) -> None:
        body = galaxy_source.body(galaxy_source.read(HARNESS), "void gf_UgaSnap (")
        self.assertEqual(tuple(re.findall(r'lp_t \+ "(\w+)"', body)), angel.SNAP_KEYS)

    def test_the_phases_and_the_unit_are_the_maps(self) -> None:
        core = galaxy_source.read(APP / "core" / "hero_drop.galaxy")
        for name, value in (("IDLE", IDLE), ("WAIT", WAIT), ("ANGEL", ANGEL)):
            self.assertEqual(int(galaxy_source.constant(core, "int", f"c_DROP_PHASE_{name}")), value)
        text = galaxy_source.read(APP / "systems" / "upgrades" / "angel.galaxy")
        self.assertEqual(galaxy_source.constant(text, "string", "c_ANGEL_UNIT"), angel.MEDIVAC)


class AngelNoneTests(SectionCase):
    section = "angel_none"

    def check(self, checks: Checks) -> None:
        angel.check_none(checks)

    def rows(self) -> BankSection:
        return none_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(28)

    def test_a_medivac_without_the_upgrade_fails(self) -> None:
        # Negative (R-UPG-66).
        got = self.fails(started=True, **over("start", flying(Made=1, Starts=1)))
        self.assertIn("started", got)
        self.assertIn("startMade", got)
        self.assertIn("startPhase", got)

    def test_no_pod_fails(self) -> None:
        self.assertEqual(self.fails(backPods=0, backLandings=0), ["dead->back Pods", "dead->back Landings"])

    def test_an_aim_kept_over_the_death_fails(self) -> None:
        self.assertEqual(self.fails(aimAfter=True), ["aimAfter"])

    def test_a_dash_kept_over_the_death_fails(self) -> None:
        self.assertEqual(self.fails(dashAfter=True), ["dashAfter"])

    def test_a_grenade_thrown_at_the_death_fails(self) -> None:
        self.assertEqual(self.fails(throws=1), ["throws"])

    def test_no_aim_before_the_death_proves_nothing(self) -> None:
        self.assertEqual(self.fails(aimBefore=False), ["aimBefore"])


class AngelFlyTests(SectionCase):
    section = "angel_fly"

    def check(self, checks: Checks) -> None:
        angel.check_fly(checks)

    def rows(self) -> BankSection:
        return fly_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(95)

    def test_the_pod_with_the_upgrade_fails(self) -> None:
        got = self.fails(started=False, **over("fly", dead(Pods=1)))
        self.assertIn("started", got)
        self.assertIn("flyPhase", got)
        self.assertIn("t0->fly Pods", got)

    def test_a_medivac_the_player_does_not_fly_fails(self) -> None:
        self.assertEqual(self.fails(flyMedBound=False, flyBoundType=COMMANDER), ["flyMedBound", "flyBoundType"])

    def test_a_medivac_that_can_load_fails(self) -> None:
        self.assertEqual(self.fails(hasLoad=True), ["hasLoad"])

    def test_a_medivac_with_no_drop_ability_fails(self) -> None:
        self.assertEqual(self.fails(hasDrop=False), ["hasDrop"])

    def test_a_hero_switch_in_the_flight_fails(self) -> None:
        got = self.fails(switchBlocked=0, switchBoundType=OTHER_BODY)
        self.assertEqual(got, ["switchBoundType", "fly->switch Blocked"])

    def test_a_medivac_that_does_not_fly_fails(self) -> None:
        self.assertEqual(self.fails(climb100=0), ["climb100"])
        self.assertEqual(self.fails(flown100=40), ["flown100"])

    def test_a_medivac_that_does_not_heal_fails(self) -> None:
        self.assertEqual(self.fails(healLife1000=10000, healEnergy1=200), ["healLife1000", "the heal takes energy"])

    def test_a_drop_onto_a_building_fails(self) -> None:
        got = self.fails(**over("refuse", snap(At(med=AWAY), Made=1, Starts=1, Blocked=1, Drops=1, Returns=1)))
        self.assertIn("refusePhase", got)
        self.assertIn("refuseRefused", got)
        self.assertIn("refuseDrops", got)
        self.assertIn("fly->refuse Returns", got)

    def test_free_ground_under_the_building_proves_nothing(self) -> None:
        self.assertEqual(self.fails(wallFree=True), ["wallFree"])

    def test_a_drop_that_brings_no_hero_fails(self) -> None:
        got = self.fails(**over("drop", flying(Made=1, Starts=1, Blocked=1, Refused=1)))
        self.assertIn("dropPhase", got)
        self.assertIn("dropToshAlive", got)
        self.assertIn("dropDrops", got)

    def test_a_hero_dropped_somewhere_else_fails(self) -> None:
        self.assertEqual(self.fails(heroAt100=700), ["heroAt100"])

    def test_no_medic_fails(self) -> None:
        self.assertEqual(self.fails(dropMedics=1, medicAlive=False), ["fly->drop Medics", "medicAlive"])

    def test_two_medics_fail(self) -> None:
        self.assertEqual(self.fails(dropMedics=3), ["fly->drop Medics"])

    def test_a_pod_with_the_drop_fails(self) -> None:
        self.assertEqual(self.fails(dropPods=1, dropLandings=1), ["t0->drop Pods", "t0->drop Landings"])

    def test_the_drop_ability_on_the_hero_fails(self) -> None:
        # Negative (R-UPG-17).
        self.assertEqual(self.fails(heroHasDrop=True), ["heroHasDrop"])

    def test_a_level_lost_over_the_drop_fails(self) -> None:
        self.assertEqual(self.fails(t0Level=7), ["t0->drop Level"])

    def test_a_medivac_that_stays_at_the_drop_fails(self) -> None:
        self.assertEqual(self.fails(orderHome100=-1), ["the Medivac is ordered home"])
        got = self.fails(homeMedHome100=900)
        self.assertEqual(got, ["homeMedHome100"])

    def test_a_medivac_already_home_at_the_drop_passes(self) -> None:
        self.assertEqual(self.fails(orderHome100=-1, dropMedHome100=20), [])

    def test_a_medivac_that_never_rests_fails(self) -> None:
        self.assertEqual(self.fails(homeMedMove=True), ["homeMedMove"])
        self.assertEqual(self.fails(homeMedH100=575), ["homeMedH100"])

    def test_a_medivac_still_under_the_players_keys_fails(self) -> None:
        self.assertEqual(self.fails(dropMedDirect=1), ["dropMedDirect"])


class AngelAgainTests(SectionCase):
    section = "angel_again"

    def check(self, checks: Checks) -> None:
        angel.check_again(checks)

    def rows(self) -> BankSection:
        return again_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(60)

    def test_a_second_medivac_while_the_first_waits_fails(self) -> None:
        self.assertEqual(self.fails(flyMade=2), ["t0->fly Made"])

    def test_no_medivac_left_from_the_first_drop_proves_nothing(self) -> None:
        self.assertEqual(self.fails(t0MedAlive=False), ["t0MedAlive"])

    def test_a_shot_down_medivac_that_ends_the_wait_fails(self) -> None:
        got = self.fails(lostPhase=IDLE, lostPending=False)
        self.assertEqual(got, ["lostPhase", "lostPending"])

    def test_a_new_medivac_for_the_same_death_fails(self) -> None:
        got = self.fails(lostStarted=True, lostStartMade=2)
        self.assertEqual(got, ["lostStarted", "t0->lostStart Made"])

    def test_no_pod_after_the_loss_fails(self) -> None:
        self.assertIn(
            "t0->pod Pods",
            self.fails(**over("pod", snap(LOST, Made=1, Starts=2, Drops=1, Lost=1))),
        )

    def test_the_pod_for_every_death_after_a_loss_fails(self) -> None:
        got = self.fails(nextStarted=False, **over("next", dead(Made=1, Starts=2, Drops=1, Lost=1, Pods=1)))
        self.assertIn("nextStarted", got)
        self.assertIn("t0->next Made", got)


class AngelBodyTests(SectionCase):
    section = "angel_body"

    def check(self, checks: Checks) -> None:
        angel.check_body(checks)

    def rows(self) -> BankSection:
        return body_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(24)

    def test_a_medivac_for_kerrigan_fails(self) -> None:
        got = self.fails(started=True, **over("start", flying(Made=2, Starts=1)))
        self.assertIn("started", got)
        self.assertIn("startPhase", got)
        self.assertIn("t0->start Starts", got)

    def test_a_medivac_for_a_seat_with_no_rank_fails(self) -> None:
        # Negative (R-UPG-67).
        self.assertEqual(self.fails(seat2Started=True, seat2Made=1), ["seat2Started", "seat2Made"])

    def test_a_medivac_for_no_seat_fails(self) -> None:
        self.assertEqual(self.fails(noSeatStarted=True), ["noSeatStarted"])

    def test_no_pod_for_kerrigan_fails(self) -> None:
        self.assertEqual(self.fails(backPods=0), ["t0->back Pods"])

    def test_tosh_played_proves_nothing(self) -> None:
        self.assertEqual(self.fails(bodyType=COMMANDER), ["bodyType"])


class AngelGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self) -> None:
        data = {
            "angel_none": none_rows(),
            "angel_fly": fly_rows(),
            "angel_again": again_rows(),
            "angel_body": body_rows(),
        }
        checks = run(angel.check_angel, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row.section for row in checks.results}, set(data))


if __name__ == "__main__":
    unittest.main()
