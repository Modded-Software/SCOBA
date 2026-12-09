"""Host tests for the unit scale footprints and plan (R-USC-5, R-USC-6, R-USC-30..35)."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from mapgen.unitscale import config
from mapgen.unitscale.entries import Plan
from mapgen.unitscale.footprint import scale_footprint, scaled_id
from testkit.profiles.baseai.baseai_patch import DEPOT_MAP, DEPOT_STOCK, swap_depot

STOCK_2X2 = """<CFootprint id="Footprint2x2">
    <Layers index="Place" Area="-1,-1,1,1"><Rows value="xx"/><Rows value="xx"/></Layers>
    <Shape><Radius value="1.4143"/><Offsets value="-1,-1;-1,1;1,1;1,-1"/></Shape>
</CFootprint>"""
STOCK_3X3 = """<CFootprint id="Footprint3x3">
    <Layers index="Place" Area="-1,-1,2,2"><Rows value="xxx"/><Rows value="xox"/><Rows value="xxx"/></Layers>
</CFootprint>"""
STOCK_1X1 = """<CFootprint id="Footprint1x1">
    <Layers index="Check"><Sets index="0"><Positive index="Dense" value="1"/></Sets><Rows value="x"/></Layers>
</CFootprint>"""


class NoElement(AssertionError):
    def __init__(self, path: str) -> None:
        super().__init__(f"no {path}")


def layer(xml: str) -> ET.Element:
    found = ET.fromstring(xml).find("Layers")
    if found is None:
        raise NoElement("Layers")
    return found


def value(xml: str, path: str) -> str | None:
    found = ET.fromstring(xml).find(path)
    if found is None:
        raise NoElement(path)
    return found.get("value")


class FootprintTest(unittest.TestCase):
    def test_an_even_footprint_doubles_about_its_centre(self) -> None:
        ident, xml = scale_footprint(ET.fromstring(STOCK_2X2), 2)
        self.assertEqual(ident, "FootprintScobaX2Footprint2x2")
        self.assertEqual(layer(xml).get("Area"), "-2,-2,2,2")
        self.assertEqual([r.get("value") for r in layer(xml).findall("Rows")], ["xxxx"] * 4)
        self.assertEqual(value(xml, "Shape/Radius"), "2.8286")
        self.assertEqual(value(xml, "Shape/Offsets"), "-2,-2;-2,2;2,2;2,-2")

    def test_an_odd_footprint_keeps_its_world_square(self) -> None:
        # Stock 3x3 covers [-1.5, 1.5]; x2 covers [-3, 3].
        _, xml = scale_footprint(ET.fromstring(STOCK_3X3), 2)
        self.assertEqual(layer(xml).get("Area"), "-3,-3,3,3")
        rows = [r.get("value") for r in layer(xml).findall("Rows")]
        self.assertEqual(rows[2], "xxooxx")
        # Negative: the hole is two cells, not one.
        self.assertEqual(sum(r.count("o") for r in rows if r), 4)

    def test_a_layer_without_area_is_centred_and_keeps_its_sets(self) -> None:
        _, xml = scale_footprint(ET.fromstring(STOCK_1X1), 2)
        self.assertEqual(layer(xml).get("Area"), "-1,-1,1,1")
        self.assertEqual(value(xml, "Layers/Sets/Positive"), "1")

    def test_the_id_names_the_factor(self) -> None:
        self.assertEqual(scaled_id("Footprint3x3", 2), "FootprintScobaX2Footprint3x3")


class PlanTest(unittest.TestCase):
    """The checked-in plan: stock x factor, and nothing the operator kept at stock (O-USC-2)."""

    plan: Plan

    @classmethod
    def setUpClass(cls) -> None:
        cls.plan = Plan.model_validate_json(config.PLAN.read_text(encoding="utf-8"))

    def value(self, cls_name: str, ident: str, tag: str, index: str | None = None) -> str | None:
        for entry in self.plan.entries:
            if (entry.cls, entry.id) != (cls_name, ident):
                continue
            for f in entry.fields:
                if f.tag == tag and f.attr("index") == index:
                    return f.attr("value")
        return None

    def test_the_hall_has_six_times_the_life_and_the_declared_supply(self) -> None:
        self.assertEqual(self.value("CUnit", "CommandCenter", "LifeMax"), "9000")
        self.assertEqual(self.value("CUnit", "CommandCenter", "Food"), "45")

    def test_other_buildings_take_the_default_factors(self) -> None:
        self.assertEqual(self.value("CUnit", "SupplyDepot", "LifeMax"), "1200")
        self.assertEqual(self.value("CUnit", "SupplyDepot", "Food"), "24")
        self.assertEqual(self.value("CUnit", "Barracks", "CostResource", "Minerals"), "450")
        self.assertEqual(self.value("CWeaponLegacy", "TwinIbiksCannon", "Range"), "18")

    def test_morph_forms_are_in_the_plan(self) -> None:
        for unit in ("OrbitalCommand", "PlanetaryFortress", "BarracksFlying", "SupplyDepotLowered"):
            self.assertIn(unit, self.plan.units)

    def test_infested_buildings_and_the_base_turret_weapon_are_scaled(self) -> None:
        # Operator 2026-12-07: the infested buildings scale too; the stock weapon scales.
        self.assertEqual(self.value("CUnit", "InfestedCC", "LifeMax"), "9000")
        self.assertEqual(self.value("CUnit", "InfestedSupply", "Food"), "24")
        self.assertEqual(self.value("CWeaponLegacy", "LongboltMissile", "Range"), "21")
        # Negative: the shared weapon and the CC death model are no longer skipped.
        skipped = {s.what for s in self.plan.skipped}
        self.assertNotIn("weapon LongboltMissile", skipped)
        self.assertNotIn("model CommandCenterDeath", skipped)

    def fields_of(self, cls_name: str, ident: str) -> dict[tuple[str, str | None], tuple[str | None, str]]:
        """(tag, index) -> (value, stock) of one plan entry."""
        for entry in self.plan.entries:
            if (entry.cls, entry.id) == (cls_name, ident):
                return {(f.tag, f.attr("index")): (f.attr("value"), f.stock) for f in entry.fields}
        return {}

    def test_buildings_keep_sight_and_armor_and_no_build_time_scales(self) -> None:
        # O-USC-2 for the buildings; build time stays stock for every unit (R-USC-44).
        for unit in ("CommandCenter", "SupplyDepot", "Barracks", "MissileTurret", "Bunker"):
            tags = {tag for tag, _ in self.fields_of("CUnit", unit)}
            kept = {"Sight", "LifeArmor", "Speed", "Height", "TurningRate", "StationaryTurningRate"}
            self.assertFalse(tags & kept, unit)
        tags = {f.tag for e in self.plan.entries for f in e.fields}
        self.assertNotIn("CostTime", tags)
        self.assertNotIn("Acceleration", tags)

    def test_ladder_units_scale_sight_and_armor_by_their_factor_and_turn_by_its_inverse(self) -> None:
        # R-USC-43, 50: Thor costs 6 supply, so 6x; its turn rates / 6.
        thor = self.fields_of("CUnit", "Thor")
        turns = (("TurningRate", 1 / 6), ("StationaryTurningRate", 1 / 6))
        for tag, factor in (("Sight", 6.0), ("LifeArmor", 6.0), *turns):
            value, stock = thor[(tag, None)]
            self.assertIsNotNone(value, tag)
            self.assertAlmostEqual(float(value or 0), float(stock) * factor, places=3, msg=tag)
        self.assertEqual(thor[("TurningRate", None)], ("60", "360"))
        # The largest ground units move twice stock (operator 2026-12-09).
        self.assertEqual(thor[("Speed", None)], ("3.75", "1.875"))
        # Negative: a smaller ground unit keeps its stock speed; the plan writes none.
        self.assertNotIn(("Speed", None), self.fields_of("CUnit", "Ravager"))
        # An air unit moves twice its factor: Banshee, 3 supply x 2 for air, x 2.
        banshee = self.fields_of("CUnit", "Banshee")
        value, stock = banshee[("Speed", None)]
        self.assertAlmostEqual(float(value or 0), float(stock) * 12, places=3)
        # It turns slower all the same.
        value, stock = banshee[("TurningRate", None)]
        self.assertAlmostEqual(float(value or 0), float(stock) / 6, places=3)
        # Negative: a factor-1 unit (SCV) has no entry at all (R-USC-40).
        self.assertNotIn("SCV", self.plan.units)
        self.assertEqual(self.fields_of("CUnit", "SCV"), {})

    def test_shared_entries_are_skipped_with_a_reason(self) -> None:
        self.assertTrue(self.plan.skipped)
        self.assertTrue(all(s.reason for s in self.plan.skipped))
        # Negative: no in-profile unit is reported as outside a profile.
        outside = {s.what for s in self.plan.skipped if "not in a profile" in s.reason}
        self.assertFalse(outside & {f"unit {u}" for u in self.plan.units})


class DepotPatchTest(unittest.TestCase):
    TEXT = (
        '<Catalog>\n<CUnit id="MissileTurret">\n        <Footprint value="FootprintScobaX2Footprint2x2Contour"/>\n'
        '    </CUnit>\n<CUnit id="SupplyDepot">\n        '
        + "\n        ".join(DEPOT_MAP)
        + "\n    </CUnit>\n</Catalog>\n"
    )

    def test_only_the_depot_goes_back_to_stock(self) -> None:
        out = swap_depot(self.TEXT, Path("UnitData.xml"))
        for line in DEPOT_STOCK:
            self.assertIn(line, out)
        # Negative: the turret keeps its scaled footprint.
        self.assertIn(DEPOT_MAP[0], out)
        self.assertEqual(out.count(DEPOT_MAP[0]), 1)

    def test_a_depot_without_the_scaled_footprint_fails(self) -> None:
        with self.assertRaises(SystemExit):
            swap_depot(self.TEXT.replace('FootprintScobaX2Footprint2x2"', 'Footprint2x2"'), Path("UnitData.xml"))


if __name__ == "__main__":
    unittest.main()
