"""Host tests for the hero save in the maps (SPEC-PROGRESSION 8): on in the
played map (mapgen/hero_save), off in every test map (patch_hero_save)."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from mapgen import hero_save as save_check
from testkit.map_builder import (
    HERO_SAVE_FILE,
    HERO_SAVE_OFF,
    HERO_SAVE_ON,
    patch_hero_save,
)

ROOT = Path(__file__).resolve().parents[4]
SRC_MAP = ROOT / "src" / "SCOBA.SC2Map"


def _root(tmp: str, text: str) -> tuple[Path, Path]:
    root = Path(tmp)
    path = root / HERO_SAVE_FILE
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    return root, path


def _copy(tmp: str) -> Path:
    """The files of the source map that the check reads."""
    root = Path(tmp) / "map"
    for rel in (save_check.CORE_FILE, *save_check.HOOKS, Path("BankList.xml")):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SRC_MAP / rel, root / rel)
    return root


class NothingToEdit(AssertionError):
    """The copied map file lacks the text a test edits: the source changed under the test."""

    def __init__(self, path: Path, old: str) -> None:
        super().__init__(f"{path.name}: no '{old}' to edit")


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise NothingToEdit(path, old)
    path.write_text(text.replace(old, new), encoding="utf-8")


class HeroSavePatchTest(unittest.TestCase):
    def test_switch_turned_off(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root, path = _root(tmp, f"// x\n{HERO_SAVE_ON}\n")
            patch_hero_save(root)
            text = path.read_text(encoding="utf-8")
            self.assertIn(HERO_SAVE_OFF, text)
            self.assertNotIn(HERO_SAVE_ON, text)

    def test_missing_switch_fails(self) -> None:
        # Negative: a renamed constant must not leave the save on in a test map.
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = _root(tmp, "const bool c_HERO_SAVE_ON = true;\n")
            with self.assertRaises(SystemExit):
                patch_hero_save(root)

    def test_switch_already_off_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root, _ = _root(tmp, f"{HERO_SAVE_OFF}\n")
            with self.assertRaises(SystemExit):
                patch_hero_save(root)

    def test_patched_source_file_is_off(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            patch_hero_save(root)
            text = (root / HERO_SAVE_FILE).read_text(encoding="utf-8")
            self.assertEqual(text.count(HERO_SAVE_OFF), 1)
            # The runtime switch starts from the constant: off with it.
            self.assertIn("bool gv_heroSaveOn = c_HERO_SAVE_ENABLED;", text)


class HeroSaveValidatorTest(unittest.TestCase):
    def test_source_map_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(save_check.check(_copy(tmp)), [])

    def test_save_off_in_the_played_map_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            patch_hero_save(root)
            self.assertTrue(any("c_HERO_SAVE_ENABLED" in p for p in save_check.check(root)))

    def test_bank_not_listed_for_a_seat_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            _edit(root / "BankList.xml", '<Bank Name="SCOBAHERO" Player="4"/>', "")
            problems = save_check.check(root)
            self.assertEqual(len(problems), 1)
            self.assertIn("player 4", problems[0])

    def test_bank_not_listed_at_all_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            _edit(root / "BankList.xml", '"SCOBAHERO"', '"SCOBAOTHER"')
            self.assertIn("player 1, 2, 3, 4, 5, 6", "\n".join(save_check.check(root)))

    def test_other_bank_name_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            _edit(root / save_check.CORE_FILE, '"SCOBAHERO"', '"SCOBA"')
            self.assertTrue(any("c_HERO_SAVE_BANK" in p for p in save_check.check(root)))

    def test_each_missing_hook_fails(self) -> None:
        for rel, calls in save_check.HOOKS.items():
            for call in calls:
                with tempfile.TemporaryDirectory() as tmp:
                    root = _copy(tmp)
                    _edit(root / rel, call, "// removed")
                    problems = save_check.check(root)
                    self.assertTrue(any(call in p for p in problems), f"{rel}: {call}")

    def test_missing_core_file_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            (root / save_check.CORE_FILE).unlink()
            self.assertEqual(len(save_check.check(root)), 1)


if __name__ == "__main__":
    unittest.main()
