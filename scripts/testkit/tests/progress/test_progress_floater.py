"""Host tests for the progression profile: the `weapon` and `floater` groups' arithmetic and checks."""

from __future__ import annotations

import math
import unittest

from pydantic import BaseModel, ConfigDict

from hitvolumes.records import Box, Capsule, HitVolumes, Sphere, UnitRecord
from testkit.bank import BankData, BankSection, BankValue
from testkit.checks import Checks
from testkit.profiles.progress import spec as progress


def weapon_section(hits: list[int], air: int = 0) -> BankSection:
    """The tosh_damage scenario as the harness banks it."""
    return {
        "heroWeapon": "ToshAuto",
        "weaponEffect": "SCOBAToshShot",
        "shotEffect": "ToshU",
        "amount": "1",
        "random": "3",
        "armor1000": 0,
        "regen1000": 0,
        "alive": True,
        "hits": len(hits),
        "min1000": min(hits),
        "max1000": max(hits),
        "out": len([d for d in hits if not progress.TOSH_MIN_1000 <= d <= progress.TOSH_MAX_1000]),
        "raw": ",".join(str(d) for d in hits),
        "air1000": air,
    }


class ProgressWeaponCheckTests(unittest.TestCase):
    def failures(self, section: BankSection) -> int:
        checks = Checks({"tosh_damage": section})
        progress.check_weapon(checks)
        return checks.failures

    def test_one_to_four_passes(self) -> None:
        self.assertEqual(self.failures(weapon_section([1000, 2000, 3000, 4000] * 15)), 0)

    def test_fractions_inside_the_range_pass(self) -> None:
        self.assertEqual(self.failures(weapon_section([1000 + 50 * n for n in range(60)])), 0)

    def test_old_damage_fails(self) -> None:
        # 8 to 12: the damage before R-PROG-40.
        self.assertGreater(self.failures(weapon_section([8000, 9000, 10000, 11000, 12000] * 12)), 0)

    def test_no_random_part_fails(self) -> None:
        self.assertGreater(self.failures(weapon_section([1000] * 60)), 0)

    def test_a_hit_above_four_fails(self) -> None:
        self.assertGreater(self.failures(weapon_section([1000, 2000, 3000, 4000] * 14 + [1000, 2000, 3000, 5000])), 0)

    def test_range_not_reached_fails(self) -> None:
        # 1 to 3 only: the top of the range never comes.
        self.assertGreater(self.failures(weapon_section([1000, 2000, 3000] * 20)), 0)

    def test_air_shot_damage_fails(self) -> None:
        self.assertGreater(self.failures(weapon_section([1000, 2000, 3000, 4000] * 15, air=2000)), 0)

    def test_missing_hits_fail(self) -> None:
        self.assertGreater(self.failures(weapon_section([1000, 4000] * 10)), 0)


# Hit volume data for the checks: a Marine with its middle at 0.5, a Thor at
# 3.0, a Mutalisk at 0.6. The Hive has shapes and is unpickable: no volume.
VOLUMES = HitVolumes(
    units={
        "Marine": UnitRecord(source="fuzzy", shapes=[Sphere(c=(0.0, 0.0, 0.5), r=0.4)]),
        "Thor": UnitRecord(source="fuzzy", shapes=[Capsule(a=(0.0, 0.0, 1.0), b=(0.0, 1.0, 5.0), r=1.0)]),
        "Mutalisk": UnitRecord(
            source="fuzzy",
            shapes=[Box(c=(0.0, 0.0, 0.6), u=((1, 0, 0), (0, 1, 0), (0, 0, 1)), h=(0.5, 0.3, 0.2))],
        ),
        "Hive": UnitRecord(source="fuzzy", shapes=[Sphere(c=(0.0, 0.0, 2.0), r=2.0)]),
    }
)
MARINE_MID = 0.5


def start_row(key: str, unit_type: str, mid: int | None, unit_height: int = 0) -> BankSection:
    """One unit type of the floater_start scenario as the harness banks it."""
    row: BankSection = {
        f"{key}Type": unit_type,
        f"{key}Valid": True,
        f"{key}Known": mid is not None,
        f"{key}UnitHeight1000": unit_height,
        f"{key}Start1000": unit_height + (mid or 0),
        f"{key}Missing": 0,
    }
    if mid is not None:
        row[f"{key}Mid1000"] = mid
        row[f"{key}Shapes"] = 1
    return row


def start_section() -> BankSection:
    return {
        **start_row("marine", "Marine", 500),
        **start_row("thor", "Thor", 3000),
        **start_row("flyer", "Mutalisk", 600, 3750),
        **start_row("none", "Hive", None),
    }


def math_section() -> BankSection:
    out: BankSection = {}
    for key, start in zip(("low", "high"), progress.ARC_MATH_STARTS, strict=True):
        out.update(
            {
                f"{key}Start1000": int(start * 1000),
                f"{key}Flight1000": int(progress.arc_flight(start, 4.0) * 1000),
                f"{key}Top1000": int(progress.arc_top(start, 4.0) * 1000),
                f"{key}Back1000": int(start * 1000),
                f"{key}Land1000": 0,
                f"{key}Late1000": 0,
            }
        )
    return out


class Arc(BaseModel):
    """One damage number's arc: up speed, side, view yaw, side speed, start; the trace when not the arc's own."""

    model_config = ConfigDict(frozen=True)

    up: float = 4.0
    sign: int = 1
    yaw: float = 90.0
    side: float = 1.5
    trace: list[int] | None = None
    on: list[int] | None = None
    start: float = MARINE_MID


def arc_sections(shot: Arc | None = None) -> BankData:
    """The floater scenarios as the harness banks them, from the arc itself."""
    shot = Arc() if shot is None else shot
    up, sign, yaw, side, start = shot.up, shot.sign, shot.yaw, shot.side, shot.start
    flight = progress.arc_flight(start, up)
    ages = [progress.ARC_LOOP * (n + 1) for n in range(28)]
    trace = shot.trace
    if trace is None:
        trace = [int(progress.arc_height(start, up, age) * 1000) if age < flight else 0 for age in ages]
    on = shot.on
    if on is None:
        on = [1 if age < flight else 0 for age in ages]
    angle = math.radians(yaw - 90.0 * sign)
    many, pool = progress.ARC_MANY, progress.ARC_POOL
    arc: BankSection = {
        "t0Count": 5,
        "t0Landed": 5,
        "t0Flying": 0,
        "otherDamage1000": 2000,
        "airDamage1000": 0,
        "noneCount": 5,
        "noneLanded": 5,
        "noneFlying": 0,
        "oneCount": 6,
        "oneLanded": 5,
        "oneFlying": 1,
        "start1000": int(start * 1000),
        "victimStart1000": int(start * 1000),
        "damage1000": 3000,
        "up1000": int(up * 1000),
        "flight1000": int(flight * 1000),
        "sideX1000": int(math.cos(angle) * side * 1000),
        "sideY1000": int(math.sin(angle) * side * 1000),
        "sign": sign,
        "yaw1000": int(yaw * 1000),
        "startDist1000": 300,
        "trace": ",".join(str(h) for h in trace),
        "on": ",".join(str(flag) for flag in on),
        "doneCount": 6,
        "doneLanded": 6,
        "doneFlying": 0,
        "right": 13,
        "left": 11,
        "upMin1000": 3520,
        "upMax1000": 4480,
        "manyCount": 6 + many,
        "manyLanded": 6 + many - 3,
        "manyFlying": 3,
        "manyDoneCount": 6 + many,
        "manyDoneLanded": 6 + many,
        "manyDoneFlying": 0,
        "pool": pool,
        "burstCount": 6 + many + pool + 12,
        "burstLanded": 6 + many,
        "burstFlying": pool,
        "burstDoneCount": 6 + many + pool + 12,
        "burstDoneLanded": 6 + many + pool,
        "burstDoneFlying": 0,
    }
    return {"floater_math": math_section(), "floater_start": start_section(), "floater_arc": arc}


class ProgressFloaterArithmeticTests(unittest.TestCase):
    def test_arc_starts_at_the_start_height_and_ends_on_the_ground(self) -> None:
        for start in (0.0, 0.5, 3.0):
            for up in (3.5, 4.0, 4.5):
                self.assertAlmostEqual(progress.arc_height(start, up, 0.0), start)
                self.assertAlmostEqual(progress.arc_height(start, up, progress.arc_flight(start, up)), 0.0, places=6)

    def test_arc_top_is_above_the_start_and_halfway_back(self) -> None:
        start, up = 0.5, 4.0
        top_at = up / progress.ARC_GRAVITY
        self.assertAlmostEqual(progress.arc_height(start, up, top_at), progress.arc_top(start, up))
        self.assertGreater(progress.arc_top(start, up), start)
        self.assertAlmostEqual(progress.arc_height(start, up, 2.0 * top_at), start)

    def test_arc_never_below_the_ground(self) -> None:
        self.assertEqual(progress.arc_height(0.5, 4.0, 10.0), 0.0)

    def test_a_higher_start_flies_longer(self) -> None:
        self.assertGreater(progress.arc_flight(3.0, 4.0), progress.arc_flight(0.5, 4.0))

    def test_fall_is_gravity(self) -> None:
        # Equal time steps: the height changes by g x step^2 less each step.
        step = 0.1
        h = [progress.arc_height(3.0, 4.0, step * n) for n in range(4)]
        self.assertAlmostEqual((h[2] - h[1]) - (h[1] - h[0]), -progress.ARC_GRAVITY * step * step)
        self.assertAlmostEqual((h[3] - h[2]) - (h[2] - h[1]), -progress.ARC_GRAVITY * step * step)


class ProgressVolumeMidTests(unittest.TestCase):
    def mid(self, unit_type: str) -> float:
        got = progress.volume_mid(unit_type, VOLUMES)
        assert got is not None, unit_type
        return got

    def test_middle_of_each_shape_kind(self) -> None:
        self.assertAlmostEqual(self.mid("Marine"), 0.5)
        # The capsule's ends are at z 1 and 5, each with radius 1: 0 to 6.
        self.assertAlmostEqual(self.mid("Thor"), 3.0)
        self.assertAlmostEqual(self.mid("Mutalisk"), 0.6)

    def test_no_volume(self) -> None:
        # Unpickable scenery has shapes in the data and no volume in the map.
        self.assertIsNone(progress.volume_mid("Hive", VOLUMES))
        self.assertIsNone(progress.volume_mid("NoSuchUnit", VOLUMES))

    def test_committed_data_has_the_scenario_types(self) -> None:
        marine, thor = progress.volume_mid("Marine"), progress.volume_mid("Thor")
        self.assertIsNotNone(progress.volume_mid("Mutalisk"))
        self.assertIsNone(progress.volume_mid("Hive"))
        assert marine is not None
        assert thor is not None
        # The scenario's own negative needs these: a Marine is not at 1.6, a Thor is higher.
        self.assertGreater(abs(marine * 1000 - progress.ARC_OLD_HEIGHT_1000), 500)
        self.assertGreater(thor, marine + 1.0)


class ProgressFloaterStartCheckTests(unittest.TestCase):
    def failures(self, **changes: BankValue) -> int:
        section = start_section()
        section.update(changes)
        checks = Checks({"floater_start": section})
        progress.check_floater_start(checks, VOLUMES)
        return checks.failures

    def test_good_start_passes(self) -> None:
        self.assertEqual(self.failures(), 0)

    def test_old_fixed_height_fails(self) -> None:
        self.assertGreater(self.failures(marineMid1000=1600, marineStart1000=1600), 0)

    def test_one_height_for_every_unit_fails(self) -> None:
        self.assertGreater(self.failures(thorMid1000=500, thorStart1000=500), 0)

    def test_middle_that_is_not_the_data_fails(self) -> None:
        self.assertGreater(self.failures(thorMid1000=4000, thorStart1000=4000), 0)

    def test_flyer_start_without_its_height_fails(self) -> None:
        self.assertGreater(self.failures(flyerStart1000=600), 0)

    def test_flyer_on_the_ground_fails(self) -> None:
        self.assertGreater(self.failures(flyerUnitHeight1000=0, flyerStart1000=600), 0)

    def test_made_up_height_without_a_volume_fails(self) -> None:
        self.assertGreater(self.failures(noneStart1000=1600), 0)

    def test_volume_for_the_scenery_fails(self) -> None:
        self.assertGreater(self.failures(noneKnown=True), 0)

    def test_lookup_that_counts_a_missing_type_fails(self) -> None:
        self.assertGreater(self.failures(noneMissing=1), 0)


class ProgressFloaterCheckTests(unittest.TestCase):
    def failures(self, data: BankData) -> int:
        checks = Checks(data)
        progress.check_floater(checks, VOLUMES)
        return checks.failures

    def test_arc_from_another_height_than_its_victim_fails(self) -> None:
        # The old arc: every number from 1.6, whatever the unit.
        data = arc_sections(Arc(start=1.6))
        data["floater_arc"]["victimStart1000"] = int(MARINE_MID * 1000)
        self.assertGreater(self.failures(data), 0)

    def test_arc_start_that_is_not_the_volume_middle_fails(self) -> None:
        self.assertGreater(self.failures(arc_sections(Arc(start=1.6))), 0)

    def test_good_arc_passes_to_either_side(self) -> None:
        for sign in (1, -1):
            for yaw in (90.0, 0.0, 215.0):
                self.assertEqual(self.failures(arc_sections(Arc(sign=sign, yaw=yaw))), 0, (sign, yaw))

    def test_straight_rise_fails(self) -> None:
        # The old floater: up at a steady 1.05 per second for 1.6 s, never down.
        rise = [int((MARINE_MID + 1.05 * progress.ARC_LOOP * (n + 1)) * 1000) for n in range(28)]
        self.assertGreater(self.failures(arc_sections(Arc(trace=rise, on=[1] * 25 + [0] * 3))), 0)

    def test_number_that_never_lands_fails(self) -> None:
        data = arc_sections()
        data["floater_arc"]["on"] = ",".join(["1"] * 28)
        self.assertGreater(self.failures(data), 0)

    def test_number_that_rises_again_fails(self) -> None:
        data = arc_sections()
        trace = [int(h) for h in str(data["floater_arc"]["trace"]).split(",")]
        trace[12] = trace[11] + 300
        data["floater_arc"]["trace"] = ",".join(str(h) for h in trace)
        self.assertGreater(self.failures(data), 0)

    def test_push_along_the_view_fails(self) -> None:
        data = arc_sections()
        arc = data["floater_arc"]
        arc["sideX1000"], arc["sideY1000"] = arc["sideY1000"], arc["sideX1000"]
        self.assertGreater(self.failures(data), 0)

    def test_push_to_the_other_side_than_its_sign_fails(self) -> None:
        data = arc_sections(Arc(sign=1))
        data["floater_arc"]["sign"] = -1
        self.assertGreater(self.failures(data), 0)

    def test_one_side_only_fails(self) -> None:
        data = arc_sections()
        data["floater_arc"]["right"], data["floater_arc"]["left"] = 24, 0
        self.assertGreater(self.failures(data), 0)

    def test_number_for_a_unit_that_is_no_hero_fails(self) -> None:
        data = arc_sections()
        data["floater_arc"]["noneCount"] = 6
        self.assertGreater(self.failures(data), 0)

    def test_number_left_in_flight_fails(self) -> None:
        data = arc_sections()
        data["floater_arc"]["burstDoneFlying"] = 2
        self.assertGreater(self.failures(data), 0)

    def test_more_in_flight_than_slots_fails(self) -> None:
        data = arc_sections()
        data["floater_arc"]["burstFlying"] = progress.ARC_POOL + 12
        self.assertGreater(self.failures(data), 0)

    def test_wrong_gravity_in_the_map_fails(self) -> None:
        # Half the gravity: the flight is longer and the top higher.
        data = arc_sections()
        data["floater_math"]["lowFlight1000"] = 1900
        self.assertGreater(self.failures(data), 0)


if __name__ == "__main__":
    unittest.main()
