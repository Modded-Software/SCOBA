"""Host tests for the Upgrades build check (mapgen/checks/upgrades, R-UPG-1, R-UPG-4)."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from mapgen.checks import upgrades as check
from testkit.tests.textmatch import NothingToEdit

ROOT = Path(__file__).resolve().parents[4]
SRC_MAP = ROOT / "src" / "SCOBA.SC2Map"


FONTS = Path("Base.SC2Data") / "UI" / "FontStyles.SC2Style"


def _copy(tmp: str) -> Path:
    """The map's own script and its font styles, as the check reads them."""
    root = Path(tmp) / "map"
    shutil.copytree(SRC_MAP / check.APP, root / check.APP)
    (root / FONTS).parent.mkdir(parents=True)
    shutil.copy(SRC_MAP / FONTS, root / FONTS)
    return root


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise NothingToEdit(path.name, old)
    path.write_text(text.replace(old, new), encoding="utf-8")


class BannedNameTest(unittest.TestCase):
    def test_lines_with_the_banned_name(self) -> None:
        text = 'int a;\nStringToText("Inventory");\n// the inventory button\nint b;\n'
        self.assertEqual(check.old_name_lines(text), [2, 3])

    def test_the_engine_frame_name_is_not_the_banned_name(self) -> None:
        line = "UISetFrameVisible(PlayerGroupAll(), c_syncFrameTypeInventoryPanel, false);\n"
        self.assertEqual(check.old_name_lines(line), [])
        # The banned name beside the engine name on one line is found.
        self.assertEqual(check.old_name_lines(line.rstrip() + " // Inventory\n"), [1])


class UpgradesCheckTest(unittest.TestCase):
    def test_source_map_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(check.check(_copy(tmp)), [])

    def test_banned_tooltip_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            _edit(root / check.APP / "core" / "upgrades.galaxy", '= "Upgrades";', '= "Inventory";')
            problems = check.check(root)
            self.assertTrue(any("c_UPG_BUTTON_TIP" in p for p in problems), problems)
            self.assertTrue(any("core/upgrades.galaxy:" in p and "old name" in p for p in problems), problems)

    def test_banned_name_in_a_comment_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            path = root / check.APP / "ui" / "player_bars.galaxy"
            path.write_text(path.read_text(encoding="utf-8") + "// as the inventory button\n", encoding="utf-8")
            problems = check.check(root)
            self.assertEqual(len(problems), 1, problems)
            self.assertIn("ui/player_bars.galaxy", problems[0])

    def test_each_missing_hook_fails(self) -> None:
        for rel, lines in check.HOOKS.items():
            for line in lines:
                with tempfile.TemporaryDirectory() as tmp:
                    root = _copy(tmp)
                    _edit(root / rel, line, "// removed")
                    self.assertTrue(any(line in p for p in check.check(root)), f"{rel}: {line}")

    def test_missing_file_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            (root / check.APP / "ui" / "upgrades_dialog.galaxy").unlink()
            self.assertTrue(any("upgrades_dialog.galaxy lacks" in p for p in check.check(root)))


class CardCheckTest(unittest.TestCase):
    """The panel is a command card of icon buttons, not a table of text rows."""

    def problems(self, old: str, new: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            _edit(root / check.APP / "core" / "upgrades.galaxy", old, new)
            return check.check(root)

    def test_the_source_card_is_five_by_three(self) -> None:
        core = (SRC_MAP / check.APP / "core" / "upgrades.galaxy").read_text(encoding="utf-8")
        self.assertEqual(check.card_problems(core), [])
        got = dict(check.CARD_CONSTANT.findall(core))
        self.assertEqual((got["c_UPG_COLS"], got["c_UPG_CARD_ROWS"], got["c_UPG_SLOTS"]), ("5", "3", "15"))

    def test_a_list_of_ten_rows_fails(self) -> None:
        problems = self.problems("const int c_UPG_SLOTS = 15;", "const int c_UPG_SLOTS = 10;")
        self.assertTrue(any("c_UPG_SLOTS 10 is not 5 x 3" in p for p in problems), problems)

    def test_one_column_fails(self) -> None:
        problems = self.problems("const int c_UPG_COLS = 5;", "const int c_UPG_COLS = 1;")
        self.assertTrue(any("a command card is 5 x 3" in p for p in problems), problems)

    def test_a_card_size_that_is_not_its_cells_fails(self) -> None:
        problems = self.problems("const int c_UPG_CARD_W = 404;", "const int c_UPG_CARD_W = 760;")
        self.assertTrue(any("c_UPG_CARD_W 760 is not 5 cells" in p for p in problems), problems)
        problems = self.problems("const int c_UPG_CARD_H = 240;", "const int c_UPG_CARD_H = 340;")
        self.assertTrue(any("c_UPG_CARD_H 340 is not 3 cells" in p for p in problems), problems)

    def test_a_missing_card_constant_fails(self) -> None:
        problems = self.problems("const int c_UPG_CARD_ROWS = 3;", "")
        self.assertTrue(any("lacks the card constant c_UPG_CARD_ROWS" in p for p in problems), problems)

    def test_each_name_of_the_text_table_fails(self) -> None:
        for name in check.TABLE_NAMES:
            with tempfile.TemporaryDirectory() as tmp:
                root = _copy(tmp)
                path = root / check.APP / "ui" / "upgrades_card.galaxy"
                path.write_text(path.read_text(encoding="utf-8") + f"int {name}Again;\n", encoding="utf-8")
                problems = check.check(root)
                self.assertEqual(len(problems), 1, problems)
                self.assertIn("not a table of text rows", problems[0])
                self.assertIn(name, problems[0])

    def test_the_source_holds_no_name_of_the_text_table(self) -> None:
        for path in sorted((SRC_MAP / check.APP).rglob("*.galaxy")):
            text = path.read_text(encoding="utf-8")
            for name in check.TABLE_NAMES:
                self.assertNotIn(name, text, path.name)


if __name__ == "__main__":
    unittest.main()
