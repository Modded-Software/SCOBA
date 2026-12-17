"""Bullet time profile (REQ-BULLET-TIME): real ` presses from the host.

One press: the game speed ramps to Slower over 1.5 real seconds and the
vinyl swoosh plays. The next press ramps back to Normal with the reversed
vinyl swoosh. Harness: testkit/galaxy/bullet/bullettime.galaxy. The sound
itself is an operator check.
"""

from __future__ import annotations

import itertools
import os
import re
import time
from pathlib import Path

import workpaths
from project_root import project_root
from testkit import input_driver
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.profiles.bank_checks import _report
from testkit.profiles.bullettime.dof import check_dof
from testkit.profiles.crushtest_sway import angle_gap, forward_of
from testkit.profiles.registry import PROFILE_BANKS, profile_output
from testkit.runner import TestContext, TestRunSpec

ROOT = project_root()
TAP_S = 0.12
RAMP_S = 3.0
RAMP_MS = (1200, 2000)
SLOWER = 0
FASTER = 2
ON_LOG = "2 1 1 0 "
OFF_LOG = "0 1 1 2 "


def _tap(key: str) -> None:
    input_driver.key_edge(key, True)
    try:
        time.sleep(TAP_S)
    finally:
        input_driver.key_edge(key, False)


GROUPS = ("bt", "trail", "sound", "ramp", "dof")


class UnknownGroup(SystemExit):
    def __init__(self, group: str) -> None:
        super().__init__(f"bullettime: unknown group {group}; groups: {', '.join(GROUPS)}")


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def _runs(group: str) -> bool:
    return selected_group() in ("all", group)


def on_ready(ctx: TestContext, data: BankData) -> None:
    if data.get("bt_start", {}).get("waiting") != 1:
        return
    # Group trail takes no host input.
    if not _runs("bt"):
        return
    input_driver.focus()
    time.sleep(0.3)
    _tap("grave")
    # The harness measures the slowdown for 1 s after the bt_on snap.
    time.sleep(4.5)
    _tap("grave")
    # After the harness snaps bt_first: the second round.
    time.sleep(3.5)
    _tap("grave")
    time.sleep(RAMP_S)
    _tap("grave")
    time.sleep(RAMP_S)


def _ramp_ms(checks: Checks, s: str) -> None:
    got = checks.num(s, "t", "RampMs")
    _report(checks, f"{s} ramp takes 1.5 s", got is not None and RAMP_MS[0] <= got <= RAMP_MS[1], f"ms={got}")


def check_on(checks: Checks) -> None:
    s = "bt_on"
    checks.raw(s, "t", ("Speed", "SpeedLog", "On", "Presses", "TogglesOn", "VinylOn", "RampMs"))
    checks.true(s, "t", "On")
    checks.eq(s, "t", "Speed", SLOWER)
    checks.eq(s, "t", "Presses", 1)
    checks.eq(s, "t", "TogglesOn", 1)
    checks.eq(s, "t", "VinylOn", 1)
    checks.eq(s, "t", "SpeedLog", ON_LOG)
    checks.true(s, "t", "Locked")
    _ramp_ms(checks, s)
    # The engine really slows: 0.6 s of game time in 1 s of real time.
    checks.raw(s, "t", ("GameMs", "RealMs", "Locked"))
    checks.between(s, "t", "GameMs", 450, 750)
    checks.between(s, "t", "RealMs", 850, 1250)


def check_first(checks: Checks) -> None:
    s = "bt_first"
    checks.raw(s, "t", ("Speed", "SpeedLog", "On", "Presses", "TogglesOff", "VinylOff", "RampMs"))
    checks.false(s, "t", "On")
    checks.eq(s, "t", "Speed", FASTER)
    checks.eq(s, "t", "Presses", 2)
    checks.eq(s, "t", "TogglesOff", 1)
    checks.eq(s, "t", "VinylOff", 1)
    checks.eq(s, "t", "SpeedLog", OFF_LOG)
    _ramp_ms(checks, s)


def check_again(checks: Checks) -> None:
    s = "bt_again"
    checks.raw(s, "t", ("Speed", "On", "Presses", "TogglesOn", "TogglesOff", "VinylOn", "VinylOff"))
    checks.eq(s, "t", "TogglesOn", 2)
    checks.eq(s, "t", "TogglesOff", 2)
    checks.eq(s, "t", "VinylOn", 2)
    checks.eq(s, "t", "VinylOff", 2)
    checks.eq(s, "t", "Presses", 4)
    checks.false(s, "t", "On")
    checks.eq(s, "t", "Speed", FASTER)
    # Back at Normal: 1.0 s of game time in 1 s of real time.
    checks.raw(s, "t", ("GameMs", "RealMs", "Locked"))
    checks.between(s, "t", "GameMs", 800, 1150)
    checks.between(s, "t", "RealMs", 850, 1250)
    checks.true(s, "t", "Locked")


TRAIL_KEYS = ("Bt", "Made", "Alive", "Moved100", "BtOn")
# Two copies per step (operator 2026-12-16): Tosh's walk cycle 0.667 s, two
# steps a cycle, so a mark each 0.167 s, about 6 in a 1 s walk. One per
# step made 3; the dash rate (0.02 s) made 50.
TRAIL_WALK = (5, 8)
# Alive at once: 0.3 s of life, a copy each 0.167 s: two, three at a
# loop's overlap.
TRAIL_ALIVE = (0, 3)
# Walk phase x 1000 of the marks: the stride flight frames (core/jump
# c_JUMP_GAIT_FLIGHT 0.05, two strides a cycle) and the points half way
# between. A copy is made the loop the phase crosses one: at most one
# loop's advance past it (0.0625 s of a 0.667 s cycle: 94, 120 with slack).
STRIDE_MARKS = (50, 300, 550, 800)
STRIDE_SLACK = 120


def _past_mark(phase: int) -> int:
    """How far past the nearest stride mark the phase is, x 1000."""
    return min((phase - mark) % 1000 for mark in STRIDE_MARKS)


def _steps_on_stride(checks: Checks, s: str) -> None:
    """Each copy was made just past a mark: a stride flight frame or half way."""
    raw = checks.text(s, "walk", "GaitLog")
    phases = [int(x) for x in (raw or "").split()]
    late = [p for p in phases if _past_mark(p) > STRIDE_SLACK]
    ok = bool(phases) and not late
    _report(checks, f"{s} each copy on a step", ok, f"phases={phases} late={late}")


WALKED100 = 50  # the walk really moved the hero, x 100
FACE_SAMPLES = 3  # c_BT_FACE_SAMPLES
FACE_SLACK = 10.0  # degrees between a copy and the hero as drawn
FACE_AWAY = 30.0  # degrees the walk must face from 0 for the check to count
# Operator 2026-12-16: a bullet time copy is born at 0, rises to 0.4 and fades
# back to 0. Opacity samples of the first copy, one a game loop.
OPACITY_SAMPLES = 8  # c_BT_OPACITY_SAMPLES
OPACITY_RE = re.compile(r"Opacity\[\s*(-?[\d.]+)\]")
COPY_RE = re.compile(r"CActorModel\[ScobaDashGhost\]")
BIRTH_MAX = 0.5  # the first sample, in the loop it was made
PEAK = 0.4  # c_DASH_GHOST_PEAK (operator 2026-12-16: max 40%)
PEAK_GAP = 0.05  # the highest sample within this of PEAK
FADE_DROP = 0.15  # a later sample this far under the peak, or the copy gone


def opacity_of(text: str) -> float | None:
    """A live copy's opacity; None when the copy is gone (no text). The
    engine writes no Opacity field at full opacity (run 20261216-130157:
    a live copy between 0.80 and 0.46 had none), so a live copy without
    it is 1."""
    if not COPY_RE.search(text):
        return None
    found = OPACITY_RE.search(text)
    return float(found.group(1)) if found else 1.0


def check_opacity(checks: Checks) -> None:
    s = "bt_opacity"
    keys = [f"op{i}" for i in range(OPACITY_SAMPLES)]
    checks.raw(s, "", keys)
    seen = [opacity_of(checks.text(s, "", k) or "") for k in keys]
    alive = [v for v in seen if v is not None]
    detail = f"opacity={seen}"
    _report(checks, f"{s} born near 0", bool(alive) and seen[0] is not None and seen[0] <= BIRTH_MAX, detail)
    peak = max(alive) if alive else None
    at = seen.index(peak) if peak is not None else -1
    near = peak is not None and abs(peak - PEAK) <= PEAK_GAP
    _report(checks, f"{s} rises to about {PEAK}, never above", near and at > 0, detail)
    after = seen[at + 1 :] if at >= 0 else []
    fades = any(v is None or (peak is not None and v <= peak - FADE_DROP) for v in after)
    _report(checks, f"{s} fades after the peak", bool(after) and fades, detail)


# Operator 2026-12-16: the trail fades in and out with the toggle's ramp.
# The cap (the most opacity a copy can reach) x 100 runs 0 to 100 on, 100 to
# 0 off, over the 1.5 s real ramp. Group `ramp`.
RAMP_KEYS = ("Caps", "CapLog", "Bt", "Moved100", "FirstCap", *(f"op{i}" for i in range(6)))
RAMP_EDGE = 15  # the first loop's cap off its start (x 100)
RAMP_FULL = 99  # the cap at the ramp's end (x 100)
RAMP_FIRST_MAX = 50  # the first copy on the way in is capped under half (x 100)
RAMP_COPIES_MIN = 3
RAMP_ZERO_LOOPS = 3  # loops walked with the cap at 0 (off)
CAP_OPACITY_GAP = 0.15  # the first copy's highest opacity off its cap


def cap_log(log: str) -> list[tuple[int, int]]:
    """(cap x 100, copies made so far) per loop from the `CapLog` key."""
    return [(int(a), int(b)) for a, b in (part.split(":") for part in log.split())]


def ints(text: str) -> list[int]:
    return [int(v) for v in text.split()]


def _monotone(values: list[int], rising: bool) -> bool:
    pairs = list(itertools.pairwise(values))
    return all(b >= a for a, b in pairs) if rising else all(b <= a for a, b in pairs)


def _first_copy_peak(checks: Checks, s: str, t: str) -> float | None:
    seen = [opacity_of(checks.text(s, t, f"op{i}") or "") for i in range(6)]
    alive = [v for v in seen if v is not None]
    return max(alive) if alive else None


def _check_ramp_way(checks: Checks, s: str, t: str, rising: bool) -> None:
    checks.raw(s, t, RAMP_KEYS)
    log = cap_log(checks.text(s, t, "CapLog") or "")
    caps = [c for c, _ in log]
    start, end = (0, 100) if rising else (100, 0)
    detail = f"caps={caps}"
    checks.report(s, f"{t} cap starts near {start}", bool(caps) and abs(caps[0] - start) <= RAMP_EDGE, detail)
    checks.report(s, f"{t} cap moves one way", _monotone(caps, rising), detail)
    reached = bool(caps) and (caps[-1] >= RAMP_FULL if rising else caps[-1] == 0)
    checks.report(s, f"{t} cap reaches {end}", reached, detail)
    made = ints(checks.text(s, t, "Caps") or "")
    checks.report(s, f"{t} copies made", len(made) >= RAMP_COPIES_MIN, f"copy caps={made}")
    checks.report(s, f"{t} copy caps follow the ramp", _monotone(made, rising), f"copy caps={made}")
    first = checks.num(s, t, "FirstCap")
    peak = _first_copy_peak(checks, s, t)
    detail = f"first cap={first} highest opacity={peak}"
    ok = first is not None and peak is not None and abs(peak - PEAK * first / 100.0) <= CAP_OPACITY_GAP
    checks.report(s, f"{t} first copy's opacity tops out at its cap", ok, detail)
    checks.gt(s, t, "Moved100", 100)
    if rising:
        checks.report(s, "on first copy capped low", first is not None and first < RAMP_FIRST_MAX, f"first cap={first}")
        return
    # Negative: no copy once the cap is 0, while he walks on.
    zero = next((i for i, (c, _) in enumerate(log) if c == 0), None)
    after = log[zero:] if zero is not None else []
    none_after = len(after) >= RAMP_ZERO_LOOPS and after[0][1] == after[-1][1]
    checks.report(s, "off no copy once the cap is 0", none_after, f"from loop {zero}: {after[:1]} -> {after[-1:]}")


def check_ramp(checks: Checks) -> None:
    s = "bt_ramp"
    checks.true(s, "", "openFound")
    _check_ramp_way(checks, s, "on", True)
    _check_ramp_way(checks, s, "off", False)


# Operator 2026-12-16 (R-BT-6): the shot and reload sound at each game
# speed: the stock one at Normal, the slowed copy at Slow (P80) and Slower (P60).
SOUND_SPEEDS = (("bs_normal", 2, ""), ("bs_slow", 1, "P80"), ("bs_slower", 0, "P60"))
SOUND_KEYS = ("speed", "shot", "effects", "shotSound", "shotSounds", "shotData")
RELOAD_KEYS = ("reloading", "reloadSound", "reloadSounds", "reloadData")
# Operator 2026-12-16: a 3D sound is heard from the camera target, the aim
# point when aiming, so the shooter heard his own shot and reload where he
# pointed. The shooter gets the 2D copy (<sound>Seat); the other seats the
# 3D sound on the hero. Where it is heard stays an operator check.
WHO_PARTS = ("Seat", "SeatData", "SeatMode", "Others", "OthersMode", "OthersN", "Volume")
WHO_KEYS = tuple(f"{kind}{k}" for kind in ("shot", "reload") for k in WHO_PARTS)
OTHER_SEATS_MIN = 1  # the other seats: every player but the shooter
# Operator 2026-12-16: the trigger shot plays at 60% volume; the reload
# stays at 100%.
VOLUME = {"shot": 60.0, "reload": 100.0}
VOLUME_TOL = 0.5


def _check_who(checks: Checks, s: str, kind: str, want: str) -> None:
    """The shooter hears the speed's 2D copy; the others its 3D sound."""
    checks.eq(s, "", f"{kind}Seat", want + "Seat")
    checks.true(s, "", f"{kind}SeatData")
    two_d = checks.text(s, "", "mode2D")
    seat, other = checks.text(s, "", f"{kind}SeatMode"), checks.text(s, "", f"{kind}OthersMode")
    detail = f"seat={seat!r} others={other!r} 2D={two_d!r}"
    checks.report(s, f"{kind} shooter's copy is 2D", bool(two_d) and seat == two_d, detail)
    checks.eq(s, "", f"{kind}Others", want)
    # Negative: the other seats do not get the 2D copy.
    checks.report(s, f"{kind} others' sound is not 2D", other is not None and other != two_d, detail)
    checks.gt(s, "", f"{kind}OthersN", OTHER_SEATS_MIN - 1)
    # The shot at 60; negative: the reload is not lowered with it.
    checks.between(s, "", f"{kind}Volume", VOLUME[kind] - VOLUME_TOL, VOLUME[kind] + VOLUME_TOL)


def check_sound(checks: Checks) -> None:
    """Each real shot plays one shot sound, the copy of the game speed; each
    reload one reload sound, the same. Negative: no slowed copy at Normal."""
    for s, speed, suffix in SOUND_SPEEDS:
        checks.raw(s, "", SOUND_KEYS + RELOAD_KEYS + WHO_KEYS + ("mode2D",))
        _check_who(checks, s, "shot", f"ScobaToshShot{suffix}")
        _check_who(checks, s, "reload", f"ScobaReload{suffix}")
        checks.eq(s, "", "speed", speed)
        checks.true(s, "", "shot")
        effects = checks.num(s, "", "effects")
        checks.eq(s, "", "shotSounds", effects if effects is not None else -1)
        checks.eq(s, "", "shotSound", "ScobaToshShot" + suffix)
        checks.true(s, "", "shotData")
        checks.true(s, "", "reloading")
        checks.eq(s, "", "reloadSounds", 1)
        checks.eq(s, "", "reloadSound", "ScobaReload" + suffix)
        checks.true(s, "", "reloadData")


def check_face(checks: Checks) -> None:
    """Operator 2026-12-16: the copies face the way Tosh faces. The copy's
    forward angle read from its actor text (R.F) the loop it was made,
    against the unit facing then. The walk faces 90, not 0, so a copy left
    at the default 0 fails."""
    s = "bt_face"
    for i in range(FACE_SAMPLES):
        k = f"f{i}"
        checks.raw(s, "", (f"{k}Ghost", f"{k}Hero", f"{k}Facing"))
        ghost = forward_of(checks.text(s, "", f"{k}Ghost") or "")
        # The unit actor's text has no R.F (run 20261216-120120): the unit
        # facing is the way the hero is drawn.
        facing = checks.num(s, "", f"{k}Facing")
        gap = None if ghost is None or facing is None else angle_gap(ghost, facing)
        detail = f"ghost={ghost} facing={facing}"
        _report(checks, f"{s} {k} copy faces as the hero", gap is not None and gap <= FACE_SLACK, detail)
        # A facing near 0 proves nothing: the copy's default is 0.
        away = facing is not None and angle_gap(facing, 0.0) > FACE_AWAY
        _report(checks, f"{s} {k} facing away from the default", away, f"facing={facing}")


def check_trail(checks: Checks) -> None:
    """Operator 2026-12-16: bullet time leaves the dash's copies, one per
    step of Tosh's walk."""
    s = "bt_trail"
    for tag in ("on0", "walk", "stand0", "stand", "off0", "off", "kerr0", "kerr"):
        checks.raw(s, tag, TRAIL_KEYS)
    checks.raw(s, "", ("openFound",))
    checks.true(s, "", "openFound")
    checks.true(s, "on0", "BtOn")
    checks.gt(s, "walk", "Moved100", WALKED100)
    on0, walk = checks.num(s, "on0", "Bt"), checks.num(s, "walk", "Bt")
    made = None if on0 is None or walk is None else walk - on0
    ok = made is not None and TRAIL_WALK[0] <= made <= TRAIL_WALK[1]
    _report(checks, f"{s} walk copies two per step", ok, f"made={made}")
    _steps_on_stride(checks, s)
    checks.between(s, "walk", "Alive", TRAIL_ALIVE[0], TRAIL_ALIVE[1])
    # Negative: a standing hero leaves none, and the walk's copies are gone.
    checks.lt(s, "stand", "Moved100", 5)
    a, b = checks.num(s, "stand0", "Bt"), checks.num(s, "stand", "Bt")
    _report(checks, f"{s} no copy while standing", a is not None and a == b, f"{a} -> {b}")
    checks.eq(s, "stand", "Alive", 0)
    # Negative: bullet time off, a walk leaves none.
    checks.false(s, "off", "BtOn")
    checks.gt(s, "off", "Moved100", WALKED100)
    a, b = checks.num(s, "off0", "Made"), checks.num(s, "off", "Made")
    _report(checks, f"{s} no copy with bullet time off", a is not None and a == b, f"{a} -> {b}")
    # Negative: Kerrigan walks under bullet time, no copy (Tosh's model).
    checks.raw(s, "", ("kerrType",))
    checks.true(s, "kerr", "BtOn")
    checks.gt(s, "kerr", "Moved100", WALKED100)
    a, b = checks.num(s, "kerr0", "Made"), checks.num(s, "kerr", "Made")
    _report(checks, f"{s} no copy on Kerrigan", a is not None and a == b, f"{a} -> {b}")


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="bullettime",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("bullettime"),
        bank_names=PROFILE_BANKS["bullettime"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "bullet" / "bullettime.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "bullet" / "bullettime_dof.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/bullettime/common",
            "scripts/test/bullettime/bullettime",
            "scripts/test/bullettime/bullettime_dof",
        ),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_BtTest_Init();"),
    )


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    if _runs("bt"):
        check_on(checks)
        check_first(checks)
        check_again(checks)
    if _runs("trail"):
        check_trail(checks)
        check_face(checks)
        check_opacity(checks)
    if _runs("sound"):
        check_sound(checks)
    if _runs("ramp"):
        check_ramp(checks)
    if _runs("dof"):
        check_dof(checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="bullettime",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("bullettime"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["bullettime"],
        ready_section="bt_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
