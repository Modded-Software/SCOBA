"""The measured models of the rim falls.

The normal waterfall and the rock come from the water features' file
(scripts/data/water_models.json). The rock waterfalls have their own file
(scripts/data/rim_models.json, measure.py): the water features measure no
rock waterfall.
"""

from __future__ import annotations

from pathlib import Path

from mapgen.waterfeatures import models as water_models
from mapgen.waterfeatures.models import FallsFile, Models, falls_of
from project_root import project_root

from . import config

DATA = project_root() / "scripts" / "data" / "rim_models.json"


class NoMeasuredModel(ValueError):
    def __init__(self, kind: str) -> None:
        super().__init__(f"rim falls: no measured model of {kind}")


def load(path: Path = DATA) -> Models:
    base = water_models.load()
    data = FallsFile.model_validate_json(Path(path).read_text(encoding="utf-8"))
    falls = {**base.falls, **falls_of(data.falls)}
    for kind in (config.ROCK_FALL, config.FALL):
        if kind not in falls:
            raise NoMeasuredModel(kind)
    if config.ROCK_SOURCE not in base.rocks:
        raise NoMeasuredModel(config.ROCK_SOURCE)
    return Models(falls=falls, pipes=base.pipes, rocks=base.rocks)
