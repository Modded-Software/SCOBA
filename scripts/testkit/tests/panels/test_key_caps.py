"""Host tests for mapgen.key_caps and ui/keycap.galaxy: the key glyph
backgrounds (REQ-RADIAL-MENU R-RAD-11). How a glyph looks on the screen is
an operator check (O-RAD-1)."""

from __future__ import annotations

import re
import unittest

from mapgen import key_caps as kc
from project_root import project_root
from testkit.tests.tempdirs import temp_dir

MAP = project_root() / "src" / "SCOBA.SC2Map"
KEYCAP = MAP / "scripts" / "app" / "ui" / "keycap.galaxy"
KEY = kc.BACKGROUNDS[0]


def galaxy(pattern: str) -> str:
    match = re.search(pattern, KEYCAP.read_text(encoding="utf-8"), re.DOTALL)
    if match is None:
        raise AssertionError(pattern)
    return match.group(1)


class FileTest(unittest.TestCase):
    def test_apply_then_check_passes_and_a_change_fails(self) -> None:
        folder = temp_dir(self)
        self.assertEqual(kc.check(folder), [f"key caps: missing {KEY.texture}"])
        kc.apply(folder)
        self.assertEqual(kc.check(folder), [])
        (folder / KEY.texture).write_bytes(b"x")
        self.assertEqual(len(kc.check(folder)), 1)


if __name__ == "__main__":
    unittest.main()
