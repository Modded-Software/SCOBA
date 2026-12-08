"""Host tests for the ladder unit profile of the unit scale tool (REQ-UNIT-SCALE R-USC-40 to 48)."""

from __future__ import annotations

import json
import unittest
import xml.etree.ElementTree as ET

from pydantic import JsonValue

from mapgen.unitscale import config
from mapgen.unitscale.entries import Plan
from mapgen.unitscale.links import Data
from mapgen.unitscale.reach import blockers, map_children, pin_fields, ranges, upgrade_fields, upgrade_items
from mapgen.unitscale.select import Select, roster
from mapgen.unitscale.unitfields import death_of, death_time, extra_fields, hand_death, walk_field
from mapgen.unitscale.values import at_least, field, vec_at_least
from project_root import project_root
from skillsheet.stack import Stack

UNITS = """<Catalog>
<CUnit id="Tank"><Race value="Terr"/><Food value="-3"/><Attributes index="Mechanical" value="1"/>
  <Speed value="2.25"/><Sight value="11"/><LifeArmor value="1"/><DeathTime value="2"/></CUnit>
<CUnit id="Ship"><Race value="Terr"/><Food value="-2"/><Attributes index="Mechanical" value="1"/>
  <PlaneArray index="Air" value="1"/><Height value="3.75"/></CUnit>
<CUnit id="Trooper"><Race value="Terr"/><Food value="-1"/><Attributes index="Biological" value="1"/></CUnit>
<CUnit id="Bug"><Race value="Zerg"/><Food value="-2"/></CUnit>
<CUnit id="Hive"><Race value="Zerg"/><Food value="-2"/><Attributes index="Structure" value="1"/></CUnit>
<CUnit id="Lord"><Race value="Zerg"/><Food value="8"/></CUnit>
<CUnit id="Campaign"><Race value="Zerg"/><Food value="-4"/></CUnit>
<CUnit id="MapBug" parent="Bug"><Sight value="60"/></CUnit>
</Catalog>"""
LADDER = frozenset({"Tank", "Ship", "Trooper", "Bug", "Hive", "Lord"})
SELECT = Select(ladder="mods/voidmulti.sc2mod", races=(("Terr", "Mechanical"), ("Zerg", "")), air=2.0)

UPGRADES = """<Catalog>
<CUpgrade default="1" id="Base">
  <EffectArray Reference="Unit,Tank,LifeArmor" Value="1"/>
  <EffectArray Reference="Unit,Trooper,LifeArmor" Value="1"/>
  <EffectArray Reference="Unit,Tank,Speed" Operation="Set" Value="9"/>
  <EffectArray Reference="Unit,Tank,LifeMax" Value="0"/>
</CUpgrade>
<CUpgrade id="Level1" parent="Base"><EffectArray index="1" Value="2"/></CUpgrade>
<CUpgrade id="Level2" parent="Base"><EffectArray index="0" Value="2"/></CUpgrade>
</Catalog>"""


def stack(text: str, prefix: str) -> Stack:
    return Stack([ET.fromstring(text)], prefix)


def rule(f: float, own: dict[str, JsonValue] | None = None) -> config.Rule:
    return config.unit_rule("melee_units", "X", f, own or {})


class SelectTest(unittest.TestCase):
    def setUp(self) -> None:
        self.units = stack(UNITS, "CUnit")

    def test_ground_takes_its_supply_and_air_twice_it(self) -> None:
        found = roster(self.units, SELECT, LADDER)
        self.assertEqual(found["Tank"], 3.0)
        self.assertEqual(found["Ship"], 4.0)
        self.assertEqual(found["Bug"], 2.0)

    def test_the_roster_leaves_out_what_the_rule_excludes(self) -> None:
        found = roster(self.units, SELECT, LADDER)
        # Negative: no biological Terran, no structure, nothing that gives
        # supply, nothing outside the ladder mod.
        for unit in ("Trooper", "Hive", "Lord", "Campaign", "MapBug"):
            self.assertNotIn(unit, found, unit)


class FloorTest(unittest.TestCase):
    def test_the_larger_of_floor_and_scaled_value_wins(self) -> None:
        r = rule(2.0, {"floor": {"Radius": 1.5, "Speed": 2}})
        self.assertEqual(at_least(1.0, r, "Radius")[0], 1.5)
        self.assertEqual(at_least(5.0, r, "Speed"), (5.0, ""))
        # Negative: a field without a floor keeps the scaled value.
        self.assertEqual(at_least(0.25, r, "Height"), (0.25, ""))

    def test_a_vector_floor_applies_per_axis(self) -> None:
        r = rule(2.0, {"floor": {"Scale": [3, 3, 1]}})
        value, note = vec_at_least((2.0, 2.0, 2.0), r, "Scale")
        self.assertEqual(value, (3.0, 3.0, 2.0))
        self.assertIn("per-axis", note)

    def test_an_unknown_floor_field_fails(self) -> None:
        with self.assertRaises(config.BadShape):
            rule(2.0, {"floor": {"LifeMax": 5}})


class UnitFieldsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.units = stack(UNITS, "CUnit")

    def test_speed_sight_and_armor_scale_by_the_factor(self) -> None:
        got = {f.tag: f.attr("value") for f in extra_fields(self.units, "Tank", rule(3.0))}
        self.assertEqual(got, {"Speed": "6.75", "Sight": "33", "LifeArmor": "3"})
        # Negative: a unit without a Height gets none written.
        self.assertNotIn("Height", got)

    def test_flying_height_scales(self) -> None:
        got = {f.tag: f.attr("value") for f in extra_fields(self.units, "Ship", rule(4.0))}
        self.assertEqual(got["Height"], "15")

    def test_walk_pace_follows_the_speed(self) -> None:
        text = '<Catalog><CActorUnit id="Tank"><WalkAnimMoveSpeed value="1.5"/></CActorUnit></Catalog>'
        actors = stack(text, "CActor")
        self.assertEqual([f.attr("value") for f in walk_field(actors, "Tank", rule(3.0))], ["4.5"])

    def test_the_death_floor_raises_the_slowdown(self) -> None:
        actors = stack('<Catalog><CActorUnit id="Tank"/></Catalog>', "CActor")
        self.assertEqual(death_of(actors, "Tank", rule(3.0, {"floor": {"Death": 8}})), 8)
        self.assertEqual(death_of(actors, "Tank", rule(12.0, {"floor": {"Death": 8}})), 12)
        # Negative: no floor, the factor alone.
        self.assertEqual(death_of(actors, "Tank", rule(3.0)), 3)

    def test_a_hand_death_time_scale_is_found(self) -> None:
        # It stacks on the slow death copy (Roach 8 x 8): the plan fails on it.
        actors = stack(
            '<Catalog><CActorUnit id="Tank">'
            '<On Terms="UnitDeath" Send="AnimSetTimeScaleGlobal 0.125"/></CActorUnit>'
            '<CActorUnit id="Clean"><On Terms="UnitBirth" Send="AnimSetTimeScaleGlobal 0.5"/></CActorUnit></Catalog>',
            "CActor",
        )
        self.assertEqual(hand_death(actors, "Tank"), 8)
        self.assertEqual(hand_death(actors, "Clean"), 1)

    def test_no_scaled_actor_in_src_keeps_a_hand_death(self) -> None:
        plan = Plan.model_validate_json(config.PLAN.read_text(encoding="utf-8"))
        text = (project_root() / "src" / "SCOBA.SC2Map" / "Base.SC2Data" / "GameData" / "ActorData.xml").read_text(
            encoding="utf-8"
        )
        actors = stack(text, "CActor")
        slowed = {e.id for e in plan.entries if e.catalog == "actor" and any(f.tag == "DeathArray" for f in e.fields)}
        self.assertIn("Roach", slowed)
        self.assertEqual([a for a in sorted(slowed) if hand_death(actors, a) > 1], [])

    def test_death_time_stretches_only_a_stock_value(self) -> None:
        self.assertEqual([f.attr("value") for f in death_time(self.units, "Tank", 4)], ["8"])
        # Negative: no DeathTime in the stack, none written.
        self.assertEqual(death_time(self.units, "Bug", 4), [])


class ReachTest(unittest.TestCase):
    def setUp(self) -> None:
        self.units = stack(UNITS, "CUnit")
        self.upgrades = stack(UPGRADES, "CUpgrade")

    def test_upgrade_items_merge_by_position(self) -> None:
        items = upgrade_items(self.upgrades, "Level1")
        self.assertEqual([i["Value"] for i in items], ["1", "2", "9", "0"])
        self.assertEqual(items[1]["Reference"], "Unit,Trooper,LifeArmor")

    def test_only_additions_to_scaled_fields_scale(self) -> None:
        owners = {("unit", "Tank"): rule(3.0)}
        got = {(f.attr("index"), f.attr("Value")) for f in upgrade_fields(self.upgrades, "Level2", owners)}
        # Item 0 (Tank armor, 2 in Level2) x3. Negative: Trooper is not
        # scaled, Set is not an addition, a 0 changes nothing.
        self.assertEqual(got, {("0", "6")})

    def test_map_wide_ability_ranges_stay(self) -> None:
        abils = stack(
            '<Catalog><CAbilEffectTarget id="Shot"><Range value="7"/></CAbilEffectTarget>'
            '<CAbilEffectTarget id="Jump"><Range value="500"/></CAbilEffectTarget></Catalog>',
            "CAbil",
        )
        self.assertEqual([f.attr("value") for f in ranges(abils, "Shot", 6.0)], ["42"])
        self.assertEqual(ranges(abils, "Jump", 12.0), [])

    def test_a_map_child_keeps_the_stock_values_it_does_not_set(self) -> None:
        children = map_children(self.units, {"Bug"}, frozenset({"MapBug"}))
        self.assertEqual(children, {"MapBug": "Bug"})
        parent = [field("LifeMax", "70", "35"), field("Sight", "22", "11")]
        pinned = {f.tag: f.attr("value") for f in pin_fields(self.units, "MapBug", parent)}
        self.assertEqual(pinned, {"LifeMax": "35"})

    def test_a_shared_entry_is_blocked_by_a_ladder_or_map_user(self) -> None:
        data = Data.__new__(Data)
        data.map_units = frozenset({"MapBug"})
        self.assertEqual(blockers(data, LADDER, {"Campaign"}, None), set())
        self.assertEqual(blockers(data, LADDER, {"Campaign", "MapBug", "Trooper"}, None), {"MapBug", "Trooper"})
        # A declared reason lets it through.
        self.assertEqual(blockers(data, LADDER, {"MapBug"}, "never shown"), set())


class ConfigTest(unittest.TestCase):
    def test_a_unit_rule_scales_everything_but_the_pace(self) -> None:
        r = rule(6.0)
        self.assertEqual((r.cost, r.life, r.weapon, r.speed, r.sight, r.armor, r.height), (6.0,) * 7)
        self.assertEqual((r.anim, r.death), (1.0, 6))
        self.assertTrue(r.walk)

    def test_an_unknown_unit_key_fails(self) -> None:
        with self.assertRaises(config.UnknownKey):
            rule(2.0, {"life": 3})

    def test_the_profile_declares_the_shared_exception_by_kind(self) -> None:
        profiles = json.loads(config.PROFILES.read_text(encoding="utf-8"))["profiles"]
        shared = profiles["melee_units"]["shared"]
        self.assertIn("weapon GlaiveWurm", shared)
        # Negative: the glaive effect chain is the air creep weapon's too (O-USC-12).
        self.assertNotIn("effect GlaiveWurm", shared)
        self.assertTrue(all(k.split(" ")[0] in {"weapon", "effect", "ability"} for k in shared))


if __name__ == "__main__":
    unittest.main()
