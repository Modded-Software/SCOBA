"""Host tests for scripts/mapgen/unitscale/apply.py (R-USC-2, R-USC-10, R-USC-11)."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

import workpaths
from mapbuild import reports
from mapgen.unitscale import config
from mapgen.unitscale.apply import HandValue, ManyEntries, applied, apply, merge
from mapgen.unitscale.entries import Entry, Field, Plan

PATH = Path("UnitData.xml")
SCALE = Field(tag="Scale", attrs=(("value", "3.000000,3.000000,3.000000"),), stock="1", why="visual")
TIME = Field(tag="On", attrs=(("Terms", "ActorCreation"), ("Send", "AnimSetTimeScaleGlobal 0.500000")))
LIFE = Field(tag="LifeMax", attrs=(("value", "1200"),), stock="400", why="life x3")


def catalog(*bodies: str) -> str:
    return '<?xml version="1.0" encoding="us-ascii"?>\n<Catalog>\n' + "".join(bodies) + "</Catalog>\n"


def actor(fields: tuple[Field, ...], ident: str = "Barracks", parent: str = "") -> Entry:
    return Entry(catalog="actor", cls="CActorUnit", id=ident, fields=fields, parent=parent)


class MergeTest(unittest.TestCase):
    def test_fields_go_into_the_one_entry(self) -> None:
        text = catalog('    <CActorUnit id="Barracks">\n        <Model value="X"/>\n    </CActorUnit>\n')
        out = merge(text, actor((SCALE,)), PATH)
        self.assertIn('<Model value="X"/>', out)
        self.assertIn('<Scale value="3.000000,3.000000,3.000000"/>', out)
        self.assertEqual(out.count('id="Barracks"'), 1)

    def test_a_closed_entry_is_opened(self) -> None:
        out = merge(catalog('    <CActorUnit id="Barracks" parent="P"/>\n'), actor((SCALE,)), PATH)
        self.assertIn('<CActorUnit id="Barracks" parent="P">', out)
        self.assertIn("</CActorUnit>", out)

    def test_a_missing_entry_is_added_with_its_parent(self) -> None:
        out = merge(catalog(), actor((SCALE,), "XPlacementScaled", "XPlacement"), PATH)
        self.assertIn('<CActorUnit id="XPlacementScaled" parent="XPlacement">', out)
        self.assertLess(out.index("XPlacementScaled"), out.index("</Catalog>"))

    def test_a_hand_value_fails(self) -> None:
        # Negative (R-USC-10): the tool never stacks on a hand Scale.
        text = catalog('    <CActorUnit id="Barracks">\n        <Scale value="2"/>\n    </CActorUnit>\n')
        with self.assertRaises(HandValue):
            merge(text, actor((SCALE,)), PATH)

    def test_a_hand_value_of_another_index_is_kept(self) -> None:
        mine = Field(tag="CostResource", attrs=(("index", "Minerals"), ("value", "450")))
        text = catalog('    <CUnit id="Barracks">\n        <CostResource index="Vespene" value="9"/>\n    </CUnit>\n')
        out = merge(text, Entry(catalog="unit", cls="CUnit", id="Barracks", fields=(mine,)), PATH)
        self.assertIn('<CostResource index="Vespene" value="9"/>', out)
        self.assertIn('<CostResource index="Minerals" value="450"/>', out)

    def test_a_replace_field_drops_the_map_line(self) -> None:
        model = Field(tag="Model", attrs=(("value", "A.m3"),), replace=True)
        text = catalog('    <CModel id="D">\n        <Model value="B.m3"/>\n    </CModel>\n')
        out = merge(text, Entry(catalog="model", cls="CModel", id="D", fields=(model,)), PATH)
        self.assertIn('<Model value="A.m3"/>', out)
        self.assertNotIn("B.m3", out)

    def test_only_a_time_scale_on_counts_as_the_owned_on(self) -> None:
        other = catalog(
            '    <CActorUnit id="Barracks">\n        <On Terms="UnitBirth" Send="Create Foo"/>\n    </CActorUnit>\n'
        )
        self.assertIn('Send="Create Foo"', merge(other, actor((TIME,)), PATH))
        own = other.replace("Create Foo", "AnimSetTimeScaleGlobal 0.25")
        with self.assertRaises(HandValue):
            merge(own, actor((TIME,)), PATH)

    def test_two_entries_with_one_id_fail(self) -> None:
        text = catalog('    <CActorUnit id="Barracks"/>\n', '    <CActorUnit id="Barracks"/>\n')
        with self.assertRaises(ManyEntries):
            merge(text, actor((SCALE,)), PATH)

    def test_an_id_prefix_is_another_entry(self) -> None:
        # Negative: BarracksFlying is not Barracks.
        out = merge(catalog('    <CActorUnit id="BarracksFlying"/>\n'), actor((SCALE,)), PATH)
        self.assertEqual(out.count("<CActorUnit "), 2)


class ApplyTest(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp(dir=workpaths.path("SC2_WORK")))
        self.map = self.root / "m.SC2Map"
        self.data = self.map / "Base.SC2Data" / "GameData"
        self.data.mkdir(parents=True)
        (self.data / "UnitData.xml").write_text(catalog('    <CUnit id="SupplyDepot"/>\n'), encoding="utf-8")
        (self.data / "FootprintData.xml").write_text(catalog(), encoding="utf-8")

    def tearDown(self) -> None:
        shutil.rmtree(self.root)

    def plan(self) -> Plan:
        unit = Entry(catalog="unit", cls="CUnit", id="SupplyDepot", fields=(LIFE,))
        return Plan(
            profiles_sha="x",
            units=("SupplyDepot",),
            legs=(),
            entries=(unit, actor((SCALE,), "SupplyDepot")),
            footprints=(("FootprintScobaX2Footprint2x2", '    <CFootprint id="FootprintScobaX2Footprint2x2"/>\n'),),
            deaths=(),
            skipped=(),
        )

    def test_it_writes_once(self) -> None:
        self.assertTrue(apply(self.map, self.plan(), deaths=False))
        units = (self.data / "UnitData.xml").read_text(encoding="utf-8")
        self.assertIn('<LifeMax value="1200"/>', units)
        footprints = (self.data / "FootprintData.xml").read_text(encoding="utf-8")
        self.assertIn('id="FootprintScobaX2Footprint2x2"', footprints)
        self.assertIn("Scale", (self.data / "ActorData.xml").read_text(encoding="utf-8"))
        self.assertTrue(reports.path(self.map, config.REPORT).exists())
        # Negative: the report is not in the map.
        self.assertFalse((self.map / config.REPORT).exists())
        # Negative (R-USC-2): a second run changes nothing, and no marker file says so.
        self.assertEqual(sorted(p.name for p in self.map.iterdir()), ["Base.SC2Data"])
        self.assertFalse(apply(self.map, self.plan(), deaths=False))
        self.assertEqual((self.data / "UnitData.xml").read_text(encoding="utf-8"), units)
        self.assertEqual(units.count("LifeMax"), 1)

    def test_a_hand_value_stops_the_apply(self) -> None:
        (self.data / "UnitData.xml").write_text(
            catalog('    <CUnit id="SupplyDepot">\n        <LifeMax value="999"/>\n    </CUnit>\n'), encoding="utf-8"
        )
        with self.assertRaises(HandValue):
            apply(self.map, self.plan(), deaths=False)
        self.assertFalse(reports.path(self.map, config.REPORT).exists())
        self.assertFalse(applied(self.data, self.plan()))


if __name__ == "__main__":
    unittest.main()
