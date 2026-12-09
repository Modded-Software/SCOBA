"""The walk pace of every scaled unit by the engine's pace law (mapgen/unitscale/pacecheck.py, R-USC-44)."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from mapgen.unitscale import config, pacecheck
from mapgen.unitscale.pacecheck import Change, Data, change, changes
from skillsheet.stack import Stack

ACTORS = """<Catalog>
<CActorUnit id="Tank"><Model value="Tank"/><WalkAnimMoveSpeed value="2"/>{tank}</CActorUnit>
<CActorUnit id="Bug"><Model value="Bug"/><WalkAnimMoveSpeed value="{bug_walk}"/>{bug}</CActorUnit>
<CActorUnit id="Egg"><Model value="Egg"/><WalkAnimMoveSpeed value="0"/></CActorUnit>
<CActorUnit id="Post"><Model value="Post"/><WalkAnimMoveSpeed value="2"/></CActorUnit>
</Catalog>"""
MODELS = """<Catalog>
<CModel id="Tank"><ScaleMax value="0.5,0.5,0.5"/><ScaleMin value="0.5,0.5,0.5"/></CModel>
<CModel id="Bug"/><CModel id="Egg"/><CModel id="Post"/>
</Catalog>"""
UNITS = """<Catalog>
<CUnit id="Tank"><Speed value="{tank}"/></CUnit>
<CUnit id="Bug"><Speed value="{bug}"/></CUnit>
<CUnit id="Egg"><Speed value="1"/></CUnit>
<CUnit id="Post"/>
</Catalog>"""
# Units whose size is not their factor (unit_scale.json): a declared Scale
# floor above it (Battlecruiser, Queen), or a patched visual (the Viking in
# both forms: factor 3, look 3 from unit_patches.toml, operator 2026-12-09).
# (speed factor, size factor). Every other air unit has speed = 2 x size
# (R-USC-43, operator 2026-12-09). A ground unit keeps its stock speed, the
# largest (factor 6 and up) twice it.
FLOORED = {
    "Battlecruiser": (24.0, 16.0),
    "Queen": (1.0, 2.5),
    "VikingAssault": (1.0, 3.0),
    "VikingFighter": (6.0, 3.0),
}
AIR_BOOST = config.AIR_SPEED_BOOST
LARGE = ("Thor", "ThorWreckage", "Ultralisk")  # ground units of factor 6 (stock supply 6)
# Every air unit steps faster than stock: speed 2 x the factor on a size of
# the factor (the engine paces the clip by speed / size). The Viking
# Fighter: speed 6 on a look of 3, x2. The Battlecruiser: 24 on 16, x1.5.
FASTER = ["Banshee", "Battlecruiser", "BroodLord", "BroodLordCocoon", "Corruptor", "Liberator"]
# The one ground unit: the Predator, drawn 0.8 (its patch, operator
# 2026-12-09: "keep it small") at stock speed, steps 1 / 0.8 = 1.25x.
FASTER += ["Medivac", "Mutalisk", "Predator", "Raven", "VikingFighter", "Viper"]
NEAR = 3  # decimal places: the plan writes six
# Every actor that carried the tool's WalkAnimMoveSpeed until 2026-12-08 and has a speed.
# The Broodling and the Locust in both forms left the plan (operator 2026-12-08: stock size).
# Since 2026-12-09 also the patched walkers: Brakk, Goliath, InfestedSiegeBreaker,
# Kraith, Marauder, Marine, Mitosaurus A/B/C, Predator, RoachCorpser (11).
MOVERS = 43
UNSCALED = ("Broodling", "LocustMP", "LocustMPFlying")


def data(tank_scale: str, bug_scale: str, tank_speed: float, bug_speed: float, bug_walk: float = 1.5) -> Data:
    actors = ACTORS.format(tank=tank_scale, bug=bug_scale, bug_walk=bug_walk)
    units = UNITS.format(tank=tank_speed, bug=bug_speed)
    return Data(
        actors=Stack([ET.fromstring(actors)], "CActor"),
        models=Stack([ET.fromstring(MODELS)], "CModel"),
        units=Stack([ET.fromstring(units)], "CUnit"),
    )


BEFORE = data("", "", 2.25, 3.0)
SCALE3 = '<Scale value="3,3,3"/>'


class ChangeTest(unittest.TestCase):
    def test_speed_and_size_by_one_factor_keep_the_pace(self) -> None:
        got = change(BEFORE, data(SCALE3, SCALE3, 6.75, 9.0), "Tank")
        assert got is not None
        self.assertEqual((got.speed, got.size, got.walk), (3.0, 3.0, 1.0))
        self.assertTrue(got.kept)

    def test_a_larger_size_than_speed_slows_the_pace(self) -> None:
        got = change(BEFORE, data('<Scale value="4,4,4"/>', "", 6.75, 3.0), "Tank")
        assert got is not None
        self.assertAlmostEqual(got.pace, 0.75)
        # Negative.
        self.assertFalse(got.kept)

    def test_a_scaled_walk_value_slows_the_pace_by_the_factor(self) -> None:
        # Negative: the defect of 2026-12-08, WalkAnimMoveSpeed x 3 beside Scale x 3.
        got = change(BEFORE, data(SCALE3, SCALE3, 6.75, 9.0, bug_walk=4.5), "Bug")
        assert got is not None
        self.assertAlmostEqual(got.pace, 1 / 3)
        self.assertFalse(got.kept)

    def test_no_walk_value_or_no_speed_gives_no_row(self) -> None:
        # Negative.
        after = data(SCALE3, SCALE3, 6.75, 9.0)
        self.assertIsNone(change(BEFORE, after, "Egg"))
        self.assertIsNone(change(BEFORE, after, "Post"))
        self.assertEqual([c.unit for c in changes(BEFORE, after, ("Tank", "Post", "Egg", "Bug"))], ["Bug", "Tank"])


class BuiltMapTest(unittest.TestCase):
    """The plan's units: the map's source against the built map."""

    found: list[Change]

    @classmethod
    def setUpClass(cls) -> None:
        cls.found = pacecheck.built_changes()

    def test_every_mover_is_read(self) -> None:
        self.assertEqual(len(self.found), MOVERS, [c.unit for c in self.found])

    def test_the_broodling_and_the_locust_are_not_scaled(self) -> None:
        # Negative: the plan names none of them, so the tool changes none.
        self.assertEqual([c.unit for c in self.found if c.unit in UNSCALED], [])

    def test_the_tool_leaves_every_walk_value(self) -> None:
        self.assertEqual([c.unit for c in self.found if c.walk != 1.0], [])

    def plain(self, air: bool) -> list[Change]:
        return [c for c in self.found if c.air is air and c.unit not in FLOORED]

    def test_both_kinds_are_read(self) -> None:
        self.assertTrue(self.plain(air=True))
        self.assertTrue(self.plain(air=False))

    def test_an_air_unit_moves_twice_its_size(self) -> None:
        for c in self.plain(air=True):
            self.assertAlmostEqual(c.speed, AIR_BOOST * c.size, NEAR, c.unit)
            self.assertAlmostEqual(c.pace, AIR_BOOST, NEAR, c.unit)

    def test_a_ground_unit_keeps_its_stock_speed(self) -> None:
        ground = [c for c in self.found if not c.air and c.unit not in LARGE]
        self.assertGreater(len(ground), len(FLOORED))
        for c in ground:
            self.assertEqual(c.speed, 1.0, c.unit)
            # Its legs step slower by its size: feet on the ground.
            self.assertAlmostEqual(c.pace, 1 / c.size, NEAR, c.unit)

    def test_the_largest_ground_units_move_twice_stock(self) -> None:
        large = {c.unit: c for c in self.found if c.unit in LARGE}
        self.assertEqual(sorted(large), sorted(LARGE))
        for c in large.values():
            self.assertEqual(c.speed, config.LARGE_GROUND_SPEED, c.unit)
            self.assertAlmostEqual(c.pace, config.LARGE_GROUND_SPEED / c.size, NEAR, c.unit)

    def test_no_other_ground_unit_is_faster_than_stock(self) -> None:
        # Negative (operator 2026-12-08: x factor and x sqrt(factor) were too fast).
        fast = [c.unit for c in self.found if not c.air and c.speed > 1.0]
        self.assertEqual(sorted(fast), sorted(LARGE))

    def test_only_air_units_step_faster_than_stock(self) -> None:
        # Negative: no other ground unit steps faster than stock.
        self.assertEqual([c.unit for c in self.found if c.pace > 1.0 + pacecheck.SAME], FASTER)
        fighter = next(c for c in self.found if c.unit == "VikingFighter")
        self.assertAlmostEqual(fighter.pace, 2.0, NEAR)
        predator = next(c for c in self.found if c.unit == "Predator")
        self.assertAlmostEqual(predator.pace, 1.25, NEAR)

    def test_the_units_sized_apart_from_their_factor(self) -> None:
        got = {c.unit: (round(c.speed, NEAR), c.size) for c in self.found if c.unit in FLOORED}
        self.assertEqual(got, {unit: (round(speed, NEAR), size) for unit, (speed, size) in FLOORED.items()})

    def test_the_viking_on_the_ground_walks_at_stock_speed(self) -> None:
        # Operator 2026-12-08: x3 (6.75) and x sqrt(3) (3.90) were too fast. Now 2.25.
        viking = next(c for c in self.found if c.unit == "VikingAssault")
        self.assertEqual(viking.speed, 1.0)
        self.assertFalse(viking.air)


if __name__ == "__main__":
    unittest.main()
