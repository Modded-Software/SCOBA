"""The X tools run on the display the environment names, never a guessed one."""

from __future__ import annotations

import os
import unittest
from unittest import mock

import input_inject


class DisplayTest(unittest.TestCase):
    def test_the_named_display_is_used(self) -> None:
        with mock.patch.dict(os.environ, {"DISPLAY": ":7"}):
            self.assertEqual(input_inject.x_env()["DISPLAY"], ":7")

    def test_a_missing_display_fails(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True), self.assertRaises(input_inject.NoDisplay):
            input_inject.x_env()

    def test_a_blank_display_fails(self) -> None:
        # Negative: no ":0" stands in for a blank value.
        with mock.patch.dict(os.environ, {"DISPLAY": ""}), self.assertRaises(input_inject.NoDisplay):
            input_inject.x_env()


if __name__ == "__main__":
    unittest.main()
