"""Host tests for the progression profile: the `reset` group's checks and the code they test."""

from __future__ import annotations

import re
import unittest

from project_root import project_root
from testkit.checks import Checks
from testkit.profiles.progress import progress_reset as reset
from testkit.profiles.progress import spec as progress

APP = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app"
HARNESS = project_root() / "scripts" / "testkit" / "galaxy" / "progress" / "progress_reset.galaxy"
MODULE = APP / "ui" / "panels_reset.galaxy"


ICON = '<img path="Assets\\Textures\\icon-mineral-terran.dds"/>'
SUB = '<n/><s val="StandardTooltipHeaderSub">'


def tip(name: str, cost: int, rest: str) -> str:
    return f'<s val="StandardTooltipHeader_White">{name}</s>{SUB}{ICON} {cost}</s>{rest}'


def stats_section(**changes) -> dict:
    out = {"upgNone": True, "anchorBottom": 7,
           "baseLifeMax1000": 500000, "spentLevels": 6, "spentRandom": 1, "spentPoints": 0, "spentMinerals": 1000,
           "spentLifeMax1000": 515000, "result": 1, "resetLevels": 0, "resetRandom": 0, "resetPoints": 5,
           "resetMinerals": 500, "resetSpeed": 0, "resetLifeMax1000": 500000, "poorResult": -1,
           "poor0LifeMax1000": 515000, "poor1Levels": 3, "poor1Points": 0, "poor1Minerals": 299,
           "poor1LifeMax1000": 515000, "noneResult": 0, "noneLevels": 0, "noneMinerals": 500,
           "otherPanel": -1, "otherHints": 0, "otherLevels": 1, "otherPoints": 0, "otherMinerals": 500,
           "clickPanel": 0, "clickHints": 1, "clickLevels": 6, "clickPoints": 0, "clickMinerals": 1000,
           "shortResult": 99, "shortHalfText": "3", "shortLevels": 6, "shortPoints": 0, "shortMinerals": 1000,
           "leftResult": 99, "leftLevels": 6, "leftPoints": 0, "leftMinerals": 1000,
           "holdHalfText": "2", "afterText": "Reset", "doneHints0": 1, "doneHints1": 1,
           "spentTip": tip("Reset Stats", 500, "gives back 5 stat points"), "spentTipUi": "500",
           "poorTip": tip("Reset Stats", 300, "Not enough minerals " + reset.HINT),
           "noneTip": tip("Reset Stats", 0, "No stat points to give back")}
    for t in ("stats", "abil"):
        out.update({f"{t}Shown": True, f"{t}Enabled": True, f"{t}Anchor": 7})
        out.update({f"{t}{k}": v for k, v in reset.BUTTON.items()})
    out.update(changes)
    return out


def skills_section(**changes) -> dict:
    out = {"made": 3, "result": 1, "again": 2, "poorResult": -1, "noneResult": 0,
           "pickedTip": tip("Reset Skills", 300, "gives back 3 skill points")}
    rows = {
        "picked": dict(Points=0, Learned=3, Order="0 4 8", Trees=3, KeyColumn=4, On=3, Minerals=1000),
        "reset": dict(Points=3, Learned=0, Order="", Trees=0, KeyColumn=1, On=0, Minerals=700, Button0=True,
                      Button4=False),
        "again": dict(Points=1, Learned=2, Order="2 6", On=2, Minerals=700),
        "poor": dict(Points=1, Learned=2, Order="2 6", On=2, Minerals=199),
        "none": dict(Learned=0, Minerals=500),
    }
    for t, row in rows.items():
        out.update({t + k: v for k, v in row.items()})
    out.update(changes)
    return out


def run(stats=None, skills=None) -> int:
    checks = Checks({reset.S_STATS: stats_section(**(stats or {})), reset.S_SKILLS: skills_section(**(skills or {}))})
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

    def test_short_hold_resets_fails(self) -> None:
        self.assertEqual(run(stats={"shortResult": 1, "shortLevels": 0}), 2)
        self.assertEqual(run(stats={"leftResult": 1}), 1)

    def test_hint_after_reset_fails(self) -> None:
        self.assertEqual(run(stats={"doneHints1": 2}), 1)

    def test_tip_price_wrong_fails(self) -> None:
        self.assertEqual(run(stats={"spentTip": tip("Reset Stats", 100, "gives back 5 stat points")}), 1)
        self.assertEqual(run(stats={"spentTip": tip("Reset Stats", 500, "Not enough minerals gives back 5 stat points")}), 1)
        self.assertEqual(run(stats={"poorTip": tip("Reset Stats", 300, reset.HINT)}), 1)
        self.assertEqual(run(skills={"pickedTip": tip("Reset Skills", 100, "gives back 1 skill points")}), 1)

    def test_wrong_price_fails(self) -> None:
        self.assertEqual(run(stats={"resetMinerals": 1000}), 1)
        self.assertEqual(run(skills={"resetMinerals": 1000}), 1)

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
        self.assertEqual(int(re.search(r"c_RESET_MINERALS = (\d+);", code).group(1)), reset.PRICE)
        for name, value in (("DONE", reset.DONE), ("NOTHING", reset.NOTHING), ("POOR", reset.POOR),
                            ("NO_SEAT", reset.NO_SEAT), ("NONE", reset.NONE), ("W", reset.BUTTON["W"]),
                            ("H", reset.BUTTON["H"]), ("INSET", reset.BUTTON["Y"])):
            self.assertEqual(int(re.search(rf"c_RESET_{name} = (-?\d+);", code).group(1)), value)
        self.assertEqual(float(re.search(r"c_RESET_HOLD = ([\d.]+);", code).group(1)), reset.HOLD_SECONDS)
        self.assertIn(f'c_RESET_HINT = "{reset.HINT}";', code)
        self.assertIn(f'c_RESET_TEXT = "{reset.BUTTON["Text"]}";', code)
        harness = HARNESS.read_text(encoding="utf-8")
        self.assertIn(f"c_PGR_NO_RUN = {reset.NO_RUN};", harness)
        self.assertGreater(float(re.search(r"c_PGR_HOLD = ([\d.]+);", harness).group(1)), reset.HOLD_SECONDS)
        self.assertLess(float(re.search(r"c_PGR_SHORT = ([\d.]+);", harness).group(1)), reset.HOLD_SECONDS)
        styles = (project_root() / "src" / "SCOBA.SC2Map" / "Base.SC2Data" / "UI" / "FontStyles.SC2Style").read_text(encoding="utf-8")
        self.assertIn(f'<Style name="{reset.BUTTON["Style"]}" template="TalentTreeButtonText" height="12"', styles)

    def test_click_does_not_reset(self) -> None:
        code = MODULE.read_text(encoding="utf-8")
        click = re.search(r"int gf_PanelResetClick \(.*?\n}\n", code, re.S).group(0)
        self.assertNotIn("gf_StatsReset", click)
        self.assertNotIn("gf_SkillsReset", click)
        self.assertNotIn("gf_PanelResetRun", click)
        self.assertIn("c_RESET_HINT", click)

    def test_included_and_started(self) -> None:
        main = (APP / "main.galaxy").read_text(encoding="utf-8")
        self.assertLess(main.index('include "scripts/app/ui/panels_close"'), main.index('include "scripts/app/ui/panels_reset"'))
        self.assertIn("gt_PanelsReset_Init();", main)
        self.assertIn("gf_PanelResetButtonsCreate();", (APP / "ui" / "stats_dialog.galaxy").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
