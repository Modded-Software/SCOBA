"""baseai flight group: camera refollow on the bound Alt+4 Viking and the
Goliath's footfall dust and sound. Scenarios in
scripts/testkit/galaxy/baseai/baseai_feel.galaxy."""

from __future__ import annotations

from testkit.checks import Checks

from .baseai_common import _ok

CAM_NEAR_100 = 400  # camera target within 4 of the bound unit after a refollow
FX_TICKS = 48  # gf_BeFxSeen samples
DUST_SHOWN = 160  # characters of the dust actor text in the log
FX_KINDS = ("D", "W", "S")  # dust, splash, sound actor text per tick


def _restored(checks: Checks, s: str, k: str, name: str) -> None:
    """The camera refollowed at least once and follows the unit (`Follows` is a flag)."""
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


def _texts(checks: Checks, s: str, k: str, f: str) -> list[str]:
    """The actor text of every tick that showed the actor (a missing or empty text: not shown)."""
    found = (checks.text(s, "", f"{k}{f}{t}") for t in range(1, FX_TICKS + 1))
    return [text for text in found if text]


def check_footfall(checks: Checks, s: str) -> None:
    """Goliath on dry ground: dust and sound, no splash."""
    checks.true(s, "", "feelDryOk")
    k = "fxGDry"
    shown = {f: _texts(checks, s, k, f) for f in FX_KINDS}
    n = {f: len(texts) for f, texts in shown.items()}
    dust = shown["D"][0] if shown["D"] else ""
    print(f"{s} raw {k}: dust={n['D']} splash={n['W']} sound={n['S']} dustActor={dust[:DUST_SHOWN]!r}")
    checks.raw(s, "", tuple(k + f for f in ("Ground", "InWater", "Wet", "Slot", "At")))
    _ok(checks, s, "Goliath dry: dust actor", n["D"] > 0, f"ticks={n['D']}")
    _ok(checks, s, "Goliath dry: sound actor", n["S"] > 0, f"ticks={n['S']}")
    _ok(checks, s, "Goliath dry: no splash", n["W"] == 0, f"ticks={n['W']}")


def check_feel_extra(checks: Checks, s: str) -> None:
    checks.true(s, "", "feelBound")
    checks.raw(s, "", ("feelType",))
    check_cam(checks, s)
    check_footfall(checks, s)
