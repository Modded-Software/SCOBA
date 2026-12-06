"""Host pins on REQ-SQUAD R-SQUAD-5/6: member levelling along pre-defined
build directions, the shared kill XP, and the revive. The in-game proof is a
later run; these pins hold the source to the decisions."""

from __future__ import annotations

import unittest

from project_root import project_root
from testkit import galaxy_source

APP = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app"
LEVEL = APP / "systems" / "squad" / "squad_level.galaxy"
SQUAD = APP / "systems" / "squad" / "squad.galaxy"
XP = APP / "systems" / "progress" / "xp.galaxy"
MAIN = APP / "main.galaxy"
PORTRAITS = APP / "ui" / "squad_portraits.galaxy"


def level() -> str:
    return galaxy_source.read(LEVEL)


class BuildTest(unittest.TestCase):
    def test_the_build_is_per_type_not_random(self) -> None:
        body = galaxy_source.body(level(), "int gf_SquadBuild (string lp_type, int lp_stat) {")
        for t in ("Marine", "Medic", "SCV", "SiegeTank", "Viking"):
            self.assertIn(f'lp_type == "{t}"', body)
        self.assertNotIn("Random", body)
        self.assertIn("return 1;", body)

    def test_infantry_favours_life_and_speed(self) -> None:
        body = galaxy_source.body(level(), "int gf_SquadBuild (string lp_type, int lp_stat) {")
        self.assertIn("if (lp_stat == 0) { return 2; }", body)
        self.assertIn("if (lp_stat == 4) { return 1; }", body)

    def test_stats_use_the_hero_prop_map_and_percent_step(self) -> None:
        body = galaxy_source.body(level(), "void gf_SquadApplyStats (int lp_player, int lp_slot, unit lp_u) {")
        self.assertIn("gf_HeroStatProp(lv_stat)", body)
        self.assertIn("c_STAT_PERCENT_STEP", body)
        self.assertIn("c_unitPropNormal", body)
        self.assertIn("gf_SquadBuild(lv_type, lv_stat)", body)


class LevelTest(unittest.TestCase):
    def test_the_cost_curve_is_the_heros(self) -> None:
        body = galaxy_source.body(level(), "void gf_SquadMemberXp (int lp_player, int lp_slot, int lp_amount) {")
        self.assertIn("gf_XpLevelCost(gv_squadLevel[lp_player][lp_slot])", body)
        self.assertIn("gf_SquadLevelUp(lp_player, lp_slot);", body)

    def test_kill_xp_shares_to_living_members(self) -> None:
        body = galaxy_source.body(level(), "void gf_SquadDeathXp (int lp_player, int lp_xp) {")
        self.assertIn("c_SQUAD_XP_SHARE", body)
        self.assertIn("!gv_squadDead[lp_player][lv_slot]", body)
        self.assertIn("gf_SquadMemberXp(lp_player, lv_slot, lv_share);", body)

    def test_the_death_award_hook_shares_xp(self) -> None:
        self.assertIn("gf_SquadDeathXp(lv_player, lv_xp);", galaxy_source.read(XP))

    def test_a_death_keeps_the_seat_record(self) -> None:
        body = galaxy_source.body(level(), "void gf_SquadMemberDied (unit lp_u) {")
        self.assertIn("gf_SquadRecord(lv_p, lv_slot, lp_u);", body)
        self.assertIn("gv_squadDead[lv_p][lv_slot] = true;", body)
        self.assertIn("gv_squadDeaths[lv_p] += 1;", body)

    def test_join_replace_unlock_record_the_seat(self) -> None:
        text = galaxy_source.read(SQUAD)
        self.assertIn("gf_SquadRecord(lp_player, lv_slot, lp_u);", text)
        self.assertIn("gf_SquadRecord(lp_player, lp_slot, gv_squadPending[lp_player]);", text)
        opener = galaxy_source.body(text, "bool gf_SquadUnlock (int lp_player) {")
        self.assertIn("gf_SquadRecord(lp_player, lv_slot, gv_squadPending[lp_player]);", opener)


class ReviveTest(unittest.TestCase):
    def test_revive_pays_per_level_and_rebuilds(self) -> None:
        body = galaxy_source.body(level(), "bool gf_SquadRevive (int lp_player, int lp_slot) {")
        self.assertIn("gf_SquadReviveMin(gv_squadLevel[lp_player][lp_slot])", body)
        self.assertIn("gf_SquadReviveGas(gv_squadLevel[lp_player][lp_slot])", body)
        self.assertIn("c_playerPropOperSubtract, lv_min", body)
        self.assertIn("UnitCreate(1, gv_squadType[lp_player][lp_slot]", body)
        self.assertIn("gf_SquadApplyStats(lp_player, lp_slot, lv_u);", body)
        self.assertIn("gv_squadDead[lp_player][lp_slot] = false;", body)
        self.assertIn("Not enough minerals or gas", body)

    def test_revive_refuses_a_living_or_empty_seat(self) -> None:
        body = galaxy_source.body(level(), "bool gf_SquadRevive (int lp_player, int lp_slot) {")
        self.assertIn("!gv_squadDead[lp_player][lp_slot]", body)
        self.assertIn('gv_squadType[lp_player][lp_slot] == ""', body)

    def test_a_dead_portrait_click_revives(self) -> None:
        sig = "bool gt_SquadPortraitsClick_Func (bool testConds, bool runActions) {"
        body = galaxy_source.body(galaxy_source.read(PORTRAITS), sig)
        self.assertIn("gf_SquadRevive(lv_p, lv_i);", body)


class WiringTest(unittest.TestCase):
    def test_main_wires_the_level_module(self) -> None:
        text = galaxy_source.read(MAIN)
        self.assertIn('include "scripts/app/systems/squad/squad_level"', text)
        self.assertIn("gt_SquadDeath_Init();", text)

    def test_the_death_trigger_fires_on_a_hired_unit(self) -> None:
        body = galaxy_source.body(level(), "bool gt_SquadDeath_Func (bool testConds, bool runActions) {")
        self.assertIn("gf_SquadHired(lv_victim)", body)
        self.assertIn("gf_SquadMemberDied(lv_victim);", body)
        self.assertIn("TriggerAddEventUnitDied(gt_SquadDeath, null);", level())


if __name__ == "__main__":
    unittest.main()
