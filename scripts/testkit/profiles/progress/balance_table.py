"""The skill table of REQ-PROGRESSION 3.9 (R-PROG-80..90), as data.

Index = row * 4 + tree (support, defense, offense, specialist). Each entry:
ability id, energy cost, cooldown in seconds, cast range (None: no target).
The `balance` group compares the game's catalog with it.
"""

from __future__ import annotations

ROW_COST = (15.0, 25.0, 35.0, 45.0, 55.0)  # R-PROG-80
ROW_COOLDOWN = (6.0, 10.0, 14.0, 18.0, 24.0)  # R-PROG-82
ULT_COST = 75.0
RANGE = 14.0  # R-PROG-83
ENERGY_REGEN = 1.0  # R-PROG-81

# Rows 1 to 5: (id, range). None: the skill has no target.
_ROWS = (
    (("heal", RANGE), ("VoodooShield", None), ("HydraliskFrenzy", None), ("ZHybridGravitonPrison", RANGE)),
    (("GuardianShield", None), ("BlindingCloud", RANGE), ("Irradiate", RANGE), ("ForceField", RANGE)),
    (("InvulnerabilityShield", RANGE), ("SpectreShield", RANGE), ("MindBlast", RANGE), ("TemporalField", RANGE)),
    (("NanoRepair", RANGE), ("ZeratulBlink", 16.0), ("KarassPsiStorm", RANGE), ("StunningBlast", RANGE)),
    (("Frenzy", RANGE), ("RogueGhostCloak", None), ("Implosion", RANGE), ("ArtanisVortex", RANGE)),
)
# The ultimates keep their stock cast; cost 75 (R-PROG-80), cooldown 60 to 90.
_ULTS = (
    ("SummonCompanion", 90.0, None),
    ("BansheeCloak", 60.0, None),
    ("HeroNuclearStrike", 90.0, 20.0),
    ("ZHybridPsionicShockwave", 60.0, None),
)


def table() -> tuple[tuple[str, float, float, float | None], ...]:
    rows = [(abil, ROW_COST[r], ROW_COOLDOWN[r], rng) for r, row in enumerate(_ROWS) for abil, rng in row]
    rows += [(abil, ULT_COST, cd, rng) for abil, cd, rng in _ULTS]
    return tuple(rows)


SKILLS = table()
