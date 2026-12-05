"""Build step: water features of the built map (REQ-WATER-FEATURES).

Runs on the built map after the props are placed, so positions are in
256-map units, and before resources, footprints and flora, so they see the
final ground. The engine ground (terrain/sync_height.py) is baked later
from the same height map.

Writes: t3HeightMap (carved ground), Objects (placed water doodads of the
sites dropped, the feature's falls and rocks added, trees on moved ground
moved with it), WaterData.xml (pool height), CellAttribute_Pnp (pool
unpathable), t3TextureMasks (dirt texture on the pool walls), Preload.xml,
and a marker with the report.
"""

from __future__ import annotations

import re
from functools import partial
from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict

from flora import config as flora_config
from flora import lift
from flora.terrain import bilinear, water_rects
from mapgen import spore_scale

from . import compose, config, ground, paint
from . import plan as planner
from . import sites as site_finder
from .compose import Placement
from .models import Models, load

MARKER = ".water_features"
BLOCK_RE = re.compile(r"([ \t]*)<ObjectDoodad\b[^>]*?(?:/>|>.*?</ObjectDoodad>)[ \t]*\r?\n", re.DOTALL)
POSITION_PARTS = 3  # "x,y,z"
TREE_FOLLOW = 0.01  # a tree whose ground moved less than this stays where it is
WRITE_SLACK = 0.01  # the height map's quantization: written ground this close to the plan is the plan
SHOWN_HEAD = 120  # characters of a bad object shown in its error


class WaterBuildError(ValueError):
    """The water features cannot be built: the message says what is wrong."""


class BadObject(WaterBuildError):
    def __init__(self, block: str, why: str) -> None:
        super().__init__(f"{why}: {block[:SHOWN_HEAD]}")


class NoPlacedObjects(WaterBuildError):
    def __init__(self) -> None:
        super().__init__("no </PlacedObjects> in Objects")


class NoPreloadSpot(WaterBuildError):
    def __init__(self, kind: str, path: Path) -> None:
        super().__init__(f"no place for {kind} in {path}")


class NoSite(WaterBuildError):
    def __init__(self) -> None:
        super().__init__(f"water features: no {config.SITE_WATER} water under a pipe of {sorted(config.PIPE_UNITS)}")


class PlanFailed(WaterBuildError):
    def __init__(self, wrong: list[str]) -> None:
        super().__init__("water features failed:\n" + "\n".join(wrong))


class GroundOff(WaterBuildError):
    def __init__(self, off: float) -> None:
        super().__init__(f"water features: written ground is {off:.3f} off the plan")


class Counts(BaseModel):
    """What the build changed, for the report."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    dropped: int  # placed water doodads the feature replaced
    trees: int  # trees moved with their ground
    vertices: int  # height map vertices written
    painted: int  # cells made unpathable
    rock: int  # texture mask cells that gained dirt


def _attr(block: str, name: str) -> str | None:
    m = re.search(rf'\b{name}="([^"]*)"', block.split(">", 1)[0])
    return m.group(1) if m else None


def _position(block: str) -> tuple[str, str, str]:
    """The x, y, z text of an object's Position; an object without one is broken Objects."""
    text = _attr(block, "Position")
    parts = None if text is None else text.split(",")
    if parts is None or len(parts) != POSITION_PARTS:
        raise BadObject(block, "doodad without an x,y,z Position")
    return parts[0], parts[1], parts[2]


def pending_unit_scale(map_dir: Path) -> dict[str, float]:
    """Scale a later build step still applies to placed pipe units."""
    if (Path(map_dir) / spore_scale.PSI_DESTROYER_MARKER).exists():
        return {}
    return dict.fromkeys(spore_scale.PSI_DESTROYER_UNITS, spore_scale.PSI_DESTROYER_SCALE)


def drop_placed(text: str, sites: list[site_finder.Site]) -> tuple[str, int]:
    """Objects without the placed water doodads at the sites: the feature replaces them."""
    dropped = 0

    def repl(m: re.Match[str]) -> str:
        nonlocal dropped
        block = m.group(0)
        if _attr(block, "Type") not in config.WATER_TYPES:
            return block
        x, y, _z = (float(v) for v in _position(block))
        if any(site_finder.rect_distance((x, y), site.rect) <= config.CLEAR_MARGIN for site in sites):
            dropped += 1
            return ""
        return block

    return BLOCK_RE.sub(repl, text), dropped


def move_trees(text: str, old: np.ndarray, new: np.ndarray) -> tuple[str, int]:
    """Trees with an absolute height follow the ground they stand on."""
    moved = 0

    def repl(m: re.Match[str]) -> str:
        nonlocal moved
        block = m.group(0)
        kind = _attr(block, "Type")
        if kind is None or not kind.startswith("ZerusTree") or 'Index="HeightAbsolute" Value="1"' not in block:
            return block
        x, y, z = _position(block)
        delta = bilinear(new, float(x), float(y)) - bilinear(old, float(x), float(y))
        if abs(delta) < TREE_FOLLOW:
            return block
        moved += 1
        head, sep, rest = block.partition(">")
        return re.sub(r'\bPosition="[^"]*"', f'Position="{x},{y},{float(z) + delta:.4f}"', head, count=1) + sep + rest

    return BLOCK_RE.sub(repl, text), moved


def doodad_rise(map_dir: Path) -> float:
    """Planned z to the z written to Objects.

    The plan is in ground space: the computed ground of flora/terrain.py.
    A doodad with an absolute height sits on the visible ground at computed
    ground + GROUND_LIFT (flora, tuned by the operator 2026-11-16). The
    water height is in that same space. flora.lift later raises every
    non-flora absolute doodad by DOODAD_LIFT, so that part is left out here
    while the lift is still to come.
    """
    pending = 0.0 if (Path(map_dir) / lift.MARKER).exists() else flora_config.DOODAD_LIFT
    return flora_config.GROUND_LIFT - pending


def doodad_xml(oid: int, p: Placement, rise: float, newline: str) -> str:
    variation = f' Variation="{p.variation}"' if p.variation else ""
    flags = "".join(f'        <Flag Index="{flag}" Value="1"/>{newline}' for flag in config.FLAGS)
    return (
        f'    <ObjectDoodad Id="{oid}"{variation} Position="{p.x:.4f},{p.y:.4f},{p.z + rise:.4f}"'
        f' Rotation="{p.rotation:.4f}" Scale="{p.flat:.4f},{p.flat:.4f},{p.scale:.4f}" Type="{p.kind}">'
        f"{newline}{flags}    </ObjectDoodad>{newline}"
    )


def rock_xml(oid: int, r: compose.RockPlacement, rise: float, newline: str) -> str:
    flags = "".join(f'        <Flag Index="{flag}" Value="1"/>{newline}' for flag in config.FLAGS)
    return (
        f'    <ObjectDoodad Id="{oid}" Variation="{r.variation}" Position="{r.x:.4f},{r.y:.4f},{r.z + rise:.4f}"'
        f' Rotation="{r.rotation:.4f}" Scale="{r.scale:.4f},{r.scale:.4f},{r.scale:.4f}" Type="{r.kind}">'
        f"{newline}{flags}    </ObjectDoodad>{newline}"
    )


def add_doodads(
    text: str, placements: list[Placement], rise: float, rocks: tuple[compose.RockPlacement, ...] = ()
) -> str:
    close = text.rfind("</PlacedObjects>")
    if close < 0:
        raise NoPlacedObjects
    newline = "\r\n" if "\r\n" in text else "\n"
    next_id = max((int(v) for v in re.findall(r'\bId="(\d+)"', text)), default=0) + 1
    body = "".join(doodad_xml(next_id + k, p, rise, newline) for k, p in enumerate(placements))
    body += "".join(rock_xml(next_id + len(placements) + k, r, rise, newline) for k, r in enumerate(rocks))
    return text[:close] + body + text[close:]


def update_preload(path: Path, objects: str) -> None:
    """Preload every placed water doodad type, with the variations placed."""
    if not path.is_file():
        return
    pre = path.read_bytes().decode("utf-8")
    newline = "\r\n" if "\r\n" in pre else "\n"
    placed: dict[str, set[int]] = {}
    for m in BLOCK_RE.finditer(objects):
        kind = _attr(m.group(0), "Type")
        if kind is not None and (kind in config.WATER_TYPES or kind == config.ROCK_TYPE):
            # The editor leaves out Variation 0.
            variation = _attr(m.group(0), "Variation")
            placed.setdefault(kind, set()).add(0 if variation is None else int(variation))
    for kind, used in sorted(placed.items()):
        varied = kind in ("RockWaterfall", config.ROCK_TYPE)  # models with variations
        line = (
            f'<Actor id="{kind}" Variations="{",".join(map(str, sorted(used)))}"/>'
            if varied
            else f'<Actor id="{kind}"/>'
        )
        entry = re.compile(rf'<Actor id="{kind}"( Variations="[^"]*")?/>')
        if entry.search(pre):
            pre = entry.sub(line, pre, count=1)
            continue
        actors = list(re.finditer(r'<Actor id="[^"]*"[^>]*/>', pre))
        at = actors[-1].end() if actors else pre.rfind("</Preload>")
        if at < 0:
            raise NoPreloadSpot(kind, path)
        pre = pre[:at] + (newline + line if actors else line + newline) + pre[at:]
    path.write_bytes(pre.encode("utf-8"))


def _under_rock(cells: np.ndarray, r: compose.RockPlacement, reach: float) -> None:
    """Mark the cells whose nearest point to the rock is within its reach."""
    n = cells.shape[0]
    for cy in range(max(0, int(r.y - reach)), min(n, int(r.y + reach) + 1)):
        for cx in range(max(0, int(r.x - reach)), min(n, int(r.x + reach) + 1)):
            if np.hypot(min(max(r.x, cx), cx + 1) - r.x, min(max(r.y, cy), cy + 1) - r.y) <= reach:
                cells[cy, cx] = True


def no_path_cells(plan: planner.Plan, models: Models) -> np.ndarray:
    """Cells of the pools deep enough to block, and the cells under the rocks."""
    n = plan.ground.shape[0] - 1
    cells = np.zeros((n, n), dtype=bool)
    vz = plan.ground
    for i, site in enumerate(plan.sites):
        level = plan.levels[site.water]
        deep = plan.pools[i] & (vz < level - config.NO_PATH_DEPTH)
        # A cell is blocked when any of its four vertices is deep water.
        cells |= deep[:-1, :-1] | deep[1:, :-1] | deep[:-1, 1:] | deep[1:, 1:]
    for r in plan.rocks:
        _under_rock(cells, r, models.rocks[r.kind][r.variation].radius * r.scale)
    return cells


def report(plan: planner.Plan, models: Models, old: np.ndarray, counts: Counts) -> str:
    lines = [
        f"sites={len(plan.sites)} dropped_placed={counts.dropped} trees_moved={counts.trees}"
        f" vertices_moved={counts.vertices} cells_painted={counts.painted}"
    ]
    lines.append(f"wall texture {config.WALL_TEXTURE}: {counts.rock} mask cells gained dirt on the pool walls")
    lines.append(
        "heights below are in ground space (computed ground); doodads and water are written GROUND_LIFT higher"
    )
    delta = plan.ground - old
    lines.append(f"ground change: lowest {delta.min():.2f} highest {delta.max():.2f}")
    for i in range(len(plan.sites)):
        lines += _site_report(plan, models, i)
    return "\n".join(lines) + "\n"


def _site_report(plan: planner.Plan, models: Models, i: int) -> list[str]:
    site = plan.sites[i]
    level = plan.levels[site.water]
    lines = [
        f"site {i}: water {site.water} rect {site.rect} level {level:.3f}"
        f" (WaterData height {level + flora_config.GROUND_LIFT:.3f}) pool_vertices {int(plan.pools[i].sum())}"
    ]
    lines.extend(
        f"  mouth {k}: at {m.x:.2f},{m.y:.2f} lip {m.lip_z:.2f} top {m.top_z:.2f} radius {m.radius:.2f}"
        f" drop {m.lip_z - level:.2f}"
        for k, m in enumerate(site.mouths)
    )
    lines.extend(
        f"  fall {p.kind} v{p.variation}: at {p.x:.2f},{p.y:.2f},{p.z:.2f} turn {p.rotation:.3f}"
        f" scale {p.flat:.3f}x{p.scale:.3f} top {compose.top_z(models, p):.2f}"
        f" surface {compose.surface_z(models, p):.2f}"
        for p in plan.placements
        if p.site == i
    )
    for r in plan.rocks:
        if r.site == i:
            top = r.z + models.rocks[r.kind][r.variation].hi[2] * r.scale
            lines.append(
                f"  rock {r.kind} v{r.variation}: at {r.x:.2f},{r.y:.2f},{r.z:.2f} turn {r.rotation:.3f}"
                f" scale {r.scale:.3f} top {top:.2f} (water {level:.2f})"
            )
    return lines


def _write_water(map_dir: Path, levels: dict[str, float]) -> None:
    water = map_dir / "Base.SC2Data" / "GameData" / "WaterData.xml"
    text = water.read_bytes().decode("utf-8")
    for name, level in sorted(levels.items()):
        # Water height is in doodad space: ground space + GROUND_LIFT.
        text = ground.set_water_height(text, name, level + flora_config.GROUND_LIFT)
    water.write_bytes(text.encode("utf-8"))


def apply_water_features(map_dir: Path, models: Models | None = None) -> str:
    map_dir = Path(map_dir)
    marker = map_dir / MARKER
    if marker.exists():
        return ""
    if models is None:
        models = load()
    objects_path = map_dir / "Objects"
    objects = objects_path.read_bytes().decode("utf-8")
    old = ground.vertex_z(map_dir)
    mouths = site_finder.pipe_mouths(objects, models, partial(bilinear, old), pending_unit_scale(map_dir))
    found = site_finder.find(water_rects(map_dir), mouths)
    if not found:
        raise NoSite
    plan = planner.make(old, found, models)
    wrong = planner.problems(old, plan, models) + paint.problems(map_dir)
    if wrong:
        raise PlanFailed(wrong)

    objects, dropped = drop_placed(objects, found)
    objects, trees = move_trees(objects, old, plan.ground)
    objects = add_doodads(objects, plan.placements, doodad_rise(map_dir), plan.rocks)
    objects_path.write_bytes(objects.encode("utf-8"))
    vertices = ground.write_vertex_z(map_dir, old, plan.ground)
    _write_water(map_dir, plan.levels)
    painted = ground.paint_no_path(map_dir, no_path_cells(plan, models))
    update_preload(map_dir / "Preload.xml", objects)
    rock = paint.apply(map_dir, plan.ground, plan.sites)

    # What was written is what was planned: the ground is read back.
    off = float(np.abs(ground.vertex_z(map_dir) - plan.ground).max())
    if off > WRITE_SLACK:
        raise GroundOff(off)
    counts = Counts(dropped=dropped, trees=trees, vertices=vertices, painted=painted, rock=rock)
    text = report(plan, models, old, counts)
    marker.write_text(text, encoding="utf-8")
    return text
