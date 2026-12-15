"""Shared constants of the weapons profile parts (REQ-WEAPONS).

The map's magazine and reload values (systems/weapons/magazine,
ui/weapons_labels) and the raw bank keys every magazine/reload snap banks.
"""

from __future__ import annotations

from testkit.checks import Change

# The map's constants (systems/weapons/magazine, ui/weapons_labels).
CAPACITY = 30
CAST_MS = 1500
COOLDOWN_MS = 1000
RAW = (
    "Loaded",
    "Capacity",
    "Reloading",
    "Auto",
    "Reloads",
    "Refused",
    "ShotsBlocked",
    "AutoChanges",
    "CastMs",
    "BracketPlays",
    "BracketClears",
    "Behavior",
    "CooldownMs",
    "CmdAutoCast",
    "CmdCooldown",
    "Shots",
    "FireShots",
    "AimActive",
    "Alive",
    "HeroType",
    "HeroIsTosh",
    "AmmoText",
    "ClipText",
    "AmmoString",
    "ClipString",
    "Shown",
    "Pulse",
    "Hooked",
    "AmmoVisible",
    "ClipVisible",
)


def _step(key: str, before: str, after: str) -> Change:
    return Change(key=key, before=before, after=after)
