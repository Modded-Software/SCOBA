"""Per-unit patches over the data rules (operator 2026-12-09).

scripts/data/unit_patches.toml declares the special cases: one table per
unit type, with a reason, and per system what it overrides:

- scale: keys of the unit's rule in scripts/data/unit_scale.json (visual,
  factor, floor, ...). They win over the profile's (mapgen/unitscale/config).
- footfall: size, the unit's footstep size in place of the roster rule's
  (footfall/roster.py, footfall/fx.py).

A patch is validated when read: an unknown system, an unknown footfall key
or size, or a missing reason stops the build.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import tomllib
from pydantic import Field, JsonValue

from project_root import project_root
from records import Frozen

PATCHES = project_root() / "scripts" / "data" / "unit_patches.toml"

type Size = Literal["Small", "Medium", "Large"]


class FootfallPatch(Frozen):
    size: Size | None = None


class Patch(Frozen):
    """One unit's patch."""

    reason: str
    scale: dict[str, JsonValue] = Field(default_factory=dict)
    footfall: FootfallPatch = FootfallPatch()


class NoReason(SystemExit):
    def __init__(self, unit: str) -> None:
        super().__init__(f"{PATCHES.name}: [{unit}] needs a reason")


def read(path: Path | None = None) -> dict[str, Patch]:
    """Unit type -> its patch."""
    body = tomllib.loads((PATCHES if path is None else path).read_text(encoding="utf-8"))
    out = {str(unit): Patch.model_validate(table) for unit, table in body.items()}
    for unit, patch in out.items():
        if not patch.reason.strip():
            raise NoReason(unit)
    return out


def scale(unit: str, patches: dict[str, Patch] | None = None) -> dict[str, JsonValue]:
    """The unit's scale keys from its patch; empty without one."""
    found = (read() if patches is None else patches).get(unit)
    return {} if found is None else dict(found.scale)


def footfall_size(unit: str, patches: dict[str, Patch] | None = None) -> Size | None:
    """The unit's patched footstep size; None: the rule's."""
    found = (read() if patches is None else patches).get(unit)
    return None if found is None else found.footfall.size
