"""Host tests for the upgrades profile: its registry, its harness files and
the values it shares with the map. The checks of each group have their own
module: test_upgrades_<group>."""

from __future__ import annotations

import contextlib
import io
import os
import re
import unittest
from unittest import mock

from project_root import project_root
from testkit import galaxy_order, galaxy_source
from testkit.bank import BankSection
from testkit.checks import Checks
from testkit.galaxy_order import harness_texts
from testkit.profiles.profile_modules import profile_module
from testkit.profiles.registry import PROFILE_BANKS, case_timeout, profile_output
from testkit.profiles.upgrades import spec as upgrades
from testkit.profiles.upgrades import upgrades_base as base

APP = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app"
PLAYTEST = project_root() / "scripts" / "playtest.sh"


class UpgradesRegistryTests(unittest.TestCase):
    def test_registered(self) -> None:
        self.assertIs(profile_module("upgrades"), upgrades)
        self.assertEqual(PROFILE_BANKS["upgrades"], ("SCOBAUPGRADES", "SCOBAUPGSAVE"))

    def test_map_spec_matches_registry(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "panel"}):
            spec = upgrades.map_spec()
        self.assertEqual(spec.profile, "upgrades")
        self.assertEqual(spec.output, profile_output("upgrades"))
        self.assertEqual(spec.bank_names, PROFILE_BANKS["upgrades"])
        self.assertIn('gv_dbgGroup = "panel";', spec.init_calls)

    def test_groups(self) -> None:
        for group in ("all", *upgrades.GROUPS):
            with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": group}):
                self.assertEqual(upgrades.selected_group(), group)

    def test_unknown_group(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "missing"}), self.assertRaises(SystemExit):
            upgrades.selected_group()

    def test_playtest_knows_the_profile_and_its_groups(self) -> None:
        text = PLAYTEST.read_text(encoding="utf-8")
        self.assertIn("upgrades [group]", text)
        # Any registered profile runs; the full suite gets its own timeout.
        self.assertIs(profile_module("upgrades"), upgrades)
        self.assertEqual(case_timeout("upgrades", "all"), 480.0)
        self.assertEqual(case_timeout("upgrades", "panel"), 150.0)
        usage = text[text.index("upgrades [group]") : text.index("baseai [group]")]
        for group in upgrades.GROUPS:
            self.assertIn(group, usage)


class UpgradesMapValueTests(unittest.TestCase):
    """The values the checks hold are the map's (core/upgrades.galaxy)."""

    def setUp(self) -> None:
        self.core = galaxy_source.read(APP / "core" / "upgrades.galaxy")

    def test_button_and_tab_texts(self) -> None:
        self.assertEqual(galaxy_source.constant(self.core, "string", "c_UPG_BUTTON_TIP"), base.BUTTON_TIP)
        self.assertEqual(
            galaxy_source.constant(self.core, "string", "c_UPG_TAB_HERO_NAME"), base.TAB_NAMES[base.TAB_HERO]
        )
        self.assertEqual(
            galaxy_source.constant(self.core, "string", "c_UPG_TAB_ARMY_NAME"), base.TAB_NAMES[base.TAB_ARMY]
        )

    def test_tab_numbers(self) -> None:
        self.assertEqual(int(galaxy_source.constant(self.core, "int", "c_UPG_TAB_HERO")), base.TAB_HERO)
        self.assertEqual(int(galaxy_source.constant(self.core, "int", "c_UPG_TAB_ARMY")), base.TAB_ARMY)
        self.assertEqual(int(galaxy_source.constant(self.core, "int", "c_UPG_TABS")), len(base.TAB_NAMES))

    def test_the_panel_is_a_scene_dialog(self) -> None:
        scene = galaxy_source.read(APP / "systems" / "scene.galaxy")
        rows = re.findall(r"if \(lp_i == (\d+)\) \{ return (gv_\w+)", galaxy_source.body(scene, "int gf_SceneDialog ("))
        self.assertIn("gv_upgDialog", [name for _, name in rows])
        self.assertIn("gv_singleButtonDialogUpgrades", [name for _, name in rows])
        count = galaxy_source.constant(galaxy_source.read(APP / "core" / "scene.galaxy"), "int", "c_SCENE_DIALOGS")
        self.assertEqual(int(count), len(rows))
        self.assertEqual([int(i) for i, _ in rows], list(range(len(rows))))

    def test_the_tab_click_is_gated(self) -> None:
        scene = galaxy_source.read(APP / "systems" / "scene.galaxy")
        self.assertIn("return gt_UpgDialog;", scene)
        dialog = galaxy_source.read(APP / "ui" / "upgrades_dialog.galaxy")
        self.assertIn("gf_InputHeld(EventPlayer())", galaxy_source.body(dialog, "bool gt_UpgDialog_Func ("))

    def test_hero_rows_are_the_maps(self) -> None:
        names = [
            f"c_UPG_{name}"
            for name in (
                "DOUBLE_JUMP",
                "DASH",
                "DAMAGE_REDUCTION",
                "ENERGY",
                "AMMUNITION",
                "GRENADE_STUN",
                "GRENADE_EXPLOSIVE",
                "GRENADE_BURNING",
                "GUARDIAN_ANGEL",
            )
        ]
        self.assertEqual(
            [int(galaxy_source.constant(self.core, "int", name)) for name in names], list(range(len(base.HERO_ROWS)))
        )
        self.assertEqual(int(galaxy_source.constant(self.core, "int", "c_UPG_HERO_ROWS")), len(base.HERO_ROWS))
        self.assertEqual(int(galaxy_source.constant(self.core, "int", "c_UPG_COST_STEP")), base.COST_STEP)
        self.assertEqual(galaxy_source.constant(self.core, "string", "c_UPG_COMMANDER"), base.COMMANDER)

    def test_hero_rows_match_the_table_the_map_makes(self) -> None:
        table = galaxy_source.read(APP / "systems" / "upgrades" / "table.galaxy")
        body = galaxy_source.body(table, "void gf_UpgTableHero (")
        made = []
        for line in body.splitlines():
            row = re.search(r'gf_UpgHeroRow\("([^"]+)", "[^"]+", (\d+), (\d+)\)', line)
            if not row:
                continue
            tech = re.search(r"\), (c_UPG_TECH_\w+)\);", line)
            made.append(
                (
                    row.group(1),
                    int(row.group(2)),
                    int(row.group(3)),
                    galaxy_source.constant(self.core, "string", tech.group(1)) if tech else "",
                )
            )
        self.assertEqual(tuple(made), base.HERO_ROWS)
        top = int(galaxy_source.constant(self.core, "int", "c_UPG_RANKS"))
        for name, ranks, _level, _tech in base.HERO_ROWS:
            self.assertLess(ranks, top, name)

    def test_check_codes_and_reasons(self) -> None:
        codes = ("OK", "NO_ROW", "NO_PLAYER", "MAX", "LEVEL", "POOR")
        for name in codes:
            self.assertEqual(int(galaxy_source.constant(self.core, "int", f"c_UPG_{name}")), getattr(base, name))
        for name in ("POOR", "MAX", "LEVEL", "COLOR"):
            self.assertEqual(
                galaxy_source.constant(self.core, "string", f"c_UPG_WHY_{name}"), getattr(base, f"WHY_{name}")
            )

    def test_the_card_is_the_maps(self) -> None:
        # R-UPG-4: a command card, 5 x 3 icon buttons.
        self.assertEqual(int(galaxy_source.constant(self.core, "int", "c_UPG_COLS")), base.CARD_COLS)
        self.assertEqual(int(galaxy_source.constant(self.core, "int", "c_UPG_CARD_ROWS")), base.CARD_ROWS)
        self.assertEqual(int(galaxy_source.constant(self.core, "int", "c_UPG_SLOTS")), base.SLOTS)
        self.assertGreater(base.SLOTS, len(base.HERO_ROWS))

    def test_the_rank_number_and_the_hover_are_the_checks_texts(self) -> None:
        card = galaxy_source.read(APP / "ui" / "upgrades_card.galaxy")
        rank = galaxy_source.body(card, "string gf_UpgRowRankText (int lp_player, int lp_row)")
        self.assertIn('+ "/" +', rank)
        lines = galaxy_source.body(card, "string gf_UpgRowTipLines (int lp_player, int lp_row)")
        self.assertIn('"Rank " +', lines)
        self.assertIn('" of " +', lines)
        self.assertIn('"<n/><c val=\\"" + c_UPG_WHY_COLOR + "\\">" + lv_why + "</c>"', lines)

    def test_same_image_reads_one_file_in_any_case(self) -> None:
        self.assertTrue(base.same_image("assets/textures/a.dds", "Assets\\Textures\\A.dds"))
        self.assertFalse(base.same_image("Assets\\Textures\\b.dds", "Assets\\Textures\\a.dds"))
        self.assertFalse(base.same_image("", ""))
        self.assertFalse(base.same_image(None, "Assets\\Textures\\a.dds"))

    def test_state_keys_are_the_harness_keys(self) -> None:
        harness = galaxy_source.read(upgrades.HARNESS / "upgrades" / "upgrades_base.galaxy")
        keys = re.findall(r'lp_t \+ "(\w+)"', galaxy_source.body(harness, "void gf_UgState ("))
        self.assertEqual(tuple(keys), base.STATE_KEYS)

    def test_snapshot_keys_are_the_harness_keys(self) -> None:
        harness = galaxy_source.read(upgrades.HARNESS / "upgrades" / "upgrades_base.galaxy")
        keys = re.findall(r'lp_t \+ "(\w+)"', galaxy_source.body(harness, "void gf_UgPanelSnap ("))
        self.assertEqual(tuple(keys), base.SNAP_KEYS)


def calls_before_definition(files: list[tuple[str, str]]) -> list[str]:
    """The harness's own gf_Ug/gt_Ug calls made above their definition (testkit.galaxy_order)."""
    return galaxy_order.calls_before_definition(files, "Ug")


class UpgradesHarnessFileTests(unittest.TestCase):
    def test_every_group_has_a_check(self) -> None:
        self.assertEqual(set(upgrades.CHECKS), set(upgrades.GROUPS))

    def test_files_are_there_with_one_name_each(self) -> None:
        for path in upgrades.HARNESS_FILES:
            self.assertTrue(path.is_file(), path)
        names = [path.name for path in upgrades.HARNESS_FILES]
        self.assertEqual(len(set(names)), len(names), names)

    def test_includes_are_the_files_in_their_order(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "all"}):
            spec = upgrades.map_spec()
        self.assertEqual(spec.galaxy_files, upgrades.HARNESS_FILES)
        self.assertEqual(
            spec.galaxy_includes, tuple(f"scripts/test/upgrades/{path.stem}" for path in upgrades.HARNESS_FILES)
        )
        self.assertEqual(spec.galaxy_includes[0], "scripts/test/upgrades/common")
        self.assertEqual(spec.galaxy_includes[1], "scripts/test/upgrades/upgrades_base")
        self.assertEqual(spec.galaxy_includes[-1], "scripts/test/upgrades/upgrades")

    def test_runner_runs_every_group(self) -> None:
        runner = upgrades.HARNESS_FILES[-1].read_text(encoding="utf-8")
        for group in upgrades.GROUPS:
            self.assertIn(f'if (gf_DbgGroup("{group}")) {{', runner, group)
        # Negative: it runs no group the profile does not know.
        for group in re.findall(r'gf_DbgGroup\("(\w+)"\)', runner):
            self.assertIn(group, upgrades.GROUPS)
        self.assertIn("gt_UpgradesTest_Init", runner)

    def test_one_harness_file_per_group_in_run_order(self) -> None:
        names = [path.stem for path in upgrades.HARNESS_FILES]
        self.assertEqual(
            names, ["common", "upgrades_base", *(f"upgrades_{group}" for group in upgrades.GROUPS), "upgrades"]
        )
        # The angel group kills the hero: no group runs after it.
        self.assertEqual(upgrades.GROUPS[-1], "angel")
        runner = upgrades.HARNESS_FILES[-1].read_text(encoding="utf-8")
        self.assertEqual(tuple(re.findall(r'gf_DbgGroup\("(\w+)"\)', runner)), upgrades.GROUPS)

    def test_every_group_file_has_its_entry(self) -> None:
        runner = upgrades.HARNESS_FILES[-1].read_text(encoding="utf-8")
        for group in upgrades.GROUPS:
            entry = f"gf_Ug{group.capitalize()}Group"
            text = (upgrades.HARNESS / "upgrades" / f"upgrades_{group}.galaxy").read_text(encoding="utf-8")
            self.assertIn(f"void {entry} () {{", text, group)
            self.assertIn(f"{entry}();", runner, group)

    def test_the_end_counts_are_banked(self) -> None:
        runner = upgrades.HARNESS_FILES[-1].read_text(encoding="utf-8")
        keys = re.findall(r'BankValueSetFromInt\(gv_dbgBank, "upgrades_end", "(\w+)"', runner)
        self.assertEqual(tuple(keys), upgrades.END_ZERO)

    def test_an_end_count_above_zero_fails(self) -> None:
        for key in upgrades.END_ZERO:
            end: BankSection = dict.fromkeys(upgrades.END_ZERO, 0)
            end[key] = 1
            checks = Checks({"meta": {"done": 1, "hero": True}, "upgrades_end": end})
            with (
                mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "none"}),
                mock.patch.object(upgrades, "selected_group", return_value="none"),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                upgrades.check(mock.Mock(errors=[]), {}, checks)
            self.assertEqual([row.key for row in checks.results if row.status == "FAIL"], [key])

    def test_the_save_bank_is_the_profiles_second_bank(self) -> None:
        text = galaxy_source.read(upgrades.HARNESS / "upgrades" / "upgrades_save.galaxy")
        self.assertEqual(galaxy_source.constant(text, "string", "c_UGS_BANK"), PROFILE_BANKS["upgrades"][1])
        runner = upgrades.HARNESS_FILES[-1].read_text(encoding="utf-8")
        self.assertIn(f'BankLoad("{PROFILE_BANKS["upgrades"][0]}", 1)', runner)

    def test_harness_files_are_under_the_line_limit(self) -> None:
        for path in upgrades.HARNESS_FILES[1:]:
            self.assertLessEqual(len(path.read_text(encoding="utf-8").splitlines()), 512, path.name)

    def test_no_harness_call_above_its_definition(self) -> None:
        self.assertEqual(calls_before_definition(harness_texts(upgrades.HARNESS_FILES)), [])

    def test_the_runner_first_is_found(self) -> None:
        # Negative: with the runner above its groups every group call is early.
        files = harness_texts(upgrades.HARNESS_FILES)
        found = calls_before_definition([files[-1], *files[:-1]])
        self.assertTrue(any("gf_UgPanelGroup" in line for line in found), found)

    def test_the_harness_never_holds_the_banned_name(self) -> None:
        for name, text in harness_texts(upgrades.HARNESS_FILES[1:]):
            self.assertNotIn(base.BANNED_NAME, text.lower(), name)


if __name__ == "__main__":
    unittest.main()
