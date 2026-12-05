from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from testkit.bank import BankUnreadable, find_latest_bank, read_bank

XML = """<?xml version="1.0" encoding="UTF-8"?>
<Bank version="1">
  <Section name="meta">
    <Key name="done"><Value int="1"/></Key>
    <Key name="profile"><Value string="aim"/></Key>
    <Key name="ready"><Value flag="1"/></Key>
    <Key name="depth"><Value fixed="0.467"/></Key>
    <Key name="dry"><Value fixed="-1"/></Key>
  </Section>
</Bank>
"""


class BankTests(unittest.TestCase):
    def test_read_types(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "SCOBAAIMTEST.SC2Bank"
            path.write_text(XML)
            data = read_bank(path)
            self.assertEqual(data["meta"]["done"], 1)
            self.assertEqual(data["meta"]["profile"], "aim")
            self.assertTrue(data["meta"]["ready"])
            self.assertEqual(data["meta"]["depth"], 0.467)
            self.assertEqual(data["meta"]["dry"], -1.0)

    def test_nameless_key_is_unreadable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "SCOBAAIMTEST.SC2Bank"
            path.write_text(XML.replace('<Key name="done">', "<Key>"))
            with self.assertRaisesRegex(BankUnreadable, "Key element has no name"):
                read_bank(path)

    def test_unknown_value_kind_is_unreadable(self) -> None:
        # Negative: the key is not dropped in silence.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "SCOBAAIMTEST.SC2Bank"
            path.write_text(XML.replace('<Value int="1"/>', '<Value point="1,2"/>'))
            with self.assertRaisesRegex(BankUnreadable, r"key done holds a value of kind \['point'\]"):
                read_bank(path)

    def test_key_without_value_is_unreadable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "SCOBAAIMTEST.SC2Bank"
            path.write_text(XML.replace('<Value string="aim"/>', ""))
            with self.assertRaisesRegex(BankUnreadable, "key profile has no Value element"):
                read_bank(path)

    def test_find_latest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            docs = Path(tmp)
            banks = docs / "Banks"
            banks.mkdir()
            first = banks / "SCOBAAIMTEST.SC2Bank"
            second = banks / "Other.SC2Bank"
            first.write_text(XML)
            second.write_text(XML)
            found = find_latest_bank(docs, "SCOBAAIMTEST", 0)
            self.assertEqual(found, first)


if __name__ == "__main__":
    unittest.main()
