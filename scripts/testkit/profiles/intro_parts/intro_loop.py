"""Intro checks, groups `boot`, `rhythm`, `wrap` and `gate`: the loop while it plays.

The map start and the seeded fight, the cuts on the theme's beat grid, the
wrap to the first shot, real keys that move nothing.
Harness: testkit/galaxy/intro/intro_loop.galaxy.
"""

from __future__ import annotations

from hitvolumes import intro_shots as S
from testkit.checks import Change, Checks

from .intro_base import ANGLE_TOL, DIST_TOL, LOOP_MS, STATE_LOOP
from .intro_base import angle as _angle
from .intro_base import report as _report

FIRST_CUT_MS = 2600  # prompt cut, incl. the ~1 s S2 pre-warm (operator 2026-11-30)
PREWARM_MS = 1000  # c_INTRO_PREWARM: S2 rendered during the opening black
SEED_TERRAN, SEED_ZERG = 5, 10
CLOCK_RUN_100 = 500  # the game clock runs more than 5 s from t0 to t6
CUTS = 10  # cuts read in the rhythm scenario
BEAT_TOL_MS = 40  # a cut within this of the beat grid
OLD_LOOP_MS = 72000  # the old 72 s loop, off the grid
START_TO_X10 = 160  # x10: each group starts more than 16 cells back from the X
FIGHT_MAX_MS = 640 * 62  # the fight starts within 640 loops


def check_boot(checks: Checks) -> None:
    s = "boot"
    # R-INTRO-1: the loop state from the first loop; the first cut soon after.
    checks.eq(s, "", "earlyState", STATE_LOOP)
    # The S2 pre-warm runs once during the opening black, before the loop's
    # zero (operator 2026-11-30). It delays the first cut by ~1 s; the cut
    # still lands promptly after the pre-warm.
    checks.eq(s, "", "prewarms", 1)
    checks.between(s, "", "firstCutMs", PREWARM_MS - 200, FIRST_CUT_MS)
    for t in ("t0", "t1", "t6"):
        _boot_loop_state(checks, s, t)
    # Negative: no touchdown impact before any drop.
    checks.eq(s, "t0", "LandSounds", 0)
    for t in ("t0", "t1"):
        checks.raw(s, t, ("DialogMask",))
    checks.raw(s, "t6", ("DialogMask", "DialogReshown"))
    checks.gt(s, "t0", "DialogsKept", 0)
    checks.gt(s, "t0", "TrigAll", 0)
    for key in ("HeroX10", "HeroY10"):
        checks.eq(s, "t6", key, checks.value(s, "t0", key))
    _boot_fight(checks, s)
    # R-INTRO-14: the world runs.
    checks.rose(s, Change(key="Clock100", before="t0", after="t6"), CLOCK_RUN_100)
    checks.rose(s, Change(key="SpawnLeft100", before="t6", after="t0"), 0)
    # R-INTRO-11 negative: a reinforcement in the loop drops no hero pod.
    checks.eq(s, "treinf", "Pods", checks.value(s, "t0", "Pods"))
    checks.false(s, "treinf", "Pending")
    checks.true(s, "treinf", "Hidden")
    checks.eq(s, "treinf", "State", STATE_LOOP)


def _boot_loop_state(checks: Checks, s: str, t: str) -> None:
    """The loop state at one snap: scene, hidden hero, input hold, music, bars."""
    checks.eq(s, t, "State", STATE_LOOP)
    checks.true(s, t, "Active")
    # R-INTRO-2, 8: no map dialog, cinematic mode, prompt on.
    checks.eq(s, t, "Dialogs", 0)
    # No hero pod before SPACE (engine count, whole map).
    checks.eq(s, t, "HeroPodUnits", 0)
    checks.true(s, t, "Cinematic")
    checks.true(s, t, "Prompt")
    # R-INTRO-9: hero out of the world, no input trigger on.
    checks.true(s, t, "Alive")
    checks.true(s, t, "Hidden")
    checks.true(s, t, "Paused")
    checks.false(s, t, "Selectable")
    checks.false(s, t, "Selected")
    checks.eq(s, t, "Orders", 0)
    # Per-player hold: player 1 held, no trigger disabled, player 2 not held.
    checks.true(s, t, "InputHeld")
    checks.false(s, t, "InputHeld2")
    checks.eq(s, t, "TrigOn", checks.value(s, t, "TrigAll"))
    checks.true(s, t, "JumpKeyOn")
    checks.true(s, t, "TickOn")
    # R-INTRO-15: the theme plays; the id resolves (U5).
    checks.true(s, t, "Music")
    checks.true(s, t, "MusicValid")
    checks.true(s, t, "HumValid")
    checks.true(s, t, "SilenceValid")
    # R-INTRO-23: the 16:8 bars show for the whole loop.
    checks.eq(s, t, "Bars", 2)


def _boot_fight(checks: Checks, s: str) -> None:
    """R-INTRO-13: both groups start back from the X, walk in, meet at the X
    and fight there."""
    checks.eq(s, "", "seeded", SEED_TERRAN + SEED_ZERG)
    checks.eq(s, "", "seedTerran", SEED_TERRAN)
    checks.eq(s, "", "seedZerg", SEED_ZERG)
    checks.raw(s, "", ("t1TerranToX10", "t1ZergToX10", "meetMs", "fightMs", "t1TerranAtX", "t1ZergAtX"))
    # Negative: no fight at the start (operator 2026-11-17).
    checks.eq(s, "", "t1TerranHurt100", 0)
    checks.eq(s, "", "t1ZergHurt100", 0)
    checks.gt(s, "", "t1TerranToX10", START_TO_X10)
    checks.gt(s, "", "t1ZergToX10", START_TO_X10)
    checks.gt(s, "", "meetMs", -1)
    checks.lt(s, "", "fightMs", FIGHT_MAX_MS)
    checks.gt(s, "", "t6TerranHurt100", 0)
    checks.gt(s, "", "t6ZergHurt100", 0)
    # Negative: no extra units on the other lanes.
    checks.eq(s, "", "laneUnits6", checks.value(s, "", "laneUnits0"))


def check_rhythm(checks: Checks) -> None:
    """R-INTRO-20: every cut on the theme's beat grid, into pass 2."""
    s = "rhythm"
    checks.eq(s, "", "done", 1)
    raw = checks.need_text(s, "", "cuts")
    loop_ms = checks.need_num(s, "", "loopMs")
    if raw is None or loop_ms is None:
        return
    got = [int(x) for x in raw.split(",") if x]
    _report(checks, f"{s} ten cuts seen", len(got) >= CUTS, f"cuts={len(got)}")
    ideal = [sum(x.length for x in S.SHOTS[:k]) * 1000.0 for k in range(len(S.SHOTS))]
    ideal.append(loop_ms)
    for k in range(min(CUTS, len(got))):
        _report(
            checks,
            f"{s} cut {k} on the beat grid",
            abs(got[k] - ideal[k]) <= BEAT_TOL_MS,
            f"ms={got[k]} want={ideal[k]:.0f}",
        )
    # Negative: the old 72 s loop was off the grid.
    if len(got) >= CUTS:
        last = got[CUTS - 1]
        _report(checks, f"{s} not the old 72 s loop", abs(last - OLD_LOOP_MS) > BEAT_TOL_MS, f"ms={last}")


def check_wrap(checks: Checks) -> None:
    s = "wrap"
    checks.eq(s, "t0", "Shot", len(S.SHOTS) - 1)
    checks.eq(s, "t1", "Shot", 0)
    checks.moved(s, Change(key="Pass", before="t0", after="t1"), 1)
    # The Psi Destroyer hum: on in S9, off after the cut to S1 (2026-11-18).
    checks.true(s, "t0", "Hum")
    checks.false(s, "t1", "Hum")
    length = checks.need_num(s, "", "s7LenMs")
    if length is not None:
        checks.between(s, "", "s7Ms", length - 2 * LOOP_MS, length + 3 * LOOP_MS)
    checks.eq(s, "", "afterS7", 7)


GATE_ROW = 0  # c_IT_GATE_ROW: S1, the longest row; the host key latency fits in it


def check_gate(checks: Checks) -> None:
    s = "gate"
    for t in ("tw", "t1", "tf"):
        for key in ("HeroX10", "HeroY10", "HeroTag", "JumpPresses", "Pods"):
            checks.eq(s, t, key, checks.value(s, "t0", key))
        checks.eq(s, t, "Orders", 0)
        checks.eq(s, t, "State", STATE_LOOP)
        checks.eq(s, t, "Shot", GATE_ROW)
        checks.false(s, t, "OrderMode")
        checks.true(s, t, "HeroIsTosh")
        checks.true(s, t, "Hidden")
        checks.true(s, t, "InputHeld")
        checks.eq(s, t, "TrigOn", checks.value(s, t, "TrigAll"))
        yaw, syaw = checks.num(s, t, "CamYaw100"), checks.num(s, t, "InYaw100")
        dist, sdist = checks.num(s, t, "CamDist100"), checks.num(s, t, "InDist100")
        ok = (
            yaw is not None
            and syaw is not None
            and dist is not None
            and sdist is not None
            and _angle(yaw / 100, syaw / 100) <= ANGLE_TOL
            and abs(dist - sdist) <= DIST_TOL * sdist
        )
        _report(checks, f"{s} {t} camera is the row's", ok, f"yaw={yaw}/{syaw} dist={dist}/{sdist}")
