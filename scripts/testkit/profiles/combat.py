"""WASD / Point & Click combat profile.

Every check reads the test bank. Nothing here needs visual inspection.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path

import workpaths
from project_root import project_root
from testkit import host_keys, input_driver
from testkit.bank import BankData, find_latest_bank, read_bank
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .bank_checks import _delta, _no_damage, _report, _shots, _still
from .camheight import check_camclamp, check_camheight
from .combat_parts.combat_hold import check_hold
from .combat_parts.combat_jitter import check_jitter
from .combat_parts.combat_kerrigan import (
    check_breath,
    check_psi_probe,
    check_psi_watch,
    check_talons,
    check_weapons,
)
from .combat_parts.combat_keys import check_keys, press_real_key
from .combat_parts.combat_keys_log import check_host_log
from .combat_parts.combat_keys_race import check_race_host, play_race, sent_presses
from .combat_parts.combat_keys_real import BankReader, Driver, play_combo, sent_buttons
from .combat_parts.combat_mark import check_mark
from .combat_parts.combat_skillstuck import check_skill_stuck
from .pose import check_combat_pose
from .registry import PROFILE_BANKS, profile_output
from .tps_shot import RING_SLACK_MS, ring_matches, shot_clocks

# The old fixed Psi Blast ring (1 s) 0.5 s after the shot.
OLD_RING_AT_500_MS = 500
# Tosh's ring set at the shot's impact (run combat/20261210-080921).
IMPACT_RING_MS = 37

ROOT = project_root()

GROUPS = (
    "idle",
    "single",
    "auto",
    "cancel",
    "wasd",
    "keys",
    "hold",
    "button",
    "switch",
    "pose",
    "kerrigan",
    "psiprobe",
    "talons",
    "psiwatch",
    "camheight",
    "camclamp",
    "skillstuck",
    "mark",
    "jitter",
)


class UnknownGroup(SystemExit):
    """SC2_TEST_GROUP names no combat group."""

    def __init__(self, group: str) -> None:
        super().__init__(f"unknown combat group: {group}; choose all or one of {', '.join(GROUPS)}")


# The target regenerates about one point between snapshots.
DAMAGE_TOL = 4
AUTO_REPEATS = 3  # least shots of an auto attack
BURST_COMMANDS = 48


def selected_group() -> str:
    """One scenario group for a fast run, or `all` for the full suite."""
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="combat",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("combat"),
        bank_names=PROFILE_BANKS["combat"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "combat" / "combat_cam.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "combat" / "combat_pose.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "kerrigan" / "combat_kerrigan.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "kerrigan" / "combat_talons.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "combat" / "combat_single.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "combat" / "combat_keys.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "combat" / "combat_keys_real.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "combat" / "combat_keys_race.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "combat" / "combat_keys_stuck.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "combat" / "combat_skillstuck.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "combat" / "combat_mark.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "combat" / "combat_jitter.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "combat" / "combat.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/combat/common",
            "scripts/test/combat/combat_cam",
            "scripts/test/combat/combat_pose",
            "scripts/test/combat/combat_kerrigan",
            "scripts/test/combat/combat_talons",
            "scripts/test/combat/combat_single",
            "scripts/test/combat/combat_keys",
            "scripts/test/combat/combat_keys_real",
            "scripts/test/combat/combat_keys_race",
            "scripts/test/combat/combat_keys_stuck",
            "scripts/test/combat/combat_skillstuck",
            "scripts/test/combat/combat_mark",
            "scripts/test/combat/combat_jitter",
            "scripts/test/combat/combat",
        ),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_DbgTest_Init();"),
    )


def _read_test_bank() -> BankData | None:
    """The test bank of this run. The runner deleted every older one."""
    path = find_latest_bank(workpaths.path("SC2_DOCUMENTS"), PROFILE_BANKS["combat"][0], 0.0)
    if path is None:
        return None
    try:
        return read_bank(path)
    except RuntimeError as exc:
        # The game was writing the file. The caller reads again.
        print(f"warning: bank read failed, retrying: {exc}", file=sys.stderr)
        return None


def _logged(ctx: TestContext, name: str, play: Callable[[BankReader, Driver], None], driver: Driver) -> list[str]:
    """A host sequence with the host key log (5.8b) beside it: what the X
    server held. Returns the lines of the log."""
    log = host_keys.Recording(ctx.run_dir / name)
    log.start()
    try:
        play(_read_test_bank, driver)
    finally:
        lines = log.stop()
    return lines


def on_ready(ctx: TestContext, data: BankData) -> None:
    # Group keys: the harness waits for a real W key (key_real), then for
    # the real keys and mouse of key_combo, then for those of key_race.
    if data.get("key_real", {}).get("waiting") != 1:
        return
    press_real_key(data)

    ctx.errors.extend(check_host_log(_logged(ctx, "host_keys.log", play_combo, input_driver)))
    ctx.errors.extend(check_race_host(_logged(ctx, "host_keys_race.log", play_race, input_driver)))


def expected_clicks(group: str) -> int:
    """Mouse clicks a run must count: the ones the host sends, none else."""
    return sent_buttons() + sum(sent_presses().values()) if group in ("all", "keys") else 0


def _buttons_match(checks: Checks, data: BankData) -> None:
    """R-PNC-48: in every snapshot each toggle button shows the hero state."""
    count = 0
    bad: list[str] = []
    for section, values in data.items():
        for key, auto in values.items():
            if not key.endswith("Auto") or key == "auto":
                continue
            tag = key[: -len("Auto")]
            attack = values.get(tag + "AttackBtnSingle")
            chase = values.get(tag + "ChaseBtnStand")
            stand = values.get(tag + "Stand")
            # A snapshot without the three button values is not one of the
            # hero snapshots; the count check fails if none has them.
            if attack is None or chase is None or not isinstance(stand, int | float):
                continue
            count += 1
            if bool(attack) == bool(auto) or bool(chase) != (stand > 0):
                bad.append(f"{section}.{tag}")
    ok = count > 0 and not bad
    _report(checks, "toggle buttons match hero state", ok, f"snapshots={count} mismatches={bad[:6]}")


def _button_after_shot(checks: Checks, section: str) -> None:
    """R-PNC-46: a shot the engine started on its own sets the button cooldown."""
    checks.true(section, "tshot", "ShotSeen")
    # Read in the loop that saw the shot: the 0.15 s Tosh clock is over by tshot.
    checks.gt(section, "tshot", "EarlyBtnMs", 0)


KERRIGAN_SINGLE = ("psi_close_single", "psiblast_single")


def _single_shots(checks: Checks, section: str, damage: bool = True) -> None:
    """One command gives one full shot. Three commands give three."""
    _shots(checks, section, "t0000", "t1500", 1)
    _shots(checks, section, "t1500", "t4000", 0)
    _shots(checks, section, "t0000", "t8000", 3)
    checks.false(section, "t1500", "AttackOrder")
    checks.false(section, "t4000", "AttackOrder")
    checks.false(section, "t8000", "AttackOrder")
    one = _delta(checks, section, "t0000", "t4000", "EnemyHp")
    three = _delta(checks, section, "t0000", "t8000", "EnemyHp")
    if damage:
        ok = one is not None and three is not None and one < 0 and abs(three - 3 * one) <= DAMAGE_TOL
        _report(checks, f"{section} damage per shot", ok, f"one={one} three={three}")
    shot_clocks(checks, section, again=False, tag="tclock", bounded=section not in KERRIGAN_SINGLE)
    # Over: an expired clock keeps its last step below 0 (at the 0.1 s
    # period: -25, combat/20261127-105141), never a running value.
    checks.between(section, "t4000", "ButtonCdMs", -62, 0)
    checks.between(section, "t4000", "CooldownMs", -62, 0)
    _still(checks, section, "t0000", "t8000")


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:

    checks.eq("meta", "", "done", 1)

    # Mouse clicks are not asserted (operator 2026-12-05). Group keys sends
    # its own clicks (key_combo): raw only.
    sent = expected_clicks(selected_group())
    print(f"done raw RealClicks={checks.value('done', 'tend', 'RealClicks')} (host sent {sent})")

    # R-PNC-47: defaults. R-PNC-48: the buttons show them.
    checks.false("startup", "t0000", "Auto")
    checks.eq("startup", "t0000", "Stand", 1)
    checks.eq("startup", "t0000", "Root", 1)
    checks.true("startup", "t0000", "AttackBtnSingle")
    checks.true("startup", "t0000", "ChaseBtnStand")
    _buttons_match(checks, data)

    group = selected_group()
    print(f"group: {group}")
    for name in GROUPS:
        if group in ("all", name):
            GROUP_CHECKS[name](checks)


def _check_idle(checks: Checks) -> None:
    # R-PNC-41: single never acquires.
    checks.true("single_idle", "t0000", "InRange")
    checks.false("single_idle", "tend", "AttackOrder")
    _no_damage(checks, "single_idle", "t0000", "tend")
    _shots(checks, "single_idle", "t0000", "tend", 0)
    _still(checks, "single_idle", "t0000", "tend")

    # R-PNC-41, R-PNC-15: no retaliation; the attacker is the UI target.
    # The UI target is set by the engine attacked event, so it proves the hit.
    checks.false("single_attacked", "tend", "AttackOrder")
    checks.false("single_attacked", "tend", "SinglePending")
    _no_damage(checks, "single_attacked", "t0000", "tend")
    _shots(checks, "single_attacked", "t0000", "tend", 0)
    checks.true("single_attacked", "tend", "TargetEnemy")
    _still(checks, "single_attacked", "t0000", "tend")


def _check_single(checks: Checks) -> None:
    checks.true("single_shot", "t0000", "HeroIsTosh")
    # R-PNC-21, R-PNC-46: one shot per command; the button cooldown runs.
    # The button cooldown is set by data on each shot. Its clock overlay is an
    # operator check.
    _single_shots(checks, "single_shot")

    # R-PNC-24: stand, out of range.
    checks.false("single_out_stand", "t0000", "InRange")
    checks.false("single_out_stand", "tend", "AttackOrder")
    checks.true("single_out_stand", "tend", "TargetEnemy")
    _no_damage(checks, "single_out_stand", "t0000", "tend")
    _still(checks, "single_out_stand", "t0000", "tend")
    # The Out of range floater is off (2026-11-17): none is created.
    checks.eq("single_out_stand", "tend", "PncRangeFloat", checks.value("single_out_stand", "t0000", "PncRangeFloat"))

    # R-PNC-23 with single: walk in, one shot, idle.
    checks.decrease("single_out_move", "t0000", "t5000", "Distance")
    _shots(checks, "single_out_move", "t0000", "t5000", 1)
    _shots(checks, "single_out_move", "t5000", "tend", 0)
    checks.false("single_out_move", "tend", "AttackOrder")

    _single_burst(checks, "single_burst")


def _single_burst(checks: Checks, section: str) -> None:
    """R-PNC-21: every one of the commands in a row gives exactly one shot."""
    checks.raw(section, "", ("perCommand",))  # shots per command
    checks.eq(section, "", "commands", BURST_COMMANDS)
    checks.eq(section, "", "doubles", 0)
    checks.eq(section, "", "none", 0)
    commands = checks.whole(section, "", "commands")
    if commands is not None:
        checks.raw(section, "", [f"c{100 + index}" for index in range(commands)])
        _shots(checks, section, "t0000", "tend", commands)
    # Negative: no shot without a command, and no order left.
    _shots(checks, section, "tend", "tlate", 0)
    checks.false(section, "tend", "AttackOrder")
    checks.false(section, "tlate", "AttackOrder")
    _still(checks, section, "t0000", "tlate")


def _check_auto(checks: Checks) -> None:
    # R-PNC-22: auto repeats a commanded attack.
    repeat = _delta(checks, "auto_click", "t0000", "tend", "Shots")
    _report(checks, "auto_click repeats", repeat is not None and repeat >= AUTO_REPEATS, f"shots={repeat}")
    checks.true("auto_click", "tend", "TargetEnemy")
    _button_after_shot(checks, "auto_click")

    # R-PNC-40, R-PNC-51: auto, stand.
    checks.damage("auto_stand_in", "t0000", "tend")
    _still(checks, "auto_stand_in", "t0000", "tend")
    _button_after_shot(checks, "auto_stand_in")
    checks.false("auto_stand_out", "t0000", "InRange")
    _no_damage(checks, "auto_stand_out", "t0000", "tend")
    _still(checks, "auto_stand_out", "t0000", "tend")

    # R-PNC-52: auto, move.
    checks.false("auto_move_near", "t0000", "InRange")
    checks.decrease("auto_move_near", "t0000", "tend", "Distance")
    checks.damage("auto_move_near", "t0000", "tend")
    far = _delta(checks, "auto_move_far", "t0000", "tend", "Distance")
    print(f"auto_move_far distance delta (info, engine scan range): {far}")

    # R-PNC-43: the toggle ability switches to single and stops the attack.
    checks.true("auto_to_single", "t0000", "Auto")
    checks.false("auto_to_single", "t0000", "AttackBtnSingle")
    checks.true("auto_to_single", "t1000", "AttackBtnSingle")
    checks.false("auto_to_single", "tback", "AttackBtnSingle")
    checks.false("auto_to_single", "t1000", "Auto")
    checks.false("auto_to_single", "t1000", "AttackOrder")
    _shots(checks, "auto_to_single", "t1000", "tend", 0)
    print(
        "auto_to_single raw: endSeenTicks="
        f"{checks.value('auto_to_single', '', 'endSeenTicks')}"
        f" endOrderCount={checks.value('auto_to_single', '', 'endOrderCount')}"
    )
    checks.true("auto_to_single", "tback", "Auto")


def _check_cancel(checks: Checks) -> None:
    # R-PNC-30: cancel.
    checks.true("cancel", "t0000", "AttackOrder")
    checks.true("cancel", "t0000", "TargetEnemy")
    checks.false("cancel", "tend", "AttackOrder")
    checks.true("cancel", "tend", "TargetNone")
    checks.false("cancel", "tend", "SinglePending")
    _no_damage(checks, "cancel", "t0000", "tend")

    # R-PNC-25, R-PNC-27, R-PNC-28: right click on the ground.
    checks.true("ground_move", "t0000", "TargetEnemy")
    checks.true("ground_move", "tend", "TargetNone")
    checks.displacement("ground_move", "t0000", "tend")
    checks.true("ground_stand", "tend", "TargetNone")
    _still(checks, "ground_stand", "t0000", "tend")


def _check_wasd(checks: Checks) -> None:
    # R-PNC-53: WASD moves in stand; the root returns on release.
    checks.eq("wasd_stand", "t0000", "Root", 1)
    checks.displacement("wasd_stand", "t0000", "tend")
    checks.eq("wasd_stand", "tend", "Root", 1)

    # R-PNC-54: the engine fires while WASD moves the hero.
    checks.displacement("move_fire_auto", "t0000", "tend")
    checks.damage("move_fire_auto", "t0000", "tend")
    checks.displacement("move_fire_single", "t0000", "tend")
    _no_damage(checks, "move_fire_single", "t0000", "tend")


def _check_button(checks: Checks) -> None:
    # Three button presses: weapon_button, button_ring, button_start.
    checks.eq("done", "tend", "StatusExecs", 3)
    # R-PNC-45, R-PNC-46: Weapon Attack button.
    _shots(checks, "weapon_button", "t0000", "tend", 1)
    checks.damage("weapon_button", "t0000", "tend")
    shot_clocks(checks, "weapon_button", again=False, tag="tclock")
    # Over: below 0 by less than one loop (combat/20261127-105419: -25, -50).
    checks.between("weapon_button", "tend", "ButtonCdMs", -62, 0)
    checks.between("weapon_button", "tend", "CooldownMs", -62, 0)
    checks.false("weapon_button", "tend", "AttackOrder")
    _check_button_ring(checks)
    _check_button_start(checks)


def _check_button_start(checks: Checks) -> None:
    """The ring starts full at attack start (operator 2026-12-10). Set at the
    shot's impact it read 37 of Tosh's 150 ms (run combat/20261210-080921)."""
    s = "button_start"
    checks.raw(s, "", ("ringMaxMs", "ringMaxLoop", "shots", "periodMs"))
    checks.raw(s, "", tuple(f"l{i}RingMs" for i in range(16)))
    checks.eq(s, "", "shots", 1)
    period = checks.num(s, "", "periodMs")
    ring = checks.num(s, "", "ringMaxMs")
    # Read once a loop: the start can fall up to one loop before the read.
    full = period is not None and ring is not None and period - RING_SLACK_MS <= ring <= period + RING_SLACK_MS
    checks.report(s, "ring starts full", full, f"ringMaxMs={ring} periodMs={period} slack={RING_SLACK_MS}")
    # Negative: not the impact-time value of the run before.
    checks.gt(s, "", "ringMaxMs", IMPACT_RING_MS)


def _check_button_ring(checks: Checks) -> None:
    """The ring is the real cooldown (operator 2026-12-10): Kerrigan's Psi
    Blast under the ATTACKSPEED buff (x1.5); the old fixed ring was 1 s."""
    s = "button_ring"
    reads = ("r0000", "r0500", "r1000", "r2500")
    raw: tuple[str, ...] = ("RingMs", "LeftMs", "AttackCdMs", "Weapons", "W1Ms", "P1Ms", "W1Name", "W1CatPeriod")
    raw = (*raw, "W2Ms", "P2Ms", "W2Name", "W2CatPeriod", "CmdCd")
    checks.raw("weapon_button", "r0000", raw)
    for tag in ("p0", "padd", "pneg", "ploop"):
        checks.raw("button_probe", tag, raw)
    checks.raw(s, "tclock", ("ShotSeen", "EarlyBtnMs", "EarlyLeftMs", "EarlyCdMs"))
    for tag in reads:
        checks.raw(s, tag, raw)
    checks.true(s, "tclock", "ShotSeen")
    ring_matches(checks, s, "tclock", "EarlyBtnMs", "EarlyLeftMs")
    for tag in reads:
        ring_matches(checks, s, tag, "RingMs", "LeftMs")
    checks.eq(s, "", "speedBuff", 1)
    checks.gt(s, "r0000", "RingMs", 0)
    checks.true(s, "r0000", "CmdCd")
    # Negative: not the old fixed 1 s ring, which read 500 here.
    checks.at_most(s, "r0500", "RingMs", OLD_RING_AT_500_MS - RING_SLACK_MS)
    # Negative: long after the period, no ring is left.
    checks.at_most(s, "r2500", "RingMs", 0)


def _check_switch(checks: Checks) -> None:
    # R-PNC-44: hero switch keeps both toggles.
    checks.false("switch_single_stand", "tend", "Auto")
    checks.eq("switch_single_stand", "tend", "Stand", 1)
    checks.false("switch_single_stand", "tend", "HeroIsTosh")
    checks.true("switch_single_stand", "tend", "AttackBtnSingle")
    checks.true("switch_single_stand", "tend", "ChaseBtnStand")
    checks.false("switch_auto_move", "tend", "HeroIsTosh")
    checks.true("switch_auto_move", "tend", "Auto")
    checks.eq("switch_auto_move", "tend", "Stand", 0)
    checks.false("switch_auto_move", "tend", "AttackBtnSingle")
    checks.false("switch_auto_move", "tend", "ChaseBtnStand")


def _check_kerrigan(checks: Checks) -> None:
    checks.false("psi_close_single", "t0000", "HeroIsTosh")
    # One full shot per command; Psi Blast also up close (operator
    # 2026-11-22: not the talons), with damage.
    _single_shots(checks, "psi_close_single")
    check_weapons(checks, "psi_close_single", 3)
    _single_shots(checks, "psiblast_single")
    check_weapons(checks, "psiblast_single", 3)
    _button_after_shot(checks, "psi_close_auto")
    check_weapons(checks, "psi_close_auto", 0, auto=True)
    check_breath(checks)


GROUP_CHECKS = {
    "idle": _check_idle,
    "single": _check_single,
    "auto": _check_auto,
    "cancel": _check_cancel,
    "wasd": _check_wasd,
    "keys": check_keys,
    "hold": check_hold,
    "button": _check_button,
    "switch": _check_switch,
    "pose": check_combat_pose,
    "kerrigan": _check_kerrigan,
    "psiprobe": check_psi_probe,
    "talons": check_talons,
    "psiwatch": check_psi_watch,
    "camheight": check_camheight,
    "camclamp": check_camclamp,
    "skillstuck": check_skill_stuck,
    "mark": check_mark,
    "jitter": check_jitter,
}


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="combat",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("combat"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["combat"],
        ready_section="meta",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
