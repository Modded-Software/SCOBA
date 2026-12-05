"""herodrop groups alive, wave, loop and seat2: deaths, revives and the drop scene around them (R-DROP-8, 9, 14).

Split from herodrop.py (file length). Used by herodrop and intro.
"""

from __future__ import annotations

from testkit.checks import Change, Checks
from testkit.profiles.bank_checks import _report

from .herodrop_zoom import LAND_MS, LOOP_MS, PHASE_ARM, PHASE_FALL, PHASES, zoom_armed, zoom_follow

# Escort pods in the air at once: a Terran escort lands one pod at a time;
# two drops in a row overlap.
ESCORT_PODS_MAX = 2
MIN_READS = 20  # Birth reads per drop: more than this many loops of the fall
LOOPS = 5
FOLLOW_KEYS = ("FollowN", "FollowHero", "FollowDropHero", "Selected", "SelectedN", "Alive")


def scene_on(checks: Checks, s: str, t: str, on: bool) -> None:
    """The drop scene (SPEC-HERO-DROP 3b): owner, cinematic, input, dialogs."""
    checks.eq(s, t, "SceneDrop", on)
    checks.eq(s, t, "Cinematic", on)
    checks.eq(s, t, "InputHeld", on)
    if on:
        checks.eq(s, t, "Dialogs", 0)


def follow_raw(checks: Checks, s: str, tags: tuple[str, ...]) -> None:
    """Raw engine camera follow and selection per snap (probe)."""
    for t in tags:
        print(f"{s} raw follow {t}: " + " ".join(f"{k}={checks.value(s, t, k)}" for k in FOLLOW_KEYS))


def follow_drop(checks: Checks, s: str, during: tuple[str, ...], after: tuple[str, ...]) -> None:
    """No camera follow from death to touchdown: a followed corpse holds
    the camera off the pod line (herodrop/20261119-170732). After: the new
    hero only."""
    for t in during:
        checks.eq(s, t, "FollowN", 0)
        checks.false(s, t, "FollowDropHero")
    for t in after:
        checks.eq(s, t, "FollowN", 1)
        checks.true(s, t, "FollowHero")


def check_alive(checks: Checks) -> None:
    s = "drop_alive"
    checks.true(s, "t0", "Alive")
    checks.eq(s, "tend", "Pods", checks.value(s, "t0", "Pods"))
    checks.false(s, "tend", "Pending")
    checks.true(s, "tend", "Alive")
    checks.eq(s, "tend", "Landings", checks.value(s, "t0", "Landings"))
    checks.eq(s, "tend", "Deaths", checks.value(s, "t0", "Deaths"))
    checks.eq(s, "tend", "Zooms", checks.value(s, "t0", "Zooms"))
    checks.eq(s, "tend", "Phase", 0)
    checks.false(s, "tend", "Cinematic")
    checks.eq(s, "tend", "HeroPods", 0)
    checks.eq(s, "tend", "LanePods", 0)


def check_far(checks: Checks) -> None:
    """The play case (operator 2026-11-19: no Birth on a revive): death far
    from the spawn, real reinforcement with lane pods. The engine reports
    Birth on the hero pod every loop of the fall (negative: no misses)."""
    s = "drop_far"
    keys = ("deadByDamage", "podSeen", "camToPod100", "deathToPod100", "reads", "misses", "landMs")
    print(f"{s} raw " + " ".join(f"{k}={checks.value(s, '', k)}" for k in keys))
    print(f"{s} raw clipTrace={checks.value(s, '', 'clipTrace')}")
    checks.true(s, "", "podSeen")
    checks.gt(s, "", "deathToPod100", 3000)
    checks.eq(s, "", "misses", 0)
    checks.gt(s, "", "reads", MIN_READS)
    checks.between(s, "", "landMs", *LAND_MS)
    checks.true(s, "tafter", "Alive")


def check_loop(checks: Checks) -> None:
    """Five natural deaths in a row (operator 2026-11-19: consistency); the
    hero comes back after each as a fresh unit (R-DROP-8). Every cycle runs
    the same sequence: zoom, scene, one hero pod, Birth every loop."""
    s = "drop_loop"
    checks.eq(s, "", "loops", LOOPS)
    life_max = checks.num(s, "t0", "LifeMax")
    # The spent point took: current life max above the data value (normal).
    base = checks.num(s, "t0", "LifeMaxBase")
    _report(
        checks,
        f"{s} t0 LifeMax above LifeMaxBase",
        life_max is not None and base is not None and life_max > base,
        f"LifeMax={life_max} LifeMaxBase={base}",
    )
    checks.eq(s, "", "phases", PHASES * LOOPS)
    land: list[float | None] = []
    for n in range(1, LOOPS + 1):
        c = f"c{n}"
        checks.raw(s, "", (c + "reads", c + "misses", c + "landMs"))
        zoom_follow(checks, s, c + "zoom")
        zoom_armed(checks, s, c + "zoom")
        checks.eq(s, c + "zoom", "Phase", PHASE_ARM)
        checks.moved(s, Change(key="Zooms", before="t0", after=c + "zoom"), n - 1)
        checks.moved(s, Change(key="Zooms", before="t0", after=c + "fall"), n)
        scene_on(checks, s, c + "zoom", True)
        scene_on(checks, s, c + "fall", True)
        checks.eq(s, c + "fall", "Phase", PHASE_FALL)
        checks.eq(s, c + "fall", "HeroPods", 1)
        # Lane pods: only escort pods (R-DROP-14), this drop's and the one before.
        checks.between(s, c + "fall", "LanePods", 0, ESCORT_PODS_MAX)
        checks.eq(s, "", c + "misses", 0)
        checks.gt(s, "", c + "reads", MIN_READS)
        checks.between(s, "", c + "landMs", *LAND_MS)
        land.append(checks.num(s, "", c + "landMs"))
        follow_raw(checks, s, (f"dead{n}", c + "zoom", c + "fall", f"back{n}"))
        follow_drop(checks, s, (f"dead{n}", c + "zoom", c + "fall"), (f"back{n}",))
        scene_on(checks, s, f"back{n}", False)
        checks.moved(s, Change(key="SceneEnters", before="t0", after=f"back{n}"), n)
        checks.eq(s, f"back{n}", "Phase", 0)
        checks.between(s, f"back{n}", "LanePods", 0, ESCORT_PODS_MAX)
    # Consistency: the land time of the five cycles within two loops.
    times = [ms for ms in land if ms is not None]
    _report(
        checks,
        f"{s} land time consistent",
        len(times) == LOOPS and max(times) - min(times) <= 2 * LOOP_MS,
        f"landMs={land}",
    )
    for n in range(1, LOOPS + 1):
        d, b = f"dead{n}", f"back{n}"
        checks.raw(s, "", (d + "ByDamage", d + "OldValid", b + "OldValid"))
        checks.raw(s, b, ("Type", "LifeMax"))
        checks.false(s, d, "Alive")
        checks.true(s, d, "Pending")
        checks.moved(s, Change(key="Deaths", before="t0", after=d), n)
        for key in ("Valid", "Alive", "HeroActive", "HeroTps"):
            checks.true(s, b, key)
        for key in ("Hidden", "Paused", "Pending", "PodValid", "InputHeld"):
            checks.false(s, b, key)
        checks.moved(s, Change(key="Landings", before="t0", after=b), n)
        checks.moved(s, Change(key="Returns", before="t0", after=b), n)
        checks.eq(s, b, "Type", checks.value(s, "t0", "Type"))
        checks.eq(s, b, "LifeMax", life_max)
        checks.true(s, "", d + "ByDamage")
        checks.eq(s, b, "Life", checks.value(s, b, "LifeMax"))
        checks.lt(s, b, "HeroToPod100", 150)
        # Negative: the dead unit is gone after the return, not before.
        checks.false(s, "", b + "OldValid")


def check_seat2(checks: Checks) -> None:
    """Seat 2 dies and comes back; seat 1 is untouched (R-DROP-9)."""
    s = "drop_seat2"
    keys = (
        "t0Valid2",
        "t0Bound2",
        "t0Owner2",
        "deadByDamage2",
        "deadPending2",
        "deadPending1",
        "deadDeaths2",
        "podSeen2",
        "fallHeld1",
        "fallHeld2",
        "backAlive2",
        "backNew2",
        "backOldValid2",
        "backOwner2",
        "backType2",
        "backSeatHero2",
        "backLandings2",
        "backHeld2",
        "backToPod100",
        "backToSpawn100",
        "oneSame",
        "oneAlive",
        "onePods",
        "oneYawDelta100",
    )
    print(f"{s} raw " + " ".join(f"{k}={checks.value(s, '', k)}" for k in keys))
    checks.true(s, "", "t0Valid2")
    checks.true(s, "", "t0Bound2")
    checks.eq(s, "", "t0Owner2", 2)
    checks.true(s, "", "deadByDamage2")
    checks.true(s, "", "deadPending2")
    checks.gt(s, "", "deadDeaths2", 0)
    checks.true(s, "", "podSeen2")
    checks.true(s, "", "fallHeld2")
    checks.true(s, "", "backAlive2")
    checks.true(s, "", "backNew2")
    checks.false(s, "", "backOldValid2")
    checks.eq(s, "", "backOwner2", 2)
    checks.eq(s, "", "backType2", "ToshSCOBA")
    checks.true(s, "", "backSeatHero2")
    checks.gt(s, "", "backLandings2", 0)
    checks.false(s, "", "backHeld2")
    checks.lt(s, "", "backToPod100", 150)
    # Seat 1: no drop, no hold, same hero, camera yaw unchanged.
    checks.false(s, "", "deadPending1")
    checks.false(s, "", "fallHeld1")
    checks.true(s, "", "oneSame")
    checks.true(s, "", "oneAlive")
    checks.eq(s, "", "onePods", checks.value(s, "", "onePods0"))
    checks.between(s, "", "lanePods2", 0, ESCORT_PODS_MAX)
    checks.lt(s, "", "oneYawDelta100", 100)
