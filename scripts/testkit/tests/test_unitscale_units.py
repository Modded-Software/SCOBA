"""Host tests for the ladder unit profile of the unit scale tool (REQ-UNIT-SCALE R-USC-40 to 48)."""

from __future__ import annotations

import json
import unittest
import xml.etree.ElementTree as ET

from pydantic import JsonValue

from mapgen import unitpatch
from mapgen.unitscale import config
from mapgen.unitscale.entries import Plan
from mapgen.unitscale.links import Data
from mapgen.unitscale.reach import blockers, map_children, pin_fields, ranges, upgrade_fields, upgrade_items
from mapgen.unitscale.select import Select, roster
from mapgen.unitscale.unitfields import death_time, extra_fields, hand_death
from mapgen.unitscale.values import at_least, field, vec_at_least
from project_root import project_root
from skillsheet.stack import Stack

UNITS = """<Catalog>
<CUnit id="Tank"><Race value="Terr"/><Food value="-3"/><Attributes index="Mechanical" value="1"/>
  <Speed value="2.25"/><Sight value="11"/><LifeArmor value="1"/><DeathTime value="2"/>
  <TurningRate value="360"/><StationaryTurningRate value="720"/></CUnit>
<CUnit id="Ship"><Race value="Terr"/><Food value="-2"/><Attributes index="Mechanical" value="1"/>
  <PlaneArray index="Air" value="1"/><Height value="3.75"/><TurningRate value="1000"/>
  <StationaryTurningRate value="0"/></CUnit>
<CUnit id="Trooper"><Race value="Terr"/><Food value="-1"/><Attributes index="Biological" value="1"/></CUnit>
<CUnit id="Bug"><Race value="Zerg"/><Food value="-2"/></CUnit>
<CUnit id="Hive"><Race value="Zerg"/><Food value="-2"/><Attributes index="Structure" value="1"/></CUnit>
<CUnit id="Lord"><Race value="Zerg"/><Food value="8"/></CUnit>
<CUnit id="Campaign"><Race value="Zerg"/><Food value="-4"/></CUnit>
<CUnit id="MapBug" parent="Bug"><Sight value="60"/></CUnit>
</Catalog>"""
LADDER = frozenset({"Tank", "Ship", "Trooper", "Bug", "Hive", "Lord"})
# Death model copy prefix -> the unit's own factor rounded up, for the 13
# units that had a hand On UnitDeath time scale (R-USC-46).
FORMER_HAND_DEATHS = {
    "RoachDeath": 2,
    "ZerglingDeath": 2,
    "ZerglingUpgradeDeath": 2,
    "QueenDeath": 2,
    "InfestorDeath": 2,
    "HellionDeath": 2,
    "HellionEx1Death": 2,
    "LurkerDeath": 3,
    "SiegeTank": 3,
    "VikingAssault": 3,
    "ThorDeath": 6,
    "ThorWrecked": 6,
    "Ultralisk_Remastered": 6,
    "BansheeDeath": 6,
    "Battlecruiser_Remastered": 12,
}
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


def rule(f: float, own: dict[str, JsonValue] | None = None, air: bool = False) -> config.Rule:
    """A ladder unit's rule; a ground unit unless `air`."""
    return config.unit_rule("melee_units", "X", config.UnitFactor(f, air), own or {})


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


OTHER_FACTORS = (
    "footprint",
    "cost",
    "life",
    "energy",
    "weapon",
    "height",
    "sight",
    "armor",
    "abilities",
    "upgrades",
    "missiles",
)


class VisualTest(unittest.TestCase):
    """A declared look apart from the factor (R-USC-42: the Viking, operator 2026-12-08)."""

    def test_a_declared_visual_sizes_the_look_alone(self) -> None:
        r = rule(3.0, {"visual": 2.5})
        self.assertEqual(r.visual, (2.5, 2.5, 2.5))
        # Negative: every other factor stays the unit's.
        for name in OTHER_FACTORS:
            self.assertEqual(r.factor(name), 3.0, name)
        self.assertEqual(r.death, 3)
        self.assertEqual(r.speed, 1.0)
        self.assertEqual(rule(3.0, {"visual": 2.5}, air=True).speed, 6.0)  # twice the factor, not the look
        # The turn rate goes by the factor, not by the look.
        self.assertAlmostEqual(r.turn, 1 / 3)

    def test_without_one_the_look_is_the_factor(self) -> None:
        self.assertEqual(rule(3.0).visual, (3.0, 3.0, 3.0))

    def test_a_bad_visual_is_refused(self) -> None:
        bad: tuple[JsonValue, ...] = (0, -1, "big", [1, 2])
        for value in bad:
            with self.assertRaises(config.ConfigError):
                rule(3.0, {"visual": value})

    def test_the_viking_in_both_forms(self) -> None:
        # Factor 3 in the profile; the look x3 is its patch (unit_patches.toml, operator 2026-12-09).
        units = json.loads(config.PROFILES.read_text(encoding="utf-8"))["profiles"]["melee_units"]["units"]
        for form in ("VikingAssault", "VikingFighter"):
            self.assertEqual(units[form], {"factor": 3}, form)
            self.assertEqual(unitpatch.scale(form), {"visual": 3}, form)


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

    def test_sight_and_armor_scale_by_the_factor_and_the_turn_rates_by_its_inverse(self) -> None:
        got = {f.tag: f.attr("value") for f in extra_fields(self.units, "Tank", rule(4.0))}
        # Sight 11 x 4; armor 1 x 4; turn rates 360 / 4 and 720 / 4 (R-USC-50).
        want = {"Sight": "44", "LifeArmor": "4", "TurningRate": "90", "StationaryTurningRate": "180"}
        self.assertEqual(got, want)
        # Negative: a ground unit keeps its stock speed, so none is written
        # (operator 2026-12-08: x4 and x2 were both too fast).
        self.assertNotIn("Speed", got)
        # Negative: a unit without a Height gets none written.
        self.assertNotIn("Height", got)

    def test_an_air_units_speed_scales_by_twice_the_factor(self) -> None:
        got = {f.tag: f.attr("value") for f in extra_fields(self.units, "Tank", rule(4.0, air=True))}
        self.assertEqual(got["Speed"], "18")  # 2.25 x 4 x 2 (operator 2026-12-09)

    def test_a_large_ground_units_speed_is_twice_stock(self) -> None:
        got = {f.tag: f.attr("value") for f in extra_fields(self.units, "Tank", rule(6.0))}
        self.assertEqual(got["Speed"], "4.5")  # 2.25 x 2 (operator 2026-12-09)

    def test_an_air_unit_turns_slower_too(self) -> None:
        got = {f.tag: f.attr("value") for f in extra_fields(self.units, "Ship", rule(4.0, air=True))}
        self.assertEqual(got["TurningRate"], "250")
        # Negative: a turn rate of 0 stays as it is; none is written.
        self.assertNotIn("StationaryTurningRate", got)

    def test_a_ground_unit_keeps_its_speed(self) -> None:
        self.assertEqual(config.speed_factor(3.0, air=False), 1.0)
        self.assertEqual(config.speed_factor(5.0, air=False), 1.0)  # negative: below the large size
        # A factor of 1 changes nothing on the ground.
        self.assertEqual(config.speed_factor(1.0, air=False), 1.0)

    def test_the_largest_ground_units_walk_twice_stock(self) -> None:
        # Operator 2026-12-09: the large footfall size (Thor, Ultralisk: 6 supply).
        self.assertEqual(config.speed_factor(6.0, air=False), 2.0)
        self.assertEqual(config.speed_factor(8.0, air=False), 2.0)

    def test_an_air_unit_moves_twice_its_factor(self) -> None:
        # Operator 2026-12-09: air units twice on top of the factor.
        self.assertEqual(config.speed_factor(6.0, air=True), 12.0)
        self.assertEqual(config.speed_factor(4.0, air=True), 8.0)

    def test_the_turn_factor_is_one_over_the_factor(self) -> None:
        self.assertAlmostEqual(config.turn_factor(3.0), 1 / 3)
        self.assertEqual(config.turn_factor(1.25), 0.8)
        self.assertEqual(config.turn_factor(1.0), 1.0)
        # Negative: no scaled unit turns faster than stock.
        self.assertLess(config.turn_factor(12.0), 1.0)

    def test_no_ground_unit_of_the_profile_floors_its_speed(self) -> None:
        # A Speed floor on a ground unit would be dead text (its speed is not written).
        units = json.loads(config.PROFILES.read_text(encoding="utf-8"))["profiles"]["melee_units"]["units"]
        for name, unit in units.items():
            if not unit.get("air"):
                self.assertNotIn("Speed", unit.get("floor", {}), name)

    def test_flying_height_scales(self) -> None:
        got = {f.tag: f.attr("value") for f in extra_fields(self.units, "Ship", rule(4.0, air=True))}
        self.assertEqual(got["Height"], "15")

    def test_a_walk_pace_floor_is_rejected(self) -> None:
        # Negative: the engine owns the walk pace (R-USC-44); a hand value
        # made every scaled unit walk at stock pace / its factor (2026-12-08).
        with self.assertRaises(config.BadShape):
            rule(12.0, {"floor": {"WalkAnimMoveSpeed": 1}})

    def test_the_plan_writes_no_walk_pace(self) -> None:
        # Negative: no entry of the plan in the repository carries the field.
        plan = Plan.model_validate_json(config.PLAN.read_text(encoding="utf-8"))
        written = [e.id for e in plan.entries for f in e.fields if f.tag == "WalkAnimMoveSpeed"]
        self.assertEqual(written, [])
        # Positive: the same actors are still scaled.
        scaled = {e.id for e in plan.entries if e.catalog == "actor" and any(f.tag == "Scale" for f in e.fields)}
        self.assertLessEqual({"Thor", "Ultralisk", "Queen", "Battlecruiser"}, scaled)

    def test_the_death_slowdown_is_the_factor_rounded_up(self) -> None:
        self.assertEqual(rule(3.0).death, 3)
        self.assertEqual(rule(1.25).death, 2)
        self.assertEqual(rule(12.0).death, 12)
        # Negative: a factor below 1 never speeds a death up.
        self.assertEqual(rule(0.5).death, 1)

    def test_a_death_floor_is_rejected(self) -> None:
        # Negative: the former hand time scale never reached the death model
        # (F4); a Death floor would slow it 8x (regression of 2026-12-07).
        with self.assertRaises(config.BadShape):
            rule(2.0, {"floor": {"Death": 8}})

    def test_the_plan_slows_former_hand_deaths_by_the_factor_only(self) -> None:
        plan = Plan.model_validate_json(config.PLAN.read_text(encoding="utf-8"))
        stretch: dict[str, set[int]] = {}
        for death in plan.deaths:
            name = death.target.rsplit("\\", 1)[-1]
            for prefix in FORMER_HAND_DEATHS:
                if name.startswith(prefix):
                    stretch.setdefault(prefix, set()).add(death.stretch)
        self.assertEqual(stretch, {p: {s} for p, s in FORMER_HAND_DEATHS.items()})

    def test_a_hand_death_time_scale_is_found(self) -> None:
        # The tool alone owns the death speed: the plan fails on a hand one.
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
        self.assertEqual((r.cost, r.life, r.weapon, r.sight, r.armor, r.height), (6.0,) * 6)
        self.assertEqual(r.speed, 2.0)  # the largest ground units: twice stock
        self.assertEqual(rule(3.0).speed, 1.0)
        self.assertEqual(rule(6.0, air=True).speed, 12.0)
        self.assertAlmostEqual(r.turn, 1 / 6)
        self.assertAlmostEqual(rule(6.0, air=True).turn, 1 / 6)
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
