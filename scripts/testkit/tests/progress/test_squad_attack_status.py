"""Host tests for scripts/mapgen/squad_attack_status.py (REQ-SQUAD R-SQUAD-10):
the melee unit list, the injection into UnitData.xml, the requirement data
and the script that turns the button on and off."""

from __future__ import annotations

import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import workpaths
from mapbuild.layers import DATA as DATA_LAYER
from mapgen import squad_attack_status as sas
from project_root import project_root
from skillsheet.stack import Stack
from testkit import galaxy_source

ROOT = project_root()
SRC = ROOT / "src" / "SCOBA.SC2Map"
DATA = SRC / "Base.SC2Data" / "GameData"
APP = SRC / "scripts" / "app"


def unit_data() -> str:
    return (DATA / "UnitData.xml").read_text(encoding="utf-8")


def entry(text: str, ident: str) -> str:
    span = sas.entry_span(text, ident)
    assert span is not None, ident
    return text[span[0] : span[1]]


class UnitListTest(unittest.TestCase):
    def test_the_list_holds_every_drivable_unit(self) -> None:
        units = sas.read_list()
        self.assertEqual(units, sorted(set(units)))
        # All units (operator 2026-12-06): fighters, workers, casters, no weapon too.
        for kept in ("Marine", "Reaper", "Zealot", "Zergling", "Ultralisk", "SiegeTank", "SCV", "Probe", "Drone"):
            self.assertIn(kept, units)
        for kept in ("VikingFighter", "VikingAssault", "Medic", "Raven", "WidowMine", "Firebat", "Goliath"):
            self.assertIn(kept, units)

    def test_the_list_leaves_out_what_must_not_have_it(self) -> None:
        units = sas.read_list()
        # Structures and the heroes, which list the hero ability themselves.
        for left in ("Barracks", "PhotonCannon", "Tosh", "Kerrigan"):
            self.assertNotIn(left, units)
        # The hero bodies, children of the heroes, and script helpers.
        for left in ("ToshSCOBA", "KerriganSCOBA", "SCOBAAngelMedivac"):
            self.assertNotIn(left, units)
        held = sas.map_holders(unit_data())
        self.assertEqual(held, {"Tosh", "Kerrigan"})
        self.assertFalse(held & set(units))
        # Negative: the Alt+4 test unit is a stock Viking with the squad button.
        self.assertNotIn("VikingFighter", held)


class PatchTest(unittest.TestCase):
    def test_every_listed_unit_gets_one_button(self) -> None:
        units = sas.read_list()
        out = sas.patch(unit_data(), units)
        ET.fromstring(out)
        for ident in units:
            self.assertEqual(entry(out, ident).count(sas.MARKER), 1, ident)
            self.assertIn(f'<AbilArray Link="{sas.ABIL}"/>', entry(out, ident))

    def test_the_buttons_take_the_move_and_attack_slots(self) -> None:
        lines = sas.lines()
        attack = next(line for line in lines if sas.MARKER in line)
        self.assertIn('Face="SCOBAAutoAttackStatus"', attack)
        self.assertIn('Row="0" Column="0"', attack)
        for cmd in (sas.CHASE_ON, sas.CHASE_OFF):
            chase = next(line for line in lines if cmd in line)
            self.assertIn('Row="0" Column="4"', chase)
        abils = [line.strip() for line in lines if "<AbilArray" in line]
        self.assertEqual(
            abils,
            [f'<AbilArray Link="{a}"/>' for a in (sas.ABIL, "SCOBAAutoAttackToggle", sas.CHASE)],
        )
        # Negative: no auto-attack toggle button; no layout requirement
        # (it gates nothing, run 20261206-202852).
        self.assertFalse(any("SCOBAAutoAttackToggle," in line for line in lines))
        self.assertFalse(any("Requirements=" in line for line in lines))

    def test_the_attack_takes_the_move_entry_and_move_comes_after(self) -> None:
        move = {"index": "3", "Face": "Move", "Row": "0", "Column": "0"}
        card = [line.strip() for line in sas.lines(move) if "<LayoutButtons" in line]
        self.assertTrue(card[0].startswith('<LayoutButtons index="3" Face="SCOBAAutoAttackStatus"'), card[0])
        self.assertIn(sas.MARKER, card[0])
        self.assertEqual(card[1], '<LayoutButtons Face="Move" Type="AbilCmd" AbilCmd="move,Move" Row="0" Column="0"/>')
        # Negative: without a Move entry nothing is replaced and no Move added.
        plain = [line for line in sas.lines() if "<LayoutButtons" in line]
        self.assertFalse(any("index=" in line or "move,Move" in line for line in plain))

    def test_the_marine_move_is_entry_zero_and_kept_on_the_card(self) -> None:
        moves = sas.read_moves()
        self.assertEqual(moves["Marine"]["index"], "0")
        out = entry(sas.patch(unit_data(), ["Marine"]), "Marine")
        self.assertLess(out.index('index="0" Face="SCOBAAutoAttackStatus"'), out.index('AbilCmd="move,Move"'))
        # Every listed unit with a Move in (0, 0) is in the list's move cards.
        self.assertGreater(len(moves), 300)
        self.assertTrue(set(moves) <= set(sas.read_list()))

    def test_card_buttons_append_replace_and_remove(self) -> None:
        root = ET.fromstring(
            "<Catalog>"
            '<CUnit id="P"><CardLayouts><LayoutButtons AbilCmd="stop,Stop"/>'
            '<LayoutButtons AbilCmd="move,Move" Row="0" Column="0"/></CardLayouts></CUnit>'
            '<CUnit id="C" parent="P"><CardLayouts index="0"><LayoutButtons index="0" removed="1"/>'
            '<LayoutButtons AbilCmd="attack,Execute"/></CardLayouts></CUnit>'
            "</Catalog>"
        )
        stack = Stack([root], "CUnit")
        cmds = [None if b is None else b.get("AbilCmd") for b in sas.card_buttons(stack, "C")]
        self.assertEqual(cmds, [None, "move,Move", "attack,Execute"])
        self.assertEqual(sas.move_card(stack, "C"), {"index": "1", "Face": "Move", "Row": "0", "Column": "0"})

    def test_patch_is_idempotent_and_keeps_the_map_entries(self) -> None:
        units = sas.read_list()
        before = unit_data()
        once = sas.patch(before, units)
        self.assertEqual(sas.patch(once, units), once)
        # The map's own Marine entry keeps what it had.
        old = entry(before, "Marine")
        new = entry(once, "Marine")
        self.assertTrue(new.startswith(old[: old.rindex("</CUnit>")].rstrip()))
        # Negative: the heroes are not touched.
        for hero in ("Tosh", "Kerrigan"):
            self.assertEqual(entry(once, hero), entry(before, hero), hero)

    def test_check_finds_a_map_without_the_buttons(self) -> None:
        scratch = workpaths.path("SC2_TMP")
        scratch.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(dir=scratch))
        try:
            data = tmp / sas.UNIT_DATA
            data.parent.mkdir(parents=True)
            shutil.copyfile(DATA / "UnitData.xml", data)
            shutil.copyfile(DATA / "AbilData.xml", tmp / sas.ABIL_DATA)
            self.assertEqual(len(sas.check(tmp)), len(sas.read_list()))
            self.assertEqual(sas.apply(tmp), 1)
            self.assertEqual(sas.check(tmp), [])
            self.assertEqual(sas.apply(tmp), 0)
        finally:
            shutil.rmtree(tmp)

    def test_the_build_applies_and_checks_it(self) -> None:
        self.assertIn("squad attack status", [step.name for step in DATA_LAYER.steps])
        validate = (ROOT / "scripts" / "mapbuild" / "validate.py").read_text(encoding="utf-8")
        self.assertIn("fail_all(check_squad_attack_status(map_dir))", validate)


class RequirementDataTest(unittest.TestCase):
    def test_the_member_ability_carries_the_requirement(self) -> None:
        abil = (DATA / "AbilData.xml").read_text(encoding="utf-8")
        self.assertEqual(sas.ability_problems(abil), [])
        # Negative: the hero's original has no requirement.
        hero = ET.fromstring(abil).find(f"CAbilEffectTarget[@id='{sas.HERO_ABIL}']")
        assert hero is not None
        for cmd in hero.findall("CmdButtonArray"):
            self.assertIsNone(cmd.get("Requirements"))
        # Negative: each ungated command is found (attack Execute, chase On, Off).
        bad = abil.replace('Requirements="SCOBASquadDriven"', "")
        self.assertEqual(len(sas.ability_problems(bad)), 3)
        chase = ET.fromstring(abil).find(f"CAbilBehavior[@id='{sas.HERO_CHASE}']")
        assert chase is not None
        for cmd in chase.findall("CmdButtonArray"):
            self.assertIsNone(cmd.get("Requirements"))

    def test_the_requirement_counts_the_driven_behavior_on_the_unit(self) -> None:
        req = ET.parse(DATA / "RequirementData.xml").getroot().find("CRequirement[@id='SCOBASquadDriven']")
        assert req is not None
        links = {n.get("index"): n.get("Link") for n in req.findall("NodeArray")}
        self.assertEqual(links, {"Use": "SCOBASquadDrivenCount", "Show": "SCOBASquadDrivenCount"})
        nodes = ET.parse(DATA / "RequirementNodeData.xml").getroot()
        node = nodes.find("CRequirementCountBehavior[@id='SCOBASquadDrivenCount']")
        assert node is not None
        count = node.find("Count")
        assert count is not None
        self.assertEqual((count.get("Link"), count.get("State")), ("SCOBASquadDriven", "CompleteOnlyAtUnit"))
        behaviors = ET.parse(DATA / "BehaviorData.xml").getroot()
        self.assertIsNotNone(behaviors.find("CBehaviorBuff[@id='SCOBASquadDriven']"))


class ScriptTest(unittest.TestCase):
    def test_the_names_match_the_build(self) -> None:
        consts = galaxy_source.read(APP / "core" / "globals.galaxy")
        self.assertIn(f'const string c_SQUAD_DRIVEN = "{sas.REQUIREMENT}";', consts)
        self.assertIn(f'const string c_SQUAD_CHASE_TOGGLE = "{sas.CHASE}";', consts)
        self.assertIn(f'const string c_HERO_ATTACK_ABIL = "{sas.HERO_ABIL}";', consts)
        self.assertIn(f'const string c_SQUAD_ATTACK_ABIL = "{sas.ABIL}";', consts)
        self.assertIn(f'const string c_SQUAD_ATTACK_CD = "Abil/{sas.ABIL}";', consts)
        attack = galaxy_source.read(APP / "systems" / "combat_attack.galaxy")
        self.assertIn("AbilityCommand(c_SQUAD_ATTACK_ABIL, 0)", attack)

    def test_control_turns_it_on_and_release_off(self) -> None:
        text = galaxy_source.read(APP / "systems" / "squad" / "squad.galaxy")
        control = galaxy_source.body(text, "void gf_SquadControl (int lp_player, unit lp_u) {")
        self.assertIn("UnitBehaviorAdd(lp_u, c_SQUAD_DRIVEN, lp_u, 1);", control)
        self.assertIn("gf_AttackSingleSet(lp_u, !UnitCheckAbilCmdState(", control)
        release = galaxy_source.body(text, "void gf_SquadRelease (int lp_player) {")
        self.assertIn("UnitBehaviorRemove(lv_old, c_SQUAD_DRIVEN, c_unitBehaviorCountAll);", release)
        self.assertIn("gf_ChaseStandSet(lv_old, false);", release)
        # Negative: no ability is hidden by script; a hidden "move" takes
        # no WASD orders.
        self.assertNotIn("UnitAbilityShow", control + release)

    def test_stock_buttons_hide_by_a_show_only_requirement(self) -> None:
        hide = "SCOBASquadCardHide"
        abil = ET.parse(DATA / "AbilData.xml").getroot()
        want = {
            # Move stays shown: a hidden command refuses WASD orders
            # (squad run 20261206-221107).
            ("CAbilMove", "move"): {"HoldPos"},
            ("CAbilStop", "stop"): {"Stop"},
            ("CAbilAttack", "attack"): {"Execute"},
        }
        for (cls, ident), cmds in want.items():
            el = abil.find(f"{cls}[@id='{ident}']")
            assert el is not None, ident
            got = {c.get("index") for c in el.findall("CmdButtonArray") if c.get("Requirements") == hide}
            self.assertEqual(got, cmds, ident)
        req = ET.parse(DATA / "RequirementData.xml").getroot().find(f"CRequirement[@id='{hide}']")
        assert req is not None
        nodes = {n.get("index"): n.get("Link") for n in req.findall("NodeArray")}
        # Show only: a Use node would refuse WASD move orders.
        self.assertEqual(nodes, {"Show": "SCOBASquadNotDriven"})
        node = ET.parse(DATA / "RequirementNodeData.xml").getroot().find("CRequirementNot[@id='SCOBASquadNotDriven']")
        assert node is not None
        operand = node.find("OperandArray")
        assert operand is not None
        self.assertEqual(operand.get("value"), "SCOBASquadDrivenCount")

    def test_attack_auto_is_the_button_autocast(self) -> None:
        fsm = galaxy_source.read(APP / "systems" / "combat" / "combat_fsm.galaxy")
        handler = galaxy_source.body(fsm, "bool gt_AttackAutoCast_Func (bool testConds, bool runActions) {")
        self.assertIn("!gf_AttackAutoCastOn(lv_u)", handler)
        init = galaxy_source.body(fsm, "void gt_AttackAutoCast_Init () {")
        for abil in ("c_HERO_ATTACK_ABIL", "c_SQUAD_ATTACK_ABIL"):
            self.assertIn(f"AbilityCommand({abil}, 0), c_unitAbilAutoCastChangeAll", init)
        single = galaxy_source.body(fsm, "void gf_AttackSingleSet (unit lp_unit, bool lp_single) {")
        self.assertIn("OrderSetAutoCast(AbilityCommand(gf_AttackAbil(lp_unit), 0), !lp_single)", single)
        chase = galaxy_source.body(fsm, "void gf_ChaseStandSet (unit lp_unit, bool lp_stand) {")
        self.assertIn("c_SQUAD_CHASE_TOGGLE", chase)
        init_app = galaxy_source.read(APP / "app" / "init.galaxy")
        self.assertIn("gt_AttackAutoCast_Init();", init_app)
        # A driven member keeps Chase Stand (combat_attack refuses it on other regular units).
        attack = galaxy_source.read(APP / "systems" / "combat_attack.galaxy")
        self.assertIn("UnitBehaviorCount(EventUnit(), c_SQUAD_DRIVEN) <= 0", attack)

    def test_a_press_is_a_member_attack(self) -> None:
        text = galaxy_source.read(APP / "systems" / "combat_attack.galaxy")
        body = galaxy_source.body(text, "bool gt_WeaponAttackCmd_Func (bool testConds, bool runActions) {")
        member = body.index("if (AbilityCommandGetAbility(EventUnitAbility()) == c_SQUAD_ATTACK_ABIL) {")
        self.assertLess(member, body.index("gf_PncAttack(lv_player, lv_target);"))
        # One shot by the aim shot path; an attack order was refused on a
        # driven member (runs squad/20261210-042112, -081910).
        self.assertIn("if (gf_AimShotPressAt(lv_player, lv_target)) {", body[member:])
        self.assertNotIn('OrderTargetingUnit(AbilityCommand("attack", 0), lv_target)', body[member:])
        # Negative: an undriven or foreign press does nothing.
        self.assertIn("if (!gv_squadLimited[lv_player] || EventUnit() != lv_hero) {", body)
        self.assertIn("if (lv_player < 1 || lv_player > 6) {", body)


if __name__ == "__main__":
    unittest.main()
