"""Host pins on REQ-SQUAD: the squad rules in systems/squad, the portraits in
ui/squad_portraits, and the hooks that let a hired unit be controlled. The
in-game proof is a later run; these pins hold the source to the decisions."""

from __future__ import annotations

import unittest

from project_root import project_root
from testkit import galaxy_source

APP = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app"
SQUAD = APP / "systems" / "squad" / "squad.galaxy"
PORTRAITS = APP / "ui" / "squad_portraits.galaxy"
MAIN = APP / "main.galaxy"


def squad() -> str:
    return galaxy_source.read(SQUAD)


def portraits() -> str:
    return galaxy_source.read(PORTRAITS)


def seat_min(i: int) -> int:
    """The operator's price ladder (2026-12-06)."""
    return (1000, 2500, 5000, 10000, 25000)[i]


class ConstantsTest(unittest.TestCase):
    def test_the_sizes_and_the_free_seats(self) -> None:
        text = squad()
        for kept in (
            "const int c_SQUAD_SLOTS = 6;",
            "const int c_SQUAD_BENCH = 8;",
            "const int c_SQUAD_OPEN_START = 2;",
            "const int c_SQUAD_REVIVE_MIN = 50;",
            "const int c_SQUAD_REVIVE_GAS = 10;",
        ):
            self.assertIn(kept, text, kept)

    def test_the_price_ladder(self) -> None:
        body = galaxy_source.body(squad(), "int gf_SquadSeatMin (int lp_i) {")
        for i, price in enumerate((1000, 2500, 5000, 10000)):
            self.assertIn(f"if (lp_i == {i}) {{ return {price}; }}", body)
        self.assertIn("return 25000;", body)
        self.assertEqual(seat_min(4), 25000)

    def test_the_next_seat_price_stops_at_the_cap(self) -> None:
        body = galaxy_source.body(squad(), "int gf_SquadNextMin (int lp_player) {")
        self.assertIn("gv_squadOpen[lp_player] - c_SQUAD_OPEN_START", body)
        self.assertIn("c_SQUAD_SLOTS - c_SQUAD_OPEN_START", body)
        self.assertIn("return 0;", body)

    def test_revive_scales_with_the_level(self) -> None:
        self.assertIn("return c_SQUAD_REVIVE_MIN * lp_level;", squad())
        self.assertIn("return c_SQUAD_REVIVE_GAS * lp_level;", squad())
        self.assertEqual(50 * 3, 150)
        self.assertEqual(10 * 3, 30)
        self.assertNotEqual(50 * 3, 50)


class RulesTest(unittest.TestCase):
    def test_join_takes_a_free_seat_else_asks(self) -> None:
        body = galaxy_source.body(squad(), "void gf_SquadJoin (int lp_player, unit lp_u) {")
        self.assertIn("gf_SquadFreeSlot(lp_player)", body)
        self.assertIn("gv_squadJoins[lp_player] += 1;", body)
        self.assertIn("gv_squadAsk[lp_player] = c_SQUAD_ASK_REPLACE;", body)
        self.assertIn("gf_SquadAskShow(lp_player);", body)

    def test_replace_benches_the_old_member(self) -> None:
        body = galaxy_source.body(squad(), "void gf_SquadReplace (int lp_player, int lp_slot) {")
        self.assertIn("gv_squadMember[lp_player][lp_slot] = gv_squadPending[lp_player];", body)
        self.assertIn("gf_SquadBenchAdd(lp_player, lv_old);", body)
        self.assertIn("gv_squadReplaces[lp_player] += 1;", body)

    def test_a_full_bench_asks_to_kick(self) -> None:
        body = galaxy_source.body(squad(), "void gf_SquadBenchAdd (int lp_player, unit lp_u) {")
        self.assertIn("gv_squadAsk[lp_player] = c_SQUAD_ASK_KICK;", body)

    def test_kick_frees_the_slot_and_benches_the_waiter(self) -> None:
        body = galaxy_source.body(squad(), "void gf_SquadKick (int lp_player, int lp_slot) {")
        self.assertIn("gv_squadBench[lp_player][lp_slot] = null;", body)
        self.assertIn("gf_SquadBenchAdd(lp_player, lv_wait);", body)
        self.assertIn("gv_squadKicks[lp_player] += 1;", body)

    def test_buy_seat_pays_and_opens_one_seat(self) -> None:
        body = galaxy_source.body(squad(), "bool gf_SquadBuySeat (int lp_player) {")
        self.assertIn("c_playerPropOperSubtract, lv_min", body)
        self.assertIn("c_playerPropOperSubtract, lv_gas", body)
        self.assertIn("gv_squadOpen[lp_player] += 1;", body)
        self.assertIn("gv_squadUnlocks[lp_player] += 1;", body)
        self.assertIn("Not enough minerals or gas", body)

    def test_unlock_buys_and_seats_the_pending_hire(self) -> None:
        body = galaxy_source.body(squad(), "bool gf_SquadUnlock (int lp_player) {")
        self.assertIn("if (!gf_SquadBuySeat(lp_player)) {", body)
        self.assertIn("gv_squadMember[lp_player][lv_slot] = gv_squadPending[lp_player];", body)
        # Negative: one count per seat, in gf_SquadBuySeat only.
        self.assertNotIn("gv_squadUnlocks", body)

    def test_buy_ask_only_from_no_ask(self) -> None:
        body = galaxy_source.body(squad(), "void gf_SquadBuyAsk (int lp_player) {")
        self.assertIn("gv_squadAsk[lp_player] != c_SQUAD_ASK_NONE", body)
        self.assertIn("gv_squadAsk[lp_player] = c_SQUAD_ASK_BUY;", body)

    def test_release_drops_the_old_body(self) -> None:
        body = galaxy_source.body(squad(), "void gf_SquadRelease (int lp_player) {")
        for kept in (
            "gf_AimEnd(lp_player);",
            "gf_StrafeHoldSet(lp_player, false);",
            "gf_OrderExit(lp_player);",
            "gf_PncCancel(lp_player);",
            'UnitBehaviorRemove(lv_old, "UnitDirectControl", 1);',
            'Order(AbilityCommand("stop", 0))',
        ):
            self.assertIn(kept, body)

    def test_control_saves_the_hero_and_binds_the_member(self) -> None:
        body = galaxy_source.body(squad(), "void gf_SquadControl (int lp_player, unit lp_u) {")
        self.assertIn("gv_squadHero[lp_player] = gv_tPSUNIT[lp_player];", body)
        self.assertLess(body.index("gf_SquadRelease(lp_player);"), body.index("gf_SquadBindMember(lp_player, lp_u);"))
        self.assertIn("gv_squadLimited[lp_player] = true;", body)
        self.assertIn("UnitBehaviorAdd(lp_u, c_SQUAD_DRIVEN, lp_u, 1);", body)
        self.assertIn("UnitBehaviorAdd(lp_u, c_SCOBA_TPS_BEHAVIOR, lp_u, 1);", body)
        self.assertIn("gf_ControlModeApply(lp_player);", body)

    def test_the_follow_swap_stops_pans_then_follows(self) -> None:
        body = galaxy_source.body(squad(), "void gf_SquadFollowSwap (int lp_player, unit lp_new) {")
        pan = body.index("CameraPan(lp_player, UnitGetPosition(lp_new)")
        stop = body.index("gf_CameraFollowStop(lp_player);")
        follow = body.index("libNtve_gf_ConvertUnitToUnitGroup(lp_new), true, false);")
        self.assertLess(stop, pan)
        self.assertLess(pan, follow)
        self.assertIn("gf_SquadFollowSwap(lp_player, lp_u);", squad())
        self.assertIn("gf_SquadFollowSwap(lp_player, lv_hero);", squad())

    def test_the_pan_comes_before_the_blended_arm(self) -> None:
        body = galaxy_source.body(squad(), "void gf_SquadBindMember (int lp_player, unit lp_u) {")
        swap = body.index("gf_SquadFollowSwap(lp_player, lp_u);")
        arm = body.index("CameraSetValue(lp_player, c_cameraValueDistance")
        self.assertLess(swap, arm)
        restore = galaxy_source.body(squad(), "void gf_SquadRestore (int lp_player) {")
        self.assertLess(
            restore.index("gf_SquadFollowSwap(lp_player, lv_hero);"),
            restore.index("gf_HeroBindPlayer(lp_player, lv_hero);"),
        )

    def test_the_member_bind_keeps_its_stats(self) -> None:
        body = galaxy_source.body(squad(), "void gf_SquadBindMember (int lp_player, unit lp_u) {")
        self.assertIn("gv_tPSUNIT[lp_player] = lp_u;", body)
        self.assertIn("gf_CameraArm(lp_u)", body)
        # Negative: the member is no developer hero-switch body.
        self.assertNotIn("gv_heroActive", body)
        # Negative: the hero's stats, skills and upgrades must not land on it.
        self.assertNotIn("gf_StatApplyAll", body)
        self.assertNotIn("gf_SkillsApply", body)
        self.assertNotIn("gf_UpgHeroSync", body)
        self.assertNotIn("gf_PncEnsure", body)

    def test_restore_binds_the_hero_back(self) -> None:
        body = galaxy_source.body(squad(), "void gf_SquadRestore (int lp_player) {")
        self.assertIn("gf_HeroBindPlayer(lp_player, lv_hero);", body)
        self.assertLess(body.index("gf_SquadRelease(lp_player);"), body.index("gf_HeroBindPlayer(lp_player, lv_hero);"))
        self.assertIn("gv_squadLimited[lp_player] = false;", body)
        self.assertIn('UnitAbilityShow(lv_hero, "stop", true);', body)

    def test_attack_uses_the_units_own_weapon(self) -> None:
        body = galaxy_source.body(squad(), "void gf_SquadAttack (int lp_player) {")
        self.assertIn('OrderTargetingUnit(AbilityCommand("attack", 0), lv_target)', body)
        cd = galaxy_source.body(squad(), "int gf_SquadAttackCdMs (int lp_player) {")
        self.assertIn("UnitWeaponPeriodRemaining(lv_u, 1)", cd)
        self.assertIn("* 1000.0 / 16.0", cd)
        self.assertIn("UnitWeaponCount(lv_u) < 1", cd)

    def test_a_driven_member_has_no_jump(self) -> None:
        jump = galaxy_source.read(APP / "systems" / "jump.galaxy")
        body = galaxy_source.body(jump, "bool gf_JumpPress (int lp_player) {")
        guard = body.index("if (gv_squadLimited[lp_player]) {")
        # The guard rejects before any jump state is set (R-SQUAD-15).
        self.assertLess(guard, body.index("gv_jumpPhase[lp_player] = c_JUMP_RISE;"))
        self.assertLess(guard, body.index("gf_JumpAirPress(lp_player)"))
        self.assertIn("return false;", body[guard : body.index("}", guard)])

    def test_a_driven_member_stops_with_a_move(self) -> None:
        move = galaxy_source.read(APP / "systems" / "movement.galaxy")
        body = galaxy_source.body(move, "order gf_MoveStopOrder (unit lp_u) {")
        # A hidden Stop refuses orders (run 20261206-221107).
        self.assertIn("UnitBehaviorCount(lp_u, c_SQUAD_DRIVEN) > 0", body)
        self.assertIn('OrderTargetingPoint(AbilityCommand("move", 0), UnitGetPosition(lp_u))', body)
        strafe = galaxy_source.read(APP / "systems" / "strafe.galaxy")
        stop = galaxy_source.body(strafe, "void gf_AimMoveStop (int lp_player) {")
        self.assertIn("gf_MoveStopOrder(lv_hero)", stop)

    def test_workers_are_hireable(self) -> None:
        hire = galaxy_source.read(APP / "systems" / "hire.galaxy")
        body = galaxy_source.body(hire, "int gf_HireCheck (int lp_player, unit lp_unit) {")
        # R-SQUAD-16: no worker refusal; structures and script units stay refused.
        self.assertNotIn("c_unitFlagWorker", body)
        self.assertIn("UnitTypeTestAttribute(lv_type, c_unitAttributeStructure)", body)
        self.assertLess(body.index("AIIsScriptControlled(lp_unit)"), body.index("c_unitAttributeStructure"))


class HooksTest(unittest.TestCase):
    def test_hire_joins_the_squad(self) -> None:
        text = galaxy_source.read(APP / "systems" / "hire.galaxy")
        self.assertIn("gf_SquadJoin(lp_player, lp_unit);", text)

    def test_a_controlled_member_is_not_a_regular_unit(self) -> None:
        text = galaxy_source.read(APP / "systems" / "controls.galaxy")
        self.assertIn("!gv_squadLimited[lp_player]", text)

    def test_a_hired_member_gets_the_tps_toggle(self) -> None:
        text = galaxy_source.read(APP / "systems" / "hero_switch.galaxy")
        self.assertIn("gf_UnitIsHero(lp_unit) || gf_SquadHired(lp_unit)", text)

    def test_s_turns_a_driven_member_to_the_camera(self) -> None:
        text = galaxy_source.read(APP / "systems" / "movement.galaxy")
        # R-SQUAD-11: S stays backward (yaw + 180); the member takes the free
        # walk, which faces the walk direction, even while aiming.
        self.assertNotIn("lv_w = lv_w || lv_s;", text)
        tick = galaxy_source.body(text, "void gf_MoveTick (int lp_player) {")
        self.assertIn("gf_StrafeMoveActive(lp_player) && !gv_squadLimited[lp_player]", tick)
        turn = galaxy_source.read(APP / "systems" / "animation_turn.galaxy")
        facing = galaxy_source.body(turn, "void gf_AnimFacingTick (int lp_player) {")
        self.assertLess(facing.index("if (gv_squadLimited[lp_player]) {"), facing.index("CameraGetYaw(lp_player)"))
        aim = galaxy_source.body(galaxy_source.read(APP / "systems" / "aim.galaxy"), "void gf_AimEnd (int lp_player) {")
        self.assertIn("!gv_squadLimited[lp_player]", aim)

    def test_a_controlled_member_never_strafes(self) -> None:
        text = galaxy_source.read(APP / "systems" / "strafe.galaxy")
        self.assertIn("if (gv_squadLimited[lp_player]) {", text)

    def test_ctrl_c_restores_the_hero(self) -> None:
        text = galaxy_source.read(APP / "systems" / "input.galaxy")
        self.assertIn("gf_SquadRestore(lv_player);", text)

    def test_an_attacker_never_steals_the_members_target(self) -> None:
        body = galaxy_source.body(
            galaxy_source.read(APP / "systems" / "targeting" / "ui_target.galaxy"),
            "bool gt_Target_Func (bool testConds, bool runActions) {",
        )
        gate = body.index("if (gv_squadLimited[lv_player]) {")
        self.assertLess(gate, body.index("gf_UnitTargetSet(lv_player, lv_attacker);"))

    def test_a_dead_driven_member_restores_the_hero(self) -> None:
        text = galaxy_source.read(APP / "systems" / "squad" / "squad_level.galaxy")
        body = galaxy_source.body(text, "void gf_SquadMemberDied (unit lp_u) {")
        self.assertIn("gf_SquadRestore(lv_p);", body)

    def test_the_driven_member_stays_the_selected_body(self) -> None:
        text = galaxy_source.read(APP / "systems" / "selection.galaxy")
        body = galaxy_source.body(text, "unit gf_HeroUnit (int lp_player) {")
        self.assertLess(body.index("if (gv_squadLimited[lp_player]"), body.index("if (lp_player == 1) {"))

    def test_no_dev_hero_switch_while_driving(self) -> None:
        text = galaxy_source.read(APP / "systems" / "hero_switch.galaxy")
        body = galaxy_source.body(text, "void gf_HeroSwitchTo (unit lp_target) {")
        self.assertIn("if (gv_squadLimited[1]) {", body)

    def test_the_dev_o_key_excludes_ctrl(self) -> None:
        text = galaxy_source.read(APP / "ui" / "abilities_dialog_update.galaxy")
        self.assertIn("c_keyO, true, c_keyModifierStateIgnore, c_keyModifierStateExclude", text)

    def test_ctrl_o_controls_the_target(self) -> None:
        body = galaxy_source.body(squad(), "bool gt_SquadControlKey_Func (bool testConds, bool runActions) {")
        self.assertIn("gf_SquadControl(lv_p, gv_unitTarget[lv_p]);", body)
        self.assertIn("c_keyO, true, c_keyModifierStateIgnore, c_keyModifierStateRequire", squad())

    def test_main_wires_both_modules(self) -> None:
        text = galaxy_source.read(MAIN)
        self.assertIn('include "scripts/app/systems/squad/squad"', text)
        self.assertIn('include "scripts/app/ui/squad_portraits"', text)
        self.assertIn("gt_Squad_Init();", text)
        self.assertIn("gt_SquadPortraits_Init();", text)

    def test_the_control_button_sits_beside_order_with_underline(self) -> None:
        text = galaxy_source.read(APP / "systems" / "orders.galaxy")
        self.assertIn("gv_sCOBAControlButton = DialogControlLastCreated();", text)
        # Same line: Control at lv_controlX, y 0; no second row.
        self.assertIn("lv_controlX, 0,", text)
        self.assertNotIn("c_ORDER_BUTTON_H + 2", text)
        self.assertIn("gv_sCOBAControlUnderline = DialogControlLastCreated();", text)
        hire = galaxy_source.read(APP / "systems" / "hire.galaxy")
        self.assertIn("lv_own && gf_SquadHired(lv_unit)", hire)
        inp = galaxy_source.read(APP / "systems" / "input.galaxy")
        self.assertIn("gf_SquadControl(lv_player, gv_unitTarget[lv_player]);", inp)


class PortraitsTest(unittest.TestCase):
    def test_click_targets_and_ctrl_click_controls(self) -> None:
        body = galaxy_source.body(portraits(), "bool gt_SquadPortraitsClick_Func (bool testConds, bool runActions) {")
        self.assertIn("gv_squadCtrlHeld[lv_p]", body)
        self.assertIn("gf_SquadControl(lv_p, gv_squadMember[lv_p][lv_i]);", body)
        self.assertIn("gf_UnitTargetSet(lv_p, gv_squadMember[lv_p][lv_i]);", body)

    def test_the_attack_apply_keeps_the_stock_abilities(self) -> None:
        body = galaxy_source.body(portraits(), "void gf_SquadAttackApply (int lp_player) {")
        self.assertIn("gf_SquadAttackCdMs(lp_player)", body)
        # Negative: no script hides an ability; a hidden "move" takes no
        # WASD orders. The data requirement hides only the buttons.
        self.assertNotIn("UnitAbilityShow", body)
        self.assertNotIn("UnitAbilityShow", squad().replace('UnitAbilityShow(lv_hero, "stop", true);', ""))
        # Negative: no script cooldown write (mapgen/checks/aim_shot bans it).
        self.assertNotIn("UnitAbilityAddCooldown", portraits())

    def test_the_portraits_sit_at_the_left_edge(self) -> None:
        body = galaxy_source.body(portraits(), "void gf_SquadPortraitsCreate (int lp_player) {")
        self.assertIn("c_anchorBottomLeft, c_SQP_MARGIN, c_SQP_ABOVE_MAP", body)
        self.assertIn("const int c_SQP_ABOVE_MAP = 324;", portraits())
        # Negative: no longer under the bars at the top left.
        self.assertNotIn("c_SQP_MARGIN, 140", body)
        self.assertIn("const int c_SQP_MARGIN = 10;", portraits())

    def test_the_portraits_are_buttons_with_a_layered_icon(self) -> None:
        body = galaxy_source.body(portraits(), "void gf_SquadPortraitsCreate (int lp_player) {")
        self.assertIn("libNtve_gf_CreateDialogItemButton(gv_sqpDlg[lp_player]", body)
        # The button face stays empty (its default border); the icon is a
        # separate image layered inside, never the button face.
        self.assertIn("gv_sqpIconCtl[lp_player][lv_i] = DialogControlLastCreated();", body)
        self.assertIn('StringToText(""), "");', body)

    def test_empty_seat_is_bare_locked_has_a_plus(self) -> None:
        body = galaxy_source.body(portraits(), "void gf_SquadPortraitsApply (int lp_player) {")
        self.assertIn("DialogControlSetVisible(gv_sqpPlusH[lp_player][lv_i], lv_one, lv_locked);", body)
        self.assertIn("DialogControlSetVisible(gv_sqpPlusV[lp_player][lv_i], lv_one, lv_locked);", body)
        self.assertIn('DialogControlSetVisible(gv_sqpIconCtl[lp_player][lv_i], lv_one, lv_icon != "");', body)
        # Negatives: no disabled-slot picture (a second, offset border), and
        # the icon never lands on the button face (pink/white block).
        self.assertNotIn("trainingslot", portraits())
        self.assertNotIn("SetDialogItemImage(gv_sqpBtn", body)

    def test_the_tick_writes_a_seat_only_when_it_changes(self) -> None:
        body = galaxy_source.body(portraits(), "void gf_SquadPortraitsApply (int lp_player) {")
        guard = body.index("if (lv_key == gv_sqpIcon[lp_player][lv_i]) {")
        # Negative: one tooltip write, after the change guard.
        self.assertEqual(body.count("libNtve_gf_SetDialogItemTooltip"), 1)
        self.assertLess(guard, body.index("libNtve_gf_SetDialogItemTooltip"))

    def test_every_seat_has_a_backing_and_layer_order(self) -> None:
        text = portraits()
        body = galaxy_source.body(text, "void gf_SquadPortraitsCreate (int lp_player) {")
        self.assertIn("Color(4, 8, 6), c_SQP_Z_BACK, c_SQP_BACK_TRANSP);", body)
        # Only the backgrounds are almost transparent (operator 2026-12-06);
        # the button and the "+" stay solid.
        self.assertIn("const fixed c_SQP_BACK_TRANSP = 90.0;", text)
        self.assertIn("const fixed c_SQP_SOLID = 0.0;", text)
        fade = "DialogControlFadeTransparency("
        bar = galaxy_source.body(text, "int gf_SqpBar (")
        self.assertIn(fade + "DialogControlLastCreated(), PlayerGroupSingle(lp_player), 0.0, lp_transp);", bar)
        self.assertEqual(body.count("c_SQP_Z_ICON, c_SQP_SOLID);"), 2)
        # Negative: no fade on the icon; no colour alpha or alpha property
        # (they drew the backing solid black). The button: 50 % (operator).
        self.assertIn("const fixed c_SQP_BUTTON_TRANSP = 50.0;", text)
        self.assertIn(fade + "gv_sqpBtn[lp_player][lv_i], lv_one, 0.0, c_SQP_BUTTON_TRANSP);", body)
        self.assertNotIn(fade + "gv_sqpIconCtl", text)
        self.assertNotIn("ColorWithAlpha", text)
        self.assertNotIn("c_triggerControlPropertyAlpha", text)
        self.assertIn("gv_sqpBtn[lp_player][lv_i], c_SQP_Z_BUTTON, lv_one);", body)
        self.assertIn("gv_sqpIconCtl[lp_player][lv_i], c_SQP_Z_ICON, lv_one);", body)
        for kept in ("c_SQP_Z_BACK = 514;", "c_SQP_Z_BUTTON = 515;", "c_SQP_Z_ICON = 516;"):
            self.assertIn(kept, text)

    def test_a_locked_seat_click_asks_to_buy(self) -> None:
        body = galaxy_source.body(portraits(), "bool gt_SquadPortraitsClick_Func (bool testConds, bool runActions) {")
        self.assertIn("if (lv_i >= gv_squadOpen[lv_p]) {", body)
        self.assertIn("gf_SquadBuyAsk(lv_p);", body)
        self.assertIn("gf_SquadBuyConfirm(lv_p);", body)
        self.assertIn("gv_sqpBuyCancel[lv_p]", body)
        hide = galaxy_source.body(portraits(), "void gf_SquadAskHide (int lp_player) {")
        self.assertIn("DialogSetVisible(gv_sqpBuyDlg[lp_player], lv_one, false);", hide)

    def test_the_hovers_use_the_panel_tooltip_look(self) -> None:
        lines = galaxy_source.body(portraits(), "string gf_SqpTipLines (int lp_player, int lp_i) {")
        for kept in ("gf_TipLine(", "gf_TipWarn(", "gf_TipBody(", "gf_SqpCostLines("):
            self.assertIn(kept, lines)
        for title in ('"Locked Seat"', '"Empty Seat"'):
            self.assertIn(title, lines)
        tip = galaxy_source.body(portraits(), "text gf_SqpTipText (int lp_player, string lp_lines) {")
        self.assertIn("gf_TipTitleText(UnitTypeGetName(gv_sqpTipType[lp_player])", tip)
        cost = galaxy_source.body(portraits(), "string gf_SqpCostLines (int lp_player, int lp_min, int lp_gas) {")
        self.assertIn("gf_WalletResourceText(lp_player", cost)
        # Each locked seat shows its own price (R-SQUAD-3). Negative: never
        # the next seat's price on every locked seat.
        self.assertIn("gf_SquadSeatMin(lp_i - c_SQUAD_OPEN_START)", lines)
        self.assertNotIn("gf_SquadNextMin(", lines)
        # Negative: no plain one-line hover left.
        self.assertNotIn('"Locked seat: "', portraits())
        self.assertNotIn('". Click: target. Ctrl + click: control."', portraits())

    def test_the_strip_is_a_scene_dialog(self) -> None:
        scene = galaxy_source.body(galaxy_source.read(APP / "systems" / "scene.galaxy"), "int gf_SceneDialog (")
        for dialog in ("gv_sqpDlg", "gv_sqpBuyDlg", "gv_sqpReplaceDlg", "gv_sqpKickDlg"):
            self.assertIn(f"return {dialog}[lp_player];", scene)

    def test_no_floating_attack_dialog(self) -> None:
        text = portraits()
        self.assertNotIn("gv_sqpAttackDlg", text)
        self.assertNotIn("gv_sqpAttackBtn", text)


if __name__ == "__main__":
    unittest.main()
