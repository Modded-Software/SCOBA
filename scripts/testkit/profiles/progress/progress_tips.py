"""Progression checks, group `tips` (REQ-PROGRESSION R-PROG-87).

What a skill tooltip says, measured in the game. The numbers of a tooltip
come from the data (`make tooltip-check`); these checks hold its words.
tips_blink: Blink takes the hero to a point 25 away (range 40).
tips_haste: Haste makes the hero walk 1.5 times as fast for 15 s.
tips_veil: Shadow Veil cloaks the hero and own units within 5, not one at
10; with no energy left the cloak ends.
tips_area: who each area skill reaches: an own and an enemy Marine inside.
Time Warp slows the enemy only; Blinding Cloud, Vortex and Psionic
Shockwave reach own units too.
tips_irradiate: Irradiate burns the enemy and not the own unit beside it.
tips_guard: Guardian Field takes 2 off a hit on an own unit near the hero.
Engine state: positions, life, behavior counts, unit properties.
Harness: testkit/galaxy/progress/progress_tips.galaxy.
"""

from __future__ import annotations

from testkit.checks import Checks

from .progress_base import report as _ok

LIFE_1000 = 300000  # c_PGP_LIFE
BLINK_TOL_1000 = 2000  # the teleport places the hero on free ground near the point
GUARD_1000 = 2000  # GuardianShield DamageResponse.ModifyAmount -2
WAVE_1000 = 100000  # ZHybridPsionicShockwaveSpellDamage
STORM_HIT_1000 = 25000  # KarassPsiStormDamage Amount
STORM_MIN_HITS = 9  # KarassPsiStormPersistent PeriodCount; 11 measured
HIT_TOL_1000 = 500

S_BLINK = "tips_blink"
S_HASTE = "tips_haste"
S_VEIL = "tips_veil"
S_AREA = "tips_area"
S_IRRADIATE = "tips_irradiate"
S_GUARD = "tips_guard"

AREA_KEYS = {
    "storm": ("KarassPsiStorm",),
    "nuke": (),
    "vortex": ("VortexBehavior", "VortexBehaviorEnemy"),
    "cloud": ("BlindingCloud",),
    "warp1": ("TemporalRiftUnit", "TemporalField"),
    "warp2": ("TemporalRiftUnit", "TemporalField"),
    "warp3": ("TemporalRiftUnit", "TemporalField"),
    "waveHold": ("ZHybridPsionicShockwaveHeightAndStun",),
    "wave": (),
}
ISSUED = ("storm", "nuke", "vortex", "cloud", "warp", "wave")


def _raw(checks: Checks, s: str, keys: list[str]) -> None:
    print(f"{s} raw: " + " ".join(f"{k}={checks.value(s, '', k)!r}" for k in keys))


def _loss(checks: Checks, s: str, key: str) -> float | None:
    got = checks.num(s, "", key)
    return None if got is None else LIFE_1000 - got


BLINK_SHOTS = {"a": 12000, "b": 25000, "c": 25000, "d": 25000, "e": 30000, "f": 38000}  # aim, in thousandths
BLINK_KEYS = (
    "Cliffs",
    "ToPathable",
    "ToSeen",
    "At14Seen",
    "At16Seen",
    "At30Seen",
    "FromCliff",
    "ToCliff",
    "Aim1000",
    "Issued",
    "Moved1000",
    "Left1000",
    "Energy1000",
)


def check_blink(checks: Checks) -> None:
    s = S_BLINK
    _raw(checks, s, [f"{t}{k}" for t in BLINK_SHOTS for k in BLINK_KEYS])
    for t, aim in BLINK_SHOTS.items():
        checks.true(s, t, "Issued")
        moved = checks.num(s, t, "Moved1000")
        ok = moved is not None and abs(moved - aim) <= BLINK_TOL_1000
        _ok(checks, s, f"blink {t} reaches {aim // 1000}", ok, f"moved1000={moved} want {aim}+-{BLINK_TOL_1000}")


HASTE_KEYS = ("Speed1000", "Weapons", "Weapon1", "Period1x1000", "Weapon2", "Period2x1000", "HydraliskFrenzy", "Hits")
VEIL_ROWS = (
    ("Hero", "BansheeCloak"),
    ("Hero", "CloakField"),
    ("Near", "CloakFieldEffect"),
    ("Far", "CloakFieldEffect"),
)


HASTE_FACTOR = 1.5  # HydraliskFrenzy UnifiedMoveSpeedFactor 0.5
HASTE_SECONDS = 15.0
SPEED_TOL = 0.02


def check_haste(checks: Checks) -> None:
    """Haste: +50% walk speed for 15 s; the speed is back after it."""
    s = S_HASTE
    keys = [f"{t}{k}" for t in ("before", "after", "end") for k in HASTE_KEYS]
    _raw(checks, s, [*keys, "castIssued", "afterLeft1000"])
    checks.true(s, "cast", "Issued")
    checks.eq(s, "before", "HydraliskFrenzy", 0)
    checks.eq(s, "after", "HydraliskFrenzy", 1)
    before, after = checks.num(s, "before", "Speed1000"), checks.num(s, "after", "Speed1000")
    ratio = None if not before or after is None else after / before
    ok = ratio is not None and abs(ratio - HASTE_FACTOR) <= SPEED_TOL * HASTE_FACTOR
    _ok(checks, s, "haste walks 1.5 times", ok, f"before={before} after={after} ratio={ratio}")
    left = checks.num(s, "", "afterLeft1000")
    ok = left is not None and (HASTE_SECONDS - 1) * 1000 <= left <= HASTE_SECONDS * 1000
    _ok(checks, s, "haste lasts 15 s", ok, f"left1000={left}")
    # Negative: after the buff the walk is back to its old speed.
    checks.eq(s, "end", "HydraliskFrenzy", 0)
    checks.eq(s, "end", "Speed1000", before)


def check_veil(checks: Checks) -> None:
    s = S_VEIL
    keys = [f"{t}{u}{b}" for t in ("on", "empty") for u, b in VEIL_ROWS]
    _raw(checks, s, [*keys, "onIssued", "emptyEnergy1000"])
    checks.true(s, "on", "Issued")
    checks.eq(s, "on", "HeroBansheeCloak", 1)
    checks.eq(s, "on", "HeroCloakField", 1)
    checks.eq(s, "on", "NearCloakFieldEffect", 1)
    # Negative: an own unit at 10 is not cloaked.
    checks.eq(s, "on", "FarCloakFieldEffect", 0)
    # Negative: with no energy the veil ends, and the field with it.
    checks.eq(s, "empty", "HeroBansheeCloak", 0)
    checks.eq(s, "empty", "HeroCloakField", 0)
    checks.eq(s, "empty", "NearCloakFieldEffect", 0)


def check_area(checks: Checks) -> None:
    s = S_AREA
    keys = ["heroBlock", "warpEnergy1000", "warpCd1000", "warpOrders", "warpOrder"]
    keys += [f"warp{p}{b}" for p in ("Apply", "Search") for b in ("TemporalRiftUnit", "TemporalField")]
    keys += ["warpAddTemporalRiftUnit", "warpCloudBlindingCloud", "warpFreeTemporalRiftUnit"]
    keys += ["warpAreaCount", "warpArea0", "warpFilters", "warpImpact"]
    keys += ["warpPeriodicCount", "warpWhere", "warpAbilEffect"]
    keys += [f"{t}{u}Speed1000" for t in ("warp1", "warp2", "warp3") for u in ("Own", "Foe")]
    keys += [f"{t}{u}TemporalRiftUnit" for t in ("warp1", "warp2", "warp3") for u in ("Hero", "NearFoe")]
    keys += [f"{t}FoeVortexBehaviorEnemy" for t in ("warp1", "warp2", "warp3")]
    for t, behs in AREA_KEYS.items():
        keys += [f"{t}OwnLife1000", f"{t}FoeLife1000", f"{t}HeroLife1000"]
        keys += [f"{t}{u}{b}" for b in behs for u in ("Own", "Foe")]
    _raw(checks, s, keys + [f"{t}Issued" for t in ISSUED])
    for t in ISSUED:
        checks.true(s, t, "Issued")
    # Time Warp: the enemy in the field is slowed all through.
    checks.eq(s, "storm", "OwnLife1000", LIFE_1000)
    storm = _loss(checks, s, "stormFoeLife1000")
    ok = storm is not None and storm % STORM_HIT_1000 == 0 and storm >= STORM_MIN_HITS * STORM_HIT_1000
    _ok(checks, s, "storm hurts the enemy in steps of 25", ok, f"loss={storm}")
    checks.eq(s, "nuke", "FoeLife1000", 0)
    # Negative: the nuke and the storm spare own units.
    checks.eq(s, "nuke", "OwnLife1000", LIFE_1000)
    for t in ("warp1", "warp2", "warp3"):
        checks.eq(s, t, "FoeTemporalRiftUnit", 1)
        own, foe = checks.num(s, t, "OwnSpeed1000"), checks.num(s, t, "FoeSpeed1000")
        slow = own is not None and foe is not None and foe < own
        _ok(checks, s, f"{t} enemy walks slower", slow, f"own={own} foe={foe}")
        # Negative: not the own unit beside it, not an enemy outside, not the hero.
        checks.eq(s, t, "OwnTemporalRiftUnit", 0)
        checks.eq(s, t, "NearFoeTemporalRiftUnit", 0)
        checks.eq(s, t, "HeroTemporalRiftUnit", 0)
    # Blinding Cloud and Vortex: own units too (the tooltips say so).
    checks.eq(s, "cloud", "OwnBlindingCloud", 1)
    checks.eq(s, "cloud", "FoeBlindingCloud", 1)
    checks.eq(s, "vortex", "OwnVortexBehavior", 1)
    checks.eq(s, "vortex", "FoeVortexBehaviorEnemy", 1)
    # Psionic Shockwave: both stunned; the enemy takes 100, the own unit nothing.
    checks.eq(s, "waveHold", "OwnZHybridPsionicShockwaveHeightAndStun", 1)
    checks.eq(s, "waveHold", "FoeZHybridPsionicShockwaveHeightAndStun", 1)
    checks.eq(s, "wave", "FoeLife1000", LIFE_1000 - WAVE_1000)
    checks.eq(s, "wave", "OwnLife1000", LIFE_1000)


def check_irradiate(checks: Checks) -> None:
    s = S_IRRADIATE
    _raw(checks, s, ["castIssued", "burnOwnLife1000", "burnFoeLife1000", "burnOwnIrradiate", "burnFoeIrradiate"])
    checks.true(s, "cast", "Issued")
    foe = _loss(checks, s, "burnFoeLife1000")
    _ok(checks, s, "enemy burns", foe is not None and foe > 0, f"loss={foe}")
    checks.eq(s, "burn", "FoeIrradiate", 1)
    # Negative: the own Marine 2 away takes nothing.
    checks.eq(s, "burn", "OwnIrradiate", 0)
    checks.eq(s, "burn", "OwnLife1000", LIFE_1000)


def check_guard(checks: Checks) -> None:
    s = S_GUARD
    _raw(checks, s, ["castIssued", "inGuardianShield", "outGuardianShield", "inLife1000", "outLife1000"])
    checks.true(s, "cast", "Issued")
    checks.eq(s, "in", "GuardianShield", 1)
    # Negative: an own unit 20 off has no field.
    checks.eq(s, "out", "GuardianShield", 0)
    full, guarded = _loss(checks, s, "outLife1000"), _loss(checks, s, "inLife1000")
    diff = None if full is None or guarded is None else full - guarded
    ok = diff is not None and abs(diff - GUARD_1000) <= HIT_TOL_1000
    _ok(checks, s, "guard takes 2 off", ok, f"full={full} guarded={guarded} diff={diff}")


def check_tips(checks: Checks) -> None:
    check_blink(checks)
    check_haste(checks)
    check_veil(checks)
    check_area(checks)
    check_irradiate(checks)
    check_guard(checks)
