"""Host tests for where the stats, abilities and upgrades panels sit
(REQ-UI-PANELS R-UI-7, SPEC-UI-PANELS section 5): read from the map script,
the three can be open at once without covering each other. How they look
on screen is O-UI-2."""

from __future__ import annotations

import unittest
from pathlib import Path

from testkit import galaxy_source
from testkit.tests.textmatch import must_search

APP = Path(__file__).resolve().parents[4] / "src" / "SCOBA.SC2Map" / "scripts" / "app"
VIEW_H = 1200  # the dialog space of the engine is 1200 high
VIEW_W = 1920  # a 16:10 view
SKILLS = 24  # the skill table (systems/progress/skills)
KEY_GOLD = "255,255,210,60"  # SCOBAAbilKey text, ARGB (operator 2026-12-05)
DEFAULT_PRIORITY = 512  # a dialog item's render priority unless set
RESET_FONT = 17  # SCOBAPanelReset height (operator 2026-12-05)
OLD_RESET_FONT = 12


def const(path: str, name: str) -> int:
    return int(galaxy_source.constant(galaxy_source.read(APP / path), "int", name))


class PanelLayoutTest(unittest.TestCase):
    def setUp(self) -> None:
        self.abil = galaxy_source.read(APP / "ui" / "abilities_dialog.galaxy")
        self.upg = galaxy_source.read(APP / "ui" / "upgrades_dialog.galaxy")
        self.button = const("core/constants.galaxy", "gv_cButtonSizeAbilities")
        self.gap = const("core/constants.galaxy", "gv_cButtonGapAbilities")
        self.border = const("core/constants.galaxy", "gv_cDialogBorderAbilities")
        self.cols = const("core/constants.galaxy", "gv_abilitiesnCols")
        # True: the map's layout, key column and panel centred as a pair. False: the panel alone centred.
        self.pair_centred = True

    def column_width(self) -> int:
        """gf_AbilitiesColumnWidth."""
        return self.button + self.gap + const("core/constants.galaxy", "gv_cRowGapAbilities")

    def panel_x(self) -> int:
        """gf_AbilitiesPanelX: the pair of key column and panel is centred."""
        if not self.pair_centred:
            return 0
        return (self.column_width() + const("core/constants.galaxy", "c_ABIL_COLUMN_GAP")) // 2

    def abilities_box(self) -> tuple[int, int, int, int]:
        """(left, top, right, bottom) of the abilities panel on the view."""
        header = const("core/constants.galaxy", "gv_cHeaderHeightAbilities")
        row_gap = const("core/constants.galaxy", "gv_cRowGapAbilities")
        rows = -(-SKILLS // self.cols)
        width = 2 * self.border + self.button * self.cols + self.gap * (self.cols - 1)
        height = 2 * self.border + self.button * rows + self.gap * (rows - 1) + header + row_gap
        top = const("core/constants.galaxy", "c_ABIL_PANEL_Y")
        centre = VIEW_W // 2 + self.panel_x()
        return centre - width // 2, top, centre + width // 2, top + height

    def column_box(self) -> tuple[int, int, int, int]:
        """The key column: its right edge c_ABIL_COLUMN_GAP left of the panel."""
        right = self.abilities_box()[0] - const("core/constants.galaxy", "c_ABIL_COLUMN_GAP")
        top = const("core/constants.galaxy", "c_ABIL_PANEL_Y")
        return right - self.column_width(), top, right, top + 6 * (self.button + self.gap)

    def upgrades_box(self) -> tuple[int, int, int, int]:
        core = "core/upgrades.galaxy"
        width = const(core, "c_UPG_CARD_W") + 2 * const(core, "c_UPG_BORDER")
        card_y = (
            const(core, "c_UPG_BORDER")
            + 2 * const(core, "c_UPG_TITLE_H")
            + 2 * const(core, "c_UPG_TAB_GAP")
            + const(core, "c_UPG_TAB_H")
            + const(core, "c_UPG_PAGE_GAP")
        )
        strip = const(core, "c_UPG_GROUP_CELL")  # the Terran groups fill one line
        height = (
            card_y + const(core, "c_UPG_CARD_H") + const(core, "c_UPG_PAGE_GAP") + strip + const(core, "c_UPG_BORDER")
        )
        right = VIEW_W + const(core, "c_UPG_PANEL_X")
        top = const(core, "c_UPG_PANEL_Y")
        return right - width, top, right, top + height

    def stats_box(self) -> tuple[int, int, int, int]:
        c = "core/constants.galaxy"
        width = (
            2 * const(c, "gv_cDialogBorder")
            + const(c, "c_STAT_ICON")
            + const(c, "c_STAT_NAME_W")
            + const(c, "c_STAT_VALUE_W")
            + const(c, "c_STAT_PLUS")
            + 3 * const(c, "c_STAT_COL_GAP")
        )
        rows = const(c, "c_STAT_COUNT")
        height = (
            2 * const(c, "gv_cDialogBorder")
            + const(c, "gv_cHeaderHeight")
            + const(c, "gv_cRowGap")
            + const(c, "c_STAT_ROW_H") * rows
            + const(c, "c_STAT_ROW_GAP") * (rows - 1)
        )
        return (VIEW_W - width) // 2, VIEW_H - 20 - height, (VIEW_W + width) // 2, VIEW_H - 20

    @staticmethod
    def apart(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
        return a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1]

    def test_a_skill_button_is_a_command_card_button(self) -> None:
        self.assertEqual(self.button, const("core/upgrades.galaxy", "c_UPG_CELL"))
        self.assertEqual(self.gap, const("core/upgrades.galaxy", "c_UPG_CELL_GAP"))

    def test_the_abilities_panel_is_at_the_top(self) -> None:
        self.assertIn(
            "DialogCreate(lv_cDialogWidth, lv_cDialogHeight, lv_bAnchor, gf_AbilitiesPanelX(), c_ABIL_PANEL_Y, true);",
            self.abil,
        )
        self.assertIn("lv_bAnchor = c_anchorTop;", self.abil)
        self.assertNotIn("c_anchorCenter, lv_dialogOffset", self.abil)

    def test_the_key_column_is_left_of_the_panel(self) -> None:
        self.assertIn("c_anchorTop, gf_AbilitiesColumnX(), c_ABIL_PANEL_Y, true);", self.abil)
        self.assertIn(
            "return gf_AbilitiesPanelX() - (gf_AbilitiesPanelWidth() + gf_AbilitiesColumnWidth()) / 2"
            " - c_ABIL_COLUMN_GAP;",
            self.abil,
        )

    def test_the_column_and_panel_are_centred_as_one(self) -> None:
        self.assertIn("return (gf_AbilitiesColumnWidth() + c_ABIL_COLUMN_GAP) / 2;", self.abil)
        left, right = self.column_box()[0], self.abilities_box()[2]
        self.assertLessEqual(abs((left + right) - VIEW_W), 2, (left, right))

    def test_the_panel_alone_centred_would_be_off_centre(self) -> None:
        # Negative: the screenshot of 2026-12-02, panel at offset 0.
        self.pair_centred = False
        left, right = self.column_box()[0], self.abilities_box()[2]
        self.assertGreater(abs((left + right) - VIEW_W), 2 * 8)

    def test_tree_names_and_level_keys_are_disabled_labels(self) -> None:
        styles = (APP.parents[1] / "Base.SC2Data" / "UI" / "FontStyles.SC2Style").read_text(encoding="utf-8")
        for name, height, colour in (("SCOBAAbilTree", 15, "255,255,255,255"), ("SCOBAAbilKey", 16, KEY_GOLD)):
            line = must_search(rf'<Style name="{name}" [^>]*height="(\d+)"[^>]*disabledcolor="{colour}"', styles)
            self.assertEqual(int(line.group(1)), height, name)
            self.assertLess(height, 18, name)  # TalentTreeButtonText is 18
            self.assertIn(
                f'"{name}", PlayerGroupAll());\n'
                "        DialogControlSetEnabled(DialogControlLastCreated(), PlayerGroupAll(), false);",
                self.abil,
            )

    def test_the_level_keys_stand_out_over_their_overlay(self) -> None:
        # Operator 2026-12-05: the keys must be far more visible.
        styles = (APP.parents[1] / "Base.SC2Data" / "UI" / "FontStyles.SC2Style").read_text(encoding="utf-8")
        key = must_search(r'<Style name="SCOBAAbilKey" [^>]*/>', styles).group(0)
        self.assertIn(f'textcolor="{KEY_GOLD}"', key)
        self.assertIn('outlinecolor="255,0,0,0" outlinewidth="2"', key)
        # The key text draws above the overlay image made after it.
        overlay = self.abil.index("btn-border-queue-trainingslot01-disabled.dds")
        raised = self.abil.index("RenderPriority(gv_abilitiesSelectionAdditionaColumnKeys[lv_i], c_ABIL_KEY_PRIORITY")
        self.assertLess(overlay, raised)
        consts = (APP / "core" / "constants.galaxy").read_text(encoding="utf-8")
        priority = must_search(r"const int c_ABIL_KEY_PRIORITY = (\d+);", consts)
        self.assertGreater(int(priority.group(1)), DEFAULT_PRIORITY)

    def test_the_reset_font_is_bigger_than_before(self) -> None:
        styles = (APP.parents[1] / "Base.SC2Data" / "UI" / "FontStyles.SC2Style").read_text(encoding="utf-8")
        line = must_search(r'<Style name="SCOBAPanelReset" [^>]*height="(\d+)"', styles)
        self.assertEqual(int(line.group(1)), RESET_FONT)
        self.assertGreater(RESET_FONT, OLD_RESET_FONT)

    def test_the_upgrade_tabs_have_a_smaller_font(self) -> None:
        styles = (APP.parents[1] / "Base.SC2Data" / "UI" / "FontStyles.SC2Style").read_text(encoding="utf-8")
        line = must_search(r'<Style name="SCOBAUpgTab" [^>]*height="(\d+)"', styles)
        self.assertLess(int(line.group(1)), 18)
        self.assertIn(
            'libNtve_gf_SetDialogItemStyle(gv_upgTabButton[lv_tab], "SCOBAUpgTab", PlayerGroupAll());', self.upg
        )

    def test_a_closed_skill_keeps_its_button_for_its_hover_text(self) -> None:
        update = galaxy_source.read(APP / "ui" / "abilities_dialog_update.galaxy")
        self.assertIn(
            "DialogControlSetVisible(gv_abilitiesSelectionButtons[lv_i], PlayerGroupSingle(lp_iPlayer), true);", update
        )
        self.assertIn(
            "DialogControlSetEnabled(gv_abilitiesSelectionButtons[lv_i], PlayerGroupSingle(lp_iPlayer),"
            " lv_open && !lv_learned);",
            update,
        )
        # Negative: a closed skill's button is not hidden.
        self.assertNotIn(
            "DialogControlSetVisible(gv_abilitiesSelectionButtons[lv_i], PlayerGroupSingle(lp_iPlayer), lv_open", update
        )

    def test_the_upgrades_panel_is_at_the_right_edge_below_the_reinforcements(self) -> None:
        self.assertIn("c_anchorTopRight, c_UPG_PANEL_X, c_UPG_PANEL_Y, true);", self.upg)
        bars = galaxy_source.read(APP / "ui" / "player_bars.galaxy")
        line = must_search(
            r"DialogCreate\(480, (\d+), c_anchorTopRight, (-?\d+), (\d+), false\);\n    gv_pbInfoDlg", bars
        )
        height, x, y = (int(part) for part in line.groups())
        self.assertEqual(const("core/upgrades.galaxy", "c_UPG_PANEL_X"), x)
        self.assertGreaterEqual(const("core/upgrades.galaxy", "c_UPG_PANEL_Y"), y + height)

    def test_no_two_panels_cover_each_other(self) -> None:
        boxes = {
            "abilities": self.abilities_box(),
            "keys": self.column_box(),
            "upgrades": self.upgrades_box(),
            "stats": self.stats_box(),
        }
        for one, a in boxes.items():
            self.assertGreaterEqual(a[0], 0, one)
            self.assertLessEqual(a[3], VIEW_H, one)
            for other, b in boxes.items():
                if one < other:
                    self.assertTrue(self.apart(a, b), f"{one} {a} covers {other} {b}")

    def test_the_old_size_would_cover_the_stats_panel(self) -> None:
        # Negative: the 104 buttons of before, at the same top, reach into
        # the stats panel.
        self.button, self.gap, self.border = 104, 24, 45
        self.assertFalse(self.apart(self.abilities_box(), self.stats_box()))


if __name__ == "__main__":
    unittest.main()
