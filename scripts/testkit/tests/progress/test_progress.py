"""Host tests for the progression profile: its registry, its harness files and its shared arithmetic.

The groups' checks have their own modules: test_progress_stats, test_progress_xp,
test_progress_floater, test_progress_save, test_progress_wallet, test_progress_kill_line,
test_progress_skills.
"""

from __future__ import annotations

import os
import re
import unittest
from pathlib import Path
from unittest import mock

from testkit import galaxy_order, galaxy_source
from testkit.galaxy_order import harness_texts
from testkit.profiles.profile_modules import profile_module
from testkit.profiles.progress import spec as progress
from testkit.profiles.progress.progress_base import bounty_text, resource_text
from testkit.profiles.registry import PROFILE_BANKS, profile_output


class ProgressRegistryTests(unittest.TestCase):
    def test_registered(self) -> None:
        self.assertIs(profile_module("progress"), progress)
        # The first is the bank the runner reads; the second is the save group's own save.
        self.assertEqual(PROFILE_BANKS["progress"], ("SCOBAPROGRESS", "SCOBAPROGSAVE"))

    def test_map_spec_matches_registry(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "xp"}):
            spec = progress.map_spec()
        self.assertEqual(spec.profile, "progress")
        self.assertEqual(spec.output, profile_output("progress"))
        self.assertEqual(spec.bank_names, PROFILE_BANKS["progress"])
        self.assertIn('gv_dbgGroup = "xp";', spec.init_calls)

    def test_groups(self) -> None:
        for group in ("all", *progress.GROUPS):
            with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": group}):
                self.assertEqual(progress.selected_group(), group)

    def test_unknown_group(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "missing"}), self.assertRaises(SystemExit):
            progress.selected_group()


class ProgressArithmeticTests(unittest.TestCase):
    def test_bounty_share_rounds_half_up(self) -> None:
        for cost, want in ((0, 0), (4, 0), (5, 1), (25, 3), (50, 5), (125, 13), (300, 30)):
            self.assertEqual(progress.bounty_share(cost), want, cost)

    def test_bounty_share_never_negative(self) -> None:
        self.assertEqual(progress.bounty_share(-100), 0)

    def test_xp_factor_shape(self) -> None:
        self.assertEqual(progress.xp_factor(0.0), 1.0)
        self.assertEqual(progress.xp_factor(20.0), 1.0)
        self.assertAlmostEqual(progress.xp_factor(50.0), 0.55)
        self.assertAlmostEqual(progress.xp_factor(80.0), 0.1)
        self.assertEqual(progress.xp_factor(500.0), 0.1)

    def test_xp_factor_never_zero_and_never_rises(self) -> None:
        last = 1.0
        for dist in range(0, 300, 5):
            factor = progress.xp_factor(float(dist))
            self.assertGreater(factor, 0.0, dist)
            self.assertLessEqual(factor, last, dist)
            last = factor

    def test_resource_text_gas_icon_by_race(self) -> None:
        terran = progress.resource_text("Terr", "", 100, 25, 24)
        zerg = progress.resource_text("Zerg", "+", 30, 20, 32)
        self.assertIn("icon-mineral-nobg", terran)
        self.assertIn("icon-gas-terran-nobg", terran)
        self.assertIn("/> 100 ", terran)
        self.assertTrue(terran.endswith("/> 25"))
        self.assertIn("icon-gas-zerg_nobg", zerg)
        self.assertIn("/> +30 ", zerg)
        self.assertIn('width="32"', zerg)
        self.assertNotIn("icon-gas-terran-nobg", zerg)

    def test_bounty_text_leaves_out_no_gas(self) -> None:
        no_gas = bounty_text("Terr", 5, 0)
        self.assertIn("icon-mineral-nobg", no_gas)
        self.assertTrue(no_gas.endswith("/> +5"))
        # Negative: no "+0" and no gas icon.
        self.assertNotIn("+0", no_gas)
        self.assertNotIn("icon-gas", no_gas)
        self.assertEqual(bounty_text("Terr", 30, 20), resource_text("Terr", "+", 30, 20, 32))

    def test_map_floater_uses_the_bounty_text(self) -> None:
        wallet = galaxy_source.read(
            Path(__file__).resolve().parents[4]
            / "src"
            / "SCOBA.SC2Map"
            / "scripts"
            / "app"
            / "systems"
            / "progress"
            / "wallet.galaxy"
        )
        self.assertIn("string lv_text = gf_BountyText(lp_player, lp_minerals, lp_vespene);", wallet)
        self.assertIn("if (lp_vespene <= 0) {", wallet)


def calls_before_definition(files: list[tuple[str, str]]) -> list[str]:
    """The harness's own gf_Pg/gt_Pg calls made above their definition (testkit.galaxy_order)."""
    return galaxy_order.calls_before_definition(files, "Pg")


class ProgressHarnessFileTests(unittest.TestCase):
    def test_every_group_has_a_check(self) -> None:
        self.assertEqual(set(progress.CHECKS), set(progress.GROUPS))

    def test_files_are_there_with_one_name_each(self) -> None:
        for path in progress.HARNESS_FILES:
            self.assertTrue(path.is_file(), path)
        # The map builder copies them into one folder by file name.
        names = [path.name for path in progress.HARNESS_FILES]
        self.assertEqual(len(set(names)), len(names), names)

    def test_includes_are_the_files_in_their_order(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "all"}):
            spec = progress.map_spec()
        self.assertEqual(spec.galaxy_files, progress.HARNESS_FILES)
        self.assertEqual(
            spec.galaxy_includes, tuple(f"scripts/test/progress/{path.stem}" for path in progress.HARNESS_FILES)
        )
        self.assertEqual(spec.galaxy_includes[0], "scripts/test/progress/common")
        self.assertEqual(spec.galaxy_includes[1], "scripts/test/progress/progress_base")
        # The runner calls every group: it is the last.
        self.assertEqual(spec.galaxy_includes[-1], "scripts/test/progress/progress")

    def test_runner_runs_every_group(self) -> None:
        runner = progress.HARNESS_FILES[-1].read_text(encoding="utf-8")
        for group in progress.GROUPS:
            self.assertIn(f'if (gf_DbgGroup("{group}")) {{', runner, group)
        # Negative: it runs no group the profile does not know.
        for group in re.findall(r'gf_DbgGroup\("(\w+)"\)', runner):
            self.assertIn(group, progress.GROUPS)
        self.assertIn("gt_ProgressTest_Init", runner)

    def test_no_harness_call_above_its_definition(self) -> None:
        self.assertEqual(calls_before_definition(harness_texts(progress.HARNESS_FILES)), [])

    def test_the_runner_first_is_found(self) -> None:
        # Negative: with the runner above its groups every group call is early.
        files = harness_texts(progress.HARNESS_FILES)
        found = calls_before_definition([files[-1], *files[:-1]])
        self.assertTrue(any("gf_PgSave" in line for line in found), found)
        self.assertTrue(any("gf_PgDeathInit" in line for line in found), found)

    def test_call_order_rule(self) -> None:
        early = [("a.galaxy", "void gf_PgA () {\n    gf_PgB();\n}\nvoid gf_PgB () {\n}\n")]
        self.assertEqual(calls_before_definition(early), ["a.galaxy:2: gf_PgB"])
        declared = [("a.galaxy", "void gf_PgB ();\nvoid gf_PgA () {\n    gf_PgB();\n}\nvoid gf_PgB () {\n}\n")]
        self.assertEqual(calls_before_definition(declared), [])
        # A name in a comment is no call.
        self.assertEqual(calls_before_definition([("a.galaxy", "// see gf_PgB() below\n")]), [])


if __name__ == "__main__":
    unittest.main()
