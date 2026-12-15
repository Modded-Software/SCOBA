"""Magazine checks (REQ-WEAPONS R-WPN-1, 2, 5, 7, 20).

Group `magazine` (harness: galaxy/weapons/weapons_magazine.galaxy). The two
numbers over the buttons, shots that spend rounds, the empty clip and
auto-reload. Consumption on (operator 2026-12-12).
"""

from __future__ import annotations

from testkit.checks import Checks

from .common import CAPACITY, RAW, _step

MAG = "wp_mag"


def _numbers(checks: Checks, section: str, tag: str) -> None:
    """The two numbers over the buttons, shown on a controlled Tosh."""
    checks.eq(section, tag, "Loaded", CAPACITY)
    checks.eq(section, tag, "Capacity", CAPACITY)
    checks.true(section, tag, "Shown")
    checks.true(section, tag, "Hooked")
    checks.eq(section, tag, "AmmoText", CAPACITY)
    checks.eq(section, tag, "ClipText", CAPACITY)
    checks.eq(section, tag, "AmmoString", f"{CAPACITY:02d}")
    checks.eq(section, tag, "ClipString", f"{CAPACITY:03d}")
    checks.true(section, tag, "AmmoVisible")
    checks.true(section, tag, "ClipVisible")


def _no_numbers(checks: Checks, section: str, tag: str) -> None:
    checks.false(section, tag, "Shown")
    checks.eq(section, tag, "Capacity", 0)
    checks.false(section, tag, "AmmoVisible")
    checks.false(section, tag, "ClipVisible")


def check_magazine(checks: Checks) -> None:
    """R-WPN-1, 2, 5, 7, 20: the numbers, shots that spend rounds, the empty
    clip and auto-reload (consumption on, operator 2026-12-12)."""
    for tag in ("full", "aim", "ten", "empty", "emptyBlock", "autoReload", "member", "kerrigan", "back"):
        checks.raw(MAG, tag, RAW)
    checks.true(MAG, "full", "HeroIsTosh")
    _numbers(checks, MAG, "full")
    checks.true(MAG, "aim", "AimActive")
    # Ten aim shots fire and spend ten rounds: 30 -> 20 (R-WPN-20).
    checks.moved(MAG, _step("FireShots", "aim", "ten"), 10)
    checks.moved(MAG, _step("Shots", "aim", "ten"), 10)
    checks.eq(MAG, "ten", "Loaded", CAPACITY - 10)
    checks.eq(MAG, "ten", "ShotsBlocked", 0)
    # Twenty more empty the clip: 30 shots in all, loaded 0. Running out
    # triggers the reload automatically, even with the autocast off (operator).
    checks.moved(MAG, _step("FireShots", "aim", "empty"), CAPACITY)
    checks.eq(MAG, "empty", "Loaded", 0)
    checks.false(MAG, "empty", "Auto")
    checks.true(MAG, "empty", "Reloading")
    # Negative: an empty clip fires nothing; the press is counted blocked.
    checks.eq(MAG, "", "emptyBlockDelta", 1)
    checks.eq(MAG, "", "emptyShotDelta", 0)
    checks.eq(MAG, "emptyBlock", "Loaded", 0)
    # R-WPN-7: auto-reload on, the shot that empties a fresh clip starts a cast.
    checks.true(MAG, "autoReload", "Reloading")
    checks.eq(MAG, "autoReload", "Loaded", 0)
    # Negative: a driven member and Kerrigan show no numbers, hold no magazine.
    # Driving a squad member keeps the active hero Tosh; the controlled body
    # is the member, so the magazine binds it off.
    member_type = checks.text(MAG, "member", "HeroType")
    member_ok = member_type is not None and member_type not in ("ToshSCOBA", "Tosh")
    checks.report(MAG, "member body is not Tosh", member_ok, f"got={member_type}")
    _no_numbers(checks, MAG, "member")
    checks.false(MAG, "kerrigan", "HeroIsTosh")
    _no_numbers(checks, MAG, "kerrigan")
    # Back on Tosh: the numbers return, a fresh clip full.
    checks.true(MAG, "back", "HeroIsTosh")
    _numbers(checks, MAG, "back")
    # The loaded text keeps two digits: a leading zero under ten
    # (operator 2026-12-14). Two digits and more stay as they are.
    checks.eq(MAG, "", "pad0", "00")
    checks.eq(MAG, "", "pad7", "07")
    checks.eq(MAG, "", "pad30", "30")
    checks.eq(MAG, "", "pad100", "100")
    # The capacity text keeps three digits (operator 2026-12-15).
    checks.eq(MAG, "", "cpad0", "000")
    checks.eq(MAG, "", "cpad6", "006")
    checks.eq(MAG, "", "cpad30", "030")
    checks.eq(MAG, "", "cpad100", "100")
