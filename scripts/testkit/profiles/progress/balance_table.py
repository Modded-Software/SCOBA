"""The skill table of REQ-PROGRESSION 3.9 (R-PROG-80..90), as data.

Index = row * 4 + tree (support, defense, offense, specialist). Each entry:
ability id, energy cost, cooldown in seconds, cast range (None: no target).
The `balance` group compares the game's catalog with it.
"""

from __future__ import annotations

ROW_COST = (15.0, 25.0, 35.0, 45.0, 55.0)  # R-PROG-80
ROW_COOLDOWN = (8.0, 12.0, 16.0, 20.0, 26.0)  # R-PROG-82
ULT_COST = 75.0
RANGE = 35.0  # R-PROG-83
BLINK_RANGE = 40.0  # R-PROG-83
NUKE_RANGE = 50.0  # R-PROG-83
ENERGY_REGEN = 1.0  # R-PROG-81

# Rows 1 to 5: (id, range). None: the skill has no target.
_ROWS = (
    (("heal", RANGE), ("VoodooShield", None), ("HydraliskFrenzy", None), ("ZHybridGravitonPrison", RANGE)),
    (("GuardianShield", None), ("BlindingCloud", RANGE), ("Irradiate", RANGE), ("ForceField", RANGE)),
    (("InvulnerabilityShield", RANGE), ("SpectreShield", RANGE), ("MindBlast", RANGE), ("TemporalField", RANGE)),
    (("NanoRepair", RANGE), ("ZeratulBlink", BLINK_RANGE), ("KarassPsiStorm", RANGE), ("StunningBlast", RANGE)),
    (("Frenzy", RANGE), ("RogueGhostCloak", None), ("Implosion", RANGE), ("ArtanisVortex", RANGE)),
)
# The ultimates keep their stock cast; cost 75 (R-PROG-80), cooldown 60 to 90.
_ULTS = (
    ("SummonCompanion", 90.0, None),
    ("BansheeCloak", 60.0, None),
    ("HeroNuclearStrike", 90.0, NUKE_RANGE),
    ("ZHybridPsionicShockwave", 60.0, None),
)


# R-PROG-83, operator 2026-12-05: areas 1.5 times the 2026-12-02 values,
# times 1.5 times. "id/field": value, read from the effect catalog.
EFFECTS = {
    "SCOBANanoRepairSearch/AreaArray[0].Radius": 7.5,
    "IrradiateInitialDamage/AreaArray[0].Radius": 4.5,
    "IrradiateSearchArea/AreaArray[0].Radius": 4.5,
    "MindBlastSearch/AreaArray[0].Radius": 4.5,
    "KarassPsiStormSearch/AreaArray[0].Radius": 6.0,
    "StunningBlast/AreaArray[0].Radius": 7.5,
    "GuardianShieldSearch/AreaArray[0].Radius": 12.0,
    "BlindingCloudSearch/AreaArray[0].Radius": 6.0,
    "TemporalFieldSearchArea/AreaArray[0].Radius": 7.5,
    "TemporalFieldSearchAreaImpactDummy/AreaArray[0].Radius": 7.5,
    "VortexSearchArea/AreaArray[0].Radius": 6.0,
    "ZHybridPsionicShockwaveSearchArea/AreaArray[0].Radius": 6.0,
    "HeroNukeDamage/AreaArray[0].Radius": 6.0,
    "HeroNukeDamage/AreaArray[1].Radius": 9.0,
    "HeroNukeDamage/AreaArray[2].Radius": 12.0,
    "SCOBANanoRepairPersistent/PeriodCount": 9.0,
    "KarassPsiStormPersistent/PeriodCount": 9.0,
    "GuardianShieldPersistent/PeriodCount": 23.0,
    "BlindingCloudCP/PeriodCount": 18.0,
    "TemporalFieldCreatePersistent/PeriodCount": 144.0,
    "VortexCreatePersistent/PeriodCount": 120.0,
}
# "id/Duration": seconds, read from the behavior catalog.
BEHAVIORS = {
    "SCOBASpectreShield/Duration": 9.0,
    "VoodooShield/Duration": 7.5,
    "HydraliskFrenzy/Duration": 15.0,  # operator 2026-12-05: longer than its cooldown
    "ZHybridGravitonPrison/Duration": 3.0,
    "Irradiate/Duration": 11.5,
    "ForceFieldFate/Duration": 11.5,
    "InvulnerabilityShield/Duration": 6.0,
    "MindBlastStun/Duration": 3.0,
    "StunningBlast/Duration": 3.0,
    "Frenzy/Duration": 15.0,
}
# A hold or stun on an enemy lasts at most this long (R-PROG-83).
HOLD_CAP = 3.0
HOLDS = ("ZHybridGravitonPrison/Duration", "MindBlastStun/Duration", "StunningBlast/Duration")


def table() -> tuple[tuple[str, float, float, float | None], ...]:
    rows = [(abil, ROW_COST[r], ROW_COOLDOWN[r], rng) for r, row in enumerate(_ROWS) for abil, rng in row]
    rows += [(abil, ULT_COST, cd, rng) for abil, cd, rng in _ULTS]
    return tuple(rows)


SKILLS = table()
