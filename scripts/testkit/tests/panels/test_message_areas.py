"""Host tests on where the map's messages go (operator 2026-12-05): every
text in English; errors and player notices in the error area; only the
zone lines (R-ZONE-9) in chat; no message clears the chat. What the player
sees is an operator check."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SRC_MAP = ROOT / "src" / "SCOBA.SC2Map"
APP = SRC_MAP / "scripts" / "app"
EN_STRINGS = SRC_MAP / "enUS.SC2Data" / "LocalizedData" / "GameStrings.txt"
CYRILLIC = re.compile("[\u0400-\u04ff]")
SHOW = re.compile(r"UIDisplayMessage\([^,]+,\s*(c_messageArea\w+),\s*(.+?)\);")
CHAT_FILES = {"zones.galaxy"}  # R-ZONE-9: the zone lines are chat
# Error states, by the text they show.
ERRORS = (
    "Param/Value/CE73F468",
    '"No stat points"',
    "Not enough minerals or gas",
    "c_ANGEL_NO_GROUND",
    "c_UPG_WHY_POOR",
    "Param/Value/131984B8",
    "Param/Value/20269F38",
)


def shows() -> list[tuple[str, str, str]]:
    """(file, area, text) of each UIDisplayMessage in the map's scripts."""
    out = []
    for path in sorted(APP.rglob("*.galaxy")):
        for area, text in SHOW.findall(path.read_text(encoding="utf-8")):
            out.append((path.name, area, text))
    return out


class MessageAreaTest(unittest.TestCase):
    def test_english_strings_hold_no_cyrillic(self) -> None:
        bad = [line for line in EN_STRINGS.read_text(encoding="utf-8").splitlines() if CYRILLIC.search(line)]
        self.assertEqual(bad, [])

    def test_no_skill_points_reads_in_english(self) -> None:
        self.assertIn("Param/Value/CE73F468=No skill points\n", EN_STRINGS.read_text(encoding="utf-8"))

    def test_scripts_hold_no_cyrillic(self) -> None:
        bad = [p.name for p in APP.rglob("*.galaxy") if CYRILLIC.search(p.read_text(encoding="utf-8"))]
        self.assertEqual(bad, [])

    def test_errors_go_to_the_error_area(self) -> None:
        found = {key: area for _f, area, text in shows() for key in ERRORS if key in text}
        self.assertEqual(set(found), set(ERRORS))
        self.assertEqual({k: v for k, v in found.items() if v != "c_messageAreaError"}, {})

    def test_reset_lines_go_to_the_error_area(self) -> None:
        # Operator 2026-12-05: the done line and the hint too.
        text = (APP / "ui" / "panels_reset.galaxy").read_text(encoding="utf-8")
        say = text.split("void gf_ResetSay", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("c_messageAreaError, StringToText(lv_s)", say)
        self.assertIn("c_messageAreaError, StringToText(c_RESET_HINT)", text)

    def test_ui_notices_go_to_the_error_area(self) -> None:
        for key in ("Ordering ", "c_HUD_TIP_SOON", "c_RESET_HINT", "StringToText(lv_s)"):
            areas = {area for _f, area, text in shows() if key in text}
            self.assertEqual(areas, {"c_messageAreaError"}, key)

    def test_only_the_aim_log_is_a_subtitle(self) -> None:
        # Negative: no player notice is left in the subtitle area; the aim
        # log is a developer recorder.
        self.assertEqual({f for f, area, _t in shows() if area == "c_messageAreaSubtitle"}, {"aim_log.galaxy"})

    def test_only_the_zone_lines_are_chat(self) -> None:
        chat = {f for f, area, _t in shows() if area == "c_messageAreaChat"}
        self.assertEqual(chat, CHAT_FILES)

    def test_no_message_clears_the_chat(self) -> None:
        # Negative: a clear of every area wipes the chat with it.
        for path in APP.rglob("*.galaxy"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("c_messageAreaAll", text, path.name)


if __name__ == "__main__":
    unittest.main()
