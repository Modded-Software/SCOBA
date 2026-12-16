"""Host tests for the unit scale footprints and plan (R-USC-5, R-USC-6, R-USC-30..35)."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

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
