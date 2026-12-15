"""Unit patches (scripts/data/unit_patches.toml, mapgen/unitpatch.py) and where they apply."""

from __future__ import annotations

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from pydantic import JsonValue, ValidationError

from footfall.fx import FOOTFALL_UNITS, MEDIUM
from mapgen import unitpatch
from mapgen.unitscale import config
from mapgen.unitscale.entries import Plan
from mapgen.unitscale.plan import kept_key
from skillsheet.stack import Stack

FACTORS: dict[str, JsonValue] = dict.fromkeys(
    ("visual", "footprint", "cost", "life", "energy", "weapon", "anim", "death"), 2
)
EXPLICIT: dict[str, JsonValue] = {
    "active": ["p"],
    "profiles": {"p": {"factors": FACTORS, "units": {"Armory": {}, "Bunker": {}}}},
}


def patches(text: str) -> dict[str, unitpatch.Patch]:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "p.toml"
        path.write_text(text, encoding="utf-8")
        return unitpatch.read(path)


class FileTest(unittest.TestCase):
    def test_the_vikings_are_patched(self) -> None:
        found = unitpatch.read()
        for unit in ("VikingAssault", "VikingFighter"):
            self.assertEqual(found[unit].scale, {"visual": 3})
        self.assertEqual(unitpatch.footfall_size("VikingAssault"), "Medium")
        # Negative: the Fighter flies, no footfall size.
        self.assertIsNone(unitpatch.footfall_size("VikingFighter"))
        self.assertIsNone(unitpatch.footfall_size("Marine"))

    def test_the_viking_row_is_medium(self) -> None:
        row = next(spec for spec in FOOTFALL_UNITS if spec.unit == "VikingAssault")
        self.assertIs(row.size, MEDIUM)


class ReadTest(unittest.TestCase):
    def test_a_patch_without_a_reason_fails(self) -> None:
        with self.assertRaises(unitpatch.NoReason):
            patches('[Armory]\nreason = " "\nscale = { visual = 3 }\n')
        with self.assertRaises(ValidationError):
            patches("[Armory]\nscale = { visual = 3 }\n")

    def test_an_unknown_system_or_size_fails(self) -> None:
        with self.assertRaises(ValidationError):
            patches('[Armory]\nreason = "r"\nlook = { visual = 3 }\n')
        with self.assertRaises(ValidationError):
            patches('[Armory]\nreason = "r"\nfootfall = { size = "Huge" }\n')


class ScaleTest(unittest.TestCase):
    def test_a_scale_patch_wins_over_the_profile(self) -> None:
        found = config.rules(EXPLICIT, patches=patches('[Armory]\nreason = "r"\nscale = { visual = 3 }\n'))
        self.assertEqual(found["Armory"].visual, (3.0, 3.0, 3.0))
        # Negative: the other unit and the other factors keep the profile's.
        self.assertEqual(found["Bunker"].visual, (2.0, 2.0, 2.0))
        self.assertEqual(found["Armory"].cost, 2.0)

    def test_a_patch_no_profile_takes_fails(self) -> None:
        with self.assertRaises(config.PatchUnused):
            config.rules(EXPLICIT, patches=patches('[Marine]\nreason = "r"\nscale = { visual = 3 }\n'))


UNITS = Stack(
    [
        ET.fromstring(
            '<Catalog><CUnit id="Marine"><PlaneArray index="Ground" value="1"/></CUnit>'
            '<CUnit id="Predator"><PlaneArray index="Ground" value="1"/></CUnit></Catalog>'
        )
    ],
    "CUnit",
)


class AddTest(unittest.TestCase):
    """A scale patch with a factor adds a unit no profile takes (operator 2026-12-09)."""

    def test_a_factor_adds_the_unit_with_the_whole_rule(self) -> None:
        text = '[Marine]\nreason = "r"\nscale = { factor = 1.25, keep = ["Radius", "weapon GuassRifle Range"] }\n'
        rule = config.rules(EXPLICIT, stack=UNITS, patches=patches(text))["Marine"]
        self.assertEqual(rule.profile, config.PATCH_PROFILE)
        self.assertEqual((rule.cost, rule.life, rule.weapon), (1.25, 1.25, 1.25))
        self.assertEqual(rule.visual, (1.25, 1.25, 1.25))
        self.assertEqual(rule.keep, ("Radius", "weapon GuassRifle Range"))
        self.assertTrue(rule.owns_death)
        self.assertEqual(rule.death, 2)
        self.assertEqual(rule.speed, 1.0)  # negative: a ground unit keeps its stock speed

    def test_a_look_alone_leaves_the_death_to_the_map(self) -> None:
        text = '[Predator]\nreason = "r"\nscale = { factor = 1, visual = 0.8 }\n'
        rule = config.rules(EXPLICIT, stack=UNITS, patches=patches(text))["Predator"]
        self.assertEqual(rule.visual, (0.8, 0.8, 0.8))
        self.assertEqual(rule.cost, 1.0)
        self.assertFalse(rule.owns_death)  # negative: its hand death time scale stays legal

    def test_a_bad_keep_or_no_data_fails(self) -> None:
        bad = '[Marine]\nreason = "r"\nscale = { factor = 2, keep = ["weapon GuassRifle"] }\n'
        with self.assertRaises(config.BadShape):
            config.rules(EXPLICIT, stack=UNITS, patches=patches(bad))
        good = '[Marine]\nreason = "r"\nscale = { factor = 2 }\n'
        with self.assertRaises(config.NeedsData):
            config.rules(EXPLICIT, patches=patches(good))

    def test_a_keep_entry_names_one_field(self) -> None:
        self.assertEqual(kept_key("Brakk", "LifeMax"), ("unit", "Brakk", "LifeMax"))
        self.assertEqual(kept_key("Brakk", "weapon BrakkClaws Range"), ("weapon", "BrakkClaws", "Range"))


def planned(catalog: str, ident: str, tag: str) -> list[str]:
    plan = Plan.model_validate_json(config.PLAN.read_text(encoding="utf-8"))
    return [
        f.attr("value") or ""
        for e in plan.entries
        if e.catalog == catalog and e.id == ident
        for f in e.fields
        if f.tag == tag
    ]


class CommittedPlanTest(unittest.TestCase):
    """The committed plan: the hand-scaled walkers get the rule; their kept hand values stay out."""

    def test_the_goliath_is_x215_on_its_base_life_with_the_tools_2x_death(self) -> None:
        self.assertEqual(planned("unit", "Goliath", "LifeMax"), ["322.5"])  # base 150 x 2.15
        self.assertEqual(planned("actor", "Goliath", "Scale"), ["2.150000,2.150000,2.150000"])
        # The death: the patch's 2x copy (operator 2026-12-10), not ceil(2.15) = 3.
        plan = Plan.model_validate_json(config.PLAN.read_text(encoding="utf-8"))
        links = [
            f.attr("ModelLink")
            for e in plan.entries
            if e.catalog == "actor" and e.id == "Goliath"
            for f in e.fields
            if f.tag == "DeathArray"
        ]
        self.assertEqual(links, ["GoliathDeathSlow2"])
        # One size layer: the copy is drawn as the live look, the death actor takes no actor scale.
        self.assertEqual(
            planned("model", "GoliathDeathSlow2", "ScaleMax"), planned("model", "GoliathScaled", "ScaleMax")
        )
        inherits = [f.attrs for e in plan.entries if e.id == "GoliathDeath" and e.catalog == "actor" for f in e.fields]
        self.assertEqual(inherits, [(("index", "Scale"), ("value", "0"))])
        # Negative: no 3x copy.
        self.assertEqual(planned("model", "GoliathDeathSlow3", "Model"), [])

    def test_kept_hand_values_are_not_written(self) -> None:
        self.assertEqual(planned("unit", "Brakk", "LifeMax"), [])
        self.assertEqual(planned("weapon", "BrakkClaws", "Range"), [])
        self.assertEqual(planned("unit", "Marine", "Radius"), [])
        # The other fields of the same units are scaled.
        self.assertEqual(planned("unit", "Marine", "LifeMax"), ["56.25"])
        self.assertEqual(planned("actor", "Brakk", "Scale"), ["2.200000,2.200000,2.200000"])

    def test_the_sensor_tower_z_scale_is_six(self) -> None:
        self.assertEqual(planned("actor", "SensorTower", "Scale"), ["3.000000,3.000000,6.000000"])
        self.assertEqual(planned("actor", "SensorTowerBuild", "Scale"), ["3.000000,3.000000,6.000000"])

    def test_the_predator_is_drawn_small_with_its_hand_life(self) -> None:
        self.assertEqual(planned("actor", "Predator", "Scale"), ["0.800000,0.800000,0.800000"])
        self.assertEqual(planned("unit", "Predator", "LifeMax"), [])


if __name__ == "__main__":
    unittest.main()
