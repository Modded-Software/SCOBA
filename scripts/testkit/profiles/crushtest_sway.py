"""Ring checks of the crushtest crush group (systems/footfall/sway.galaxy, footstep.galaxy).

REQ-FLORA-CRUSH 19-22 (operator 2026-12-08). Each crush walker banks, from
its spawn to its end (gf_CtEnd): footfalls of the clock, shake kicks, sway
poses written, slots wanted with none free, and the slots in use after the
walker is gone and the fade is over. The "solid" section banks the actor
text and Objects rotation of a few trees and rocks before any walker.
"""

from __future__ import annotations

import math

from testkit.checks import Checks

from .crushtest_foot import POSE_RE

SOLID_YAW_OFFSET = -90.0  # c_CRUSH_YAW_OFFSET: actor forward = Objects rotation + this
SOLID_YAW_SLACK = 2.0  # degrees
SOLID_SAMPLES = 6  # c_CT_SOLIDS
PLANT_CONTROLS = 2  # c_CT_PLANT_CONTROLS


def angle_gap(a: float, b: float) -> float:
    """Smallest difference of two angles in degrees, 0 to 180."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


def forward_of(text: str) -> float | None:
    """The forward angle (degrees) in an actor text with R.F; None without."""
    pose = POSE_RE.search(text)
    if not pose or pose.group(4) is None:
        return None
    return math.degrees(math.atan2(float(pose.group(5)), float(pose.group(4))))


def check_rings(checks: Checks, section: str, crushes: bool) -> None:
    """One crush walker: rings while it walks (crushes), none for a non-crusher; none after."""
    keys = ("stepFalls", "swayKicks", "swayPosed", "swayFull", "swayLiveWalking", "swayLiveAfter", "swayLiveFree")
    checks.raw(section, "", (*keys, "liveAfterAt", "heroesAfter"))
    if crushes:
        checks.gt(section, "", "stepFalls", 0)
        checks.eq(section, "", "swayKicks", checks.value(section, "", "stepFalls"))  # a kick per footfall
        checks.gt(section, "", "swayPosed", 0)
    else:  # negative: a Marine has no footfalls, kicks or poses
        checks.eq(section, "", "stepFalls", 0)
        checks.eq(section, "", "swayKicks", 0)
        checks.eq(section, "", "swayPosed", 0)
    checks.eq(section, "", "swayFull", 0)  # negative: no doodad left unposed
    # Negative: everything sprang back, but what a live map hero's ring holds
    # (swayLiveAfter is the raw count; the map's heroes walk).
    checks.eq(section, "", "swayLiveFree", 0)


# Held lean at the hero's stop, inside full reach: sway.galaxy c_SWAY_HERO_MAX 4.0
# (operator 2026-12-09: 3 too subtle, 6 too much). Above the max = the entry shake
# never ended, or a crusher's 15.
HERO_LEAN_MIN = 3.5
HERO_LEAN_MAX = 4.5
# Entry shake (operator 2026-12-09: "briefly shake and lean away", then "lower the
# amplitude", twice): c_SWAY_HERO_SHAKE 0.75 at the wave's first tick (gf_QuakeStep level 1.0).
HERO_SHAKE_MIN = 0.5
HERO_SHAKE_MAX = 1.0


def check_hero_ring(checks: Checks, section: str, targets: int) -> None:
    """The hero's ring (operator 2026-12-09): each tall grass cluster it reaches shakes once,
    then holds a lean away (HERO_LEAN_MIN..HERO_LEAN_MAX); none is crushed. The last
    target is out of reach (crushtest HERO_GAP_FAR) and must not lean.

    Negative: no footfall, no kick (a Marine has no footfall row), nothing crushed
    (check_crush), and everything springs back after it is gone.
    """
    keys = ("heroRings", "heroShakes", "heroShakePeak", "stepFalls", "swayKicks", "swayPosed", "swayFull")
    checks.raw(section, "", (*keys, "swayLiveAfter", "liveAfterAt", "heroesAfter"))
    checks.gt(section, "", "heroRings", 0)
    checks.at_least(section, "", "heroShakes", targets - 1)  # each plant it reached shook
    peak = checks.num(section, "", "heroShakePeak")
    ok = peak is not None and HERO_SHAKE_MIN <= peak <= HERO_SHAKE_MAX
    checks.report(section, "plants shake briefly", ok, f"peak={peak} want {HERO_SHAKE_MIN}..{HERO_SHAKE_MAX} deg")
    checks.gt(section, "", "swayPosed", 0)
    checks.eq(section, "", "stepFalls", 0)
    checks.eq(section, "", "swayKicks", 0)
    checks.eq(section, "", "swayFull", 0)
    checks.eq(section, "", "swayLiveFree", 0)
    far = targets - 1
    checks.raw(section, "", (f"t{far}Pose", f"t{far}Lean"))
    # Negative (operator 2026-12-09: "reduce to 25%"): beyond the small ring, no lean.
    checks.eq(section, "", f"t{far}Pose", -1)
    for k in range(far):
        checks.raw(section, "", (f"t{k}Pose", f"t{k}Lean"))
        checks.at_least(section, "", f"t{k}Pose", 0)
        lean = checks.num(section, "", f"t{k}Lean")
        ok = lean is not None and HERO_LEAN_MIN <= lean <= HERO_LEAN_MAX
        want = f"{HERO_LEAN_MIN}..{HERO_LEAN_MAX} deg"
        checks.report(section, f"t{k} leans away from the hero", ok, f"lean={lean} want {want}")


def check_solids(checks: Checks) -> None:
    """Trees and rocks face their Objects rotation - 90 deg, like the plants.

    The forward is read from a copy that took the doodad's bearings. The
    plants (p0, p1; -90 measured 2026-12-07) are the control of the method.
    """
    checks.gt("solid", "", "count", 0)
    keys = [f"s{k}" for k in range(SOLID_SAMPLES)] + [f"p{k}" for k in range(PLANT_CONTROLS)]
    for key in keys:
        checks.true("solid", "", f"{key}Found")
        text, yaw = checks.text("solid", "", f"{key}Text"), checks.num("solid", "", f"{key}Yaw")
        print(f"solid {key} raw: yaw={yaw} text={text!r}")
        name = f"{key} actor forward = rotation {SOLID_YAW_OFFSET:+.0f}"
        forward = forward_of(text or "")
        if forward is None or yaw is None:
            checks.report("solid", name, False, f"no forward in the actor text, or no yaw: yaw={yaw}")
            continue
        gap = angle_gap(forward, yaw + SOLID_YAW_OFFSET)
        detail = f"forward={forward:.1f} yaw={yaw:.1f} gap={gap:.1f} want<={SOLID_YAW_SLACK}"
        checks.report("solid", name, gap <= SOLID_YAW_SLACK, detail)
