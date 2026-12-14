"""Host checks for the loot reference code (SPEC-LOOT-UI 6 and 14, AUDIT-LOOT-UI C3)."""

from __future__ import annotations

import re
import unittest

from project_root import project_root
from testkit.lootref.build import BAG_FRAMES, MAIN, MODULES, OVERLAY_FRAMES, SLOT_PRIORITY, _layout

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
        self.assertNotIn('name="Slot0"', layout)
        tip = {n: p for n, _, _, p in OVERLAY_FRAMES}["LootTip"]
        self.assertGreater(SLOT_PRIORITY, 500)
        self.assertGreater(tip, SLOT_PRIORITY)

    def test_click_reaches_drop_and_never_picks_up(self) -> None:
        code = _code("loot_ui_input")
        self.assertIn("gf_LootDrop(", code)
        self.assertIn("gf_LootBankTake(", code)
        self.assertNotIn("gf_LootPickup(", code)
        self.assertEqual(code.count("gf_LootHoverEvent("), 2)
        for name in MODULES:
            self.assertNotIn("gf_LootSlotClick", _code(name), name)


if __name__ == "__main__":
    unittest.main()
