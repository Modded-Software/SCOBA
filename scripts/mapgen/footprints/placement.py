"""Placed trees and spores of a map's Objects file, and their blockers."""

from __future__ import annotations

import re

import numpy as np

from . import config
from .blocker import Blocker, build_blocker, disk_blocker
from .catalog import attr, tree_actor_id
from .slices import Slices, feet_slices, residual_rotation, segments_world

SHOWN = 120  # characters of a placed object a message quotes
EVEN = 1e-6  # x and y scales closer than this are one scale


class NoScale(ValueError):
    def __init__(self, block: str) -> None:
        super().__init__(f"placed object has no Scale: {block[:SHOWN]}")


class UnevenScale(ValueError):
    def __init__(self, block: str) -> None:
        super().__init__(f"placed object has uneven xy Scale: {block[:SHOWN]}")


class NoId(ValueError):
    def __init__(self, block: str) -> None:
        super().__init__(f"placed object has no Id: {block[:SHOWN]}")


class UnmeasuredVariation(ValueError):
    def __init__(self, key: str) -> None:
        super().__init__(f"{config.TREE_TYPE} variation {key} has no measured model")


def tree_pattern(type_pattern: str) -> re.Pattern[str]:
    return re.compile(r'<ObjectDoodad\b[^>]*\bType="' + type_pattern + r'"[^>]*>')


def placed_scale(block: str) -> float:
    value = attr(block, "Scale")
    if value is None:
        raise NoScale(block)
    parts = [float(v) for v in value.split(",")]
    if abs(parts[0] - parts[1]) > EVEN:
        raise UnevenScale(block)
    return parts[0]


def placed_id(block: str) -> str:
    ident = attr(block, "Id")
    if ident is None:
        raise NoId(block)
    return ident


def tree_variations(variation: int) -> list[str]:
    keys = [str(variation)]
    if variation >= config.TREE_VARIATION_COUNT:
        keys.append(str(variation % config.TREE_VARIATION_COUNT))
    return keys


def tree_outlines(data: Slices, block: str) -> list[np.ndarray]:
    """Feet-height outlines of one placed tree, scaled and turned by the residual rotation."""
    # The editor leaves out a Variation of 0 and a Rotation of 0.
    variation_text = attr(block, "Variation")
    variation = 0 if variation_text is None else int(variation_text)
    scale = placed_scale(block)
    rotation_text = attr(block, "Rotation")
    angle = residual_rotation(0.0 if rotation_text is None else float(rotation_text))
    models = data.models[config.TREE_TYPE]
    outlines: list[np.ndarray] = []
    for key in tree_variations(variation):
        if key not in models:
            raise UnmeasuredVariation(key)
        outlines.extend(segments_world(models[key][index], scale, angle) for index in feet_slices(data, scale))
    return outlines


def tree_blocker(data: Slices, block: str) -> Blocker:
    return build_blocker(f"tree {placed_id(block)}", tree_outlines(data, block))


def size_trees(text: str, data: Slices) -> tuple[str, list[Blocker]]:
    """Objects text with each stock tree retyped to its sized actor, and the blockers."""
    blockers: list[Blocker] = []

    def repl(match: re.Match[str]) -> str:
        block = match.group(0)
        blocker = tree_blocker(data, block)
        blockers.append(blocker)
        return re.sub(r'\bType="[^"]*"', f'Type="{tree_actor_id(blocker.polygon)}"', block, count=1)

    return tree_pattern(config.TREE_TYPE).sub(repl, text), blockers


def size_spores(text: str, data: Slices) -> dict[str, Blocker]:
    """One round blocker per spore type, sized from its largest placed instance."""
    scales: dict[str, float] = {}
    for match in re.finditer(r'<ObjectUnit\b[^>]*\bUnitType="([^"]+)"[^>]*>', text):
        unit = match.group(1)
        if unit in config.SPORE_UNITS:
            scale = placed_scale(match.group(0))
            scales[unit] = max(scales[unit], scale) if unit in scales else scale
    blockers = {}
    for unit, scale in scales.items():
        slices = data.models[unit]["0"]
        outlines = [segments_world(slices[i], scale, 0.0) for i in feet_slices(data, scale)]
        blockers[unit] = disk_blocker(unit, outlines)
    return blockers
