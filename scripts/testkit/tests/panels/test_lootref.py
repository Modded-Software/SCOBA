"""Host checks for the loot reference code (SPEC-LOOT-UI 6 and 14, AUDIT-LOOT-UI C3)."""

from __future__ import annotations

import re
import unittest

from project_root import project_root
from testkit.lootref import textures
from testkit.lootref.build import BAG_FRAMES, MAIN, MODULES, SLOT_PRIORITY, TIP_PRIORITY, _layout

GALAXY = project_root() / "scripts" / "testkit" / "lootref" / "galaxy"
HARNESS = project_root() / "scripts" / "testkit" / "galaxy" / "loot"
MAX_LINES = 512
PROBE_DRAGGABLES = 4


def _code(name: str) -> str:
    """A loot module without its line comments."""
    return re.sub(r"//[^\n]*", "", (GALAXY / f"{name}.galaxy").read_text(encoding="utf-8"))


class LootRefSourceTest(unittest.TestCase):
    def test_every_module_exists_and_is_included_in_order(self) -> None:
        for name in MODULES:
            self.assertTrue((GALAXY / f"{name}.galaxy").is_file(), name)
        includes = re.findall(r'include "scripts/app/loot/(\w+)"', MAIN)
        self.assertEqual(tuple(includes), MODULES)

    def test_engine_cursor_never_hidden(self) -> None:
        # Drag only (operator 2026-12-13, option A): no script cursor, no
        # mouse move trigger, no carried icon.
        for name in MODULES:
            code = _code(name)
            for banned in ("UISetCursorVisible", "UISetCursorAutoHide", "TriggerAddEventMouseMoved", "LootCursor"):
                self.assertNotIn(banned, code, f"{name}: {banned}")
        self.assertNotIn("LootGridX", _layout())
        self.assertNotIn('name="LootCursor"', _layout())

    def test_files_within_length_limit(self) -> None:
        for folder in (GALAXY, HARNESS):
            for path in folder.glob("*.galaxy"):
                lines = path.read_text(encoding="utf-8").count("\n")
                self.assertLessEqual(lines, MAX_LINES, path.name)

    def test_slot_frames_match_slot_counts(self) -> None:
        # One Face inside each bag frame and one top-level draggable Button per
        # slot, as many as gv_lootSlots holds (bags 0..4, paperdoll 6).
        data = (GALAXY / "loot_data.galaxy").read_text(encoding="utf-8")
        counts = {int(c): int(n) for c, n in re.findall(r"gv_lootSlots\[(\d)\] = (\d+);", data)}
        cids = {f"LootBag{k}": k for k in range(5)} | {"LootDoll": 6}
        self.assertEqual({n for n, _, _ in BAG_FRAMES}, set(cids))
        for name, _, slots in BAG_FRAMES:
            self.assertEqual(slots, counts[cids[name]], name)
        layout = _layout()
        total = sum(s for _, _, s in BAG_FRAMES)
        self.assertEqual(layout.count('<Frame type="Image" name="Face'), total)
        for name, _, slots in BAG_FRAMES:
            self.assertIn(f'<Frame type="Button" name="{name}Slot{slots - 1}">', layout)
            self.assertNotIn(f'<Frame type="Button" name="{name}Slot{slots}">', layout)
        self.assertEqual(layout.count('<Draggable val="true"/>'), len(BAG_FRAMES) + total + PROBE_DRAGGABLES)
        # Bag frames are Buttons: a plain click and a drag release send a
        # Click, which raises the bag (operator 2026-12-14). Their text is in
        # layout Labels the script fills.
        for name, _, _ in BAG_FRAMES:
            self.assertIn(f'<Frame type="Button" name="{name}">', layout)
        self.assertEqual(layout.count('<Frame type="Label" name="Title">'), len(BAG_FRAMES))
        doll = {n: s for n, _, s in BAG_FRAMES}["LootDoll"]
        self.assertEqual(layout.count('<Frame type="Label" name="DollName'), doll)

    def test_slot_buttons_are_top_level_between_bags_and_tooltip(self) -> None:
        # A Button inside its bag was clipped at the bag edge (operator
        # 2026-12-13). Top-level: 8-space indent, a direct child of the container.
        layout = _layout()
        self.assertEqual(len(re.findall(r'\n {8}<Frame type="Button" name="LootBag0Slot0">', layout)), 1)
        self.assertGreater(SLOT_PRIORITY, 500)
        self.assertGreater(TIP_PRIORITY, SLOT_PRIORITY)

    def test_tooltip_wraps_and_grows_with_its_text(self) -> None:
        # Operator 2026-12-14: tooltips wrap. One Label with a left and a right
        # anchor and no height wraps and sizes to its text; the fill and the
        # border end at its bottom.
        tip = _layout().split('<Frame type="Control" name="LootTip">', 1)[1]
        text = tip.split('<Frame type="Label" name="Text">', 1)[1].split("</Frame>", 1)[0]
        self.assertIn('<Anchor side="Left"', text)
        self.assertIn('<Anchor side="Right"', text)
        self.assertNotIn("<Height", text)
        self.assertNotIn("<Width", text)
        for name in ("Fill", "Border"):
            part = tip.split(f'<Frame type="Image" name="{name}">', 1)[1].split("</Frame>", 1)[0]
            self.assertIn('<Anchor side="Bottom" relative="$parent/Text" pos="Max"', part, name)
            self.assertIn('<TextureType val="NineSlice"/>', part, name)

    def test_panels_and_tooltip_use_the_rounded_textures(self) -> None:
        # Operator 2026-12-14: rounded corners; bag panels 50% transparent;
        # the tooltip has a thin faint-green border.
        layout = _layout()
        self.assertEqual(layout.count(textures.layout_path(textures.FILL50)), len(BAG_FRAMES))
        self.assertEqual(layout.count(textures.layout_path(textures.FILL)), 1)
        self.assertEqual(layout.count(textures.layout_path(textures.BORDER)), 1)
        border = layout.split('<Frame type="Image" name="Border">', 1)[1].split("</Frame>", 1)[0]
        color = re.search(r'<Color val="(\d+),(\d+),(\d+)"/>', border)
        self.assertIsNotNone(color)
        assert color is not None
        r, g, b = (int(v) for v in color.groups())
        self.assertGreater(g, r)
        self.assertGreater(g, b)

    def test_rounded_texture_pixels(self) -> None:
        mid = textures.SIZE // 2
        fill = textures.fill()
        half = textures.fill(textures.HALF / 255.0)
        ring = textures.border()
        # Rounded: the outermost corner pixel is clear, the middle of an edge is not.
        self.assertEqual(fill[0, 0, 3], 0)
        self.assertGreater(fill[0, mid, 3], 0)
        self.assertEqual(fill[mid, mid, 3], 255)
        # 50% panel fill.
        self.assertEqual(half[mid, mid, 3], textures.HALF)
        self.assertEqual(half[0, 0, 3], 0)
        # A thin line: drawn on the edge, clear inside and in the corner.
        self.assertGreater(ring[0, mid, 3], 0)
        self.assertEqual(ring[mid, mid, 3], 0)
        self.assertEqual(ring[3, mid, 3], 0)
        self.assertEqual(ring[0, 0, 3], 0)

    def test_stack_count_sits_inside_the_slot(self) -> None:
        # The count was cut off at the slot's bottom edge (operator
        # 2026-12-14): 4 px up from the bottom, tall enough for the digits.
        layout = _layout()
        count = layout.split('<Frame type="Label" name="Count">', 1)[1].split("</Frame>", 1)[0]
        self.assertIn('<Anchor side="Bottom" relative="$parent" pos="Max" offset="-4"/>', count)
        self.assertIn('<Height val="18"/>', count)

    def test_input_only_forwards_to_the_state_machine(self) -> None:
        # One entry point (operator 2026-12-14: one fail-safe state machine):
        # the triggers forward Click, Enter, Exit, world click and cancel.
        code = _code("loot_ui_input")
        self.assertEqual(code.count("gf_LootSmEvent("), 5)
        for banned in ("gf_LootPickup(", "gf_LootSmMove(", "gf_LootSmApply(", "gf_LootConfirmOpen(", "gf_LootRaise("):
            self.assertNotIn(banned, code, banned)

    def test_only_the_state_machine_writes_the_state(self) -> None:
        # The state and the pick are written in loot_ui_sm only; loot_ui
        # sets the pick to none once before the first slot is drawn.
        writes = re.compile(r"\b(gv_lootSm|gv_lootPick|gv_lootSmSrc)\[[^\]]*\]\s*=[^=]")
        for name in MODULES:
            found = bool(writes.search(_code(name)))
            self.assertEqual(found, name in ("loot_ui_sm", "loot_ui"), name)


if __name__ == "__main__":
    unittest.main()
