"""baseai flight group: hero Viking feel (operator 2026-11-18). Camera
refollow, turn-in-place clip, landed speed, footfall dust and splash.
Scenarios in scripts/testkit/galaxy/baseai/baseai_feel.galaxy."""

from __future__ import annotations

from testkit.checks import Checks

from .baseai_common import _ok

CAM_NEAR_100 = 400  # camera target within 4 of the hero after a refollow
TURN_SCALE_100 = 50  # gf_TurnAnimDefaults: at least 2x slower than the clip
SPEED_RATIO = 1.25  # SCOBAVikingHeroAssault Speed 2.8125 = stock 2.25 + 25 %
SPEED_TOL = 0.05
FX_TICKS = 48  # gf_BeFxSeen samples
WALK_S = 2  # the landed walk lasts this long
DUST_SHOWN = 160  # characters of the dust actor text in the log
FX_KINDS = ("D", "W", "S")  # dust, splash, sound actor text per tick


def _restored(checks: Checks, s: str, k: str, name: str) -> None:
    """The camera refollowed at least once and follows the hero (`Follows` is a flag)."""
    refollows = checks.num(s, "", k + "Refollows")
    follows = checks.value(s, "", k + "Follows")
    ok = refollows is not None and refollows >= 1 and follows is True
    _ok(checks, s, name, ok, f"refollows={refollows} follows={follows}")


def check_cam(checks: Checks, s: str) -> None:
    for k in ("camNeg", "camLost", "camDrop", "camAfter"):
        checks.raw(s, "", tuple(k + f for f in ("Refollows", "Reason", "Follows", "Dist100")))
    checks.eq(s, "", "camNegRefollows", 0)
    checks.true(s, "", "camNegFollows")
    checks.false(s, "", "camLostBefore")
    _restored(checks, s, "camLost", "lost follow restored")
    checks.at_most(s, "", "camLostDist100", CAM_NEAR_100)
    checks.eq(s, "", "camDropRefollows", 0)
    _restored(checks, s, "camAfter", "after the drop: restored")


def check_turn_anim(checks: Checks, s: str) -> None:
    for k in ("taFly", "taLand"):
        checks.raw(s, "", tuple(k + f for f in ("OnMid", "OnEnd", "Starts", "Stops", "Scale100")))
    checks.eq(s, "", "feelLandType", "SCOBAVikingHeroAssault")
    checks.true(s, "", "taLandOnMid")
    checks.false(s, "", "taLandOnEnd")
    checks.eq(s, "", "taLandStarts", 1)
    checks.at_least(s, "", "taLandStops", 1)
    # Script state: the clip is sent at half speed or slower. The look is an
    # operator check.
    sc = checks.num(s, "", "taLandScale100")
    _ok(checks, s, "turn clip time scale <= 0.5", sc is not None and 0 < sc <= TURN_SCALE_100, f"scale100={sc}")
    # Negatives: flying (not configured) and walking play no turn clip.
    checks.eq(s, "", "taFlyStarts", 0)
    for k in ("fxDry", "fxWet"):
        checks.false(s, "", k + "TurnOn")
        checks.eq(s, "", k + "TurnStarts", 0)


def check_speed(checks: Checks, s: str) -> None:
    keys = ("spHero100", "spStock100", "spHeroWalk100")
    checks.raw(s, "", keys)
    got = checks.nums(s, [("", k) for k in keys])
    if got is None or got[0] <= 0 or got[1] <= 0:
        _ok(checks, s, "landed speed", False, f"hero, stock, walk={got}")
        return
    hero, stock, walk = got
    r = hero / stock
    _ok(checks, s, f"landed speed = stock x {SPEED_RATIO}", abs(r - SPEED_RATIO) <= SPEED_TOL, f"ratio={r:.3f}")
    # Engine: the walk over 2 s at that speed.
    w = walk / (WALK_S * hero)
    _ok(checks, s, "landed walk 2 s = speed x 2", abs(w - 1.0) <= SPEED_TOL, f"ratio={w:.3f}")


def _texts(checks: Checks, s: str, k: str, f: str) -> list[str]:
    """The actor text of every tick that showed the actor (a missing or empty text: not shown)."""
    found = (checks.text(s, "", f"{k}{f}{t}") for t in range(1, FX_TICKS + 1))
    return [text for text in found if text]


def check_footfall(checks: Checks, s: str) -> None:
    checks.true(s, "", "feelDryOk")
    checks.true(s, "", "feelWetOk")
    n: dict[str, dict[str, int]] = {}
    for k in ("fxFly", "fxDry", "fxWet", "fxGDry"):
        shown = {f: _texts(checks, s, k, f) for f in FX_KINDS}
        n[k] = {f: len(texts) for f, texts in shown.items()}
        dust = shown["D"][0] if shown["D"] else ""
        print(f"{s} raw {k}: dust={n[k]['D']} splash={n[k]['W']} sound={n[k]['S']} dustActor={dust[:DUST_SHOWN]!r}")
        checks.raw(s, "", tuple(k + f for f in ("Ground", "InWater", "Wet", "Slot", "At")))
    # Dry ground: dust and sound, no splash. Goliath: the control.
    for k, who in (("fxDry", "Viking"), ("fxGDry", "Goliath")):
        _ok(checks, s, f"{who} dry: dust actor", n[k]["D"] > 0, f"ticks={n[k]['D']}")
        _ok(checks, s, f"{who} dry: sound actor", n[k]["S"] > 0, f"ticks={n[k]['S']}")
        _ok(checks, s, f"{who} dry: no splash", n[k]["W"] == 0, f"ticks={n[k]['W']}")
    # Water: splash, no dust.
    _ok(checks, s, "Viking wet: splash actor", n["fxWet"]["W"] > 0, f"ticks={n['fxWet']['W']}")
    _ok(checks, s, "Viking wet: no dust", n["fxWet"]["D"] == 0, f"ticks={n['fxWet']['D']}")
    # Flying: nothing.
    _ok(checks, s, "flying: no footfall actors", sum(n["fxFly"].values()) == 0, f"ticks={n['fxFly']}")


def check_feel_extra(checks: Checks, s: str) -> None:
    checks.true(s, "", "feelBound")
    checks.raw(s, "", ("feelType",))
    check_cam(checks, s)
    check_turn_anim(checks, s)
    check_speed(checks, s)
    check_footfall(checks, s)
