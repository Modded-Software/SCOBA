"""Build step: waterfalls at the inner rim of the map (REQ-RIM-FALLS).

Runs on the built map right after the water features, before resources,
footprints and flora, so they see the cut ground.

Writes: t3HeightMap (basins), Objects (falls and rocks added, trees on
moved ground moved with it), ActorData.xml and FootprintData.xml (the rock
without a footprint), Preload.xml. The report goes beside the map
(mapbuild/reports.py). Pathing is not painted: the rim stays walkable. The
step runs once on the staged map; it cannot run twice.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict

from flora import config as flora_config
from flora.terrain import water_rects
from mapbuild import document, reports
from mapgen.footprints.catalog import append_catalog
from mapgen.waterfeatures import build as water_build
from mapgen.waterfeatures import ground
from mapgen.waterfeatures.compose import Placement
from mapgen.waterfeatures.models import Models, rotation_facing

from . import carve, compose, config
from . import sites as site_finder
from .models import load

NOT_RAISED = 1e-9  # the cut only lowers: a rise over this is a fault
TURN_SLACK = 1e-6
WRITE_SLACK = 0.01  # the height map's quantization


class RimBuildError(ValueError):
    """The rim falls cannot be built: the message says what is wrong."""


class NoPreloadEnd(RimBuildError):
    def __init__(self, path: Path) -> None:
        super().__init__(f"{path} has no </Preload>")


class RimPlanFailed(RimBuildError):
    def __init__(self, wrong: list[str]) -> None:
        super().__init__("rim falls failed:\n" + "\n".join(wrong))


class RimGroundOff(RimBuildError):
    def __init__(self, off: float) -> None:
        super().__init__(f"rim falls: written ground is {off:.3f} off the plan")


class Plan(BaseModel):
    """The cut ground and the groups on it (a model: it holds an array)."""

    model_config = ConfigDict(extra="forbid", frozen=True, arbitrary_types_allowed=True)

    ground: np.ndarray
    groups: tuple[compose.Group, ...]


def make(vz: np.ndarray, sites: list[site_finder.Site], models: Models) -> Plan:
    """Cut every basin, then stand the groups on the cut ground."""
    cut = vz
    edges = [carve.basin_edge(vz, site) for site in sites]
    for site, edge in zip(sites, edges, strict=True):
        cut = carve.cut(cut, site, edge)
    groups = tuple(
        compose.make(i, site, cut, edge, models) for i, (site, edge) in enumerate(zip(sites, edges, strict=True))
    )
    return Plan(ground=cut, groups=groups)


def turn_gap(a: float, b: float) -> float:
    d = abs(a - b) % math.tau
    return min(d, math.tau - d)


def _fall_problems(plan: Plan, models: Models, i: int, p: Placement) -> list[str]:
    """One fall of group i: facing the wall normal, embedded (a rock waterfall), on the map."""
    out: list[str] = []
    g = plan.groups[i]
    n = plan.ground.shape[0] - 1
    gap = turn_gap(p.rotation, rotation_facing(g.site.dir))
    if gap > config.TURN_JITTER + TURN_SLACK:
        out.append(f"rim falls: group {i} {p.kind} is turned {gap:.2f} off the wall normal")
    if p.kind == config.ROCK_FALL:
        share = compose.embedded(plan.ground, models, p, g.surface)
        if share < config.EMBED_MIN:
            out.append(
                f"rim falls: group {i} {p.kind} at {p.x:.1f},{p.y:.1f} is embedded {share:.2f} of its height,"
                f" under {config.EMBED_MIN}"
            )
    if not (1.0 <= p.x <= n - 1.0 and 1.0 <= p.y <= n - 1.0):
        out.append(f"rim falls: group {i} {p.kind} is off the map")
    return out


def problems(old: np.ndarray, plan: Plan, models: Models) -> list[str]:
    out = site_finder.problems([g.site for g in plan.groups])
    delta = plan.ground - old
    if delta.max() > NOT_RAISED:
        out.append(f"rim falls: the ground is raised by {delta.max():.2f}")
    if -delta.min() > config.MAX_CUT:
        out.append(f"rim falls: the ground is cut by {-delta.min():.2f}, over {config.MAX_CUT}")
    for i, g in enumerate(plan.groups):
        kinds = [p.kind for p in g.falls]
        if config.ROCK_FALL not in kinds or config.FALL not in kinds:
            out.append(f"rim falls: group {i} lacks a rock or a normal waterfall")
        if not g.rocks:
            out.append(f"rim falls: group {i} has no rock in its basin")
        for p in g.falls:
            out += _fall_problems(plan, models, i, p)
    return out


def catalog_xml() -> tuple[str, str]:
    """(footprint, actor): the basin rock is the stock rock without a footprint."""
    layer = '        <Layers index="{0}" Area="0,0,1,1">\n            <Rows value="."/>\n        </Layers>\n'
    footprint = (
        f'    <CFootprint id="{config.NONE_FOOTPRINT}">\n'
        + layer.format("Check")
        + layer.format("Place")
        + "    </CFootprint>\n"
    )
    actor = (
        f'    <CActorDoodad id="{config.ROCK}" parent="{config.ROCK_SOURCE}">\n'
        f'        <Model value="{config.ROCK_SOURCE}"/>\n'
        f'        <Footprint value="{config.NONE_FOOTPRINT}"/>\n'
        "    </CActorDoodad>\n"
    )
    return footprint, actor


def preload_rocks(path: Path, used: set[int]) -> None:
    if not path.is_file() or not used:
        return
    text = document.read(path.parent, path.name)
    if "</Preload>" not in text:
        raise NoPreloadEnd(path)
    line = f'<Actor id="{config.ROCK}" Variations="{",".join(map(str, sorted(used)))}"/>\n'
    document.write(path.parent, path.name, text.replace("</Preload>", line + "</Preload>", 1))


def _group_report(plan: Plan, models: Models, i: int) -> list[str]:
    g = plan.groups[i]
    s = g.site
    lines = [
        f"group {i}: sector {s.sector} at {s.x:.0f},{s.y:.0f} normal {s.dir[0]:+.2f},{s.dir[1]:+.2f}"
        f" (turn {rotation_facing(s.dir):.3f}) slope {s.slope:.2f} clear {s.clear:.1f}"
        f" basin {g.basin[0]:.1f},{g.basin[1]:.1f} edge {g.edge:.2f} surface {g.surface:.2f}"
    ]
    for p in g.falls:
        top = p.z + models.falls[p.kind][p.variation].hi[2] * p.scale
        embedded = (
            f" embedded {compose.embedded(plan.ground, models, p, g.surface):.2f}" if p.kind == config.ROCK_FALL else ""
        )
        lines.append(
            f"  fall {p.kind} v{p.variation}: at {p.x:.2f},{p.y:.2f},{p.z:.2f} turn {p.rotation:.3f}"
            f" scale {p.flat:.3f}x{p.scale:.3f} top {top:.2f}{embedded}"
        )
    lines.extend(
        f"  rock {r.kind} v{r.variation}: at {r.x:.2f},{r.y:.2f},{r.z:.2f} turn {r.rotation:.3f} scale {r.scale:.3f}"
        for r in g.rocks
    )
    return lines


def report(plan: Plan, models: Models, old: np.ndarray, trees: int, vertices: int) -> str:
    falls = sum(len(g.falls) for g in plan.groups)
    rocks = sum(len(g.rocks) for g in plan.groups)
    delta = plan.ground - old
    lines = [
        f"groups={len(plan.groups)} falls={falls} rocks={rocks} trees_moved={trees} vertices_moved={vertices}",
        "heights below are in ground space (computed ground); doodads are written GROUND_LIFT higher",
        f"ground change: lowest {delta.min():.2f} highest {delta.max():.2f}",
    ]
    for i in range(len(plan.groups)):
        lines += _group_report(plan, models, i)
    return "\n".join(lines) + "\n"


def apply_rim_falls(map_dir: Path, offset: float, models: Models | None = None) -> str:
    """Run once on the staged map. `offset`: the ground offset (terrain.ground). Returns the report."""
    map_dir = Path(map_dir)
    if models is None:
        models = load()
    objects = document.read(map_dir, document.OBJECTS)
    old = ground.vertex_z(map_dir, offset)
    found = site_finder.find(old, site_finder.placed_points(objects), [rect for _name, rect in water_rects(map_dir)])
    plan = make(old, found, models)
    wrong = problems(old, plan, models)
    if wrong:
        raise RimPlanFailed(wrong)

    objects, trees = water_build.move_trees(objects, old, plan.ground)
    falls = [p for g in plan.groups for p in g.falls]
    rocks = tuple(r for g in plan.groups for r in g.rocks)
    objects = water_build.add_doodads(objects, falls, flora_config.GROUND_LIFT, rocks)
    document.write(map_dir, document.OBJECTS, objects)
    vertices = ground.write_vertex_z(map_dir, old, plan.ground)
    data = map_dir / "Base.SC2Data" / "GameData"
    footprint, actor = catalog_xml()
    append_catalog(data / "FootprintData.xml", footprint)
    append_catalog(data / "ActorData.xml", actor)
    water_build.update_preload(map_dir / "Preload.xml", objects)
    preload_rocks(map_dir / "Preload.xml", {r.variation for r in rocks})

    off = float(np.abs(ground.vertex_z(map_dir, offset) - plan.ground).max())
    if off > WRITE_SLACK:
        raise RimGroundOff(off)
    text = report(plan, models, old, trees, vertices)
    reports.write(map_dir, config.REPORT, text)
    return text
