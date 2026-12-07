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
}
