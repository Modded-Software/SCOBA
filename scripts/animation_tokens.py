"""Allowed StarCraft II M3 animation name tokens."""

from __future__ import annotations

ALLOWED_ANIMATION_TOKENS = frozenset(
    {
        "Attack",
        "Birth",
        "Blink",
        "Block",
        "Build",
        "Burrow",
        "Channel",
        "Cloak",
        "Corrupted",
        "Creep",
        "Dance",
        "Death",
        "Detect",
        "Dialogue",
        "Fidget",
        "Flail",
        "Fling",
        "Freeze",
        "Gather",
        "Jump",
        "Kill",
        "Land",
        "Listen",
        "Load",
        "Morph",
        "NearImpact",
        "Penetrate",
        "Pickup",
        "Placement",
        "Pose",
        "Reload",
        "Restart",
        "Run",
        "Shield",
        "Spell",
        "Stand",
        "Standup",
        "Talk",
        "Taunt",
        "Turn",
        "Unburrow",
        "Unload",
        "Victory",
        "Walk",
        "Work",
        "Attached",
        "Cover",
        "Dead",
        "Fly",
        "Thrown",
        "Ready",
        "Unpowered",
        "Wounded",
        "Blast",
        "Disintegrate",
        "Eat",
        "Electrocute",
        "Eviscerate",
        "Fire",
        "Silentkill",
        "Squish",
        "Forward",
        "Back",
        "Left",
        "Right",
        "Inferior",
        "Equal",
        "Superior",
        "Angry",
        "Dominant",
        "Happy",
        "Scared",
        "AngryEyes",
        "FearEyes",
        "HappyEyes",
        "SadEyes",
        "SeriousEyes",
        "SurpriseEyes",
        "Arm",
        "Chest",
        "Eye",
        "Leg",
        "Adjutant",
        "Dehaka",
        "Evomaster",
        "Horner",
        "Kerrigan",
        "Lasarra",
        "Raynor",
        "Stukov",
        "Valerian",
        "Zagara",
        "Click",
        "Highlight",
        "Hover",
        "Close",
        "Far",
        "Double",
        "Alternate",
        "Complex",
        "Simple",
        "Small",
        "Medium",
        "Large",
        "Slow",
        "Fast",
        "Turbo",
        "Enemy",
        "Lighting",
        "Glow",
        "Portrait",
        "Custom",
        "GLBirth",
        "GLStand",
        "GLDeath",
        "GLDead",
        "Default",
        "Protoss",
        "Terran",
        "Zerg",
        "Start",
        "End",
        "Zero",
        "One",
        "Two",
        "Three",
        "Four",
        "Five",
        "Six",
        "Seven",
        "Eight",
        "Nine",
        "Alternateex",
        "Berserk",
        "Bone",
        "Chain",
        "Complete",
        "Critical",
        "Decay",
        "Defend",
        "Drain",
        "EatTree",
        "Entangle",
        "Fill",
        "Flesh",
        "Gold",
        "Hit",
        "Light",
        "Looping",
        "Lumber",
        "Moderate",
        "Off",
        "Puke",
        "Severe",
        "Slam",
        "Spiked",
        "Spin",
        "StageFirst",
        "StageSecond",
        "StageThird",
        "StageFourth",
        "StageFifth",
        "Swim",
        "Throw",
        "Upgrade",
    }
)
ALLOWED_ANIMATION_TOKENS |= frozenset(str(index).zfill(2) for index in range(1, 100))
ALLOWED_ANIMATION_TOKENS |= frozenset(chr(index) for index in range(ord("A"), ord("Z") + 1))


def animation_tokens(text: str) -> list[str]:
    return [token for token in text.replace(",", " ").split() if token]


def invalid_animation_tokens(text: str) -> list[str]:
    return [token for token in animation_tokens(text) if token not in ALLOWED_ANIMATION_TOKENS]


class EmptyAnimationName(ValueError):
    def __init__(self) -> None:
        super().__init__("animation name is empty")


class UnknownAnimationTokens(ValueError):
    def __init__(self, invalid: list[str], text: str) -> None:
        super().__init__(f"unknown animation tokens {invalid} in {text!r}")


def validate_animation_name(text: str) -> str:
    if not animation_tokens(text):
        raise EmptyAnimationName
    invalid = invalid_animation_tokens(text)
    if invalid:
        raise UnknownAnimationTokens(invalid, text)
    return text


def normalized_animation_name(text: str) -> str:
    validate_animation_name(text)
    return " ".join(animation_tokens(text))
