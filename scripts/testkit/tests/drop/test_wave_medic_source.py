"""Host tests for the wave Medics: the wiring and constants against the
Galaxy text, and the stock MedivacHeal data (REQ-LANE-GATES 4). Split from
test_wave_medic.py for the file length limit."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from mapgen.checks.report import catalog, entry
from testkit import galaxy_source
from testkit.profiles.herodrop_parts import herodrop_medic as medic

ROOT = Path(__file__).resolve().parents[4]
APP = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app"
HARNESS = ROOT / "scripts" / "testkit" / "galaxy" / "herodrop" / "herodrop_medic.galaxy"
MAP = ROOT / "src" / "SCOBA.SC2Map"


class SourceTests(unittest.TestCase):
    """The checks' numbers and the wiring, against the Galaxy text."""

    def setUp(self) -> None:
        self.module = galaxy_source.read(APP / "systems" / "wave_medic.galaxy")

    def test_constants_match_the_map(self) -> None:
        self.assertEqual(float(galaxy_source.constant(self.module, "fixed", "c_WAVE_MEDIC_TRAIL")), medic.TRAIL)
        self.assertEqual(float(galaxy_source.constant(self.module, "fixed", "c_WAVE_MEDIC_SLACK")), medic.SLACK)
        self.assertEqual(float(galaxy_source.constant(self.module, "fixed", "c_WAVE_MEDIC_SAFE")), medic.SAFE)
        harness = galaxy_source.read(HARNESS)
        self.assertEqual(float(galaxy_source.constant(harness, "fixed", "c_HDM_AHEAD")), medic.AHEAD)
        # The scene's friend search reaches past the Medic ahead of its friend.
        seek = float(galaxy_source.constant(self.module, "fixed", "c_WAVE_MEDIC_FRIEND_SEEK"))
        self.assertGreater(seek, medic.AHEAD)
        # The threat search reaches past the safe distance, so an enemy the
        # Medic must avoid is seen.
        threat = float(galaxy_source.constant(self.module, "fixed", "c_WAVE_MEDIC_THREAT_SEEK"))
        self.assertGreater(threat, medic.SAFE)

    def test_the_module_is_included_before_the_lane_code_and_started(self) -> None:
        main = galaxy_source.read(APP / "main.galaxy")
        self.assertLess(
            main.index('include "scripts/app/systems/wave_medic"'),
            main.index('include "scripts/app/systems/lanegates"'),
        )
        self.assertIn("    gt_WaveMedicTick_Init();\n", main)

    def test_the_lane_code_skips_wave_medics(self) -> None:
        lanes = galaxy_source.read(APP / "systems" / "lanegates.galaxy")
        self.assertIn(
            "if (!gf_WaveMedicIs(UnitGroupLoopCurrent()))", galaxy_source.body(lanes, "void gf_GateSendGroup (")
        )
        self.assertIn("gf_WaveMedicIs(lp_unit)", galaxy_source.body(lanes, "void gf_GateFromX ("))

    def test_the_terran_wave_lists_its_medics(self) -> None:
        spawns = galaxy_source.read(APP / "systems" / "spawns.galaxy")
        wave = galaxy_source.body(spawns, "void gf_TerranLaneWave (")
        # One Medic per wave (operator 2026-12-10, was 2).
        self.assertIn('gf_CreateSpawnGroup(1, "Medic", lv_playerIndex, lp_podB)', wave)
        add = wave.index("gf_WaveMedicAdd(lv_group);")
        self.assertLess(wave.index('"Medic"'), add)
        # Listed before the lane order of that group.
        self.assertLess(add, wave.rindex("gf_OrderSpawnGroup(lv_group, 1, lv_lane);"))

    def test_a_spot_off_the_ground_goes_to_the_friend(self) -> None:
        # A spot behind the Marine was not passable (herodrop medic run, 2026-12-09).
        step = galaxy_source.body(self.module, "void gf_WaveMedicStep (")
        self.assertIn("if (!PointPathingPassable(lv_spot)) {\n            lv_spot = lv_f;", step)
        self.assertLess(step.index("PointPathingPassable"), step.index("gf_WaveMedicGo(lp_medic, lv_spot, lv_friend);"))

    def test_the_enemy_scan_keeps_only_non_allied_combat_units(self) -> None:
        enemies = galaxy_source.body(self.module, "unitgroup gf_WaveMedicEnemies (")
        foe = "libNtve_gf_PlayerIsEnemy(lp_owner, UnitGetOwner(lv_u), libNtve_ge_PlayerRelation_Ally) == false"
        self.assertIn(foe, enemies)
        self.assertIn("c_targetFilterStructure", enemies)
        self.assertIn("c_targetFilterAir", enemies)
        self.assertIn("UnitGetType(lv_u) != c_WAVE_MEDIC_TYPE", enemies)

    def test_the_medic_sits_behind_its_friend_from_the_enemy(self) -> None:
        step = galaxy_source.body(self.module, "void gf_WaveMedicStep (")
        # The back side is the direction from the enemy to the friend.
        self.assertIn("lv_angle = AngleBetweenPoints(UnitGetPosition(lv_enemy), lv_f);", step)
        # Pushed farther back until out of weapon range, capped.
        self.assertIn("DistanceBetweenPoints(lv_spot, UnitGetPosition(lv_enemy)) < c_WAVE_MEDIC_SAFE", step)
        self.assertIn("c_WAVE_MEDIC_TRAIL + c_WAVE_MEDIC_SAFE_PUSH", step)

    def test_each_medic_takes_an_unclaimed_friend(self) -> None:
        step = galaxy_source.body(self.module, "void gf_WaveMedicStep (")
        self.assertIn("UnitGroupAdd(lp_claimed, lv_friend);", step)
        hurt = galaxy_source.body(self.module, "unit gf_WaveMedicHurtOf (")
        self.assertIn("UnitGroupHasUnit(lp_claimed, lv_u)", hurt)
        tick = galaxy_source.body(self.module, "void gf_WaveMedicTickAll (")
        self.assertIn("gf_WaveMedicStep(lv_medic, lv_claimed);", tick)
        # A Medic already healing keeps its target: claimed before the rest.
        self.assertIn("UnitGroupAdd(lv_claimed, lv_target);", tick)

    def test_no_unit_group_loop(self) -> None:
        # The tick runs in its own trigger; a nested UnitGroupLoopBegin is a
        # script error (herodrop medic run, 2026-12-09). Comments aside.
        code = [line.split("//")[0] for line in self.module.splitlines()]
        self.assertFalse([line for line in code if "UnitGroupLoop" in line or "PickEachUnit" in line])

    def test_a_healing_medic_is_left_alone(self) -> None:
        free = galaxy_source.body(self.module, "bool gf_WaveMedicFree (")
        # The current order only: a queued scan-move must not count.
        self.assertIn("UnitOrder(lp_medic, 0)", free)
        self.assertNotIn("UnitOrderHasAbil", free)

    def test_a_heal_out_of_range_is_not_kept(self) -> None:
        # The Medic held a heal 5.69 away and stood still (run 20261210-033930).
        free = galaxy_source.body(self.module, "bool gf_WaveMedicFree (")
        self.assertIn("lv_abil != c_WAVE_MEDIC_HEAL", free)
        self.assertIn("> c_WAVE_MEDIC_HEAL_RANGE", free)
        self.assertIn('const string c_WAVE_MEDIC_HEAL = "MedivacHeal";', self.module)
        self.assertIn("const fixed c_WAVE_MEDIC_HEAL_RANGE = 4.0;", self.module)

    def test_a_gone_heal_target_frees_the_medic(self) -> None:
        # A removed target has no position: ScriptError in the tps run of
        # 2026-12-10 (UnitGetPosition, value 383#29).
        free = galaxy_source.body(self.module, "bool gf_WaveMedicFree (")
        guard = free.index("if (!UnitIsValid(lv_target) || !UnitIsAlive(lv_target)) {")
        self.assertLess(guard, free.index("UnitGetPosition(lv_target)"))

    def test_out_of_range_the_medic_moves_plainly(self) -> None:
        go = galaxy_source.body(self.module, "void gf_WaveMedicGo (")
        self.assertIn('> c_WAVE_MEDIC_HEAL_RANGE) {\n        lv_abil = "move";', go)
        self.assertIn('string lv_abil = "attack";', go)


def _catalog(name: str) -> ET.Element:
    return catalog(MAP, name)


class NoEntry(AssertionError):
    def __init__(self, tag: str, ident: str) -> None:
        super().__init__(f"no {tag} {ident}")


def _entry(root: ET.Element, tag: str, ident: str) -> ET.Element:
    found = entry(root, tag, ident)
    if found is None:
        raise NoEntry(tag, ident)
    return found


class HealDataTests(unittest.TestCase):
    """The Medic heals with the stock `MedivacHeal` (autocast on, 9 life a
    second). Void's `DisableMedicHealing` validator keeps the stock `heal`
    from healing (2026-12-10), so the Medic does not use it."""

    def test_the_medic_has_medivac_heal_in_the_heal_slot(self) -> None:
        unit = _entry(_catalog("UnitData.xml"), "CUnit", "Medic")
        slots = {node.get("index"): node.get("Link") for node in unit.findall("AbilArray")}
        self.assertEqual(slots, {"3": "MedivacHeal"})
        buttons = [node.get("AbilCmd") for node in unit.iter("LayoutButtons")]
        self.assertEqual(buttons, ["MedivacHeal,Execute"])

    def test_the_medic_actor_plays_spell_on_medivac_heal(self) -> None:
        # The stock Medic actor plays Spell on Abil.heal only (operator
        # 2026-12-10: no heal animation).
        actor = _entry(_catalog("ActorData.xml"), "CActorUnit", "Medic")
        events = {node.get("Terms"): node.get("Send") for node in actor.findall("On")}
        self.assertEqual(events.get("Abil.MedivacHeal.SourceChannelStart"), "$Spell PlayForever")
        self.assertEqual(events.get("Abil.MedivacHeal.SourceChannelStop"), "AnimClear Spell")
        self.assertEqual(events.get("UnitDeath"), "AnimSetTimeScaleGlobal 0.125000")

    def test_the_map_does_not_touch_medivac_heal(self) -> None:
        # The stock ability and effect as the dependencies leave them.
        for name in ("AbilData.xml", "EffectData.xml"):
            nodes = _catalog(name)
            self.assertEqual([node.tag for node in nodes if node.get("id") == "MedivacHeal"], [], name)

    def test_the_hero_heal_keeps_no_autocast(self) -> None:
        hero = _entry(_catalog("AbilData.xml"), "CAbilEffectTarget", "heal")
        flags = {node.get("index"): node.get("value") for node in hero.findall("Flags")}
        self.assertEqual(flags.get("AutoCast"), "0")

    def test_the_stock_heal_effect_is_not_overridden(self) -> None:
        effects = _catalog("EffectData.xml")
        self.assertEqual([node.tag for node in effects if node.get("id") == "heal"], [])


if __name__ == "__main__":
    unittest.main()
