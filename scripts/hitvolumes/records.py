"""The records of scripts/data/hit_volumes.json.

A unit record carries only the keys its kind of measure wrote: a type
without an actor has source and actors, a resolved type without a volume
adds the actor chain and reason, a measured type adds scale, reach and
shapes. Each record keeps that set (exclude_unset), so a load and a dump
give the same file, byte for byte.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

type Vec3 = tuple[float, float, float]
type Axes = tuple[Vec3, Vec3, Vec3]
VERSION = 2


class _Tagged(BaseModel):
    """A shape. Its kind tag k counts as set even when left at its default:
    the file is written with exclude_unset, and read needs k to pick the kind."""

    model_config = ConfigDict(frozen=True)

    def model_post_init(self, context: object, /) -> None:
        self.model_fields_set.add("k")


class Sphere(_Tagged):
    """c centre, r radius."""

    model_config = ConfigDict(frozen=True)

    k: Literal["sphere"] = "sphere"
    c: Vec3
    r: float


class Capsule(_Tagged):
    """a, b segment ends, r radius."""

    model_config = ConfigDict(frozen=True)

    k: Literal["capsule"] = "capsule"
    a: Vec3
    b: Vec3
    r: float


class Box(_Tagged):
    """c centre, u three unit axes, h three half sizes."""

    model_config = ConfigDict(frozen=True)

    k: Literal["box"] = "box"
    c: Vec3
    u: Axes
    h: Vec3


type Shape = Annotated[Sphere | Capsule | Box, Field(discriminator="k")]


class UnitRecord(BaseModel):
    """One unit type. The keys follow the measure that wrote it (module doc)."""

    model_config = ConfigDict(frozen=True, validate_by_name=True, validate_by_alias=True, serialize_by_alias=True)

    source: str
    reason: str = ""
    actor: str = ""
    model: str = ""
    m3: str = ""
    files: list[str] = Field(default_factory=list)
    actors: list[str] = Field(default_factory=list)
    models: list[str] = Field(default_factory=list)
    scale: Vec3 | None = None
    actor_scale: Vec3 | None = Field(default=None, alias="actorScale")
    model_scale: Vec3 | None = Field(default=None, alias="modelScale")
    reach: float | None = None
    zmin: float | None = None
    zmax: float | None = None
    shapes: list[Shape] = Field(default_factory=list)
    inputs: str | None = None

    def keyed(self, inputs: str) -> UnitRecord:
        """The record with its map input key (fresh.MapInputs.key)."""
        return self.model_copy(update={"inputs": inputs})


class HitVolumes(BaseModel):
    """The whole file: unit type -> record."""

    model_config = ConfigDict(frozen=True)

    units: dict[str, UnitRecord]
    version: int = VERSION

    def text(self) -> str:
        """The file text: one-space indent, sorted keys, as measure writes it."""
        data = self.model_dump(mode="json", exclude_unset=True, by_alias=True)
        return json.dumps(data, indent=1, sort_keys=True) + "\n"


def read(path: Path) -> HitVolumes:
    return HitVolumes.model_validate_json(path.read_text(encoding="utf-8"))
