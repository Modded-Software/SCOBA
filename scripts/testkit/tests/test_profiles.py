from __future__ import annotations

import unittest

from testkit.profiles.profile_modules import PROFILE_MODULES, profile_module
from testkit.profiles.registry import (
    CASE_TIMEOUT,
    PROFILE_BANKS,
    PROFILE_MAPS,
    PROFILE_TIMEOUTS,
    SUITE_TIMEOUTS,
    case_timeout,
    profile_output,
)


class ProfileTests(unittest.TestCase):
    def test_outputs_are_isolated(self) -> None:
        self.assertNotEqual(profile_output("combat"), profile_output("aim"))
        self.assertNotEqual(PROFILE_BANKS["combat"], PROFILE_BANKS["aim"])

    def test_map_specs_match_registry(self) -> None:
        for name in ("combat", "aim"):
            spec = profile_module(name).map_spec()
            self.assertEqual(spec.profile, name)
            self.assertEqual(spec.output, profile_output(name))
            self.assertEqual(spec.bank_names, PROFILE_BANKS[name])

    def test_unknown_profile(self) -> None:
        with self.assertRaises(SystemExit):
            profile_module("missing")

    def test_every_profile_has_a_map_and_banks(self) -> None:
        # playtest.sh runs any profile of PROFILE_MODULES (SPEC-BUILD F12).
        for name in PROFILE_MODULES:
            self.assertIn(name, PROFILE_MAPS, name)
            self.assertIn(name, PROFILE_BANKS, name)

    def test_timeouts_name_known_profiles(self) -> None:
        for name in (*PROFILE_TIMEOUTS, *SUITE_TIMEOUTS):
            self.assertIn(name, PROFILE_MODULES, name)
        self.assertFalse(set(PROFILE_TIMEOUTS) & set(SUITE_TIMEOUTS))

    def test_case_timeouts(self) -> None:
        self.assertEqual(case_timeout("combat", "all"), 420.0)
        self.assertEqual(case_timeout("combat", "keys"), 300.0)
        self.assertEqual(case_timeout("combat", "single"), 90.0)
        self.assertEqual(case_timeout("unitscale", "all"), CASE_TIMEOUT)
        # Negative: the keys group is combat's alone.
        self.assertEqual(case_timeout("tps", "keys"), 90.0)


if __name__ == "__main__":
    unittest.main()
