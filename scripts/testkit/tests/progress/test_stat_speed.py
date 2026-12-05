"""Host tests on the movement speed stat (REQ-PROGRESSION R-PROG-17,
REQ-SLOW-WALK R-SLOW-23): the stat is buff stacks in the game data, and no
script writes the movement speed property of a hero. That the engine joins
the stacks with the slow walk is the `slowwalk stat` group's to prove."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

from testkit.galaxy_source import body as _body
from testkit.profiles import slowwalk, slowwalk_spec
from testkit.tests.textmatch import must_search

ROOT = Path(__file__).resolve().parents[4]
SRC_MAP = ROOT / "src" / "SCOBA.SC2Map"
APP = SRC_MAP / "scripts" / "app"
BEHAVIORS = SRC_MAP / "Base.SC2Data" / "GameData" / "BehaviorData.xml"
HARNESS = ROOT / "scripts" / "testkit" / "galaxy" / "slowwalk.galaxy"
BUFF = "SCOBAStatSpeed"


def _buff() -> str:
    text = BEHAVIORS.read_text(encoding="utf-8")
    return must_search(rf'<CBehaviorBuff id="{BUFF}">(.*?)</CBehaviorBuff>', text, re.DOTALL).group(1)


class StatSpeedDataTest(unittest.TestCase):
    def test_one_stack_is_one_percent(self) -> None:
        block = _buff()
        self.assertEqual(must_search(r'UnifiedMoveSpeedFactor="([0-9.]+)"', block).group(1), "0.01")
        # Negative: not the multiplier the slow walk uses. Two multipliers
        # of one kind do not add up per stack.
        self.assertNotIn("MoveSpeedMultiplier", block)

    def test_stacks_and_is_hidden(self) -> None:
        block = _buff()
        self.assertGreaterEqual(int(must_search(r'<MaxStackCount value="(\d+)"/>', block).group(1)), 10000)
        self.assertIn('<InfoFlags index="Hidden" value="1"/>', block)
        self.assertIn('<BehaviorCategories index="Permanent" value="1"/>', block)

    def test_script_names_the_buff(self) -> None:
        text = (APP / "core" / "constants.galaxy").read_text(encoding="utf-8")
        self.assertIn(f'const string c_STAT_SPEED_BUFF = "{BUFF}";', text)


class NoScriptSpeedWriteTest(unittest.TestCase):
    def test_no_script_writes_the_speed_property(self) -> None:
        for path in sorted(APP.rglob("*.galaxy")):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if "UnitSetPropertyFixed(" in line:
                    self.assertNotIn("c_unitPropMovementSpeed", line, f"{path.name}:{number}")

    def test_stat_apply_leaves_before_the_property_write(self) -> None:
        text = (APP / "ui" / "stats_dialog.galaxy").read_text(encoding="utf-8")
        body = _body(text, "void gf_StatApply (int lp_player, int lp_stat) {")
        speed = body.index("if (lp_stat == c_STAT_SPEED) {")
        self.assertLess(speed, body.index("return;", speed))
        self.assertLess(body.index("return;", speed), body.index("UnitSetPropertyFixed("))
        self.assertIn("gf_StatSpeedApply(lv_hero, gv_sTATLEVEL[lp_player][lp_stat]);", body)

    def test_stacks_follow_the_points_both_ways(self) -> None:
        text = (APP / "ui" / "stats_dialog.galaxy").read_text(encoding="utf-8")
        body = _body(text, "void gf_StatSpeedApply (unit lp_hero, int lp_points) {")
        self.assertIn("UnitBehaviorAdd(lp_hero, c_STAT_SPEED_BUFF, lp_hero, lp_points - lv_have);", body)
        self.assertIn("UnitBehaviorRemove(lp_hero, c_STAT_SPEED_BUFF, lv_have - lp_points);", body)

    def test_hero_return_keeps_no_speed(self) -> None:
        # The kept properties are rows 0..3 of gf_HeroStatProp; row 4 is speed.
        text = (APP / "systems" / "hero_return.galaxy").read_text(encoding="utf-8")
        self.assertIn("const int c_HERO_STATS = 4;", text)
        prop = _body(text, "int gf_HeroStatProp (int lp_i) {")
        rows = re.findall(r"if \(lp_i == (\d)\) \{ return (c_unitProp\w+); \}", prop)
        self.assertEqual([int(row) for row, _ in rows], [0, 1, 2, 3])
        self.assertNotIn("c_unitPropMovementSpeed", [name for _, name in rows])


class SlowStatProfileTest(unittest.TestCase):
    def test_group_and_section(self) -> None:
        self.assertIn("stat", slowwalk_spec.GROUPS)
        self.assertEqual(slowwalk_spec.SECTIONS["stat"], ("slow_stat",))
        self.assertIn("slow_stat", slowwalk.CHECKS)

    def test_points_match_the_harness(self) -> None:
        text = HARNESS.read_text(encoding="utf-8")
        self.assertIn(f"const int c_SW_STAT_POINTS = {slowwalk_spec.STAT_POINTS};", text)
        self.assertIn('if (gf_DbgGroup("stat")) {', text)
        low, high = slowwalk_spec.STAT_RATIO
        self.assertAlmostEqual((low + high) / 2.0, 1.0 + slowwalk_spec.STAT_POINTS / 100.0)
        # Negative: a walk with no gain is outside the window.
        self.assertGreater(low, slowwalk_spec.SAME_RATIO[1])


if __name__ == "__main__":
    unittest.main()
