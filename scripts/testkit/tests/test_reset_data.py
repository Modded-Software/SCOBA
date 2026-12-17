"""Host tests for scripts/reset_data.py (make reset-data)."""

from __future__ import annotations

import re
import unittest

import reset_data
from project_root import project_root
from testkit.tests.tempdirs import temp_dir

HERO_SAVE = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "core" / "hero_save.galaxy"


class ArchiveTest(unittest.TestCase):
    def test_bank_name_is_the_scripts(self) -> None:
        match = re.search(r'const string c_HERO_SAVE_BANK = "(\w+)";', HERO_SAVE.read_text(encoding="utf-8"))
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1) if match else "", reset_data.HERO_BANK)

    def test_moves_every_copy_and_keeps_the_rest(self) -> None:
        root = temp_dir(self)
        docs = root / "docs"
        local = docs / "Banks" / "SCOBAHERO.SC2Bank"
        account = docs / "Accounts" / "1" / "Banks" / "2" / "SCOBAHERO.SC2Bank"
        other = docs / "Banks" / "SCOBARADIAL.SC2Bank"
        for path, text in ((local, "local"), (account, "account"), (other, "test")):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

        moved = reset_data.archive(docs, root / "archive", "stamp")

        self.assertEqual(len(moved), 2)
        self.assertFalse(local.exists())
        self.assertFalse(account.exists())
        stamp = root / "archive" / "stamp"
        self.assertEqual((stamp / "Banks" / "SCOBAHERO.SC2Bank").read_text(encoding="utf-8"), "local")
        kept = stamp / "Accounts" / "1" / "Banks" / "2" / "SCOBAHERO.SC2Bank"
        self.assertEqual(kept.read_text(encoding="utf-8"), "account")
        # Negative: the test banks stay.
        self.assertEqual(other.read_text(encoding="utf-8"), "test")
        # Blank now: a second reset finds nothing.
        self.assertEqual(reset_data.archive(docs, root / "archive", "again"), [])

    def test_refuses_while_the_game_runs(self) -> None:
        with self.assertRaises(reset_data.GameRunning):
            reset_data.main(lambda: [4242])
