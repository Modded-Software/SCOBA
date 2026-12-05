"""Host tests for testkit.galaxy_source: a constant's value and a function's body from Galaxy text."""

from __future__ import annotations

import unittest

from project_root import project_root
from testkit import galaxy_source

TEXT = """// Module: sample
const int c_SETS = 8;             // rows the table can hold
const int c_SETS_MORE = 12;
const fixed c_GAP = 1.5;
const string c_NAME = "ToshSCOBA";
    const int c_INNER = 3;

int gf_First (int lp_i) {
    if (lp_i == 0) {
        return 1;
    }
    return 2;
}

void gf_Second () {
    gf_First(0);
}
"""


class ConstantTests(unittest.TestCase):
    def test_value_by_kind(self) -> None:
        self.assertEqual(galaxy_source.constant(TEXT, "int", "c_SETS"), "8")
        self.assertEqual(galaxy_source.constant(TEXT, "fixed", "c_GAP"), "1.5")

    def test_string_comes_without_quotes(self) -> None:
        self.assertEqual(galaxy_source.constant(TEXT, "string", "c_NAME"), "ToshSCOBA")

    def test_a_longer_name_is_another_constant(self) -> None:
        # Negative: c_SETS is not read from the c_SETS_MORE line.
        self.assertEqual(galaxy_source.constant(TEXT, "int", "c_SETS_MORE"), "12")
        self.assertNotEqual(galaxy_source.constant(TEXT, "int", "c_SETS"), "12")

    def test_missing_fails(self) -> None:
        with self.assertRaises(AssertionError):
            galaxy_source.constant(TEXT, "int", "c_NONE")

    def test_other_kind_fails(self) -> None:
        # Negative: the kind is part of the line.
        with self.assertRaises(AssertionError):
            galaxy_source.constant(TEXT, "fixed", "c_SETS")

    def test_only_a_line_start_counts(self) -> None:
        # Negative: an indented line is no file constant.
        with self.assertRaises(AssertionError):
            galaxy_source.constant(TEXT, "int", "c_INNER")


class BodyTests(unittest.TestCase):
    def test_from_the_head_to_the_closing_brace(self) -> None:
        got = galaxy_source.body(TEXT, "int gf_First (int lp_i) {")
        self.assertTrue(got.startswith("int gf_First (int lp_i) {"))
        self.assertTrue(got.endswith("return 2;"))
        # The inner brace does not end it.
        self.assertIn("return 1;", got)

    def test_stops_before_the_next_function(self) -> None:
        # Negative: nothing of the function below.
        self.assertNotIn("gf_Second", galaxy_source.body(TEXT, "int gf_First (int lp_i) {"))

    def test_the_last_function(self) -> None:
        self.assertIn("gf_First(0);", galaxy_source.body(TEXT, "void gf_Second () {"))

    def test_missing_head_fails(self) -> None:
        with self.assertRaises(AssertionError):
            galaxy_source.body(TEXT, "void gf_Third () {")

    def test_no_end_fails(self) -> None:
        with self.assertRaises(AssertionError):
            galaxy_source.body("void gf_Open () {\n    return;", "void gf_Open () {")


class ReadTests(unittest.TestCase):
    def test_reads_a_harness_file(self) -> None:
        text = galaxy_source.read(project_root() / "scripts" / "testkit" / "galaxy" / "common.galaxy")
        self.assertIn("bool gf_DbgGroup (string lp_name)", text)
        # What it read is what the other two work on.
        self.assertIn("gv_dbgGroup", galaxy_source.body(text, "bool gf_DbgGroup (string lp_name)"))


if __name__ == "__main__":
    unittest.main()
