"""Test profiles: the map each builds and the banks it reads (modules: profile_modules.py)."""

from __future__ import annotations

from pathlib import Path

import workpaths

# Profile -> the test map it builds, below SC2_OUT (SPEC-PATHS).
PROFILE_MAPS = {
    "combat": "SCOBA256_test.SC2Map",
    "aim": "SCOBA256_aimtest.SC2Map",
    "controls": "SCOBA256_controlstest.SC2Map",
    "motion": "SCOBA256_motiontest.SC2Map",
    "pitch": "SCOBA256_pitchtest.SC2Map",
    "aimfreeze": "SCOBA256_aimfreezetest.SC2Map",
    "rungun": "SCOBA256_runguntest.SC2Map",
    "pncprobe": "SCOBA256_pncprobe.SC2Map",
    "tps": "SCOBA256_tpstest.SC2Map",
    "treepath": "SCOBA256_treepath.SC2Map",
    "fprot": "SCOBA256_fprot.SC2Map",
    "flora": "SCOBA256_flora.SC2Map",
    "crushtest": "SCOBA256_crushtest.SC2Map",
    "defenses": "SCOBA256_defenses.SC2Map",
    "fxgallery": "SCOBA256_fxgallery.SC2Map",
    "waterprobe": "SCOBA256_waterprobe.SC2Map",
    "dissolveview": "SCOBA256_dissolveview.SC2Map",
    "dropview": "SCOBA256_dropview.SC2Map",
    "jump": "SCOBA256_jumptest.SC2Map",
    "slowwalk": "SCOBA256_slowwalk.SC2Map",
    "herodrop": "SCOBA256_herodroptest.SC2Map",
    "intro": "SCOBA256_introtest.SC2Map",
    "podbirth": "SCOBA256_podbirth.SC2Map",
    "aimdof": "SCOBA256_aimdof.SC2Map",
    "skyduel": "SCOBA256_skyduel.SC2Map",
    "aircreep": "SCOBA256_aircreep.SC2Map",
    "ui": "SCOBA256_uitest.SC2Map",
    "baseai": "SCOBA256_baseai.SC2Map",
    "roster": "SCOBA256_roster.SC2Map",
    "ground": "SCOBA256_ground.SC2Map",
    "waterfeat": "SCOBA256_waterfeat.SC2Map",
    "hdbake": "SCOBA256_hdbake.SC2Map",
    "loadwait": "SCOBA256_loadwait.SC2Map",
    "cinematic": "SCOBA256_cinematic.SC2Map",
    "progress": "SCOBA256_progress.SC2Map",
    "upgrades": "SCOBA256_upgrades.SC2Map",
    "zones": "SCOBA256_zones.SC2Map",
    "hurt": "SCOBA256_hurt.SC2Map",
    "squad": "SCOBA256_squad.SC2Map",
    "unitscale": "SCOBA256_unitscale.SC2Map",
    "weapons": "SCOBA256_weapons.SC2Map",
    "loot": "SCOBA256_loot.SC2Map",
    "itemprobe": "SCOBA256_itemprobe.SC2Map",
    "bullettime": "SCOBA256_bullettime.SC2Map",
    "radial": "SCOBA256_radial.SC2Map",
}


def profile_output(name: str) -> Path:
    """The test map of profile `name`."""
    return workpaths.path("SC2_OUT") / PROFILE_MAPS[name]


PROFILE_BANKS = {
    "combat": ("SCOBATEST", "SCOBADBG"),
    "aim": ("SCOBAAIMTEST",),
    "controls": ("SCOBACONTROLSTEST",),
    "motion": ("SCOBAMOTIONTEST",),
    "pitch": ("SCOBAPITCHTEST",),
    "aimfreeze": ("SCOBAAIMFREETEST",),
    "rungun": ("SCOBARUNGUNTEST",),
    "pncprobe": ("SCOBAPNCPROBE",),
    "tps": ("SCOBATPSTEST",),
    "treepath": ("SCOBATREEPATH",),
    "fprot": ("SCOBAFPROT",),
    "flora": ("SCOBAFLORA",),
    "crushtest": ("SCOBACRUSH",),
    "defenses": ("SCOBADEFENSES",),
    "fxgallery": (),
    "waterprobe": ("SCOBAWATERPROBE",),
    "dissolveview": ("SCOBADISSOLVE",),
    "dropview": ("SCOBADROPVIEW",),
    "jump": ("SCOBAJUMPTEST",),
    "slowwalk": ("SCOBASLOWWALK",),
    "herodrop": ("SCOBAHERODROP",),
    "intro": ("SCOBAINTRO",),
    "podbirth": ("SCOBAPODBIRTH",),
    "aimdof": ("SCOBAAIMDOF",),
    "skyduel": ("SCOBASKYDUEL",),
    "aircreep": ("SCOBAAIRCREEP",),
    "ui": ("SCOBAUITEST",),
    "baseai": ("SCOBABASEAI",),
    "roster": ("SCOBAROSTER",),
    "ground": ("SCOBAGROUND",),
    "waterfeat": ("SCOBAWATERFEAT",),
    "hdbake": ("SCOBAHDBAKE",),
    "loadwait": ("SCOBALOADWAIT",),
    "cinematic": ("SCOBACINETEST",),
    # The second is the save and wallet groups' own hero save (galaxy/progress/progress_save.galaxy).
    "progress": ("SCOBAPROGRESS", "SCOBAPROGSAVE"),
    # The second is the save group's own hero save (galaxy/upgrades/upgrades_save.galaxy).
    "upgrades": ("SCOBAUPGRADES", "SCOBAUPGSAVE"),
    "zones": ("SCOBAZONES",),
    "hurt": ("SCOBAHURT",),
    "squad": ("SCOBASQUAD",),
    "unitscale": ("SCOBAUNITSCALE",),
    "weapons": ("SCOBAWEAPONS",),
    "loot": ("LOOTREF",),
    "itemprobe": ("SCOBAITEMPROBE",),
    "bullettime": ("SCOBABULLETTIME",),
    "radial": ("SCOBARADIAL",),
}

# Seconds a profile's cases may take, when SC2_CASE_TIMEOUT does not say.
CASE_TIMEOUT = 40.0
PROFILE_TIMEOUTS = {
    "aim": 150.0,
    "pncprobe": 180.0,
    "treepath": 240.0,
    "flora": 300.0,
    "crushtest": 240.0,
    "defenses": 150.0,
    "motion": 80.0,
    "jump": 90.0,
    "slowwalk": 120.0,
    "herodrop": 170.0,
    "roster": 90.0,
    "waterfeat": 150.0,
    "hdbake": 60.0,
    "podbirth": 90.0,
    "aimdof": 60.0,
    "ui": 90.0,
    "progress": 480.0,
    "zones": 180.0,
    "hurt": 120.0,
    "squad": 120.0,
    "intro": 240.0,
    "aircreep": 420.0,
    "baseai": 300.0,
    "pitch": 30.0,
    "aimfreeze": 20.0,
    "weapons": 120.0,
    "loot": 90.0,
    "itemprobe": 90.0,
    "bullettime": 90.0,
}
# Profile -> (the full suite, one group).
SUITE_TIMEOUTS = {
    "combat": (420.0, 90.0),
    "tps": (420.0, 90.0),
    # Nine groups, about 5 min of game time; the angel group alone waits for three pod drops.
    "upgrades": (480.0, 150.0),
    # Nine groups: keys about 30 s of host input, pick 15 s, walk 10 s,
    # middle 20 s, hold 10 s, nav 5 s, back 15 s, squad 10 s, area 20 s,
    # each after a hero reset and a 9 s host gap. 180 s ran out (run
    # 20261216-211258, bank incomplete).
    "radial": (420.0, 80.0),
}
# Combat's keys group: real keys and mouse from the host, about 100 s of them
# (key_combo, key_race). Run 20261127-170350 took 194 s without key_race.
COMBAT_KEYS_TIMEOUT = 300.0


def case_timeout(name: str, group: str) -> float:
    """The case timeout of profile `name` running `group` ("all": the full suite)."""
    if name == "combat" and group == "keys":
        return COMBAT_KEYS_TIMEOUT
    if name in SUITE_TIMEOUTS:
        suite, one = SUITE_TIMEOUTS[name]
        return suite if group == "all" else one
    return PROFILE_TIMEOUTS.get(name, CASE_TIMEOUT)
