"""Host tests for the wave Medics (REQ-LANE-GATES 4): the map's wiring,
the constants the checks stand on, and the `medic` group checks of the
herodrop profile on rows a correct game banks and on each fault."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from mapgen.checks.report import catalog, entry
from testkit import galaxy_source
from testkit.bank import BankSection
from testkit.checks import Checks
from testkit.profiles import herodrop
from testkit.profiles.herodrop_parts import herodrop_medic as medic
from testkit.tests.upgrades.checkrun import SectionCase, failed, run, tagged

ROOT = Path(__file__).resolve().parents[3]
APP = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app"
HARNESS = ROOT / "scripts" / "testkit" / "galaxy" / "herodrop" / "herodrop_medic.galaxy"


def snap(**edits: int | str | bool) -> BankSection:
    row: BankSection = {
        "Alive": True,
        "Order": "attack",
        "Home100": 3000,
        "Energy": 200,
        "Listed": 1,
        "Orders": 0,
        "HomeOrders": 0,
        "HurtFollows": 0,
    }
    row.update(edits)
    return row


def follow_rows() -> BankSection:
    return tagged(
        {
            "t0": {**snap(), "MarineDist100": 900, "MarineLife10": 450, "MarineLast": False},
            "t1": {**snap(Orders=9), "MarineDist100": 250, "MarineLife10": 450, "MarineLast": True},
        },
        friends0=0,
        lane=1,
        t0Ahead100=0,
        t1Ahead100=650,
        openTries=1,
        spotPassable=True,
    )


def hurt_rows() -> BankSection:
    def friends(whole: int, hurt: int, hurt_life: int, last: bool) -> BankSection:
        return {
            "WholeDist100": whole,
            "WholeLife10": 450,
            "HurtDist100": hurt,
            "HurtLife10": hurt_life,
            "HurtLast": last,
        }

    return tagged(
        {
            "t0": {**snap(), **friends(100, 700, 135, False)},
            "t1": {**snap(Orders=10, HurtFollows=10, Energy=185), **friends(800, 260, 400, True)},
        },
        friends0=0,
        hasWaveHeal=True,
        waveHealAuto=True,
        hasHeal=False,
    )


def alone_rows() -> BankSection:
    return tagged(
        {
            "t0": snap(Order="none", Home100=3000),
            "t1": snap(Order="move", Home100=2400, HomeOrders=6),
            "dead": snap(Alive=False, Listed=0, HomeOrders=6),
        },
        friends0=0,
        lane=1,
    )


def lane_rows() -> BankSection:
    return {
        "gateOrders": 1,
        "marineOrder": "attack",
        "medicOrder": "none",
        "medicListed": True,
        "marineListed": False,
        "toshHeal": True,
        "toshHealAuto": False,
        "toshWaveHeal": False,
    }


class FollowTests(SectionCase):
    section = medic.FOLLOW

    def check(self, checks: Checks) -> None:
        medic.check_follow(checks)

    def rows(self) -> BankSection:
        return follow_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(8)

    def test_a_medic_that_stays_ahead_fails(self) -> None:
        got = self.fails(t1Ahead100=0, t1MarineDist100=900)
        self.assertIn("t1Ahead100", got)
        self.assertIn("t1MarineDist100", got)

    def test_a_medic_that_goes_home_with_a_friend_near_fails(self) -> None:
        self.assertEqual(self.fails(t1HomeOrders=3), ["t0->t1HomeOrders"])

    def test_a_scene_with_another_friend_fails(self) -> None:
        self.assertEqual(self.fails(friends0=1), ["friends0"])

    def test_a_scene_off_open_ground_fails(self) -> None:
        self.assertEqual(self.fails(openTries=0, spotPassable=False), ["openTries", "spotPassable"])


class HurtTests(SectionCase):
    section = medic.HURT

    def check(self, checks: Checks) -> None:
        medic.check_hurt(checks)

    def rows(self) -> BankSection:
        return hurt_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(11)

    def test_no_heal_fails(self) -> None:
        self.assertEqual(self.fails(t1HurtLife10=135), ["t0->t1HurtLife10"])

    def test_a_medic_at_the_whole_marine_fails(self) -> None:
        got = self.fails(t1HurtDist100=800, t1HurtLast=False, t1HurtFollows=0)
        self.assertEqual(got, ["t1HurtDist100", "t1HurtLast", "t0->t1HurtFollows"])

    def test_the_whole_marine_changing_fails(self) -> None:
        self.assertEqual(self.fails(t1WholeLife10=300), ["t0->t1WholeLife10"])

    def test_no_autocast_heal_fails(self) -> None:
        # The run before MedivacHeal: the hero `heal`, autocast off, no energy spent.
        got = self.fails(hasWaveHeal=False, waveHealAuto=False, hasHeal=True, t1Energy=200)
        self.assertEqual(got, ["hasWaveHeal", "waveHealAuto", "t0->t1Energy", "hasHeal"])


def cast_rows() -> BankSection:
    return {"issued": True, "t0Life10": 168, "t1Life10": 420, "t0Energy": 200, "t1Energy": 192}


class CastTests(SectionCase):
    section = medic.CAST

    def check(self, checks: Checks) -> None:
        medic.check_cast(checks)

    def rows(self) -> BankSection:
        return cast_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(3)

    def test_a_heal_that_heals_nothing_fails(self) -> None:
        # Run 20261210-031159: the order ran, life and energy stayed.
        self.assertEqual(self.fails(t1Life10=168, t1Energy=200), ["t0->t1Life10", "t0->t1Energy"])

    def test_a_refused_order_fails(self) -> None:
        self.assertEqual(self.fails(issued=False), ["issued"])


class AloneTests(SectionCase):
    section = medic.ALONE

    def check(self, checks: Checks) -> None:
        medic.check_alone(checks)

    def rows(self) -> BankSection:
        return alone_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(9)

    def test_a_medic_that_walks_on_fails(self) -> None:
        got = self.fails(t1Order="attack", t1Home100=3500)
        self.assertIn("t1Order", got)
        self.assertIn("t0->t1 closer to home", got)

    def test_a_follow_order_with_no_friend_fails(self) -> None:
        self.assertEqual(self.fails(t1Orders=2), ["t0->t1Orders"])

    def test_a_dead_medic_kept_on_the_list_fails(self) -> None:
        self.assertEqual(self.fails(deadListed=1), ["deadListed"])


class LaneTests(SectionCase):
    section = medic.LANE

    def check(self, checks: Checks) -> None:
        medic.check_lane(checks)

    def rows(self) -> BankSection:
        return lane_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(5)

    def test_a_lane_order_on_the_medic_fails(self) -> None:
        got = self.fails(medicOrder="attack", gateOrders=2)
        self.assertEqual(got, ["medicOrder no lane order", "gateOrders"])
        self.assertEqual(self.fails(medicOrder="move"), ["medicOrder no lane order"])

    def test_a_heal_order_is_no_lane_order(self) -> None:
        self.assertEqual(self.fails(medicOrder="MedivacHeal"), [])

    def test_a_medic_off_the_list_fails(self) -> None:
        self.assertEqual(self.fails(medicListed=False), ["medicListed"])

    def test_a_changed_hero_heal_fails(self) -> None:
        got = self.fails(toshHeal=False, toshHealAuto=True, toshWaveHeal=True)
        self.assertEqual(got, ["toshHeal", "toshHealAuto", "toshWaveHeal"])


class GroupTests(unittest.TestCase):
    def test_the_group_runs_every_scenario(self) -> None:
        data = {
            medic.FOLLOW: follow_rows(),
            medic.HURT: hurt_rows(),
            medic.CAST: cast_rows(),
            medic.ALONE: alone_rows(),
            medic.LANE: lane_rows(),
        }
        checks = run(medic.check_medic, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row.section for row in checks.results}, set(data))

    def test_the_profile_has_the_group(self) -> None:
        self.assertIn("medic", herodrop.GROUPS)


class SourceTests(unittest.TestCase):
    """The checks' numbers and the wiring, against the Galaxy text."""

    def setUp(self) -> None:
        self.module = galaxy_source.read(APP / "systems" / "wave_medic.galaxy")

    def test_constants_match_the_map(self) -> None:
        self.assertEqual(float(galaxy_source.constant(self.module, "fixed", "c_WAVE_MEDIC_TRAIL")), medic.TRAIL)
        self.assertEqual(float(galaxy_source.constant(self.module, "fixed", "c_WAVE_MEDIC_SLACK")), medic.SLACK)
        harness = galaxy_source.read(HARNESS)
        self.assertEqual(float(galaxy_source.constant(harness, "fixed", "c_HDM_AHEAD")), medic.AHEAD)
        # The scene's friend search reaches past the Medic ahead of its friend.
        seek = float(galaxy_source.constant(self.module, "fixed", "c_WAVE_MEDIC_FRIEND_SEEK"))
        self.assertGreater(seek, medic.AHEAD)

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
        add = wave.index("gf_WaveMedicAdd(lv_group);")
        self.assertLess(wave.index('"Medic"'), add)
        # Listed before the lane order of that group.
        self.assertLess(add, wave.rindex("gf_OrderSpawnGroup(lv_group, 1, lv_lane);"))

    def test_a_spot_off_the_ground_goes_to_the_friend(self) -> None:
        # A spot behind the Marine was not passable (herodrop medic run, 2026-12-09).
        step = galaxy_source.body(self.module, "void gf_WaveMedicStep (")
        self.assertIn("if (!PointPathingPassable(lv_spot)) {\n            lv_spot = UnitGetPosition(lv_friend);", step)
        self.assertLess(step.index("PointPathingPassable"), step.index("gf_WaveMedicGo(lp_medic, lv_spot, lv_friend);"))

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


MAP = ROOT / "src" / "SCOBA.SC2Map"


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
