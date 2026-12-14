"""Grenade checks (REQ-WEAPONS R-WPN-50 to 57).

Group `grenade` (harness: galaxy/weapons/weapons_grenade.galaxy). The script
button, the cycling, the targeting phase and the flight path. The throw's
damage, range and friendly filters are the upgrades profile's grenade group;
here the button and the path are new.
"""

from __future__ import annotations

from testkit.checks import Checks

GRENADE = "wp_gren"
GREN_RAW = (
    "Type",
    "Cycles",
    "Idle",
    "Aim",
    "AimStarts",
    "AimEnds",
    "Throws",
    "PathMade",
    "PathGone",
    "PathLive",
    "PathActor",
    "PathX100",
    "PathY100",
    "BtnClicks",
    "BtnShown",
    "BtnType",
    "BtnCd",
    "BtnHooked",
    "IconHooked",
    "CdHooked",
    "ZoomBlocked",
    "BtnVisible",
    "Icon",
    "Alive",
)
PATH_TOTAL = 13  # 12 flight path dots and the landing marker
STUN, BLAST, BURN = 0, 1, 2


def check_grenade(checks: Checks) -> None:
    """R-WPN-50 to 57: the script button, the cycling, the targeting phase and
    the flight path. The throw's damage, range and friendly filters are the
    upgrades profile's grenade group; here the button and the path are new."""
    for tag in (
        "shown",
        "phase",
        "cold",
        "ended",
        "none",
        "kerr",
        "wheel",
        "up",
        "drawn",
        "moved",
        "pathEnd",
        "click",
        "switch",
        "death",
        "reloadEnds",
    ):
        checks.raw(GRENADE, tag, GREN_RAW)
    # R-WPN-50: the button, icon and cooldown label hook up; shown for a
    # controlled Tosh with the chosen type (Stun first), its icon, no cooldown.
    _grenade_shown(checks)
    # R-WPN-52, 57: the click enters the phase and makes the path (12 dots and
    # the landing marker), the actors live.
    checks.true(GRENADE, "phase", "Aim")
    checks.eq(GRENADE, "phase", "AimStarts", 1)
    checks.eq(GRENADE, "phase", "BtnClicks", 1)
    checks.eq(GRENADE, "phase", "PathMade", PATH_TOTAL)
    checks.eq(GRENADE, "phase", "PathLive", PATH_TOTAL)
    checks.true(GRENADE, "phase", "PathActor")
    # R-WPN-54: a throw puts the type's 8 s cooldown on the button.
    checks.eq(GRENADE, "cold", "Throws", 1)
    checks.between(GRENADE, "cold", "BtnCd", 7, 8)
    # R-WPN-55, 57: the phase end removes the path.
    checks.false(GRENADE, "ended", "Aim")
    checks.eq(GRENADE, "ended", "AimEnds", 1)
    checks.eq(GRENADE, "ended", "PathGone", PATH_TOTAL)
    checks.eq(GRENADE, "ended", "PathLive", 0)
    checks.false(GRENADE, "ended", "PathActor")
    # Negative: no rank and Kerrigan hide the button.
    checks.false(GRENADE, "none", "BtnShown")
    checks.false(GRENADE, "none", "BtnVisible")
    checks.eq(GRENADE, "none", "Type", -1)
    checks.false(GRENADE, "kerr", "BtnShown")
    checks.false(GRENADE, "kerr", "BtnVisible")
    # R-WPN-51: Ctrl+G / the wheel cycle Stun and Burning (no Explosive).
    checks.eq(GRENADE, "", "ctrlSeq", f"{BURN}{STUN}{BURN}{STUN}")
    checks.eq(GRENADE, "", "ctrlCycles", 4)
    # The wheel while G held: the type changes, the aim stays, the zoom is held
    # back and the camera does not move.
    checks.true(GRENADE, "wheel", "Aim")
    checks.true(GRENADE, "wheel", "ZoomBlocked")
    checks.gt(GRENADE, "wheel", "Type", checks.num(GRENADE, "", "wheelType0") or 0)
    checks.between(GRENADE, "", "wheelDistDelta100", -50, 50)
    # The release ends the aim and frees the zoom.
    checks.false(GRENADE, "up", "Aim")
    checks.false(GRENADE, "up", "ZoomBlocked")
    # R-WPN-57: the path is drawn in the aim and follows it when the aim moves.
    _grenade_path(checks)
    # R-WPN-53: the click in the phase throws and fires no shot, picks no UI target.
    checks.eq(GRENADE, "click", "Throws", 1)
    checks.eq(GRENADE, "", "clickShotDelta", 0)
    checks.false(GRENADE, "", "clickTarget")
    # R-WPN-55: a hero switch and death end the button phase and throw nothing.
    checks.false(GRENADE, "switch", "Aim")
    checks.eq(GRENADE, "switch", "AimEnds", 1)
    checks.eq(GRENADE, "switch", "Throws", 0)
    checks.false(GRENADE, "death", "Aim")
    checks.false(GRENADE, "death", "Alive")
    checks.eq(GRENADE, "death", "Throws", 0)
    # SPEC-WEAPONS 3: a reload ends the grenade phase; the two never stack.
    checks.false(GRENADE, "reloadEnds", "Aim")
    checks.true(GRENADE, "", "reloadEndsReloading")
    # R-WPN-56: an Explosive throw hurts the enemy, never own, allied or Tosh.
    _grenade_ff(checks)


def _grenade_shown(checks: Checks) -> None:
    """R-WPN-50: the button, icon and cooldown label hook up for a controlled Tosh."""
    checks.true(GRENADE, "shown", "BtnHooked")
    checks.true(GRENADE, "shown", "IconHooked")
    checks.true(GRENADE, "shown", "CdHooked")
    checks.true(GRENADE, "shown", "BtnShown")
    checks.true(GRENADE, "shown", "BtnVisible")
    checks.eq(GRENADE, "shown", "BtnType", STUN)
    checks.eq(GRENADE, "shown", "Type", STUN)
    checks.eq(GRENADE, "shown", "BtnCd", 0)
    icon = checks.text(GRENADE, "shown", "Icon")
    checks.report(GRENADE, "the icon is the Stun type's", icon is not None and "mindblast" in icon, f"got={icon}")


def _grenade_path(checks: Checks) -> None:
    """R-WPN-57: the path is drawn in the aim, follows it when the aim moves,
    and is removed when the aim ends."""
    checks.eq(GRENADE, "drawn", "PathMade", PATH_TOTAL)
    checks.eq(GRENADE, "drawn", "PathLive", PATH_TOTAL)
    checks.true(GRENADE, "drawn", "PathActor")
    dx = checks.num(GRENADE, "drawn", "PathX100")
    dy = checks.num(GRENADE, "drawn", "PathY100")
    mx = checks.num(GRENADE, "moved", "PathX100")
    my = checks.num(GRENADE, "moved", "PathY100")
    moved = None not in (dx, dy, mx, my) and (mx != dx or my != dy)
    checks.report(GRENADE, "the path follows the aim", moved, f"drawn=({dx},{dy}) moved=({mx},{my})")
    checks.eq(GRENADE, "pathEnd", "PathGone", PATH_TOTAL)
    checks.eq(GRENADE, "pathEnd", "PathLive", 0)
    checks.false(GRENADE, "pathEnd", "Aim")


def _grenade_ff(checks: Checks) -> None:
    """R-WPN-56: an Explosive throw hurts the enemy, never own, allied or Tosh.
    The exact damage by rank is R-UPG-38, the upgrades grenade group."""
    checks.raw(GRENADE, "", ("ffLossA", "ffLossOwn", "ffLossAlly", "ffLossHero", "ffThrows", "ffType"))
    checks.eq(GRENADE, "", "ffThrows", 1)
    checks.eq(GRENADE, "", "ffType", BLAST)
    checks.between(GRENADE, "", "ffLossA", 9000, 21000)
    checks.eq(GRENADE, "", "ffLossOwn", 0)
    checks.eq(GRENADE, "", "ffLossAlly", 0)
    checks.eq(GRENADE, "", "ffLossHero", 0)
