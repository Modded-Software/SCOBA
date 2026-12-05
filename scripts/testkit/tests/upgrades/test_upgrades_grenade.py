"""Host tests for the upgrades profile, group `grenade`: its checks pass on
the rows a correct game banks and fail on each fault (R-UPG-13, 30 to 41)."""

from __future__ import annotations

import unittest

from testkit import galaxy_source
from testkit.bank import BankData, BankSection
from testkit.checks import Checks
from testkit.profiles.upgrades import spec as upgrades
from testkit.profiles.upgrades import upgrades_grenade as grenade
from testkit.profiles.upgrades.upgrades_base import COMMANDER, OTHER_BODY
from testkit.tests.upgrades.checkrun import SectionCase, failed, run, tagged

MAP_GRENADE = upgrades.ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "systems" / "upgrades" / "grenade.galaxy"
STUN, BLAST, BURN = grenade.STUN, grenade.BLAST, grenade.BURN


def throw(kind: int, near: int = 0, far: int = 0, cold: int = 0) -> BankSection:
    """What gf_UggBank writes after one throw: the loss of the enemies in and
    outside the rank 1 radius, none for the own and the allied unit."""
    return {
        "LossA": near,
        "LossB": near,
        "LossC": far,
        "LossOwn": 0,
        "LossAlly": 0,
        "Throws": 1,
        "Cold": cold,
        "Refused": 0,
        "Type": kind,
    }


def cycle_rows() -> BankSection:
    return {
        "noneType": -1,
        "noneAim": False,
        "noneClick": False,
        "noneIdle": 2,
        "noneCycles": 0,
        "noneThrows": 0,
        "noneAimStarts": 0,
        "twoSeq": "2020",
        "twoCycles": 4,
        "twoAimStarts": 0,
        "holdAim": True,
        "holdPose": 55,
        "holdType": STUN,
        "upAim": False,
        "upStarts": 1,
        "upEnds": 1,
        "upThrows": 0,
        "upCycles": 4,
        "upType": STUN,
        "oneSeq": "000",
    }


def blast(rank: int) -> BankData:
    loss = grenade.BLAST_LOSS[rank]
    far = 0 if rank == 1 else loss
    first = {
        "Radius": str(grenade.RADIUS[rank]),
        "Amount": str(loss // 1000),
        "Clicked": True,
        "AtOnceLossA": 0,
        "HitLoop": 9,
        "ToOff100": 0,
        "Energy": 0,
        "LossHero": 0,
        "Left1000": 6400,
        "ColdClicked": True,
        **throw(BLAST, loss, far),
    }
    return {f"r{rank}": first, f"r{rank}Cold": throw(BLAST, loss, far, cold=1)}


def blast_rows() -> BankSection:
    return tagged(
        {**blast(1), **blast(5)},
        farThrows=1,
        farTo100=grenade.RANGE,
        selfThrows=1,
        selfLoss=0,
        ownType=BLAST,
        ownClicked=True,
        ownThrows=2,
        ownCold=0,
        ownLast=BLAST,
    )


def stun(rank: int) -> BankSection:
    loops = round(grenade.STUN_TIME[rank] * 16)
    return {
        "Duration": str(grenade.STUN_TIME[rank]),
        "Clicked": True,
        "FirstLoop": 9,
        "StunLoops": loops,
        "MovedOn100": 0,
        "MovedAfter100": 400,
        "OthersLoops": 0,
        "FarLoops": 0 if rank == 1 else loops,
        "WalkerLoss": 0,
        **throw(STUN),
    }


def stun_rows() -> BankSection:
    return tagged({"r1": stun(1), "r5": stun(5)})


def burn(rank: int) -> BankSection:
    whole = grenade.BURN_HIT[rank] * grenade.BURN_HITS * 1000
    return {
        "Amount": str(grenade.BURN_HIT[rank]),
        "Clicked": True,
        "FirstLoop": 9,
        "LastLoop": 81,
        "Hits": grenade.BURN_HITS,
        "Raw": "9:2000 17:2000 ",
        **throw(BURN, whole, 0 if rank == 1 else whole),
    }


def burn_rows() -> BankSection:
    return tagged({"r1": burn(1), "r5": burn(5)})


def end_rows() -> BankSection:
    return {
        "tps": True,
        "aim": True,
        "crossNull": False,
        "clickThrows": 1,
        "clickRefused": 0,
        "clickTarget": False,
        "clickShot": 0,
        "clickCdMs": 0,
        "clickAttack": False,
        "clickLoss": grenade.BLAST_LOSS[1],
        "switchAimBefore": True,
        "bodyType": OTHER_BODY,
        "switchAim": False,
        "switchDown": False,
        "switchEnds": 1,
        "switchThrows": 0,
        "kAim": False,
        "kClick": False,
        "kIdle": 1,
        "kThrows": 0,
        "kRankOf": 1,
        "backType": COMMANDER,
    }


def pitch_rows() -> BankSection:
    """In Actions the pose follows the camera (down 30, up 70); in Point & Click it stays level (40)."""
    rows: BankSection = {"tps": True, "pncTps": False, "level": 40}
    for tag, pose in (("down", 30), ("up", 70), ("pncDown", 40), ("pncUp", 40)):
        camera = pose if tag in ("down", "up") else (20 if tag == "pncDown" else 80)
        rows.update(
            {f"{tag}Pose": pose, f"{tag}Camera": camera, f"{tag}Weapon": 0, f"{tag}Pitch10": 0, f"{tag}Aim": True}
        )
    return rows


class GrenadeValueTests(unittest.TestCase):
    """The numbers the checks hold are the map's (systems/upgrades/grenade.galaxy) and R-UPG-36 to 39."""

    def setUp(self) -> None:
        self.text = galaxy_source.read(MAP_GRENADE)

    def value(self, kind: str, name: str) -> float:
        return float(galaxy_source.constant(self.text, kind, name))

    def test_by_rank(self) -> None:
        for rank in (1, 5):
            radius = self.value("fixed", "c_GRENADE_RADIUS_0") + self.value("fixed", "c_GRENADE_RADIUS_STEP") * rank
            self.assertEqual(radius, grenade.RADIUS[rank])
            stun_time = self.value("fixed", "c_GRENADE_STUN_0") + self.value("fixed", "c_GRENADE_STUN_STEP") * rank
            self.assertEqual(stun_time, grenade.STUN_TIME[rank])
            blast_loss = self.value("int", "c_GRENADE_BLAST_0") + self.value("int", "c_GRENADE_BLAST_STEP") * rank
            self.assertEqual(blast_loss * 1000, grenade.BLAST_LOSS[rank])
            # The fire: damage a second in the script, one hit each half second in the data.
            second = self.value("int", "c_GRENADE_BURN_0") + self.value("int", "c_GRENADE_BURN_STEP") * rank
            self.assertEqual(second, grenade.BURN_HIT[rank] * 2)

    def test_range_and_cooldown(self) -> None:
        self.assertEqual(self.value("fixed", "c_GRENADE_RANGE") * 100, grenade.RANGE)
        self.assertEqual(self.value("fixed", "c_GRENADE_COOLDOWN") * 1000, grenade.COOLDOWN)


class GrenadeCycleTests(SectionCase):
    section = "grenade_cycle"

    def check(self, checks: Checks) -> None:
        grenade.check_cycle(checks)

    def rows(self) -> BankSection:
        return cycle_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(20)

    def test_an_aim_with_no_type_fails(self) -> None:
        self.assertEqual(self.fails(noneAim=True, noneAimStarts=1), ["noneAim", "noneAimStarts"])

    def test_a_throw_with_no_type_fails(self) -> None:
        self.assertEqual(self.fails(noneClick=True, noneThrows=1), ["noneClick", "noneThrows"])

    def test_a_tap_onto_a_type_tosh_lacks_fails(self) -> None:
        self.assertEqual(self.fails(twoSeq="1201"), ["twoSeq"])

    def test_a_tap_that_aims_fails(self) -> None:
        self.assertEqual(self.fails(twoAimStarts=1), ["twoAimStarts"])

    def test_a_hold_that_does_not_aim_fails(self) -> None:
        self.assertEqual(self.fails(holdAim=False, holdPose=0), ["holdAim", "holdPose"])

    def test_a_release_that_throws_fails(self) -> None:
        self.assertEqual(self.fails(upThrows=1), ["upThrows"])

    def test_a_release_that_keeps_the_aim_fails(self) -> None:
        self.assertEqual(self.fails(upAim=True, upEnds=0), ["upAim", "upEnds"])

    def test_a_release_of_a_hold_counted_as_a_tap_fails(self) -> None:
        self.assertEqual(self.fails(upCycles=5, upType=BURN), ["upCycles", "upType"])


class GrenadeBlastTests(SectionCase):
    section = "grenade_blast"

    def check(self, checks: Checks) -> None:
        grenade.check_blast(checks)

    def rows(self) -> BankSection:
        return blast_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(50)

    def test_a_rank_with_the_radius_of_rank_one_fails(self) -> None:
        got = self.fails(r5Radius="2", r5LossC=0, r5ColdLossC=0)
        self.assertEqual(got, ["r5 Radius", "r5LossC"])

    def test_damage_at_the_click_fails(self) -> None:
        # R-UPG-34: the grenade flies first.
        self.assertEqual(self.fails(r1AtOnceLossA=20000, r1HitLoop=1), ["r1AtOnceLossA", "r1HitLoop"])

    def test_an_energy_cost_fails(self) -> None:
        self.assertEqual(self.fails(r1Energy=25000), ["r1Energy"])

    def test_friendly_fire_fails(self) -> None:
        self.assertEqual(self.fails(r1LossOwn=20000), ["r1LossOwn"])
        self.assertEqual(self.fails(r5LossAlly=60000), ["r5LossAlly"])
        self.assertEqual(self.fails(r5LossHero=60000), ["r5LossHero"])
        self.assertEqual(self.fails(selfLoss=20000), ["selfLoss"])

    def test_damage_outside_the_radius_fails(self) -> None:
        self.assertEqual(self.fails(r1LossC=20000, r1ColdLossC=20000), ["r1LossC"])

    def test_a_throw_inside_the_cooldown_fails(self) -> None:
        got = self.fails(r1ColdThrows=2, r1ColdCold=0, r1ColdLossA=40000)
        self.assertEqual(got, ["r1ColdThrows", "r1ColdCold", "r1ColdLossA"])

    def test_a_cold_click_that_shoots_fails(self) -> None:
        # The click in the aim is the grenade's, also when nothing is thrown.
        self.assertEqual(self.fails(r5ColdClicked=False), ["r5ColdClicked"])

    def test_a_throw_past_the_range_fails(self) -> None:
        self.assertEqual(self.fails(farTo100=2500), ["farTo100"])

    def test_one_cooldown_for_all_types_fails(self) -> None:
        self.assertEqual(self.fails(ownThrows=1, ownCold=1, ownLast=STUN), ["ownThrows", "ownCold", "ownLast"])


class GrenadeStunTests(SectionCase):
    section = "grenade_stun"

    def check(self, checks: Checks) -> None:
        grenade.check_stun(checks)

    def rows(self) -> BankSection:
        return stun_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(32)

    def test_a_stun_of_the_wrong_length_fails(self) -> None:
        self.assertEqual(self.fails(r5StunLoops=16), ["r5StunLoops"])

    def test_a_stunned_unit_that_walks_fails(self) -> None:
        self.assertEqual(self.fails(r1MovedOn100=140), ["r1MovedOn100"])

    def test_a_unit_that_never_walks_proves_nothing(self) -> None:
        self.assertEqual(self.fails(r1MovedAfter100=0), ["r1MovedAfter100"])

    def test_a_stun_that_hurts_fails(self) -> None:
        self.assertEqual(self.fails(r1WalkerLoss=5000), ["r1WalkerLoss"])
        self.assertEqual(self.fails(r5LossA=10000, r5LossB=10000), ["r5LossA"])

    def test_a_stunned_friend_or_structure_fails(self) -> None:
        self.assertEqual(self.fails(r5OthersLoops=48), ["r5OthersLoops"])

    def test_the_radius_by_rank(self) -> None:
        self.assertEqual(self.fails(r1FarLoops=16), ["r1FarLoops"])
        self.assertEqual(self.fails(r5FarLoops=0), ["r5FarLoops"])


class GrenadeBurnTests(SectionCase):
    section = "grenade_burn"

    def check(self, checks: Checks) -> None:
        grenade.check_burn(checks)

    def rows(self) -> BankSection:
        return burn_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(30)

    def test_one_hit_and_no_fire_fails(self) -> None:
        got = self.fails(r1Hits=1, r1LastLoop=9, r1LossA=2000, r1LossB=2000)
        self.assertEqual(got, ["r1Hits", "r1 the fire lasts", "r1LossA", "r1LossB"])

    def test_a_fire_that_never_ends_fails(self) -> None:
        got = self.fails(r5Hits=14, r5LastLoop=120, r5LossA=84000, r5LossB=84000, r5LossC=84000)
        self.assertEqual(got, ["r5Hits", "r5 the fire lasts", "r5LastLoop", "r5LossA", "r5LossB", "r5LossC"])

    def test_the_damage_of_rank_one_at_rank_five_fails(self) -> None:
        row = burn(1)
        got = self.fails(r5Amount=row["Amount"], r5LossA=row["LossA"], r5LossB=row["LossB"], r5LossC=row["LossA"])
        self.assertEqual(got, ["r5 Amount", "r5LossA", "r5LossB", "r5LossC"])

    def test_fire_outside_the_radius_fails(self) -> None:
        self.assertEqual(self.fails(r1LossC=20000), ["r1LossC"])

    def test_a_burnt_friend_fails(self) -> None:
        self.assertEqual(self.fails(r1LossAlly=20000), ["r1LossAlly"])


class GrenadeEndTests(SectionCase):
    section = "grenade_end"

    def check(self, checks: Checks) -> None:
        grenade.check_end(checks)

    def rows(self) -> BankSection:
        return end_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(22)

    def test_a_miss_passes_too(self) -> None:
        self.assertEqual(self.fails(clickLoss=0), [])

    def test_a_click_that_also_shoots_fails(self) -> None:
        got = self.fails(clickShot=1, clickCdMs=860, clickAttack=True, clickLoss=22500)
        self.assertEqual(got, ["clickShot", "clickCdMs", "clickAttack", "the click's damage is the grenade's or none"])

    def test_a_click_that_takes_a_ui_target_fails(self) -> None:
        self.assertEqual(self.fails(clickTarget=True), ["clickTarget"])

    def test_a_refused_throw_proves_nothing(self) -> None:
        self.assertEqual(
            self.fails(clickThrows=0, clickRefused=1, crossNull=True), ["crossNull", "clickThrows", "clickRefused"]
        )

    def test_an_aim_kept_over_the_switch_fails(self) -> None:
        self.assertEqual(
            self.fails(switchAim=True, switchDown=True, switchEnds=0), ["switchAim", "switchDown", "switchEnds"]
        )

    def test_a_throw_at_the_switch_fails(self) -> None:
        self.assertEqual(self.fails(switchThrows=1), ["switchThrows"])

    def test_a_grenade_on_kerrigan_fails(self) -> None:
        self.assertEqual(self.fails(kAim=True, kClick=True, kThrows=1, kIdle=0), ["kAim", "kClick", "kIdle", "kThrows"])


class GrenadePitchTests(SectionCase):
    section = "grenade_pitch"

    def check(self, checks: Checks) -> None:
        grenade.check_pitch(checks)

    def rows(self) -> BankSection:
        return pitch_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(11)

    def test_a_pose_that_ignores_the_camera_fails(self) -> None:
        # The bug of 2026-12-02: the step came from the crosshair point's height.
        got = self.fails(downPose=40, upPose=40)
        self.assertEqual(
            got, ["down pose step is the camera's", "up pose step is the camera's", "looking up raises the pose step"]
        )

    def test_an_upside_down_pitch_fails(self) -> None:
        got = self.fails(downPose=70, downCamera=70, upPose=30, upCamera=30)
        self.assertEqual(got, ["looking up raises the pose step"])

    def test_a_camera_pitch_in_point_and_click_fails(self) -> None:
        self.assertEqual(self.fails(pncUpPose=80), ["pncUp pose stays level"])

    def test_no_aim_proves_nothing(self) -> None:
        self.assertEqual(self.fails(upAim=False), ["upAim"])


class GrenadeGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self) -> None:
        data = {
            "grenade_cycle": cycle_rows(),
            "grenade_blast": blast_rows(),
            "grenade_stun": stun_rows(),
            "grenade_burn": burn_rows(),
            "grenade_pitch": pitch_rows(),
            "grenade_end": end_rows(),
        }
        checks = run(grenade.check_grenade, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row.section for row in checks.results}, set(data))


if __name__ == "__main__":
    unittest.main()
