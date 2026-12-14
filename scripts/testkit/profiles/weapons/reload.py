"""Reload checks (REQ-WEAPONS R-WPN-3, 4, 6, 7, 10).

Group `reload` (harness: galaxy/weapons/weapons_reload.galaxy). The cast and its
cooldown, the blocked shot, autocast, the upper-body reload clip read from the
engine's anim-length query, and the aim-drop mid-cast. The auto-reload autocast
on a CAbilEffectInstant is an unconfirmed engine assumption (SPEC-WEAPONS 2):
the raw command state is banked so a failure shows what the engine did.
"""

from __future__ import annotations

from testkit.checks import Checks

from .common import CAPACITY, CAST_MS, COOLDOWN_MS, RAW, _step

RELOAD = "wp_reload"
RELOADPOSE = "wp_reloadpose"
RELOADDROP = "wp_reloaddrop"


def check_reload(checks: Checks) -> None:
    """R-WPN-3, 4, 6, 7, 10: the cast, its cooldown, the blocked shot, autocast."""
    for tag in (
        "pre",
        "fullRefused",
        "cast",
        "blocked",
        "done",
        "refused",
        "ready",
        "second",
        "secondDone",
        "autoOn",
        "autoOff",
        "dead",
        "restored",
    ):
        checks.raw(RELOAD, tag, RAW)
    checks.true(RELOAD, "pre", "AimActive")
    checks.false(RELOAD, "pre", "Reloading")
    checks.eq(RELOAD, "pre", "Reloads", 0)
    checks.eq(RELOAD, "pre", "Behavior", 0)
    checks.eq(RELOAD, "pre", "Loaded", CAPACITY)
    # A full clip refuses the reload: no cast, no play, one refusal.
    checks.false(RELOAD, "fullRefused", "Reloading")
    checks.eq(RELOAD, "fullRefused", "Reloads", 0)
    checks.eq(RELOAD, "fullRefused", "Behavior", 0)
    checks.moved(RELOAD, _step("Refused", "pre", "fullRefused"), 1)
    checks.moved(RELOAD, _step("BracketPlays", "pre", "fullRefused"), 0)
    # The cast starts: reloading, the behavior on, the bracket played once.
    checks.true(RELOAD, "cast", "Reloading")
    checks.eq(RELOAD, "cast", "Behavior", 1)
    checks.moved(RELOAD, _step("BracketPlays", "pre", "cast"), 1)
    checks.eq(RELOAD, "cast", "Reloads", 0)
    # R-WPN-6: a shot during the cast fires nothing and is counted blocked.
    checks.moved(RELOAD, _step("ShotsBlocked", "cast", "blocked"), 1)
    checks.eq(RELOAD, "blocked", "ShotDelta", 0)
    checks.moved(RELOAD, _step("Shots", "cast", "blocked"), 0)
    # The cast ends near 1.5 s: full again, the bracket cleared, the behavior
    # gone, the 1 s cooldown under way.
    checks.false(RELOAD, "done", "Reloading")
    checks.eq(RELOAD, "done", "Reloads", 1)
    checks.eq(RELOAD, "done", "Loaded", CAPACITY)
    checks.eq(RELOAD, "done", "Behavior", 0)
    checks.moved(RELOAD, _step("BracketClears", "cast", "done"), 1)
    checks.between(RELOAD, "done", "CastMs", CAST_MS - 150, CAST_MS + 250)
    checks.between(RELOAD, "done", "CooldownMs", COOLDOWN_MS - 400, COOLDOWN_MS)
    # R-WPN-4: a second reload inside the cooldown refuses, casts nothing.
    checks.moved(RELOAD, _step("Refused", "done", "refused"), 1)
    checks.moved(RELOAD, _step("Reloads", "done", "refused"), 0)
    checks.false(RELOAD, "refused", "Reloading")
    # The cooldown runs out.
    checks.eq(RELOAD, "ready", "CooldownMs", 0)
    checks.false(RELOAD, "ready", "CmdCooldown")
    # The second reload after the cooldown plays the bracket again (the restart
    # fix, operator 2026-12-12): a second play, a second clear, a second
    # completed reload. The visible restart is an operator check.
    checks.true(RELOAD, "second", "Reloading")
    checks.moved(RELOAD, _step("BracketPlays", "ready", "second"), 1)
    checks.eq(RELOAD, "second", "Reloads", 1)
    checks.false(RELOAD, "secondDone", "Reloading")
    checks.eq(RELOAD, "secondDone", "Reloads", 2)
    checks.eq(RELOAD, "secondDone", "Loaded", CAPACITY)
    checks.moved(RELOAD, _step("BracketClears", "done", "secondDone"), 1)
    _reload_autocast(checks)
    # Negative: a dead hero refuses the reload.
    checks.false(RELOAD, "dead", "Alive")
    checks.false(RELOAD, "dead", "Reloading")
    checks.moved(RELOAD, _step("Refused", "autoOff", "dead"), 1)
    # The hero returns alive and out of the reload.
    checks.true(RELOAD, "restored", "Alive")
    checks.false(RELOAD, "restored", "Reloading")
    # R-WPN-10, engine state: the reload visibly replaces the aim pose on the
    # upper bracket, first AND second reload (the pose group below).
    _reload_pose(checks)
    # Dropping the aim to stand / walk mid-cast must not interrupt the reload.
    _reload_drop(checks)


def _reload_autocast(checks: Checks) -> None:
    """R-WPN-3: the right click autocast toggles auto-reload (raw command state)."""
    checks.true(RELOAD, "autoOn", "Auto")
    checks.true(RELOAD, "autoOn", "CmdAutoCast")
    checks.moved(RELOAD, _step("AutoChanges", "ready", "autoOn"), 1)
    checks.false(RELOAD, "autoOff", "Auto")
    checks.false(RELOAD, "autoOff", "CmdAutoCast")
    checks.moved(RELOAD, _step("AutoChanges", "autoOn", "autoOff"), 1)


def _reload_pose(checks: Checks) -> None:
    """The engine anim-length query reads what the upper bracket plays; IsStand
    means it is the reload (stand) clip rather than the aim pose. A play counter
    cannot prove the visible upper body (operator 2026-12-12)."""
    checks.raw(
        RELOADPOSE,
        "",
        (
            "standLen",
            "preLen",
            "prePlaying",
            "preIsStand",
            "firstLen",
            "firstPlaying",
            "firstIsStand",
            "firstReloading",
            "gapLen",
            "gapPlaying",
            "gapIsStand",
            "secondLen",
            "secondPlaying",
            "secondIsStand",
            "secondReloading",
            "postLen",
            "postPlaying",
            "postIsStand",
        ),
    )
    checks.gt(RELOADPOSE, "", "standLen", 0)
    # Before the cast the upper bracket does not play the reload clip.
    checks.false(RELOADPOSE, "pre", "IsStand")
    # The first reload plays the reload clip on the upper bracket.
    checks.true(RELOADPOSE, "first", "Reloading")
    checks.true(RELOADPOSE, "first", "Playing")
    checks.true(RELOADPOSE, "first", "IsStand")
    # Between casts the reload clip is gone.
    checks.false(RELOADPOSE, "gap", "IsStand")
    # The second reload plays the reload clip again (every reload animates).
    checks.true(RELOADPOSE, "second", "Reloading")
    checks.true(RELOADPOSE, "second", "Playing")
    checks.true(RELOADPOSE, "second", "IsStand")
    # After the cast the reload clip is gone.
    checks.false(RELOADPOSE, "post", "IsStand")


def _reload_drop(checks: Checks) -> None:
    """Dropping the aim to stand or walk mid-cast must not interrupt the reload
    on the upper bracket (operator 2026-12-12). The engine anim-length reads the
    reload clip through the aim drop and the walk; the hero really moves."""
    checks.raw(
        RELOADDROP,
        "",
        (
            "clipLen",
            "duringLen",
            "duringIsStand",
            "duringReloading",
            "standLen",
            "standIsStand",
            "standReloading",
            "walkLen",
            "walkIsStand",
            "walkReloading",
            "afterLen",
            "afterIsStand",
        ),
    )
    checks.gt(RELOADDROP, "", "clipLen", 0)
    # Mid-cast while aiming: the reload clip plays.
    checks.true(RELOADDROP, "during", "Reloading")
    checks.true(RELOADDROP, "during", "Playing")
    checks.true(RELOADDROP, "during", "IsStand")
    # Dropping the aim to stand: the reload keeps playing (the requirement).
    checks.true(RELOADDROP, "stand", "Reloading")
    checks.true(RELOADDROP, "stand", "Playing")
    checks.true(RELOADDROP, "stand", "IsStand")
    # Walking: the reload still keeps playing on the upper body.
    checks.true(RELOADDROP, "walk", "Reloading")
    checks.true(RELOADDROP, "walk", "Playing")
    checks.true(RELOADDROP, "walk", "IsStand")
    # The hero really walked (engine position), so the walk case is not vacuous.
    checks.displacement(RELOADDROP, "stand", "walk", 20)
    # The cast ends: the reload clip is gone.
    checks.false(RELOADDROP, "after", "IsStand")
