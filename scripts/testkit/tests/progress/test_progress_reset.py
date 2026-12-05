"""Host tests for the progression profile: the `reset` group's checks and the code they test."""

from __future__ import annotations

import re
import unittest

from project_root import project_root
from testkit.bank import BankSection, BankValue
from testkit.checks import Checks
from testkit.profiles.progress import progress_reset as reset
from testkit.profiles.progress import spec as progress
from testkit.tests.textmatch import must_search

APP = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app"
HARNESS = project_root() / "scripts" / "testkit" / "galaxy" / "progress" / "progress_reset.galaxy"
MODULE = APP / "ui" / "panels_reset.galaxy"


ICON = '<img path="Assets\\Textures\\icon-mineral-terran.dds"/>'
SUB = '<n/><s val="StandardTooltipHeaderSub">'


def tip(name: str, cost: int, rest: str) -> str:
    return f'<s val="StandardTooltipHeader_White">{name}</s>{SUB}{ICON} {cost}</s>{rest}'


def stats_section(**changes: BankValue) -> BankSection:
    out: BankSection = {
        "upgNone": True,
        "anchorBottom": 7,
        "baseLifeMax1000": 500000,
        "spentLevels": 6,
        "spentRandom": 1,
        "spentPoints": 0,
        "spentMinerals": 1000,
        "spentLifeMax1000": 515000,
        "result": 1,
        "resetLevels": 0,
        "resetRandom": 0,
        "resetPoints": 5,
        "resetMinerals": 950,
        "resetSpeed": 0,
        "resetLifeMax1000": 500000,
        "poorResult": -1,
        "poor0LifeMax1000": 515000,
        "poor1Levels": 3,
        "poor1Points": 0,
        "poor1Minerals": 29,
        "lvl4Result": 1,
        "lvl4Levels": 0,
        "lvl4Points": 27,
        "lvl4Minerals": 970,
        "lvl2Result": 1,
        "lvl2Levels": 0,
        "lvl2Points": 11,
        "lvl2Minerals": 940,
        "poor1LifeMax1000": 515000,
        "noneResult": 0,
        "noneLevels": 0,
        "noneMinerals": 500,
        "otherPanel": -1,
        "otherHints": 0,
        "otherLevels": 1,
        "otherPoints": 0,
        "otherMinerals": 500,
        "clickPanel": 0,
        "clickHints": 1,
        "clickLevels": 6,
        "clickPoints": 0,
        "clickMinerals": 1000,
        "ctrlHints": 0,
        "afterText": "Reset",
        "spentTip": tip("Reset Stats", 50, "gives back 5 stat points for 10 minerals each"),
        "spentTipUi": "50",
        "poorTip": tip("Reset Stats", 30, "Not enough minerals " + reset.HINT),
        "noneTip": tip("Reset Stats", 0, "No stat points to give back"),
    }
    for t in ("stats", "abil"):
        out.update({f"{t}Shown": True, f"{t}Enabled": True, f"{t}Anchor": 7})
        out.update({f"{t}{k}": v for k, v in reset.BUTTON.items()})
    out.update(changes)
    return out


def skills_section(**changes: BankValue) -> BankSection:
    out: BankSection = {
        "made": 3,
        "result": 1,
        "again": 2,
        "poorResult": -1,
        "noneResult": 0,
        "pickedTip": tip("Reset Skills", 300, "gives back 3 skill points"),
    }
    rows: dict[str, BankSection] = {
        "picked": {"Points": 0, "Learned": 3, "Order": "0 4 8", "Trees": 3, "KeyColumn": 4, "On": 3, "Minerals": 1000},
        "reset": {
            "Points": 3,
            "Learned": 0,
            "Order": "",
            "Trees": 0,
            "KeyColumn": 1,
            "On": 0,
            "Minerals": 700,
            "Button0": True,
            "Button4": False,
        },
        "again": {"Points": 1, "Learned": 2, "Order": "2 6", "On": 2, "Minerals": 700},
        "poor": {"Points": 1, "Learned": 2, "Order": "2 6", "On": 2, "Minerals": 199},
        "none": {"Learned": 0, "Minerals": 500},
    }
    for t, row in rows.items():
        out.update({t + k: v for k, v in row.items()})
    out.update(changes)
    return out


def run(stats: BankSection | None = None, skills: BankSection | None = None) -> int:
    stats_changes: BankSection = {} if stats is None else stats
    skills_changes: BankSection = {} if skills is None else skills
    checks = Checks({reset.S_STATS: stats_section(**stats_changes), reset.S_SKILLS: skills_section(**skills_changes)})
    reset.check_reset(checks)
    return checks.failures


class ResetChecks(unittest.TestCase):
    def test_pass(self) -> None:
        self.assertEqual(run(), 0)

    def test_missing_fails(self) -> None:
        checks = Checks({})
        reset.check_reset(checks)
        self.assertGreater(checks.failures, 0)

    def test_no_button_fails(self) -> None:
        self.assertEqual(run(stats={"abilShown": False}), 1)
        self.assertEqual(run(stats={"upgNone": False}), 1)

    def test_old_place_fails(self) -> None:
        # The first button: top left, 90 x 32, the stock font.
        self.assertEqual(run(stats={"statsAnchor": 0, "statsY": 10, "statsW": 90, "statsH": 32, "statsStyle": ""}), 5)

    def test_click_resets_fails(self) -> None:
        # The first design: a click reset at once.
        self.assertEqual(run(stats={"clickLevels": 0, "clickPoints": 5, "clickMinerals": 500, "clickHints": 0}), 4)

    def test_hint_on_ctrl_click_fails(self) -> None:
        self.assertEqual(run(stats={"ctrlHints": 1}), 1)

    def test_not_orange_fails(self) -> None:
        # The stock white button: no tint.
        self.assertEqual(run(stats={"statsGreen": 100, "statsBlue": 100}), 2)

    def test_tip_price_wrong_fails(self) -> None:
        # The old price, 100 a stat point: 500 for 5.
        self.assertEqual(
            run(stats={"spentTip": tip("Reset Stats", 500, "gives back 5 stat points for 100 minerals each")}), 1
        )
        self.assertEqual(
            run(
                stats={
                    "spentTip": tip(
                        "Reset Stats", 50, "Not enough minerals gives back 5 stat points for 10 minerals each"
                    )
                }
            ),
            1,
        )
        self.assertEqual(run(stats={"poorTip": tip("Reset Stats", 30, reset.HINT)}), 1)
        self.assertEqual(run(skills={"pickedTip": tip("Reset Skills", 100, "gives back 1 skill points")}), 1)

    def test_wrong_price_fails(self) -> None:
        self.assertEqual(run(stats={"resetMinerals": 1000}), 1)
        self.assertEqual(run(stats={"resetMinerals": 500}), 1)
        self.assertEqual(run(skills={"resetMinerals": 1000}), 1)

    def test_level_pool_short_fails(self) -> None:
        # The old refund: only the 3 points put in, not 9 a level.
        self.assertEqual(run(stats={"lvl4Points": 3}), 1)

    def test_level_pool_takes_points_fails(self) -> None:
        # Negative: a pool above 9 a level must not shrink to it.
        self.assertEqual(run(stats={"lvl2Points": 9}), 1)

    def test_points_not_back_fails(self) -> None:
        self.assertEqual(run(stats={"resetPoints": 0}), 1)
        self.assertEqual(run(skills={"resetPoints": 0}), 1)

    def test_life_not_back_fails(self) -> None:
        self.assertEqual(run(stats={"resetLifeMax1000": 515000}), 1)

    def test_skill_left_on_hero_fails(self) -> None:
        self.assertEqual(run(skills={"resetOn": 1}), 1)

    def test_poor_reset_fails(self) -> None:
        self.assertEqual(run(stats={"poorResult": 1, "poor1Levels": 0}), 2)
        self.assertEqual(run(skills={"poorLearned": 0}), 1)

    def test_free_reset_fails(self) -> None:
        self.assertEqual(run(stats={"noneMinerals": 400}), 1)

    def test_other_item_resets_fails(self) -> None:
        self.assertEqual(run(stats={"otherLevels": 0}), 1)
        self.assertEqual(run(stats={"otherPanel": 0, "otherHints": 1}), 2)


class ResetCode(unittest.TestCase):
    def test_registered(self) -> None:
        self.assertIn("reset", progress.GROUPS)
        self.assertIs(progress.CHECKS["reset"], reset.check_reset)
        self.assertIn(HARNESS, progress.HARNESS_FILES)

    def test_constants_match(self) -> None:
        code = MODULE.read_text(encoding="utf-8")
        self.assertEqual(int(must_search(r"c_RESET_MINERALS_STAT = (\d+);", code).group(1)), reset.STAT_PRICE)
        self.assertEqual(int(must_search(r"c_RESET_MINERALS_SKILL = (\d+);", code).group(1)), reset.SKILL_PRICE)
        xp = (APP / "systems" / "progress" / "xp.galaxy").read_text(encoding="utf-8")
        self.assertEqual(int(must_search(r"c_STAT_POINTS_PER_LEVEL = (\d+);", xp).group(1)), reset.POINTS_PER_LEVEL)
        self.assertIn("c_STAT_POINTS_PER_LEVEL * (gv_lEVEL[lp_player] - 1)", code)
        for name, value in (
            ("DONE", reset.DONE),
            ("NOTHING", reset.NOTHING),
            ("POOR", reset.POOR),
            ("NO_SEAT", reset.NO_SEAT),
            ("NONE", reset.NONE),
            ("W", reset.BUTTON["W"]),
            ("H", reset.BUTTON["H"]),
            ("INSET", reset.BUTTON["Y"]),
        ):
            self.assertEqual(int(must_search(rf"c_RESET_{name} = (-?\d+);", code).group(1)), value)
        for name in ("Red", "Green", "Blue"):
            got = float(must_search(rf"c_RESET_{name.upper()} = ([\d.]+);", code).group(1))
            self.assertEqual(got, reset.BUTTON[name])
        self.assertIn(f'c_RESET_HINT = "{reset.HINT}";', code)
        self.assertIn(f'c_RESET_TEXT = "{reset.BUTTON["Text"]}";', code)
        harness = HARNESS.read_text(encoding="utf-8")
        self.assertIn(f"c_PGR_NO_RUN = {reset.NO_RUN};", harness)
        styles = (project_root() / "src" / "SCOBA.SC2Map" / "Base.SC2Data" / "UI" / "FontStyles.SC2Style").read_text(
            encoding="utf-8"
        )
        style = reset.BUTTON["Style"]
        self.assertIn(
            f'<Style name="{style}" template="TalentTreeButtonText" height="12" textcolor="255,140,0,255"',
            styles,
        )

    def test_click_resets_only_with_ctrl(self) -> None:
        code = MODULE.read_text(encoding="utf-8")
        click = must_search(r"int gf_PanelResetClick \(.*?\n}\n", code, re.DOTALL).group(0)
        self.assertNotIn("gf_StatsReset", click)
        self.assertNotIn("gf_SkillsReset", click)
        # The reset runs inside the Ctrl branch only; the plain click says the hint.
        ctrl = must_search(r"if \(gv_resetCtrl\[lp_player\]\) \{.*?\n    \}\n", click, re.DOTALL).group(0)
        self.assertIn("gf_PanelResetRun", ctrl)
        self.assertIn("gf_InputHeld", ctrl)
        self.assertEqual(click.count("gf_PanelResetRun"), 1)
        self.assertIn("c_RESET_HINT", click.replace(ctrl, ""))
        # Ctrl comes from the key events, down and up.
        self.assertIn("TriggerAddEventKeyPressed(gt_PanelsResetCtrlDown, c_playerAny, c_keyControl, true", code)
        self.assertIn("TriggerAddEventKeyPressed(gt_PanelsResetCtrlUp, c_playerAny, c_keyControl, false", code)
        # Negative: the hold is gone; no mouse event drives the reset.
        self.assertNotIn("TriggerAddEventMouseClicked", code)
        self.assertNotIn("c_RESET_HOLD", code)

    def test_included_and_started(self) -> None:
        main = (APP / "main.galaxy").read_text(encoding="utf-8")
        self.assertLess(
            main.index('include "scripts/app/ui/panels_close"'), main.index('include "scripts/app/ui/panels_reset"')
        )
        self.assertIn("gt_PanelsReset_Init();", main)
        self.assertIn("gf_PanelResetButtonsCreate();", (APP / "ui" / "stats_dialog.galaxy").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
