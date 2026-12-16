"""Test profile -> its module. A package profile runs from its `spec`.

Apart from registry.py: every profile imports registry.py, so the profile
modules are imported here, where no profile imports them back.
"""

from __future__ import annotations

from types import ModuleType

from . import (
    aim,
    aimdof,
    aimfreeze,
    aircreep,
    cinematic,
    combat,
    controls,
    crushtest,
    flora,
    fprot,
    ground,
    hdbake,
    herodrop,
    hurt,
    intro,
    jump,
    loadwait,
    motion,
    pitch,
    podbirth,
    roster,
    rungun,
    skyduel,
    slowwalk,
    squad,
    tps,
    treepath,
    ui,
    waterfeat,
    waterprobe,
)
from .baseai import spec as baseai_spec
from .bullettime import spec as bullettime_spec
from .defenses import spec as defenses_spec
from .itemprobe import spec as itemprobe_spec
from .loot import spec as loot_spec
from .pncprobe import spec as pncprobe_spec
from .progress import spec as progress_spec
from .radial import spec as radial_spec
from .unitscale import spec as unitscale_spec
from .upgrades import spec as upgrades_spec
from .weapons import spec as weapons_spec
from .zones import spec as zones_spec

PROFILE_MODULES: dict[str, ModuleType] = {
    "combat": combat,
    "aim": aim,
    "controls": controls,
    "pitch": pitch,
    "motion": motion,
    "aimfreeze": aimfreeze,
    "rungun": rungun,
    "pncprobe": pncprobe_spec,
    "tps": tps,
    "treepath": treepath,
    "fprot": fprot,
    "flora": flora,
    "crushtest": crushtest,
    "defenses": defenses_spec,
    "waterprobe": waterprobe,
    "jump": jump,
    "slowwalk": slowwalk,
    "herodrop": herodrop,
    "intro": intro,
    "podbirth": podbirth,
    "aimdof": aimdof,
    "skyduel": skyduel,
    "aircreep": aircreep,
    "ui": ui,
    "baseai": baseai_spec,
    "roster": roster,
    "ground": ground,
    "waterfeat": waterfeat,
    "hdbake": hdbake,
    "loadwait": loadwait,
    "cinematic": cinematic,
    "progress": progress_spec,
    "upgrades": upgrades_spec,
    "zones": zones_spec,
    "hurt": hurt,
    "squad": squad,
    "unitscale": unitscale_spec,
    "weapons": weapons_spec,
    "loot": loot_spec,
    "itemprobe": itemprobe_spec,
    "bullettime": bullettime_spec,
    "radial": radial_spec,
}


class UnknownProfile(SystemExit):
    """A profile name with no module."""

    def __init__(self, name: str) -> None:
        super().__init__(f"unknown test profile: {name}")


def profile_module(name: str) -> ModuleType:
    """The module of profile `name`; UnknownProfile when it has none."""
    module = PROFILE_MODULES.get(name)
    if module is None:
        raise UnknownProfile(name)
    return module
