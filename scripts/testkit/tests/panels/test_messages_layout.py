"""Host tests on the chat and error text places (REQ-UI-PANELS R-UI-11,
R-UI-12) and their build check. Where the engine draws them is the
operator's (O-UI-6)."""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from mapgen.checks import messages_layout as messages
from testkit.tests.textmatch import NothingToEdit

ROOT = Path(__file__).resolve().parents[4]
SRC_MAP = ROOT / "src" / "SCOBA.SC2Map"


def _copy(tmp: str) -> Path:
    root = Path(tmp) / "map"
    for rel in (messages.LAYOUT, messages.INDEX, messages.STYLES, messages.BARS):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SRC_MAP / rel, root / rel)
    return root


def _edit(root: Path, rel: Path, old: str, new: str) -> None:
    path = root / rel
    text = path.read_text(encoding="utf-8")
    if old not in text:
        raise NothingToEdit(rel, old)
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


class MessagesLayoutTest(unittest.TestCase):
    def _fails(self, rel: Path, old: str, new: str) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = _copy(tmp)
            _edit(root, rel, old, new)
            with self.assertRaises(SystemExit):
                messages.check_messages_layout(root)

    def test_source_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            messages.check_messages_layout(_copy(tmp))

    def test_numbers_are_two_thirds_of_stock(self) -> None:
        self.assertEqual((messages.scaled(720), messages.scaled(300), messages.scaled(22)), (475, 198, 15))

    def test_chat_top_follows_the_bars(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(messages.bars_bottom(_copy(tmp)), 112)
        # Negative: the energy bar moved down, the chat would cover it.
        self._fails(messages.BARS, "c_anchorTopLeft, 10, 60, false", "c_anchorTopLeft, 10, 90, false")

    def test_chat_at_stock_size_fails(self) -> None:
        self._fails(messages.LAYOUT, '<Width val="475"/>', '<Width val="720"/>')

    def test_chat_in_the_centre_fails(self) -> None:
        # Negative: the stock place, centred over the view.
        self._fails(
            messages.LAYOUT,
            '<Anchor side="Left" relative="$parent" pos="Min" offset="14"/>',
            '<Anchor side="Left" relative="$parent" pos="Mid" offset="0"/>',
        )

    def test_chat_font_at_stock_size_fails(self) -> None:
        self._fails(
            messages.STYLES,
            'name="SCOBAChat" template="ChatDisplay" height="15"',
            'name="SCOBAChat" template="ChatDisplay" height="22"',
        )

    def test_chat_lines_from_the_bottom_fail(self) -> None:
        self._fails(messages.STYLES, 'height="15" vjustify="Top"', 'height="15" vjustify="Bottom"')

    def test_error_over_the_minimap_fails(self) -> None:
        # Negative: the stock left edge place.
        self._fails(
            messages.LAYOUT,
            '<Anchor side="Left" relative="$parent" pos="Mid" offset="-275"/>',
            '<Anchor side="Left" relative="$parent" pos="Min" offset="10"/>',
        )

    def test_error_not_at_the_bottom_fails(self) -> None:
        self._fails(
            messages.LAYOUT,
            '<Anchor side="Bottom" relative="$parent" pos="Max" offset="-80"/>',
            '<Anchor side="Bottom" relative="$parent" pos="Mid" offset="-80"/>',
        )

    def test_frame_that_takes_the_mouse_fails(self) -> None:
        self._fails(
            messages.LAYOUT,
            '<Style val="SCOBAChat"/>\n        <AcceptsMouse val="false"/>',
            '<Style val="SCOBAChat"/>\n        <AcceptsMouse val="true"/>',
        )

    def test_layout_not_included_fails(self) -> None:
        self._fails(messages.INDEX, "UI/Layout/Custom/ScobaMessages.SC2Layout", "UI/Layout/Custom/Other.SC2Layout")


if __name__ == "__main__":
    unittest.main()
