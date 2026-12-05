"""The tps group `shot`: aimed clicks, their shots, and what they hit (R-TPS-50 to 61, 73, 85)."""

from __future__ import annotations

from testkit.checks import Change, Checks

from .bank_checks import _delta, _report
from .tps_shot import shot_clocks

HALF_TURN = 180
# Hero travel (times 10) that still counts as standing.
STAND_MOST10 = 2
# Path walked in the second before the click (times 1000).
WALK_BASE_MIN1000 = 2000
# The second after the click keeps this share of the path.
WALK_KEEP = 0.97

FLOATERS = ("FloatRange", "FloatMiss", "FloatFriendly")

# Crosshair kinds, R-TPS-23 to 26: white, green, yellow, dark green.
RETICLE_NORMAL, RETICLE_ENEMY, RETICLE_FRIENDLY, RETICLE_ENEMY_FAR = 0, 1, 2, 3


def _hero_stays(checks: Checks, section: str) -> None:
    """R-TPS-60: the hero does not move from taim to tend. A missing position fails."""
    steps = [_delta(checks, section, "taim", "tend", key) for key in ("HeroX10", "HeroY10")]
    moved = None if None in steps else max(abs(step) for step in steps if step is not None)
    ok = moved is not None and moved <= STAND_MOST10
    _report(checks, f"{section} hero stays", ok, f"moved10={moved}")


def _tps_shot(checks: Checks, section: str, floater: str | None, shots: int = 1) -> None:
    """One aim click plus one click on cooldown: `shots` shots, one text at most."""
    aiming = shots == 1
    (checks.true if aiming else checks.false)(section, "taim", "AimActive")
    checks.eq(section, "taim", "ShotKind", 0)
    # R-TPS-50, R-TPS-58: two clicks, the second on cooldown, one shot.
    checks.moved(section, Change(key="Presses", before="taim", after="tend"), 2 * shots)
    checks.moved(section, Change(key="Shots", before="taim", after="tend"), shots)
    (checks.true if aiming else checks.false)(section, "tshot", "ShotSeen")
    # The shot texts are off (2026-11-17): no text of any kind. `floater`
    # names the text the shot would have shown.
    for key in FLOATERS:
        checks.moved(section, Change(key=key, before="taim", after="tend"), 0)
    if aiming:
        shot_clocks(checks, section, again=True)
    _hero_stays(checks, section)
    # The shot is over: no order, no pending outcome, root as before, no UI target.
    checks.false(section, "tend", "AttackOrder")
    checks.eq(section, "tend", "ShotKind", 0)
    checks.eq(section, "tend", "Root", checks.value(section, "taim", "Root"))
    checks.true(section, "tend", "TargetNone")


def _tps_proxy_shot(checks: Checks, section: str) -> None:
    """R-TPS-53, 54, 59: the shot went to the proxy, inside weapon range, undamaged."""
    checks.true(section, "tshot", "ProxyValid")
    reach = checks.num(section, "tshot", "WeaponRange10")
    dist = checks.num(section, "tshot", "ProxyDist10")
    ok = dist is not None and reach is not None and 0 < dist <= reach
    _report(checks, f"{section} proxy inside weapon range", ok, f"dist10={dist} range10={reach}")
    checks.eq(section, "tshot", "ProxyHp", 1000)
    checks.false(section, "tend", "CrossEnemy")


# A proxy above this height (times 100) is in the air: the shot shows no hit.
AIR_Z100 = 10
TOSH_SHOT, TOSH_AIR_SHOT = "SCOBAToshShot", "SCOBAToshAirShot"


def _air_rule(checks: Checks, section: str) -> None:
    """A proxy in the air takes the shot effect without a hit; on the ground the weapon effect."""
    height = checks.num(section, "tshot", "ProxyZ100")
    want = TOSH_AIR_SHOT if height is not None and height > AIR_Z100 else TOSH_SHOT
    print(f"{section} raw ProxyZ100={height}")
    checks.eq(section, "tshot", "ShotEffect", want)


def _shot_cases(checks: Checks, prefix: str) -> None:
    for name in ("enemy", "far"):
        raw = {
            key: checks.num(f"{prefix}_{name}", "taim", key)
            for key in ("EnemyRayT100", "PickRay", "CrossType", "CamPitch")
        }
        print(f"{prefix}_{name} raw pick {raw}")
    section = f"{prefix}_enemy"
    checks.true(section, "taim", "CrossEnemy")
    checks.true(section, "taim", "InRange")
    checks.eq(section, "taim", "ReticleKind", RETICLE_ENEMY)
    _tps_shot(checks, section, None)
    # R-TPS-52: the enemy takes the damage. Raw: life at tend, before a slow
    # missile may have landed.
    checks.raw(section, "tend", ("EnemyHp",))
    checks.raw(section, "tlate", ("EnemyHp",))
    aimed_life = checks.need_num(section, "taim", "EnemyHp")
    if aimed_life is not None:
        checks.lt(section, "tlate", "EnemyHp", aimed_life)
    # One shot only: no further shot or text after tend.
    checks.eq(section, "tlate", "Shots", checks.value(section, "tend", "Shots"))

    section = f"{prefix}_far"
    checks.true(section, "taim", "CrossEnemy")
    checks.false(section, "taim", "InRange")
    checks.eq(section, "taim", "ReticleKind", RETICLE_ENEMY_FAR)
    _tps_shot(checks, section, "FloatRange")
    # R-TPS-53: the shot fires, the enemy takes nothing, also after flight time.
    checks.eq(section, "tend", "EnemyHp", checks.value(section, "taim", "EnemyHp"))
    checks.eq(section, "tlate", "EnemyHp", checks.value(section, "taim", "EnemyHp"))
    checks.true(section, "tshot", "ProxyValid")
    checks.eq(section, "tshot", "ProxyHp", 1000)

    section = f"{prefix}_sky"
    pitch = checks.num(section, "taim", "CamPitch")
    looks_up = pitch is not None and (pitch < 0 or pitch > HALF_TURN)
    _report(checks, f"{section} camera looks up", looks_up, f"pitch={pitch}")
    _tps_shot(checks, section, "FloatMiss")
    _tps_proxy_shot(checks, section)
    checks.eq(section, "taim", "ReticleKind", RETICLE_NORMAL)
    # R-TPS-73: the sky shot aims above the ground.
    checks.gt(section, "tshot", "ProxyZ100", 100)
    # R-TPS-85: the crosshair and the text are layout frames, hooked up.
    checks.true(section, "taim", "CrosshairHooked")
    # The texts are off: none is shown.
    checks.eq(section, "tshot", "TextShown", 0)

    section = f"{prefix}_friendly"
    checks.true(section, "taim", "CrossAlly")
    checks.eq(section, "taim", "ReticleKind", RETICLE_FRIENDLY)
    _tps_shot(checks, section, "FloatFriendly")
    # R-TPS-55: a real shot at the unit, no damage.
    life = checks.num(section, "taim", "AllyHp")
    _report(checks, f"{section} ally alive", life is not None and life > 0, f"life={life}")
    checks.eq(section, "tend", "AllyHp", life)


# Tosh weapon range as the engine reports it, times 10. It includes the +2
# of the hero behavior UnitDirectControl and is twice the stock in-game
# range 7.
TOSH_RANGE10 = {"Tosh": 140, "ToshAuto": 140}


def _check_ranges(checks: Checks, section: str, weapons: dict[str, int]) -> None:
    for weapon, range10 in weapons.items():
        checks.eq(section, "taim", f"Range10_{weapon}", range10)


def check_shot(checks: Checks) -> None:
    _check_ranges(checks, "tps_shot_enemy", TOSH_RANGE10)
    # The enemy stands beyond the stock range 7 and inside the doubled one.
    checks.between("tps_shot_enemy", "taim", "Distance", 80, 135)
    # The far enemy stands outside the doubled range, on the crosshair ray.
    checks.between("tps_shot_far", "taim", "Distance", 145, 200)
    _shot_cases(checks, "tps_shot")
    # A hit on a unit runs the weapon effect. A sky shot is in the air.
    checks.eq("tps_shot_enemy", "tshot", "ShotEffect", TOSH_SHOT)
    # Negative case: a hit shows no shot text.
    checks.eq("tps_shot_enemy", "tshot", "TextShown", 0)
    checks.eq("tps_shot_friendly", "tshot", "ShotEffect", TOSH_SHOT)
    checks.eq("tps_shot_sky", "tshot", "ShotEffect", TOSH_AIR_SHOT)
    _air_rule(checks, "tps_shot_far")
    section = "tps_shot_ground"
    _tps_shot(checks, section, "FloatMiss")
    _tps_proxy_shot(checks, section)
    checks.eq(section, "taim", "ReticleKind", RETICLE_NORMAL)
    # Negative case: a miss that lands on the ground keeps its hit.
    checks.between(section, "tshot", "ProxyZ100", 0, AIR_Z100)
    checks.eq(section, "tshot", "ShotEffect", TOSH_SHOT)
    # Negative case, R-TPS-51: a click while not aiming fires nothing.
    section = "tps_shot_noaim"
    checks.true(section, "taim", "CrossEnemy")
    _tps_shot(checks, section, None, shots=0)
    checks.eq(section, "tend", "EnemyHp", checks.value(section, "taim", "EnemyHp"))
    checks.false(section, "tshot", "AttackOrder")
    _check_shot_walk(checks)
    _check_shot_stop(checks)


def _check_shot_stop(checks: Checks) -> None:
    """A stop order after the click does not cancel the shot or block the next click."""
    section = "tps_shot_stop"
    checks.eq(section, "taim", "CrossType", "none")
    # Negative case: the click never holds an attack order.
    checks.false(section, "tpress", "AttackOrder")
    checks.moved(section, Change(key="Shots", before="taim", after="tstop"), 1)
    checks.moved(section, Change(key="FloatMiss", before="taim", after="tstop"), 0)
    checks.eq(section, "tstop", "ShotKind", 0)
    # The next click fires one more shot, with no text.
    checks.true(section, "tshot", "ShotSeen")
    checks.moved(section, Change(key="Shots", before="taim", after="tend"), 2)
    checks.moved(section, Change(key="FloatMiss", before="taim", after="tend"), 0)
    checks.eq(section, "tend", "ShotKind", 0)


def _check_shot_walk(checks: Checks) -> None:
    """R-TPS-61: one click while walking, one shot, and the walk does not slow."""
    section = "tps_shot_walk"
    checks.true(section, "taim", "AimActive")
    checks.true(section, "taim", "Forward")
    checks.true(section, "taim", "MoveOrder")
    base = checks.num(section, "", "BasePath1000")
    shot = checks.num(section, "", "ShotPath1000")
    # The hero really walks in the second before the click.
    walks = base is not None and base >= WALK_BASE_MIN1000
    _report(checks, f"{section} walks before the click", walks, f"base1000={base}")
    # The second after the click covers the same path. One stalled game
    # loop out of 16 would cost 6%.
    ok = base is not None and shot is not None and shot >= base * WALK_KEEP
    _report(checks, f"{section} walk keeps its speed through the shot", ok, f"shot1000={shot} base1000={base}")
    # Negative case: the click never replaces the move order.
    for tag in ("tpress", "tshot", "tend"):
        checks.false(section, tag, "AttackOrder")
        checks.true(section, tag, "MoveOrder")
    # The shot fires: effect, cooldown, button clock. No text.
    checks.moved(section, Change(key="Shots", before="taim", after="tend"), 1)
    for key in FLOATERS:
        checks.moved(section, Change(key=key, before="taim", after="tend"), 0)
    shot_clocks(checks, section, again=False)
    _tps_proxy_shot(checks, section)
    # No shot state is left.
    checks.eq(section, "tend", "ShotKind", 0)
    checks.true(section, "tend", "TargetNone")
