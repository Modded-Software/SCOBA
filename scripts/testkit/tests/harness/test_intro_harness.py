"""Host tests for the intro profile: its groups, its harness files and their include order."""

from __future__ import annotations

import contextlib
import io
import os
import re
import unittest
from collections.abc import Callable
from unittest import mock

from testkit.checks import Checks
from testkit.galaxy_order import calls_before_definition, harness_texts
from testkit.profiles import intro
from testkit.profiles.profile_modules import profile_module
from testkit.profiles.registry import PROFILE_BANKS, profile_output


class Recorder:
    """Stands in for the checks of a group: it keeps the order they ran in."""

    def __init__(self) -> None:
        self.ran: list[str] = []

    def group(self, name: str) -> Callable[[Checks], None]:
        def run(checks: Checks) -> None:
            self.ran.append(name)

        return run


def ran_for(group: str) -> list[str]:
    """The groups whose checks run for one selected group. The profile's own checks run on no data; what
    they print and find is not this test's."""
    recorder = Recorder()
    stand_ins = {name: recorder.group(name) for name in intro.GROUPS}
    with (
        mock.patch.dict(os.environ, {"SC2_TEST_GROUP": group}),
        mock.patch.dict(intro.CHECKS, stand_ins),
        contextlib.redirect_stdout(io.StringIO()),
    ):
        intro.check(mock.Mock(errors=[]), {}, Checks({}))
    return recorder.ran


class IntroProfileTests(unittest.TestCase):
    def test_registered(self) -> None:
        self.assertIs(profile_module("intro"), intro)

    def test_map_spec_matches_registry(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "shots"}):
            spec = intro.map_spec()
        self.assertEqual(spec.profile, "intro")
        self.assertEqual(spec.output, profile_output("intro"))
        self.assertEqual(spec.bank_names, PROFILE_BANKS["intro"])
        self.assertIn('gv_dbgGroup = "shots";', spec.init_calls)
        self.assertIn("gt_IntroTest_Init();", spec.init_calls)

    def test_unknown_group(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "missing"}), self.assertRaises(SystemExit):
            intro.selected_group()

    def test_every_group_has_a_check(self) -> None:
        self.assertEqual(set(intro.CHECKS), set(intro.GROUPS))

    def test_all_runs_every_group_in_order_and_deploy_last(self) -> None:
        self.assertEqual(ran_for("all"), list(intro.GROUPS))
        self.assertEqual(intro.GROUPS[0], "boot")
        self.assertEqual(intro.GROUPS[-1], "deploy")

    def test_one_group_runs_with_boot_and_no_other(self) -> None:
        for group in intro.GROUPS[1:]:
            self.assertEqual(ran_for(group), ["boot", group], group)
        # Boot is the map start: alone, it runs once.
        self.assertEqual(ran_for("boot"), ["boot"])


class IntroHarnessFileTests(unittest.TestCase):
    def test_files_are_there_with_one_name_each(self) -> None:
        for path in intro.HARNESS_FILES:
            self.assertTrue(path.is_file(), path)
        # The map builder copies them into one folder by file name.
        names = [path.name for path in intro.HARNESS_FILES]
        self.assertEqual(len(set(names)), len(names), names)

    def test_includes_are_the_files_in_their_order(self) -> None:
        with mock.patch.dict(os.environ, {"SC2_TEST_GROUP": "all"}):
            spec = intro.map_spec()
        self.assertEqual(spec.galaxy_files, intro.HARNESS_FILES)
        self.assertEqual(spec.galaxy_includes, tuple(f"scripts/test/intro/{path.stem}" for path in intro.HARNESS_FILES))
        self.assertEqual(spec.galaxy_includes[0], "scripts/test/intro/common")
        self.assertEqual(spec.galaxy_includes[1], "scripts/test/intro/intro_base")
        # The runner calls every group: it is the last.
        self.assertEqual(spec.galaxy_includes[-1], "scripts/test/intro/intro")

    def test_runner_runs_every_group(self) -> None:
        runner = intro.HARNESS_FILES[-1].read_text(encoding="utf-8")
        for group in intro.GROUPS[1:]:
            self.assertIn(f'if (gf_DbgGroup("{group}")) {{', runner, group)
        # Boot always runs: it has no gate.
        self.assertIn("gf_ItBoot(lv_early, lv_firstCut);", runner)
        self.assertNotIn('gf_DbgGroup("boot")', runner)
        # Negative: it runs no group the profile does not know.
        gated = re.findall(r'gf_DbgGroup\("(\w+)"\)', runner)
        for group in gated:
            self.assertIn(group, intro.GROUPS)
        # The runner's order is the profile's.
        self.assertEqual(gated, list(intro.GROUPS[1:]))
        self.assertIn("void gt_IntroTest_Init ()", runner)

    def test_no_harness_call_above_its_definition(self) -> None:
        self.assertEqual(calls_before_definition(harness_texts(intro.HARNESS_FILES), "It"), [])

    def test_the_runner_first_is_found(self) -> None:
        # Negative: with the runner above its groups every group call is early.
        files = harness_texts(intro.HARNESS_FILES)
        found = calls_before_definition([files[-1], *files[:-1]], "It")
        for name in ("gf_ItBoot", "gf_ItShots", "gf_ItSeats", "gf_ItDeploy"):
            self.assertTrue(any(name in line for line in found), name)

    def test_a_group_above_what_it_shares_is_found(self) -> None:
        # Negative: the deploy uses the snapshot and the host keys of intro_base.
        files = dict(harness_texts(intro.HARNESS_FILES))
        found = calls_before_definition([("intro_deploy.galaxy", files["intro_deploy.galaxy"])], "It")
        self.assertTrue(any("gf_ItSnap" in line for line in found), found)
        self.assertTrue(any("gf_ItHost" in line for line in found), found)


if __name__ == "__main__":
    unittest.main()
