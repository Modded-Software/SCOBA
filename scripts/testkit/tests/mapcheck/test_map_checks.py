"""Host tests for the build checks of scripts/mapgen/checks/: what they
share, the map's files, the hero control data and the map script rules."""

from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path

from mapgen.checks import hero_data, report, script, structure
from testkit.tests.xmlread import attr

ROOT = Path(__file__).resolve().parents[4]
SRC_MAP = ROOT / "src" / "SCOBA.SC2Map"
ENTRY = ROOT / "scripts" / "mapbuild" / "validate.py"


class WrongExitCode(AssertionError):
    def __init__(self, code: object) -> None:
        super().__init__(f"exit code {code}")


class CheckPassed(AssertionError):
    def __init__(self) -> None:
        super().__init__("the check passed")


class CheckFailed(AssertionError):
    def __init__(self, text: str) -> None:
        super().__init__(f"the check failed: {text}")


def failure[*A](call: Callable[[*A], object], *args: *A) -> str:
    """The text a check fails with. No failure: an assertion error."""
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        try:
            call(*args)
        except SystemExit as exc:
            if exc.code != 1:
                raise WrongExitCode(exc.code) from exc
            return err.getvalue().strip()
    raise CheckPassed


def passes[*A](call: Callable[[*A], object], *args: *A) -> None:
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        try:
            call(*args)
        except SystemExit as exc:
            raise CheckFailed(err.getvalue().strip()) from exc


def catalog(text: str) -> ET.Element:
    return ET.fromstring(f"<Catalog>{text}</Catalog>")


class ReportTest(unittest.TestCase):
    def test_fail_ends_with_code_1_and_the_text(self) -> None:
        self.assertEqual(failure(report.fail, "no map"), "ERROR: no map")

    def test_fail_all_takes_the_first(self) -> None:
        self.assertEqual(failure(report.fail_all, ["first", "second"]), "ERROR: first")

    def test_fail_all_of_nothing_passes(self) -> None:
        passes(report.fail_all, [])

    def test_galaxy_text_joins_the_bootstrap_and_the_modules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts" / "app").mkdir(parents=True)
            (root / "MapScript.galaxy").write_text("// boot\n", encoding="utf-8")
            (root / "scripts" / "app" / "b.galaxy").write_text("// b\n", encoding="utf-8")
            (root / "scripts" / "app" / "a.galaxy").write_text("// a\n", encoding="utf-8")
            (root / "scripts" / "note.txt").write_text("// no\n", encoding="utf-8")
            self.assertEqual(report.galaxy_text(root), "// boot\n\n// a\n\n// b\n")

    def test_entry_and_ids(self) -> None:
        root = catalog('<CUnit id="A"/><CUnit id="B" parent="A"/><CUnit/><CButton id="A"/>')
        self.assertEqual(report.ids_of(root, "CUnit"), {"A", "B"})
        found = report.entry(root, "CUnit", "B")
        if found is None:
            self.fail("no CUnit B")
        self.assertEqual(attr(found, "parent"), "A")
        # Negative: an id of another tag is not that entry.
        self.assertIsNone(report.entry(root, "CButton", "B"))


class StructureTest(unittest.TestCase):
    def test_source_map_has_the_required_files(self) -> None:
        # The height map and the minimap are made by the build: not in the source.
        made = {"t3HeightMap", "Minimap.tga", "t3CellFlags"}
        for name in structure.REQUIRED:
            if name not in made:
                self.assertTrue((SRC_MAP / name).exists(), name)

    def test_missing_file_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(
                failure(structure.check_required, Path(tmp)), f"ERROR: missing required file: {structure.REQUIRED[0]}"
            )

    def test_bad_xml_fails_and_good_xml_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Objects").write_text("<a></a>", encoding="utf-8")
            (root / "deep").mkdir()
            (root / "deep" / "x.xml").write_text("<a><b/></a>", encoding="utf-8")
            passes(structure.check_xml, root)
            (root / "deep" / "x.xml").write_text("<a><b></a>", encoding="utf-8")
            self.assertIn("invalid XML: deep/x.xml", failure(structure.check_xml, root))


STAND_ROOT = (
    '<CBehaviorBuff id="SCOBAStandRoot"><Modification>'
    '<ModifyFlags index="SuppressMoving" value="1"/>{extra}</Modification></CBehaviorBuff>'
)
TWIN = (
    '<CWeaponLegacy id="Tosh"/><CWeaponLegacy id="ToshAuto" parent="Tosh">'
    '<AllowedMovement value="{move}"/><Arc value="360"/>'
    '<Options index="OnlyFireWhileInAttackOrder" value="0"/>'
    '<Options index="OnlyFireAtAttackOrderTarget" value="{target}"/></CWeaponLegacy>'
)
SINGLE = '<WeaponDisableArray value="ToshAuto"/>'


class HeroDataTest(unittest.TestCase):
    def test_source_map_passes_the_parts_with_no_made_file(self) -> None:
        units = report.catalog(SRC_MAP, "UnitData.xml")
        passes(hero_data.check_stand_root, report.catalog(SRC_MAP, "BehaviorData.xml"))
        passes(hero_data.check_hero_units, units)
        passes(hero_data.check_card_layout, units)
        weapons = report.catalog(SRC_MAP, "WeaponData.xml")
        passes(hero_data.check_hero_weapons, weapons, report.read(SRC_MAP / report.GAMEDATA / "BehaviorData.xml"))
        passes(hero_data.check_attack_clock, report.catalog(SRC_MAP, "EffectData.xml"), weapons)
        passes(hero_data.check_skill_arcs, report.catalog(SRC_MAP, "AbilData.xml"))

    def test_a_skill_without_arc_360_fails(self) -> None:
        skills = hero_data.TARGETED_SKILLS
        full = "".join(f'<CAbilEffectTarget id="{a}"><Arc value="360"/></CAbilEffectTarget>' for a in skills)
        passes(hero_data.check_skill_arcs, catalog(full))
        # Negative: MindBlast with the stock facing (no Arc) fails.
        rest = "".join(f'<CAbilEffectTarget id="{a}"><Arc value="360"/></CAbilEffectTarget>' for a in skills[:-1])
        narrow = rest + f'<CAbilEffectTarget id="{skills[-1]}"><Arc value="90"/></CAbilEffectTarget>'
        self.assertIn("Arc 360", failure(hero_data.check_skill_arcs, catalog(narrow)))
        missing = full.replace(
            '<CAbilEffectTarget id="MindBlast"><Arc value="360"/>', '<CAbilEffectTarget id="MindBlast">'
        )
        self.assertIn("MindBlast must cast in any facing", failure(hero_data.check_skill_arcs, catalog(missing)))

    def test_stand_root(self) -> None:
        passes(hero_data.check_stand_root, catalog(STAND_ROOT.format(extra="")))
        self.assertIn("missing behavior", failure(hero_data.check_stand_root, catalog("")))
        slowed = catalog(STAND_ROOT.format(extra='<MoveSpeedMultiplier value="0"/>'))
        self.assertIn("must not use MoveSpeedMultiplier", failure(hero_data.check_stand_root, slowed))
        no_flag = catalog(STAND_ROOT.format(extra="").replace('value="1"', 'value="0"'))
        self.assertIn("missing SuppressMoving", failure(hero_data.check_stand_root, no_flag))

    def test_hero_unit_rules(self) -> None:
        links = "".join(f'<AbilArray Link="{a}"/>' for a in hero_data.CUSTOM_ABILITIES)
        stock = f'<CUnit id="Kerrigan">{links}</CUnit><CUnit id="Tosh">{links}</CUnit>'
        heroes = '<CUnit id="ToshSCOBA" parent="Tosh"/><CUnit id="KerriganSCOBA" parent="Kerrigan"/>'
        passes(hero_data.check_hero_units, catalog(stock + heroes))
        self.assertIn("missing unit: ToshSCOBA", failure(hero_data.check_hero_units, catalog(stock)))
        other = heroes.replace('parent="Tosh"', 'parent="Marine"')
        self.assertIn("ToshSCOBA parent must be Tosh", failure(hero_data.check_hero_units, catalog(stock + other)))
        toggled = heroes.replace(
            '<CUnit id="ToshSCOBA" parent="Tosh"/>',
            '<CUnit id="ToshSCOBA" parent="Tosh"><BehaviorArray Link="SCOBAAttackSingle"/></CUnit>',
        )
        self.assertIn("must not carry a toggle behavior", failure(hero_data.check_hero_units, catalog(stock + toggled)))
        bare = stock.replace('<AbilArray Link="SCOBATPSToggle"/>', "", 1)
        self.assertIn(
            "Kerrigan missing AbilArray link: SCOBATPSToggle",
            failure(hero_data.check_hero_units, catalog(bare + heroes)),
        )

    def test_card_layout(self) -> None:
        card = "".join(f'<LayoutButtons AbilCmd="{cmd}" Face="{face}"/>' for cmd, face in hero_data.CARD_FACES.items())
        passes(hero_data.check_card_layout, catalog(card + card))
        # Negative: one hero's card only.
        self.assertIn("missing toggle buttons", failure(hero_data.check_card_layout, catalog(card)))
        wrong = card.replace('Face="SCOBARightClickMove"', 'Face="SCOBARightClickStand"')
        self.assertIn(
            "SCOBARightClickToggle,On must be SCOBARightClickMove",
            failure(hero_data.check_card_layout, catalog(card + wrong)),
        )
        mode = '<LayoutButtons AbilCmd="SCOBATPSToggle,On" Face="SCOBAControlTPS"/>'
        self.assertIn(
            "must not be on the command card", failure(hero_data.check_card_layout, catalog(card + card + mode))
        )
        # Attack auto/single moved to the Weapon Attack autocast: no card button.
        auto = '<LayoutButtons AbilCmd="SCOBAAutoAttackToggle,On" Face="SCOBAAutoAttackOn"/>'
        self.assertIn(
            "SCOBAAutoAttackToggle must not be on the command card",
            failure(hero_data.check_card_layout, catalog(card + card + auto)),
        )

    def test_attack_autocast(self) -> None:
        good = (
            '<CAbilEffectTarget id="SCOBAAutoAttackStatus"><Flags index="AutoCast" value="1"/>'
            '<AutoCastFilters value="-;Self,Player,Ally,Neutral,Enemy"/></CAbilEffectTarget>'
        )
        passes(hero_data.check_attack_autocast, catalog(good))
        self.assertIn(
            "must allow autocast",
            failure(hero_data.check_attack_autocast, catalog(good.replace('value="1"', 'value="0"'))),
        )
        self.assertIn(
            "must exclude every target",
            failure(hero_data.check_attack_autocast, catalog(good.replace(",Enemy", ""))),
        )

    def test_auto_twin(self) -> None:
        good = catalog(TWIN.format(move="Moving", target="0"))
        passes(hero_data.check_auto_twin, good, "Tosh", SINGLE)
        self.assertIn(
            "SCOBAAttackSingle must disable weapon: ToshAuto", failure(hero_data.check_auto_twin, good, "Tosh", "")
        )
        still = catalog(TWIN.format(move="None", target="0"))
        self.assertIn("must allow moving fire", failure(hero_data.check_auto_twin, still, "Tosh", SINGLE))
        bound = catalog(TWIN.format(move="Moving", target="1"))
        self.assertIn("outside attack-order targets", failure(hero_data.check_auto_twin, bound, "Tosh", SINGLE))
        self.assertIn(
            "missing auto weapon: RazorTalonsAuto", failure(hero_data.check_auto_twin, good, "RazorTalons", SINGLE)
        )

    def test_single_behavior_text(self) -> None:
        text = (
            f'<CBehaviorBuff id="SCOBAAttackSingle">{SINGLE}</CBehaviorBuff><CBehaviorBuff id="X">other</CBehaviorBuff>'
        )
        got = hero_data.single_behavior_text(text)
        self.assertIn(SINGLE, got)
        self.assertNotIn("other", got)
        self.assertIn("missing behavior: SCOBAAttackSingle", failure(hero_data.single_behavior_text, "<Catalog/>"))


class ScriptRuleTest(unittest.TestCase):
    def test_need_wants_every_name(self) -> None:
        passes(script.need, "gf_A gf_B", "lost", "gf_A", "gf_B")
        self.assertEqual(failure(script.need, "gf_A", "lost", "gf_A", "gf_B"), "ERROR: lost")

    def test_ban_wants_no_name(self) -> None:
        passes(script.ban, "gf_A", "found", "gf_B", "gf_C")
        self.assertEqual(failure(script.ban, "gf_A gf_C", "found", "gf_B", "gf_C"), "ERROR: found")

    def test_source_script_passes_the_text_rules(self) -> None:
        combined = report.galaxy_text(SRC_MAP)
        passes(script.check_start, report.read(SRC_MAP / "MapScript.galaxy"), combined)
        passes(script.check_defaults, combined)
        passes(script.check_orders, combined)
        passes(script.check_attack_clip, combined)

    def test_direct_toggle_write_fails(self) -> None:
        combined = report.galaxy_text(SRC_MAP) + "\nvoid x () { UnitBehaviorAdd(u, c_SCOBA_SINGLE_BEHAVIOR, u, 1); }\n"
        self.assertIn("toggle behavior directly: c_SCOBA_SINGLE_BEHAVIOR", failure(script.check_orders, combined))

    def test_script_combat_loop_fails(self) -> None:
        combined = report.galaxy_text(SRC_MAP) + "\nvoid gf_CombatStep () {}\n"
        self.assertIn("script combat loop", failure(script.check_orders, combined))

    def test_start_reads_init_triggers_from_the_bootstrap_only(self) -> None:
        combined = report.galaxy_text(SRC_MAP)
        self.assertEqual(
            failure(script.check_start, "// no init", combined), "ERROR: MapScript.galaxy missing InitTriggers"
        )


class EntryTest(unittest.TestCase):
    """mapbuild/validate.py is the order: the checks are in modules."""

    def test_the_entry_holds_no_check_of_its_own(self) -> None:
        text = ENTRY.read_text(encoding="utf-8")
        self.assertNotIn('fail(f"', text)
        for name in ("ET.parse", "re.search", "struct.unpack", "m3.loadModel"):
            self.assertNotIn(name, text, name)

    def test_one_fail_for_every_check(self) -> None:
        for path in [*sorted((ROOT / "scripts").glob("validate*.py")), ENTRY]:
            self.assertNotIn("def fail(", path.read_text(encoding="utf-8"), path.name)


if __name__ == "__main__":
    unittest.main()
