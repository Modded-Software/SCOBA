"""Intro checks, groups `deploy` and `seats`: the deploy.

SPACE, the countdown, the drop's zoom, the pod fall and the touchdown of
seat 1; seat 2's own deploy while seat 1 stays in its loop. The drop itself
is checked as in the herodrop profile.
Harness: testkit/galaxy/intro/intro_deploy.galaxy, intro_seats.galaxy.
"""

from __future__ import annotations

from testkit.checks import Change, Checks
from testkit.profiles.herodrop import birth_follow
from testkit.profiles.herodrop_parts.herodrop_cycles import scene_on
from testkit.profiles.herodrop_parts.herodrop_land import check_start_state
from testkit.profiles.herodrop_parts.herodrop_zoom import (
    ARM_MAX_MS,
    PHASE_ARM,
    PHASE_ZOOM,
    PHASES,
    zoom_armed,
    zoom_follow,
)

from .intro_base import PHASE_FALL, STATE_DONE, STATE_DROP, STATE_LOOP
from .intro_base import report as _report

# R-INTRO-10: the pod births first (at most c_DROP_ARM_MAX), then the
# 0.35 s zoom; seen at loop resolution (operator 2026-11-20).
ZOOM_MAX_MS = ARM_MAX_MS + 400 + 1 * 63
COUNT_BEEPS = 3  # one beep on 3, 2 and 1 (operator 2026-11-20)
# The countdown: three numbers of 1 s each from SPACE to the zoom.
COUNT_MIN_MS = 2500
COUNT_MAX_MS = 4000


def check_deploy(checks: Checks) -> None:
    """SPACE to touchdown: countdown, zoom, fall, landed state."""
    s = "deploy"
    _deploy_countdown(checks, s)
    _deploy_fall(checks, s)
    for t in ("tland", "tafter"):
        _deploy_landed(checks, s, t)
    checks.eq(s, "tland", "Life", checks.value(s, "tland", "LifeMax"))
    # The toggle defaults: Attack single, Chase stand. Touchdown start state
    # (operator 2026-11-20): TPS, arm 1.0, pitch 0 (was Point & Click, 1.5).
    checks.eq(s, "tafter", "Single", 1)
    checks.eq(s, "tafter", "Stand", 1)
    check_start_state(checks, s, "tafter")
    # Both extra presses were seen and ignored.
    checks.rose(s, Change(key="SpaceIgnored", before="t0", after="tafter"), 1)


def _deploy_countdown(checks: Checks, s: str) -> None:
    """SPACE, the countdown beeps and the zoom start (R-INTRO-10)."""
    # Raw countdown samples: clock100/countAt100/shown/active/tickOn.
    print(f"{s} raw countRaw={checks.value(s, '', 'countRaw')}")
    # R-INTRO-10: SPACE starts the drop sequence; the prompt goes.
    checks.eq(s, "", "seenState", STATE_DROP)
    # The pod exists and births before the camera changes (2026-11-20).
    phase = checks.num(s, "tzoom", "Phase")
    _report(checks, f"{s} tzoom drop in ARM or the zoom", phase in (PHASE_ARM, PHASE_ZOOM), f"phase={phase}")
    checks.eq(s, "t0", "Phase", 0)  # negative: no drop in the loop
    zoom_armed(checks, s, go_loop=False)
    # The intro shot keeps the camera until the zoom; released after.
    checks.eq(s, "tzoom", "CamHeld", phase == PHASE_ARM)
    checks.false(s, "tfall", "CamHeld")
    checks.false(s, "t0", "CamHeld")  # negative: not in the loop
    # One beep per countdown number; none before SPACE (negative).
    checks.true(s, "t0", "BeepValid")
    for t in ("tzoom", "tland"):
        checks.moved(s, Change(key="Beeps", before="t0", after=t), COUNT_BEEPS)
    # Countdown 3, 2, 1 on the prompt line, then the zoom (~3 s after SPACE).
    checks.eq(s, "", "countTrace", "321")
    count_ms = checks.num(s, "", "countMs")
    # countMs: from the engine's press (gv_introCountAt) to the zoom;
    # requestMs adds the host's key latency (raw only).
    checks.raw(s, "", ("countMs", "requestMs", "keyLatencyMs", "thirdState"))
    # The third press (a direct call 1 s into the fall) found the drop;
    # else the no-jump check below would test the wrong state.
    checks.true(s, "", "thirdSent")
    checks.eq(s, "", "thirdState", STATE_DROP)
    _report(
        checks,
        f"{s} zoom starts about 3 s after SPACE",
        count_ms is not None and COUNT_MIN_MS <= count_ms <= COUNT_MAX_MS,
        f"ms={count_ms}",
    )
    checks.false(s, "tzoom", "Prompt")  # negative: the countdown line is gone
    # The theme plays on after SPACE; it stops at touchdown (2026-11-18).
    checks.true(s, "tzoom", "Music")
    checks.true(s, "tfall", "Music")
    checks.eq(s, "tzoom", "Deploys", 1)


def _deploy_fall(checks: Checks, s: str) -> None:
    """The drop's zoom and fall under the intro scene."""
    # R-DROP-10: the drop's own zoom, checked as in herodrop drop_main.
    zoom_follow(checks, s)
    checks.lt(s, "", "zoomToFallMs", ZOOM_MAX_MS)
    checks.eq(s, "tfall", "State", STATE_DROP)
    checks.eq(s, "tfall", "Phase", PHASE_FALL)
    checks.eq(s, "", "phases", PHASES)
    checks.true(s, "", "podSeen")
    checks.eq(s, "", "podType", "SCOBAHeroPod")
    # The same drop scene as a revive (R-DROP-10), over the intro's own.
    for t in ("tzoom", "tfall"):
        scene_on(checks, s, t, True)
        checks.true(s, t, "SceneIntro")
        # R-INTRO-23: the bars ride the whole deploy.
        checks.eq(s, t, "Bars", 2)
    checks.false(s, "t0", "SceneDrop")  # negative: not before SPACE
    # R-DROP-15: one heavy impact at this touchdown, and the id resolves.
    checks.true(s, "tland", "LandSoundValid")
    checks.moved(s, Change(key="LandSounds", before="t0", after="tland"), 1)
    checks.eq(s, "tafter", "LandSounds", checks.value(s, "tland", "LandSounds"))
    # R-INTRO-18: no chat display from the loop to touchdown.
    checks.gt(s, "t0", "ChatFrame", 0)
    for t in ("t0", "tzoom", "tfall"):
        checks.true(s, t, "ChatHidden")
        checks.false(s, t, "ChatShown")
        # R-INTRO-19: hidden by relative mouse mode, not by a cursor send.
        checks.true(s, t, "MouseHidden")
    rule = [t for t in ("t0", "tzoom", "tfall") if checks.num(s, t, "CursorRule")]
    print(f"{s} raw cursor rule true at: {rule}")
    checks.lt(s, "", "podToDrop100", 100)
    # The stock drop; the camera on the Birth root (SPEC-HERO-DROP 3).
    fall = birth_follow(checks, s, checks.num(s, "", "landHeroH100"))
    # Negative: the hero stays hidden while the pod falls.
    shown = [r[0] for r in fall if r[5] == 0]
    _report(checks, f"{s} hero hidden during the fall", not shown, f"shownAt={shown[:4]}")


def _deploy_landed(checks: Checks, s: str, t: str) -> None:
    """R-INTRO-12: the state at touchdown (`tland`) and after (`tafter`)."""
    checks.eq(s, t, "State", STATE_DONE)
    checks.false(s, t, "Active")
    checks.true(s, t, "Alive")
    checks.false(s, t, "Hidden")
    checks.false(s, t, "Paused")
    checks.true(s, t, "Selectable")
    checks.eq(s, t, "Direct", 1)
    checks.false(s, t, "Cinematic")
    checks.false(s, t, "SceneDrop")
    checks.false(s, t, "SceneIntro")
    # R-INTRO-23: the bars slide out at touchdown and are gone after.
    if t == "tafter":
        checks.eq(s, t, "Bars", 0)
    else:
        bars = checks.num(s, t, "Bars")
        leaving = checks.num(s, t, "BarsLeaving")
        _report(checks, f"{s} {t} bars on the way out", bool(leaving) or bars == 0, f"bars={bars} leaving={leaving}")
    # Negative for R-INTRO-18: the chat display is back after the intro.
    checks.false(s, t, "ChatHidden")
    checks.true(s, t, "ChatShown")
    # Negative for R-INTRO-19: after touchdown the mouse hide is off and
    # the cursor and mouse look follow the control rule.
    checks.false(s, t, "MouseHidden")
    # The control send follows the TPS order a loop later: read the
    # sends well after touchdown, not in the landing loop.
    if t == "tafter":
        checks.eq(s, t, "SentCursor", checks.value(s, t, "CursorRule"))
        checks.eq(s, t, "SentRelative", not checks.value(s, t, "CursorRule"))
    checks.eq(s, t, "Phase", 0)
    checks.eq(s, t, "Dialogs", checks.value("boot", "t0", "DialogsKept"))
    checks.false(s, t, "InputHeld")
    checks.eq(s, t, "TrigOn", checks.value(s, t, "TrigAll"))
    checks.true(s, t, "JumpKeyOn")
    checks.false(s, t, "TickOn")
    checks.false(s, t, "Dof")
    checks.false(s, t, "Music")
    checks.false(s, t, "Prompt")
    checks.false(s, t, "Pending")
    checks.true(s, t, "HeroTps")
    checks.moved(s, Change(key="Pods", before="t0", after=t), 1)
    checks.moved(s, Change(key="Landings", before="t0", after=t), 1)
    checks.eq(s, t, "HeroTag", checks.value(s, "t0", "HeroTag"))
    checks.lt(s, t, "HeroToPod100", 150)
    # R-INTRO-11 negative: no jump from any SPACE; no second deploy.
    checks.eq(s, t, "JumpPresses", checks.value(s, "t0", "JumpPresses"))
    checks.eq(s, t, "Deploys", 1)


def check_seats(checks: Checks) -> None:
    """R-INTRO-16: seat 2 deploys and lands; seat 1 stays in its loop."""
    s = "seats"
    keys = (
        "State",
        "Active",
        "Held",
        "Cinematic",
        "Phase",
        "Music",
        "Prompt",
        "Deploys",
        "Pods",
        "HeroHidden",
        "HeroAlive",
    )
    for t in ("t0", "tfall", "tdone"):
        for p in (1, 2):
            print(f"{s} raw {t}p{p}: " + " ".join(f"{k}={checks.value(s, f'{t}p{p}', k)}" for k in keys))
    print(f"{s} raw fallSeen={checks.value(s, '', 'fallSeen')} doneMs={checks.value(s, '', 'doneMs')}")
    for p in (1, 2):
        checks.eq(s, f"t0p{p}", "State", STATE_LOOP)
        checks.true(s, f"t0p{p}", "Held")
        checks.true(s, f"t0p{p}", "Prompt")
    checks.true(s, "", "fallSeen")
    checks.false(s, "tfallp2", "Prompt")
    checks.true(s, "tfallp2", "Music")  # on until touchdown (2026-11-18)
    checks.true(s, "tfallp2", "Held")
    checks.true(s, "tfallp2", "Cinematic")
    checks.eq(s, "tfallp2", "Phase", PHASE_FALL)
    checks.eq(s, "tdonep2", "State", STATE_DONE)
    checks.eq(s, "tdonep2", "Phase", 0)
    checks.false(s, "tdonep2", "Active")
    checks.false(s, "tdonep2", "Held")
    checks.false(s, "tdonep2", "Cinematic")
    checks.false(s, "tdonep2", "Music")
    checks.true(s, "tdonep2", "HeroAlive")
    checks.false(s, "tdonep2", "HeroHidden")
    checks.gt(s, "tdonep2", "Pods", 0)
    # R-INTRO-23 per seat: seat 2's bars in its loop, out at its touchdown;
    # seat 1 keeps its bars (negative).
    checks.eq(s, "t0p2", "Bars", 2)
    checks.eq(s, "t0p2", "LandSounds", 0)
    checks.eq(s, "tdonep2", "LandSounds", 1)
    bars = checks.num(s, "tdonep2", "Bars")
    leaving = checks.num(s, "tdonep2", "BarsLeaving")
    _report(checks, f"{s} seat 2 bars on the way out", bool(leaving) or bars == 0, f"bars={bars} leaving={leaving}")
    checks.eq(s, "tdonep1", "Bars", 2)
    # Negative: seat 1 untouched by seat 2's deploy, fall and touchdown.
    for t in ("tfall", "tdone"):
        checks.eq(s, f"{t}p1", "State", STATE_LOOP)
        checks.true(s, f"{t}p1", "Active")
        checks.true(s, f"{t}p1", "Held")
        checks.true(s, f"{t}p1", "Cinematic")
        checks.eq(s, f"{t}p1", "Phase", 0)
        checks.true(s, f"{t}p1", "Music")
        checks.true(s, f"{t}p1", "Prompt")
        checks.true(s, f"{t}p1", "HeroHidden")
        checks.eq(s, f"{t}p1", "Deploys", checks.value(s, "t0p1", "Deploys"))
        checks.eq(s, f"{t}p1", "Pods", checks.value(s, "t0p1", "Pods"))
