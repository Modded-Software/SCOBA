"""Squad test profile (REQ-SQUAD). Unit-style scenarios over the squad rules."""

from __future__ import annotations

import time
from pathlib import Path

import workpaths
from project_root import project_root
from testkit import input_driver
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .bank_checks import _delta, _report
from .registry import PROFILE_BANKS, profile_output
from .tps_shot import RING_SLACK_MS, ring_matches

ROOT = project_root()


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="squad",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("squad"),
        bank_names=PROFILE_BANKS["squad"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "squad" / "squad.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "squad" / "squad_ui.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "squad" / "squad_walk.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/squad/common",
            "scripts/test/squad/squad",
            "scripts/test/squad/squad_ui",
            "scripts/test/squad/squad_walk",
        ),
        init_calls=("gt_SquadTest_Init();",),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    input_driver.focus()
    time.sleep(1.9)


SEATS = 6
OPEN_START = 2
# Camera arm match, in hundredths of a unit.
ARM_TOL_100 = 30
# The hero holds: it moves less than half a unit while a member is driven.
HOLD_MAX_100 = 50
# UnitWeaponPeriod reads game loops (run combat/20261210-080507).
WEAPON_LOOPS = 16


def _close(checks: Checks, where: tuple[str, str], keys: tuple[str, str], tol: int) -> None:
    a = checks.num(where[0], where[1], keys[0])
    b = checks.num(where[0], where[1], keys[1])
    ok = a is not None and b is not None and abs(a - b) <= tol
    _report(checks, f"{where[0]} {keys[0]}~{keys[1]}", ok, f"{keys[0]}={a} {keys[1]}={b} tol={tol}")


def _check_seats(checks: Checks) -> None:
    # join: two free seats, two hires, no ask.
    checks.eq("squad_join", "t0", "Count", 2)
    checks.eq("squad_join", "t0", "Joins", 2)
    checks.eq("squad_join", "t0", "Ask", 0)
    checks.eq("squad_join", "t0", "Open", 2)

    # replace: the third hire asks, then the picked seat benches the old.
    checks.eq("squad_replace", "ask", "Ask", 1)
    checks.eq("squad_replace", "t0", "Replaces", 1)
    checks.eq("squad_replace", "t0", "BenchCount", 1)
    checks.eq("squad_replace", "t0", "Ask", 0)
    checks.eq("squad_replace", "t0", "Count", 2)

    # seat buy: the next seat costs 1000/1000 and seats the pending hire.
    # Each locked seat shows its own price; four seats, four prices (R-SQUAD-3).
    prices = ("1000", "2500", "5000", "10000")
    tips = [checks.text("squad_price", "", f"Tip{i}") or "" for i in range(2, 6)]
    for i, (tip, price) in enumerate(zip(tips, prices, strict=True)):
        _report(checks, f"squad_price seat {i + 3} costs {price}", price in tip, tip[:160])
    distinct = len(set(tips))
    _report(checks, "squad_price a different price per seat", distinct == len(prices), f"{distinct} distinct")
    checks.eq("squad_unlock", "t0", "Unlocks", 1)
    checks.eq("squad_unlock", "t0", "Open", 3)
    checks.eq("squad_unlock", "t0", "LastMin", 1000)
    checks.eq("squad_unlock", "t0", "LastGas", 1000)
    checks.eq("squad_unlock", "t0", "Count", 3)

    # kick: a full bench asks, the picked slot frees and benches the waiter.
    checks.eq("squad_kick", "ask", "Ask", 2)
    checks.eq("squad_kick", "t0", "Kicks", 1)
    checks.eq("squad_kick", "t0", "Ask", 0)
    checks.eq("squad_kick", "t0", "BenchCount", 8)


def _check_buy(checks: Checks) -> None:
    # portraits: "+" on the four locked seats only, no icon on empty seats.
    for i in range(SEATS):
        locked = i >= OPEN_START
        (checks.true if locked else checks.false)("squad_buy", "t0", f"Plus{i}")
        checks.false("squad_buy", "t0", f"Icon{i}")
    checks.false("squad_buy", "t0", "BuyDlg")

    # buy: a locked click asks (ask 3) and shows the confirm dialog.
    checks.eq("squad_buy", "ask", "Ask", 3)
    checks.true("squad_buy", "ask", "BuyDlg")
    checks.eq("squad_buy", "ask", "Open", 2)
    # cancel: nothing paid, nothing opened (negative).
    checks.eq("squad_buy", "cancel", "Ask", 0)
    checks.false("squad_buy", "cancel", "BuyDlg")
    checks.eq("squad_buy", "cancel", "Open", 2)
    checks.eq("squad_buy", "cancel", "Unlocks", 0)
    checks.eq("squad_buy", "cancel", "Minerals", 5000)
    checks.eq("squad_buy", "cancel", "Gas", 5000)
    # buy: 1000/1000 paid, one seat opened, its "+" gone.
    checks.eq("squad_buy", "paid", "Open", 3)
    checks.eq("squad_buy", "paid", "Unlocks", 1)
    checks.eq("squad_buy", "paid", "Minerals", 4000)
    checks.eq("squad_buy", "paid", "Gas", 4000)
    checks.false("squad_buy", "paid", "Plus2")
    checks.true("squad_buy", "paid", "Plus3")
    checks.false("squad_buy", "paid", "BuyDlg")
    # poor: no minerals, no seat (negative); gas untouched.
    checks.eq("squad_buy", "poor", "Open", 3)
    checks.eq("squad_buy", "poor", "Unlocks", 1)
    checks.eq("squad_buy", "poor", "Gas", 4000)
    checks.eq("squad_buy", "poor", "Ask", 0)


WASD_RAW = (
    "Steps",
    "Held",
    "InputHeld",
    "StrafeActive",
    "Bound",
    "MoveOrder",
    "Orders",
    "MoveHidden",
    "MoveDisabled",
    "Stand",
    "Root",
    "Speed1000",
    "Limited",
    "HoldHidden",
    "StopHidden",
)


WALK_RAW = ("Yaw", "YawEnd", "Facing0", "Facing", "FacingRest", "Bearing", "Dist1000", "Fwd", "Back", "Strafe", "Aim")
WALK_MIN_1000 = 1500  # a Marine walks about 4.3 in 1.5 s; the floor is wide
WALK_TOL = 30.0  # degrees, for the travel bearing and the facing


def _angle_off(a: float, b: float) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


def _walk_dir(checks: Checks, tag: str, offset: float, faces: bool) -> None:
    """The travel bearing (and the facing) of one case within WALK_TOL of yaw + offset."""
    s = "squad_walk"
    yaw = checks.num(s, tag, "Yaw")
    bearing = checks.num(s, tag, "Bearing")
    facing = checks.num(s, tag, "Facing")
    checks.gt(s, tag, "Dist1000", WALK_MIN_1000)
    want = None if yaw is None else (yaw + offset) % 360.0
    off = None if want is None or bearing is None else _angle_off(bearing, want)
    name = f"{s} {tag} walks yaw{offset:+.0f}"
    _report(checks, name, off is not None and off <= WALK_TOL, f"want={want} got={bearing}")
    if not faces:
        return
    off = None if want is None or facing is None else _angle_off(facing, want)
    name = f"{s} {tag} faces yaw{offset:+.0f}"
    _report(checks, name, off is not None and off <= WALK_TOL, f"want={want} got={facing}")
    rest = checks.num(s, tag, "FacingRest")
    off = None if want is None or rest is None else _angle_off(rest, want)
    _report(checks, f"{s} {tag} keeps the facing", off is not None and off <= WALK_TOL, f"want={want} got={rest}")


def _check_walk(checks: Checks) -> None:
    # Driven member (R-SQUAD-11): the camera gives the frame, the unit faces
    # its walk. W along yaw, S toward the camera (yaw + 180), D right (yaw - 90).
    s = "squad_walk"
    for tag in ("w", "s", "d", "aims", "hero"):
        checks.raw(s, tag, WALK_RAW)
    _walk_dir(checks, "w", 0.0, True)
    _walk_dir(checks, "s", 180.0, True)
    _walk_dir(checks, "d", -90.0, True)
    # Aiming locks nothing: S still turns the unit to the camera.
    checks.true(s, "aims", "Aim")
    _walk_dir(checks, "aims", 180.0, True)
    # Negative: S is backward, never merged into forward. The aim case's
    # facing check above is the negative of the hero's strafe step (it
    # would face the camera yaw).
    for tag in ("s", "aims"):
        checks.true(s, tag, "Back")
        checks.false(s, tag, "Fwd")
    # The hero: S still walks back toward the camera (facing raw, mode as set).
    checks.true(s, "hero", "Back")
    _walk_dir(checks, "hero", 180.0, False)


def _check_control(checks: Checks) -> None:
    # control: limited TPS (no regular control), bound to the member, stop hidden.
    checks.true("squad_control", "t0", "Limited")
    checks.false("squad_control", "t0", "Regular")
    checks.true("squad_control", "t0", "Tps")
    checks.true("squad_control", "t0", "BoundIsMember0")
    checks.true("squad_control", "t0", "CamFollowsMember0")
    checks.true("squad_control", "t0", "StopHidden0")
    checks.eq("squad_control", "t0", "Controls", 1)
    # One direct-control body: the member. The hero holds, the camera leaves
    # it, and the old UI target (the member itself) is cleared (negatives).
    checks.true("squad_control", "t0", "MemberDirect")
    checks.false("squad_control", "t0", "HeroDirect")
    checks.eq("squad_control", "t0", "HeroOrders", 0)
    checks.false("squad_control", "t0", "CamFollowsHero")
    checks.true("squad_control", "t0", "TargetNull")
    checks.false("squad_control", "t0", "TargetIsMember0")
    _close(checks, ("squad_control", "t0"), ("CamDist100", "CamArm100"), ARM_TOL_100)

    _check_walk(checks)

    # wasd: W through the key path moves the driven member (R-SQUAD-15).
    # Marine speed 3.15 for 1.4 s is about 4.4; the floor 1.5 is wide.
    s = "squad_wasd"
    for tag in ("t0", "t1", "t2"):
        checks.raw(s, tag, WASD_RAW)
    checks.raw(s, "", ("DirectOk", "DirectMoved1000", "OffMoveHidden", "OffMoved1000"))
    checks.true(s, "t1", "Limited")
    checks.true(s, "t1", "Bound")
    checks.true(s, "t1", "Held")
    # Move is shown and carries the WASD order; Hold and Stop stay hidden.
    checks.false(s, "t1", "MoveHidden")
    checks.true(s, "t1", "MoveOrder")
    checks.true(s, "t1", "HoldHidden")
    checks.true(s, "t1", "StopHidden")
    checks.gt(s, "", "Moved1000", 1500)
    # Negative: released, it stands (0.5 s, at most 0.3 of drift).
    checks.lt(s, "", "StopDrift1000", 300)
    # Jump: refused on a driven member; no jump started (negative).
    checks.false(s, "", "JumpOk")
    checks.eq(s, "", "JumpStarts", 0)
    checks.true(s, "", "JumpPhaseNone")

    # restore: the hero is back, limited off, the member released.
    checks.false("squad_restore", "t0", "Limited")
    checks.false("squad_restore", "t0", "BoundIsMember0")
    checks.eq("squad_restore", "t0", "Restores", 1)
    checks.true("squad_restore", "t0", "HeroDirect")
    checks.false("squad_restore", "t0", "MemberDirect")
    checks.true("squad_restore", "t0", "CamFollowsHero")
    checks.false("squad_restore", "t0", "CamFollowsMember0")


def _check_camera(checks: Checks) -> None:
    # camera: the member walks under attack. Follow never lost, no refollow,
    # the hero holds, the attacker never becomes the UI target.
    checks.eq("squad_camera", "", "FollowLost", 0)
    # Refollows is raw data: the watchdog reacts to CameraGetTarget, which
    # reads (12, 8) after any arm change (squad_camread below).
    moved = checks.num("squad_camera", "", "HeroMoved100")
    _report(checks, "squad_camera hero holds", moved is not None and moved < HOLD_MAX_100, f"moved100={moved}")
    checks.true("squad_camera", "t0", "TargetNull")
    keeps = checks.num("squad_camera", "t0", "TargetKeeps")
    _report(checks, "squad_camera attacked", keeps is not None and keeps > 0, f"keeps={keeps}")
    checks.true("squad_camera", "t0", "Limited")
    checks.true("squad_camera", "t0", "CamFollowsMember0")
    checks.false("squad_camera", "t0", "CamFollowsHero")
    # Raw probe, banked: CamToMemberMax100 (CameraGetTarget does not track a
    # walking follow), MemberLife.

    # camread: raw. Off0 (hero, arm unchanged) is the reference; Off1 (hero,
    # arm changed) and Off2 (member control) show the engine reading.
    off0 = checks.num("squad_camread", "", "Off0")
    _report(checks, "squad_camread reference", off0 == 0, f"off0={off0}")


def _check_progress(checks: Checks) -> None:
    # attack: the controlled member holds an attack order on the target.
    # One attack on the target (R-SQUAD-9): the target loses life. The
    # order itself may be gone after the shot in Attack single (raw).
    checks.raw("squad_attack", "", ("t0AttackOrder0", "Single"))
    life0 = checks.num("squad_attack", "", "EnemyLife0")
    life1 = checks.num("squad_attack", "", "EnemyLife1")
    hurt = life0 is not None and life1 is not None and life1 < life0
    _report(checks, "squad_attack hurt the target", hurt, f"{life0}->{life1}")
    checks.true("squad_attack", "t0", "Limited")

    # level: two level-ups raise the life along the infantry build.
    checks.eq("squad_level", "t0", "Level0", 2)
    checks.eq("squad_level", "t0", "LevelUps", 2)
    base = checks.num("squad_level", "", "LifeBase")
    raised = checks.num("squad_level", "t0", "LifeMax0")
    ok = base is not None and raised is not None and raised > base
    _report(checks, "squad_level life raised", ok, f"base={base} raised={raised}")

    # revive: a dead member rebuilds, alive again, one revive.
    checks.true("squad_revive", "dead", "Member0Dead")
    checks.eq("squad_revive", "dead", "Deaths", 1)
    checks.false("squad_revive", "t0", "Member0Dead")
    checks.true("squad_revive", "t0", "Member0Valid")
    checks.eq("squad_revive", "t0", "Revives", 1)
    checks.eq("squad_revive", "t0", "Level0", 1)


def _check_button(checks: Checks) -> None:
    s = "squad_button"
    # The build gave the Marine the button (R-SQUAD-10); hidden by default.
    checks.true(s, "t0", "AHas")
    checks.true(s, "t0", "AHidden")
    checks.eq(s, "t0", "ADriven", 0)
    # Driven: shown, in place of the stock attack; Stop hidden.
    checks.eq(s, "driven", "ADriven", 1)
    checks.false(s, "driven", "AHidden")
    checks.true(s, "driven", "AAttackHidden")
    checks.true(s, "driven", "AStopHidden")
    # Negatives: an undriven Marine keeps it hidden; the hero's stays shown.
    for t in ("t0", "driven", "released"):
        checks.true(s, t, "BHas")
        checks.true(s, t, "BHidden")
        checks.false(s, t, "HeroHidden")
        checks.false(s, t, "HeroHasMember")
    # The requirement's Use half: refused undriven, taken driven.
    checks.raw(s, "", ("t0AMask", "drivenAMask", "releasedAMask"))
    # UnitIssueOrder's result says the order was queued; it says nothing of a run: raw only.
    checks.raw(s, "", ("t0AOrderOk", "t0BOrderOk", "drivenAOrderOk"))
    checks.eq(s, "t0", "AExec", 0)
    checks.eq(s, "pressed", "AExec", 1)
    for t in ("t0", "pressed", "released"):
        checks.eq(s, t, "BExec", 0)
    # A press: one member shot by the aim shot path (an attack order was
    # refused on a driven member: runs squad/20261210-042112, -081910).
    checks.eq(s, "pressed", "ButtonAttacks", 1)
    fired = _delta(checks, s, "driven", "pressed", "FireShots")
    _report(checks, f"{s} the press fired one shot", fired == 1, f"FireShots delta={fired}")
    life0 = checks.num(s, "", "EnemyLife0")
    life = checks.num(s, "later", "EnemyLife")
    hurt = life0 is not None and life is not None and life < life0
    _report(checks, f"{s} the press hurt the target", hurt, f"life0={life0} later={life}")
    # The ring: the Marine's real cooldown (operator 2026-12-10; it was the
    # button's own 1 s press cost). The press costs one loop.
    cd_keys = ("pressedButtonCdMs", "laterButtonCdMs", "later2ButtonCdMs", "pressedWeaponCdMs", "pressedExecCdMs")
    checks.raw(s, "", (*cd_keys, "pressedHeroAbilCdMs"))
    snap_raw = (
        "LeftMs",
        "PeriodMs",
        "WeaponCdMs",
        "StoredCdMs",
        "AAttackCdMs",
        "FireShots",
        "ButtonAttacks",
        "AttackOrder",
        "AOrders",
    )
    for t in ("driven", "pressed", "later", "later2", "far0", "far"):
        checks.raw(s, t, (*snap_raw, "BButtonCdMs", "BWeaponCdMs"))
        ring_matches(checks, s, t, "ButtonCdMs", "LeftMs")
        # Negative: the undriven Marine's button gets no ring.
        checks.at_most(s, t, "BButtonCdMs", 0)
    # No ring before the press. Below 0 is an expired clock's last step
    # (run squad/20261210-081910: -13), not a running ring.
    checks.at_most(s, "driven", "ButtonCdMs", 0)
    cd = checks.num(s, "pressed", "ButtonCdMs")
    loops = checks.num(s, "pressed", "PeriodMs")
    # UnitWeaponPeriod is in game loops: ms = loops x 1000 / 16.
    period = None if loops is None else loops / WEAPON_LOOPS
    runs = cd is not None and period is not None and 0 < cd <= period + RING_SLACK_MS
    _report(checks, f"{s} pressed the ring runs within the weapon period", runs, f"ButtonCdMs={cd} periodMs={period}")
    # Negative: a press while the weapon cools fires nothing.
    again = _delta(checks, s, "pressed", "later", "FireShots")
    _report(checks, f"{s} a press on cooldown fires nothing", again == 0, f"FireShots delta={again}")
    checks.eq(s, "later", "ButtonAttacks", 1)
    # Negative: out of range, no shot and no ring.
    far = _delta(checks, s, "far0", "far", "FireShots")
    _report(checks, f"{s} an out of range press fires nothing", far == 0, f"FireShots delta={far}")
    checks.at_most(s, "far", "ButtonCdMs", 0)
    # Released: hidden again, the stock buttons back.
    checks.eq(s, "released", "ADriven", 0)
    checks.true(s, "released", "AHidden")
    checks.false(s, "released", "AAttackHidden")
    checks.false(s, "released", "AStopHidden")


def _check_tips(checks: Checks) -> None:
    s = "squad_tip"
    for key in ("MemberName", "MemberLevel", "MemberKeys", "MemberStyled", "EmptyTitle"):
        checks.true(s, "", key)
    for key in ("LockedTitle", "LockedSeat", "LockedIcons", "LockedPrice"):
        checks.true(s, "", key)
    # The red line only when poor; the control line only while driven.
    checks.false(s, "", "RichWarn")
    checks.true(s, "", "PoorWarn")
    checks.false(s, "", "MemberControlIdle")
    checks.true(s, "", "MemberControlDriven")
    checks.false(s, "", "MemberControlBack")
    # Nothing changed for 1 s: no hover written (the write cost, run 20261206-190456).
    checks.eq(s, "", "IdleWrites", 0)
    # Seat transparency: no native reads it back. Operator check.


def _check_card(checks: Checks) -> None:
    s = "squad_card"
    checks.raw(s, "", ("t0HeroSingle", "t0CanAutoCast", "t0Refused", "standRefused", "autoCastChanges"))
    # The build gave the member the toggles; the hero has no member copy.
    for key in ("HasChase", "HasAutoToggle"):
        checks.true(s, "t0", key)
    checks.false(s, "t0", "HeroHasChase")
    # Undriven: the stock card, the member buttons hidden.
    for key in ("MoveHidden", "HoldHidden", "StopHidden", "AttackHidden", "ChaseShown"):
        checks.false(s, "t0", key)
    checks.true(s, "t0", "StatusHidden")
    # Driven: no Hold, Stop or Attack; Weapon Attack and Chase shown. Move
    # stays shown: a hidden command refuses WASD orders (run 20261206-221107).
    for key in ("HoldHidden", "StopHidden", "AttackHidden", "ChaseShown"):
        checks.true(s, "driven", key)
    checks.false(s, "driven", "MoveHidden")
    checks.false(s, "driven", "StatusHidden")
    # Attack starts single: autocast off (R-PNC-47).
    checks.false(s, "driven", "AutoCast")
    checks.eq(s, "driven", "Single", 1)
    # Chase Stand holds on a driven member: not undone as on a regular unit.
    checks.eq(s, "stand", "Stand", 1)
    refused0 = checks.num(s, "driven", "Refused")
    refused = checks.num(s, "stand", "Refused")
    _report(checks, f"{s} stand not refused", refused0 is not None and refused == refused0, f"{refused0}->{refused}")
    # Autocast on: Attack auto. Negative: the engine never casts the button.
    checks.true(s, "auto", "AutoCast")
    checks.eq(s, "auto", "Single", 0)
    exec0 = checks.num(s, "stand", "AExec")
    exec1 = checks.num(s, "auto", "AExec")
    _report(checks, f"{s} auto no engine cast", exec0 is not None and exec1 == exec0, f"{exec0}->{exec1}")
    checks.false(s, "single", "AutoCast")
    checks.eq(s, "single", "Single", 1)
    # Released: the stock card back, Chase back to Move, member buttons hidden.
    for key in ("MoveHidden", "HoldHidden", "StopHidden", "AttackHidden", "ChaseShown"):
        checks.false(s, "released", key)
    checks.true(s, "released", "StatusHidden")
    checks.eq(s, "released", "Stand", 0)
    # The hero: autocast on is auto; the script's single sets autocast off.
    checks.true(s, "heroauto", "HeroAutoCast")
    checks.eq(s, "heroauto", "HeroSingle", 0)
    checks.false(s, "herosingle", "HeroAutoCast")
    checks.eq(s, "herosingle", "HeroSingle", 1)
    h0 = checks.num(s, "released", "HeroExec")
    h1 = checks.num(s, "herosingle", "HeroExec")
    _report(checks, f"{s} hero no engine cast", h0 is not None and h1 == h0, f"{h0}->{h1}")


def _check_scene(checks: Checks) -> None:
    s = "squad_scene"
    checks.true(s, "t0", "Strip")
    checks.true(s, "scene", "Scene")
    checks.false(s, "scene", "Strip")
    checks.false(s, "scene", "BuyDlg")
    checks.false(s, "left", "Scene")
    checks.true(s, "left", "Strip")
    checks.true(s, "cine", "Cine")
    checks.false(s, "cine", "Strip")
    checks.false(s, "back", "Cine")
    checks.true(s, "back", "Strip")


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.eq("meta", "", "profile", "squad")
    _check_seats(checks)
    _check_buy(checks)
    _check_control(checks)
    _check_camera(checks)
    _check_progress(checks)
    _check_button(checks)
    _check_card(checks)
    _check_tips(checks)
    _check_scene(checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="squad",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("squad"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["squad"],
        ready_section="squad_join",
        ready_key="Ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
