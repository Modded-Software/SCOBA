from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import migrate_galaxy_modules as mgm

SAMPLE = """include "TriggerLibs/NativeLib"
// a comment
const int c_A = 1;
const string c_SCOBA_BUILD_STAMP = "x";
struct gs_Pair {
    int a;
};
int gv_count;
void gf_Run (int lp_a);
void gf_Run (int lp_a) {
    gv_count += lp_a;
}
void InitGlobals () {
    gv_count = 0;
}
"""


class SplitFileTest(unittest.TestCase):
    def split(self) -> mgm.Split:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "x.galaxy"
            path.write_text(SAMPLE, encoding="utf-8")
            return mgm.split_file(path)

    def test_pieces_in_order(self) -> None:
        split = self.split()
        self.assertEqual(split.constants, ["const int c_A = 1;"])
        self.assertEqual(split.types, [["struct gs_Pair {", "    int a;", "};"]])
        self.assertEqual(split.globals, ["int gv_count;"])
        self.assertEqual(split.prototypes, ["void gf_Run (int lp_a);"])
        self.assertEqual([name for name, _ in split.functions], ["gf_Run", "InitGlobals"])
        self.assertEqual(split.functions[0][1][-1], "}")

    def test_build_stamp_include_and_comment_dropped(self) -> None:
        split = self.split()
        every = [*split.constants, *split.globals, *split.prototypes]
        self.assertFalse([line for line in every if "c_SCOBA_BUILD_STAMP" in line])
        self.assertFalse([line for line in every if line.startswith(("include", "//"))])


class CollectTest(unittest.TestCase):
    def test_missing_init_function_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "MapScript.galaxy"
            script.write_text("void InitGlobals () {\n}\n", encoding="utf-8")
            combat = Path(tmp) / "combat.galaxy"
            combat.write_text("", encoding="utf-8")
            with (
                mock.patch.object(mgm, "MAPSCRIPT", script),
                mock.patch.object(mgm, "COMBAT", combat),
                self.assertRaises(mgm.NoInitFunction),
            ):
                mgm.collect()

    def test_unmapped_function_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "MapScript.galaxy"
            script.write_text("void gf_Nowhere () {\n}\n", encoding="utf-8")
            combat = Path(tmp) / "combat.galaxy"
            combat.write_text("", encoding="utf-8")
            with (
                mock.patch.object(mgm, "MAPSCRIPT", script),
                mock.patch.object(mgm, "COMBAT", combat),
                self.assertRaises(mgm.UnmappedFunction),
            ):
                mgm.collect()


if __name__ == "__main__":
    unittest.main()
