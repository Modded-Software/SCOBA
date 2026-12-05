"""Host tests for skillsheet.tips: the tooltip refs and names of R-PROG-87."""

import re
import unittest
import xml.etree.ElementTree as ET

from project_root import project_root
from skillsheet import tips
from skillsheet.stack import Stack

ABILS = """<Catalog>
    <CAbilEffectTarget id="Bolt"><CmdButtonArray index="Execute" DefaultButtonFace="BoltFace"/></CAbilEffectTarget>
    <CAbilEffectTarget id="Zap"><CmdButtonArray index="Execute" DefaultButtonFace="ZapFace"/>
        <Range index="0" value="14"/></CAbilEffectTarget>
    <CAbilBehavior id="Hide"><CmdButtonArray index="On" DefaultButtonFace="HideFace"/></CAbilBehavior>
</Catalog>"""

EFFECTS = """<Catalog>
    <CEffectEnumArea id="BoltArea"><AreaArray index="0" Radius="3"/></CEffectEnumArea>
    <CEffectDamage id="BoltDamage"><Amount value="35"/></CEffectDamage>
    <CEffectCreatePersistent id="Storm">
        <PeriodCount value="6"/><PeriodicPeriodArray value="0.5"/>
    </CEffectCreatePersistent>
    <CEffectModifyUnit id="Mend"><VitalArray index="Life" Change="40"/></CEffectModifyUnit>
</Catalog>"""

BEHAVIORS = """<Catalog>
    <CBehaviorBuff id="Rage"><Duration value="10"/>
        <Modification><DamageDealtFraction index="Ranged" value="0.5"/></Modification></CBehaviorBuff>
    <CBehaviorBuff id="Ward"><DamageResponse ModifyFraction="0.5"/></CBehaviorBuff>
</Catalog>"""


def stacks() -> dict[str, Stack]:
    return {
        "abil": Stack([ET.fromstring(ABILS)], "CAbil"),
        "effect": Stack([ET.fromstring(EFFECTS)], "CEffect"),
        "behavior": Stack([ET.fromstring(BEHAVIORS)], "CBehavior"),
    }


def texts(**changes: str) -> dict[str, str]:
    out = {
        "Button/Name/BoltFace": "Bolt",
        "Button/Tooltip/BoltFace": (
            'Deals <d ref="Effect,BoltDamage,Amount"/> within <d ref="Effect,BoltArea,AreaArray[0].Radius"/>.'
        ),
        "Button/Name/ZapFace": "Zap",
        "Button/Tooltip/ZapFace": 'Range <d ref="Abil,Zap,Range[0]"/>.',
        "Button/Name/HideFace": "Hide",
        "Button/Tooltip/HideFace": "You turn invisible.",
    }
    out.update(changes)
    return out


class Fields(unittest.TestCase):
    def test_paths(self) -> None:
        s = stacks()
        self.assertEqual(tips.field(s["effect"], "BoltArea", "AreaArray[0].Radius"), "3")
        self.assertEqual(tips.field(s["effect"], "Mend", "VitalArray[Life].Change"), "40")
        self.assertEqual(tips.field(s["effect"], "Storm", "PeriodicPeriodArray[0]"), "0.5")
        self.assertEqual(tips.field(s["behavior"], "Rage", "Modification.DamageDealtFraction[Ranged]"), "0.5")
        self.assertEqual(tips.field(s["behavior"], "Ward", "DamageResponse.ModifyFraction"), "0.5")
        self.assertEqual(tips.field(s["abil"], "Hide", "CmdButtonArray[On].DefaultButtonFace"), "HideFace")

    def test_missing_path_is_none(self) -> None:
        s = stacks()
        self.assertIsNone(tips.field(s["effect"], "BoltArea", "AreaArray[1].Radius"))
        self.assertIsNone(tips.field(s["effect"], "BoltDamage", "Radius"))

    def test_products(self) -> None:
        s = stacks()
        self.assertAlmostEqual(tips.evaluate(s, "Effect,Storm,PeriodCount*Effect,Storm,PeriodicPeriodArray[0]"), 3.0)
        self.assertAlmostEqual(tips.evaluate(s, "Behavior,Rage,Modification.DamageDealtFraction[Ranged]*100"), 50.0)

    def test_bad_refs_raise(self) -> None:
        s = stacks()
        with self.assertRaises(KeyError):
            tips.evaluate(s, "Effect,NoSuch,Amount")
        with self.assertRaises(KeyError):
            tips.evaluate(s, "Effect,BoltDamage,Radius")
        with self.assertRaises(ValueError):
            tips.evaluate(s, "Effect,BoltDamage,Amount+1")
        with self.assertRaises(ValueError):
            tips.evaluate(s, "Unit,Marine,LifeMax")


class Problems(unittest.TestCase):
    SKILLS = ("Bolt", "Zap", "Hide")

    def test_pass(self) -> None:
        self.assertEqual(tips.problems(stacks(), texts(), self.SKILLS), [])

    def test_no_name_fails(self) -> None:
        self.assertEqual(len(tips.problems(stacks(), texts(**{"Button/Name/ZapFace": ""}), self.SKILLS)), 1)

    def test_no_tooltip_fails(self) -> None:
        self.assertEqual(len(tips.problems(stacks(), texts(**{"Button/Tooltip/HideFace": ""}), self.SKILLS)), 1)

    def test_shared_name_fails(self) -> None:
        self.assertEqual(len(tips.problems(stacks(), texts(**{"Button/Name/ZapFace": "Bolt"}), self.SKILLS)), 1)

    def test_bad_ref_fails(self) -> None:
        bad = texts(**{"Button/Tooltip/ZapFace": 'Range <d ref="Abil,Zap,Range[3]"/>.'})
        self.assertEqual(len(tips.problems(stacks(), bad, self.SKILLS)), 1)

    def test_no_face_fails(self) -> None:
        self.assertEqual(len(tips.problems(stacks(), texts(), [*self.SKILLS, "Nothing"])), 1)


class MapSkills(unittest.TestCase):
    """The map's own skill list and strings (no stock data needed)."""

    MAP = project_root() / "src" / "SCOBA.SC2Map"

    def test_icons_unique(self) -> None:
        text = (self.MAP / "scripts" / "app" / "systems" / "progress" / "skills.galaxy").read_text(encoding="utf-8")
        icons = re.findall(r'gf_AddAbilitiesButton\("[A-Za-z0-9_]+", ([^,]+),', text)
        self.assertEqual(len(icons), 24)
        self.assertEqual(len(set(icons)), 24, icons)

    def test_no_stock_unit_names(self) -> None:
        names = {k: v for k, v in tips.strings(self.MAP).items() if k.startswith("Button/Name/")}
        banned = ("Medic", "Sentry", "Zeratul", "Mothership", "Spectre", "Hydralisk", "Banshee", "Ghost", "Salvage")
        for key, name in names.items():
            for word in banned:
                self.assertNotIn(word, name, key)


if __name__ == "__main__":
    unittest.main()
