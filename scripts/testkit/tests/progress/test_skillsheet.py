"""Host tests for skillsheet.sheet: the catalog walk of the skill data sheet."""

import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from pydantic import ValidationError

from project_root import project_root
from skillsheet import sheet
from skillsheet.stack import Stack

ABILS = """<Catalog>
    <CAbilEffect default="1"><Effect value="##id##"/><Range value="5"/></CAbilEffect>
    <CAbilEffectTarget default="1"><Range value="6"/></CAbilEffectTarget>
    <CAbilEffectTarget id="Bolt">
        <Cost><Vital index="Energy" value="50"/><Cooldown TimeUse="8"/></Cost>
    </CAbilEffectTarget>
    <CAbilEffectTarget id="Bolt"><Range value="9"/></CAbilEffectTarget>
    <CAbilEffectTarget id="Plain"/>
    <CAbilEffectTarget id="Child" parent="Bolt"><Effect index="0" value="BoltSet"/></CAbilEffectTarget>
</Catalog>"""

EFFECTS = """<Catalog>
    <CEffectSet id="BoltSet"><EffectArray value="BoltArea"/><EffectArray value="BoltBuff"/></CEffectSet>
    <CEffectEnumArea id="BoltArea"><AreaArray Radius="2" Effect="BoltDamage"/></CEffectEnumArea>
    <CEffectDamage id="BoltDamage"><Amount value="35"/></CEffectDamage>
    <CEffectApplyBehavior id="BoltBuff"><Behavior value="BoltStun"/></CEffectApplyBehavior>
    <CEffectDamage id="Plain"><Amount value="7"/></CEffectDamage>
    <CEffectSet id="Loop"><EffectArray value="Loop"/></CEffectSet>
</Catalog>"""

BEHAVIORS = """<Catalog>
    <CBehaviorBuff id="BoltStun"><Duration value="3"/><Modification><StateFlags index="Stun" value="1"/></Modification>
    </CBehaviorBuff>
</Catalog>"""


def stack(text: str, prefix: str) -> Stack:
    return Stack([ET.fromstring(text)], prefix)


class StackTests(unittest.TestCase):
    def setUp(self) -> None:
        self.abils = stack(ABILS, "CAbil")

    def test_later_entry_wins_field_by_field(self) -> None:
        info = sheet.abil_info(self.abils, "Bolt")
        self.assertEqual((info.energy, info.cooldown, info.range), ("50", "8", "9"))

    def test_class_default_fills_and_names_the_id(self) -> None:
        # No Effect field: the CAbilEffect default `##id##` names the ability's own id.
        info = sheet.abil_info(self.abils, "Plain")
        self.assertEqual(info.effects, ["Plain"])
        # The nearest default wins: CAbilEffectTarget's 6, not CAbilEffect's 5.
        self.assertEqual(info.range, "6")

    def test_parent_values_and_own_effect(self) -> None:
        info = sheet.abil_info(self.abils, "Child")
        self.assertEqual(info.energy, "50")
        self.assertEqual(info.effects, ["BoltSet"])

    def test_missing_field_is_absent(self) -> None:
        info = sheet.abil_info(self.abils, "Plain")
        self.assertIsNone(info.energy)
        self.assertNotIn("energy", info.dump())

    def test_json_keys_keep_their_names_and_order(self) -> None:
        dumped = sheet.abil_info(self.abils, "Bolt", 5).dump()
        self.assertEqual(
            list(dumped),
            ["id", "class", "energy", "cooldown", "range", "effects", "behaviors", "slot", "row", "tree", "chain"],
        )
        self.assertEqual((dumped["id"], dumped["class"]), ("Bolt", "CAbilEffectTarget"))
        self.assertEqual((dumped["slot"], dumped["row"], dumped["tree"]), (5, 2, "defense"))

    def test_extra_ability_is_outside_the_tree(self) -> None:
        info = sheet.abil_info(self.abils, "Bolt")
        self.assertEqual((info.slot, info.row, info.tree), (-1, 0, "extra"))

    def test_unknown_field_is_refused(self) -> None:
        with self.assertRaises(ValidationError):
            sheet.SkillRow.model_validate({"id": "Bolt", "class": "CAbil", "nope": "1"})


class ChainTests(unittest.TestCase):
    def setUp(self) -> None:
        self.effects = stack(EFFECTS, "CEffect")
        self.behaviors = stack(BEHAVIORS, "CBehavior")

    def walk(self, ident: str) -> list[sheet.ChainRow]:
        walk = sheet.ChainWalk(self.effects, self.behaviors)
        walk.effect(ident, 1)
        return walk.rows

    def test_set_area_damage_and_behavior(self) -> None:
        rows = {r.ident: r.dump() for r in self.walk("BoltSet")}
        self.assertEqual(rows["BoltArea"]["radius"], ["2"])
        self.assertEqual(rows["BoltDamage"]["amount"], "35")
        self.assertEqual(rows["BoltStun"]["duration"], "3")
        self.assertEqual(rows["BoltStun"]["mods"], ["StateFlags[Stun]=1"])
        self.assertEqual(rows["BoltDamage"]["depth"], 3)

    def test_rows_hold_only_what_the_catalog_has(self) -> None:
        rows = {r.ident: r.dump() for r in self.walk("BoltSet")}
        self.assertEqual(list(rows["BoltDamage"]), ["depth", "kind", "id", "class", "amount"])
        self.assertEqual(list(rows["BoltStun"]), ["depth", "kind", "id", "class", "duration", "mods"])

    def test_loop_is_walked_once(self) -> None:
        self.assertEqual([r.ident for r in self.walk("Loop")], ["Loop"])

    def test_unknown_effect_gives_nothing(self) -> None:
        self.assertEqual(self.walk("Nope"), [])


class SheetTests(unittest.TestCase):
    def test_json_round_trip_keeps_the_row_kinds(self) -> None:
        effect = sheet.EffectRow(depth=1, ident="E", cls="CEffectDamage", amount="5")
        behavior = sheet.BehaviorRow(depth=2, ident="B", cls="CBehaviorBuff")
        skill = sheet.SkillRow(ident="A", cls="CAbilEffectTarget", chain=[effect, behavior])
        units = sheet.TargetValues(lifeMax="35", shieldsMax=None, armor="0")
        hero = sheet.HeroValues(lifeMax="500", energyMax=None, energyStart=None, energyRegen=None)
        one = sheet.Sheet(skills=[skill], heroes={"Hero": hero}, targets={"Zergling": units})
        dumped = one.dump()
        back = sheet.Sheet.model_validate(dumped)
        self.assertEqual(back, one)
        self.assertEqual([type(c).__name__ for c in back.skills[0].chain], ["EffectRow", "BehaviorRow"])
        # Unit values keep None as JSON null.
        self.assertEqual(dumped["targets"], {"Zergling": {"lifeMax": "35", "shieldsMax": None, "armor": "0"}})

    def test_markdown_lists_the_chain(self) -> None:
        effect = sheet.EffectRow(depth=2, ident="E", cls="CEffectDamage", amount="5")
        skill = sheet.SkillRow(ident="A", cls="CAbilEffectTarget", slot=0, row=1, tree="support", chain=[effect])
        text = sheet.markdown(sheet.Sheet(skills=[skill], heroes={}, targets={}))
        self.assertIn("| 0 | 1 | support | A | CAbilEffectTarget |  |  |  |  |", text)
        self.assertIn('  - effect E (CEffectDamage) {"amount": "5"}', text)


class SkillListTests(unittest.TestCase):
    def test_the_map_names_24_skills(self) -> None:
        ids = sheet.skill_ids(project_root() / "src" / "SCOBA.SC2Map")
        self.assertEqual(len(ids), 24)
        self.assertEqual(ids[2], "HydraliskFrenzy")

    def test_wrong_count_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / sheet.SKILLS_GALAXY
            path.parent.mkdir(parents=True)
            path.write_text('gf_AddAbilitiesButton("heal", "a", "b", c);\n', encoding="utf-8")
            with self.assertRaises(sheet.SkillCount):
                sheet.skill_ids(Path(tmp))

    def test_effect_tags_have_a_fixed_order(self) -> None:
        self.assertEqual(list(sheet.EFFECT_TAGS), sorted(sheet.EFFECT_VALUE_TAGS | sheet.EFFECT_ATTR_TAGS))


if __name__ == "__main__":
    unittest.main()
