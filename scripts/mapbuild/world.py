"""World layer steps that hand values on (SPEC-BUILD 7, R3).

The resource step's halls and zones and the cinematic jungle grass go to
the later steps and the validators through the build context. No step
reads them back from a file.
"""

from __future__ import annotations

from flora.build import Inputs, apply_flora
from mapgen.cinematic_expansion import grass as cine_grass
from mapgen.resources.build import Placed
from mapgen.resources.build import apply as apply_resources

from .pipeline import BuildContext


class NoResources(RuntimeError):
    def __init__(self) -> None:
        super().__init__("the resource step has not run: its halls are needed here")


def placed(ctx: BuildContext) -> Placed:
    """The resource step's value."""
    if ctx.resources is None:
        raise NoResources
    return ctx.resources


def resources(ctx: BuildContext) -> str:
    ctx.resources = apply_resources(ctx.map_dir, ctx.ground_offset)
    return f"lines={len(ctx.resources.halls)} zones={len(ctx.resources.zones)}"


def jungle_grass(ctx: BuildContext) -> int:
    ctx.cine_grass = cine_grass(ctx.map_dir, ctx.ground_offset, placed(ctx))
    return len(ctx.cine_grass)


def flora_inputs(ctx: BuildContext) -> Inputs:
    return Inputs(halls=placed(ctx).hall_points(), cine_grass=ctx.cine_grass)


def flora(ctx: BuildContext) -> str:
    return apply_flora(ctx.map_dir, ctx.ground_offset, flora_inputs(ctx))
