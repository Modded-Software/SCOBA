from __future__ import annotations

import unittest

from testkit.profiles.profile_modules import profile_module
from testkit.profiles.registry import PROFILE_BANKS, profile_output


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


if __name__ == "__main__":
    unittest.main()
