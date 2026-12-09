"""Rule-based Zerus vegetation and lane hazards for the built map.

Runs once on the staged map after footprints.build (it reads the tree
blockers); it cannot run twice. plan() is deterministic: the same map,
halls and seed give the same plants and hazards, so check_flora()
recomputes it and compares. The halls and the cinematic grass come from
earlier steps as values (Inputs). See docs/specifications/SPEC-FLORA.md.

Modules: config (knobs), grid (distance, paths, noise), terrain (height,
slope, water), scene (trees, units, keep-outs), lanes (lanes and balanced
hazards), rules (where each family grows), scatter (spacing and caps), build.
"""

from __future__ import annotations

import math
import random
import re
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from mapbuild import document, reports
from mapgen.footprints.catalog import append_catalog
from mapgen.resources.build import read_placed
from records import Frozen

from . import border, config, crush, gates, hazard_paint, heights, pools, treevary
from . import scene as scene_mod
from . import terrain as terrain_mod
from .grid import disk_cells, distance_to
from .lanes import Lane, Placed, find_lanes, hazard_cells, place_hazards, settle
from .plant import Doodad, Plant, doodad_xml
from .rules import context
from .scatter import scatter

MAX_OBJECT_ID = 2**31 - 1
CINE_FIELDS = 7  # words of a grass row of the cinematic expansion report

# A placed flora or hazard doodad: (kind, x, y, z, absolute height flag).
type PlacedDoodad = tuple[str, float, float, float, bool]
# A cinematic grass row: (id, x, y, z, scale).
type CineGrass = tuple[int, float, float, float, float]


class Inputs(Frozen):
    """What flora takes from earlier steps: the resource line halls (kept
    clear) and the cinematic jungle grass (its own set, crushable too)."""

    halls: tuple[scene_mod.Point, ...]
    cine_grass: tuple[CineGrass, ...] = ()


def built_inputs(map_dir: Path) -> Inputs:
    """The inputs of a built map, from the reports beside it: for tools and tests."""
    return Inputs(halls=read_placed(map_dir).hall_points(), cine_grass=cine_grass_rows(map_dir))


class Plan(Frozen):
    lanes: list[Lane]
    hazards: list[Placed]
    plants: list[Plant]
    detour: list[float]
    notes: list[str]
    garden: int  # plants of the pool rings (flora/pools.py); they lead `plants`


class IdsOverflow(ValueError):
    def __init__(self, ident: int) -> None:
        super().__init__(f"object ids overflow: {ident}")


class NoPreload(ValueError):
    def __init__(self, path: Path) -> None:
        super().__init__(f"{path} has no </Preload>")


class FloraPlanFailed(ValueError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("flora plan failed:\n" + "\n".join(problems))


class NoPlacedObjectsEnd(ValueError):
    def __init__(self, path: Path) -> None:
        super().__init__(f"{path} has no </PlacedObjects>")


class NoPlacedDoodad(ValueError):
    def __init__(self, plant: Plant) -> None:
        super().__init__(f"crush: no placed doodad for {plant.kind} at ({plant.x:g},{plant.y:g})")


def plan(map_dir: Path, offset: float, halls: Sequence[scene_mod.Point], seed: int = config.SEED) -> Plan:
    """`offset`: the ground offset (terrain.ground). `halls`: the resource line halls."""
    terrain = terrain_mod.load(map_dir, offset)
    scene = scene_mod.load(map_dir, halls)
    lanes = find_lanes(terrain, scene)
    hazards, notes = place_hazards(lanes, terrain, scene)
    hazards, detour, dropped = settle(lanes, hazards, terrain, scene)
    notes += dropped
    ctx = context(terrain, scene, random.Random(seed), [pt for lane in lanes for pt in lane.points])
    blocked = hazard_cells(hazards, terrain.height.shape[0])
    plants = scatter(ctx, blocked, seed)
    garden = len(pools.garden(ctx, blocked, seed))
    return Plan(lanes=lanes, hazards=hazards, plants=plants, detour=detour, notes=notes, garden=garden)


def balance_problems(hazards: Sequence[Placed], lane_count: int) -> list[str]:
    """Per lane, both factions must have the same hazards at the same pairs and arc distances."""
    problems = []
    sides = list(config.FACTION_SIDES)
    for lane in range(lane_count):
        per_side = [sorted((h.pair, h.kind, h.along) for h in hazards if h.lane == lane and h.side == s) for s in sides]
        if per_side[0] != per_side[1]:
            problems.append(f"lane {lane}: {sides[0]} {per_side[0]} != {sides[1]} {per_side[1]}")
    return problems


def lift_of(kind: str, scale: float | None = None) -> float:
    """Placed z above the computed ground: hazards get HAZARD_LIFT more;
    a plant whose scale is under SMALL_SCALE gets SMALL_LIFT (operator
    2026-11-23). No scale: GROUND_LIFT."""
    if kind in config.HAZARD_VARIATIONS:
        return config.GROUND_LIFT + config.HAZARD_LIFT
    if scale is not None and scale < config.SMALL_SCALE:
        return config.SMALL_LIFT
    return config.GROUND_LIFT


def hazard_ground(terrain: terrain_mod.Terrain, x: float, y: float, half: float) -> float:
    """Lowest ground under a hazard footprint (operator 2026-11-16: the
    centre height left an edge floating)."""
    n = terrain.height.shape[0]
    rows, cols = disk_cells(x, y, half, (n, n))
    centre = terrain_mod.ground_z(terrain, x, y)
    if len(rows) == 0:
        return centre
    return min(centre, float(terrain.height[rows, cols].min()))


def objects_xml(p: Plan, next_id: int, terrain: terrain_mod.Terrain) -> str:
    rng = random.Random(f"{config.SEED}:hazards")
    entries = []
    ident = next_id
    for h in p.hazards:
        variation = rng.randrange(config.HAZARD_VARIATIONS[h.kind])
        z = hazard_ground(terrain, h.x, h.y, config.HAZARD_HALF[h.kind]) + lift_of(h.kind)
        doodad = Doodad(kind=h.kind, variation=variation, x=h.x, y=h.y, z=z, rotation=h.rotation, scale=1.0)
        entries.append(doodad_xml(ident, doodad))
        ident += 1
    for plant in p.plants:
        z = terrain_mod.ground_z(terrain, plant.x, plant.y) + lift_of(plant.kind, plant.scale)
        doodad = Doodad(
            kind=plant.kind,
            variation=plant.variation,
            x=plant.x,
            y=plant.y,
            z=z,
            rotation=plant.rotation,
            scale=plant.scale,
        )
        entries.append(doodad_xml(ident, doodad))
        ident += 1
    if ident > MAX_OBJECT_ID:
        raise IdsOverflow(ident)
    return "".join(entries)


def none_footprint_xml() -> str:
    layer = '        <Layers index="{0}" Area="0,0,1,1">\n            <Rows value="."/>\n        </Layers>\n'
    return (
        f'    <CFootprint id="{config.NONE_FOOTPRINT}">\n'
        + layer.format("Check")
        + layer.format("Place")
        + "    </CFootprint>\n"
    )


def plant_actors_xml() -> str:
    return "".join(
        f'    <CActorDoodad id="{kind}">\n        <Footprint value="{config.NONE_FOOTPRINT}"/>\n    </CActorDoodad>\n'
        for kind in config.FAMILIES
    )


def add_preload(map_dir: Path, kinds: Sequence[str], variations: dict[str, int]) -> None:
    text = document.read(map_dir, document.PRELOAD)
    if "</Preload>" not in text:
        raise NoPreload(map_dir / document.PRELOAD)
    lines = "".join(f'<Actor id="{k}" Variations="{",".join(str(v) for v in range(variations[k]))}"/>\n' for k in kinds)
    document.write(map_dir, document.PRELOAD, text.replace("</Preload>", lines + "</Preload>", 1))


def report_lines(p: Plan) -> list[str]:
    lines = [f"plants {len(p.plants)} hazards {len(p.hazards)} lanes {len(p.lanes)}", f"pool garden {p.garden}"]
    lines.extend(f"family {kind} {count}" for kind, count in sorted(Counter(pl.kind for pl in p.plants).items()))
    for lane in p.lanes:
        a, b, s = lane.points[0], lane.points[-1], lane.points[lane.split]
        lines.append(
            f"lane {lane.index} length {lane.length:.1f} detour {p.detour[lane.index]:.3f}"
            f" from ({a[0]:.1f},{a[1]:.1f}) split ({s[0]:.1f},{s[1]:.1f}) to ({b[0]:.1f},{b[1]:.1f})"
        )
    lines.extend(f"hazard lane {h.lane} pair {h.pair} {h.side} {h.kind} ({h.x:.2f},{h.y:.2f})" for h in p.hazards)
    lines.extend(f"note {n}" for n in p.notes)
    return lines


def apply_flora(map_dir: Path, offset: float, inputs: Inputs) -> str:
    """Run once on the staged map. Returns what it placed; the report goes beside the map."""
    map_dir = Path(map_dir)
    gates.write(map_dir, offset, inputs.halls)  # before flora: gates read the bare scene
    p = plan(map_dir, offset, inputs.halls)
    problems = balance_problems(p.hazards, len(p.lanes)) + family_problems(p)
    reports.write(map_dir, config.REPORT, "\n".join(report_lines(p)) + "\n")
    if problems:
        raise FloraPlanFailed(problems)
    text = document.read(map_dir, document.OBJECTS)
    if "</PlacedObjects>" not in text:
        raise NoPlacedObjectsEnd(map_dir / document.OBJECTS)
    next_id = scene_mod.load(map_dir, inputs.halls).next_id
    loaded_terrain = terrain_mod.load(map_dir, offset)
    flora_xml = objects_xml(p, next_id, loaded_terrain)
    border_id = next_id + len(p.hazards) + len(p.plants)
    border_xml = "".join(
        doodad_xml(border_id + i, doodad) for i, doodad in enumerate(border.plan(loaded_terrain, text))
    )
    document.write(
        map_dir, document.OBJECTS, text.replace("</PlacedObjects>", flora_xml + border_xml + "</PlacedObjects>", 1)
    )
    data = map_dir / "Base.SC2Data" / "GameData"
    append_catalog(data / "FootprintData.xml", none_footprint_xml())
    append_catalog(data / "ActorData.xml", plant_actors_xml() + border.actor_xml(config.NONE_FOOTPRINT))
    loaded = terrain_mod.load(map_dir, offset)
    (map_dir / crush.DATA_FILE).write_text(
        crush_table(p, loaded, document.read(map_dir, document.OBJECTS), inputs.cine_grass),
        encoding="utf-8",
    )
    variations = {k: f.variations for k, f in config.FAMILIES.items()} | config.HAZARD_VARIATIONS
    add_preload(map_dir, sorted({h.kind for h in p.hazards} | {pl.kind for pl in p.plants}), variations)
    hazard_paint.paint(map_dir, [(h.kind, h.x, h.y) for h in p.hazards])
    return f"plants={len(p.plants)} hazards={len(p.hazards)} lanes={len(p.lanes)}"


def family_problems(p: Plan) -> list[str]:
    counts = Counter(pl.kind for pl in p.plants)
    return [f"family {kind} has no instance" for kind in config.FAMILIES if counts[kind] == 0]


CINE_REPORT = "cinematic_expansion_report.txt"  # beside the map (mapbuild/reports.py)
CINE_GRASS = "ZerusTallGrassCluster"


def cine_grass_of(lines: Sequence[str]) -> tuple[CineGrass, ...]:
    """The grass rows of a cinematic expansion report."""
    rows = []
    for line in lines:
        parts = line.split()
        if parts and parts[0] == "grass" and len(parts) == CINE_FIELDS:
            rows.append((int(parts[1]), float(parts[2]), float(parts[3]), float(parts[4]), float(parts[5])))
    return tuple(rows)


def cine_grass_rows(map_dir: Path) -> tuple[CineGrass, ...]:
    """(id, x, y, z, scale) of the cinematic expansion's jungle grass in a
    built map, from its report beside the map (mapgen/cinematic_expansion.py).
    Empty when the set is off. For tools and tests: the build passes values."""
    path = reports.path(map_dir, CINE_REPORT)
    if not path.exists():
        return ()
    return cine_grass_of(path.read_text(encoding="utf-8").splitlines())


def placed_doodads(map_dir: Path) -> list[PlacedDoodad]:
    """(kind, x, y, z, absolute height flag) of every placed flora or hazard doodad."""
    text = (Path(map_dir) / "Objects").read_text(encoding="utf-8")
    kinds = set(config.FAMILIES) | set(config.HAZARD_VARIATIONS)
    out = []
    pattern = r'<ObjectDoodad\b[^>]*\bPosition="([^"]+)"[^>]*\bType="([^"]+)"[^>]*?(/>|>(.*?)</ObjectDoodad>)'
    for match in re.finditer(pattern, text, re.DOTALL):
        if match.group(2) in kinds:
            x, y, z = (float(v) for v in match.group(1).split(",")[:3])
            body = match.group(4)  # None for a self-closed tag: no flags
            absolute = body is not None and 'Index="HeightAbsolute" Value="1"' in body
            out.append((match.group(2), x, y, z, absolute))
    return out


GROUND_TOLERANCE = 0.25


def _spot(kind: str, x: float, y: float) -> tuple[str, str, str]:
    """A doodad's kind and position as doodad_xml writes them."""
    return (kind, f"{x:g}", f"{y:g}")


def _border_problems(
    map_dir: Path, placed: list[PlacedDoodad], terrain: terrain_mod.Terrain, cine_grass: Sequence[CineGrass]
) -> tuple[list[PlacedDoodad], list[str]]:
    """The placed flora without the border and cinematic sets, and the border's problems.

    Border plants (flora/border.py) are checked on their own: the planned
    set must be placed exactly, and they leave the flora checks. The
    cinematic jungle grass is its own set (cinematic_expansion.check)."""
    objects_text = document.read(map_dir, document.OBJECTS)
    edge = {_spot(d.kind, d.x, d.y) for d in border.plan(terrain, objects_text)}
    placed_edge = [d for d in placed if _spot(d[0], d[1], d[2]) in edge]
    rest = [d for d in placed if _spot(d[0], d[1], d[2]) not in edge]
    cine = {_spot(CINE_GRASS, x, y) for _i, x, y, _z, _s in cine_grass}
    rest = [d for d in rest if _spot(d[0], d[1], d[2]) not in cine]
    edge_brambles = sum(1 for k, *_ in edge if k == border.BRAMBLE)
    edge_trees = len(re.findall(r'Type="' + border.BORDER_TREE + '"', objects_text))
    if len(placed_edge) != edge_brambles or edge_trees != len(edge) - edge_brambles or edge_trees == 0:
        trees_want = len(edge) - edge_brambles
        return rest, [f"border: {len(placed_edge)}/{edge_brambles} brambles, {edge_trees}/{trees_want} trees placed"]
    return rest, []


def _ground_problems(p: Plan, placed: Sequence[PlacedDoodad], terrain: terrain_mod.Terrain) -> list[str]:
    # A hazard has no plant scale: lift_of gives it the hazard lift.
    scales = {_spot(pl.kind, pl.x, pl.y): pl.scale for pl in p.plants}
    off_ground = [
        (k, x, y, z)
        for k, x, y, z, a in placed
        if not a
        or abs(z - terrain_mod.ground_z(terrain, x, y) - lift_of(k, scales.get(_spot(k, x, y)))) > GROUND_TOLERANCE
    ]
    if off_ground:
        return [f"{len(off_ground)} flora doodads are not at their ground lift, e.g. {off_ground[:3]}"]
    return []


def _lane_points(p: Plan) -> list[tuple[float, float]]:
    return [pt for lane in p.lanes for pt in lane.points]


def _water_problems(p: Plan, placed: Sequence[PlacedDoodad], terrain: terrain_mod.Terrain) -> list[str]:
    """Brambles off water and lanes, lava off water, enough props in the river."""
    problems = []
    lane_points = _lane_points(p)
    to_wet = distance_to(terrain.wet)
    for k, x, y, _z, _a in placed:
        if k != "ZerusBrambles":
            continue
        to_lane = min(math.hypot(x - lx, y - ly) for lx, ly in lane_points)
        if to_wet[int(y), int(x)] <= config.BRAMBLE_WATER_CLEAR or to_lane <= config.BRAMBLE_LANE_CLEAR - 1:
            problems.append(f"bramble at ({x:.1f},{y:.1f}) is near water or on a lane (lane {to_lane:.1f})")
    for h in p.hazards:
        # A kind without a water clearance has none to check.
        clear = config.HAZARD_WATER_CLEAR.get(h.kind, 0.0)
        if clear > 0.0 and to_wet[int(h.y), int(h.x)] < config.HAZARD_HALF[h.kind] + clear - 1.0:
            problems.append(f"{h.kind} at ({h.x:.1f},{h.y:.1f}) is {to_wet[int(h.y), int(h.x)]:.1f} from water")
    wet = terrain.depth > 0
    in_river = sum(1 for _k, x, y, _z, _a in placed if wet[int(y), int(x)])
    if 100 * in_river < config.RIVER_MIN_PER_100 * int(wet.sum()):
        problems.append(
            f"river holds {in_river} props, under {config.RIVER_MIN_PER_100} per 100 of {int(wet.sum())} water cells"
        )
    return problems


def _grass_problems(p: Plan, placed: Sequence[PlacedDoodad]) -> list[str]:
    """Grass and water plants stay off the lanes."""
    lane_points = _lane_points(p)
    return [
        f"{k} at ({x:.1f},{y:.1f}) is on a lane"
        for k, x, y, _z, _a in placed
        if k in {"ZerusTallGrassCluster", "ZerusWaterPlant"}
        and min(math.hypot(x - lx, y - ly) for lx, ly in lane_points) <= config.GRASS_LANE_CLEAR - 1
    ]


def _crush_problems(p: Plan, terrain: terrain_mod.Terrain, map_dir: Path, cine_grass: Sequence[CineGrass]) -> list[str]:
    try:
        want_crush = crush_table(p, terrain, document.read(map_dir, document.OBJECTS), cine_grass)
    except NoPlacedDoodad as exc:
        return [str(exc)]
    crush_path = map_dir / crush.DATA_FILE
    # A missing table matches nothing.
    have = crush_path.read_text(encoding="utf-8").replace("\r\n", "\n") if crush_path.exists() else None
    if have != want_crush:
        return [f"{crush.DATA_FILE} does not match the placed crushable flora"]
    return []


def _footprint_problems(map_dir: Path) -> list[str]:
    """Plants never block."""
    actors = (map_dir / "Base.SC2Data" / "GameData" / "ActorData.xml").read_text(encoding="utf-8")
    problems = []
    for kind in config.FAMILIES:
        block = re.search(r'<CActorDoodad id="' + kind + r'">\s*<Footprint value="([^"]+)"/>', actors)
        if block is None or block.group(1) != config.NONE_FOOTPRINT:
            problems.append(f"{kind} keeps a blocking footprint")
    return problems


def _fade_problems(map_dir: Path, placed: Sequence[PlacedDoodad]) -> list[str]:
    """Placed flora must never fade: doodad_occlusion sets Occlusion None; it must run after apply_flora."""
    models = (map_dir / "Base.SC2Data" / "GameData" / "ModelData.xml").read_text(encoding="utf-8")
    problems = []
    for kind in sorted({k for k, *_ in placed}):
        block = re.search(r'<CModel id="' + kind + r'">(.*?)</CModel>', models, re.DOTALL)
        if block is None or not re.search(r'<Occlusion value="None"\s*/>', block.group(1)):
            problems.append(f"model {kind} can fade (no Occlusion None)")
    return problems


def check_flora(map_dir: Path, offset: float, inputs: Inputs) -> list[str]:
    """Problems with the built map's flora. Empty when all pass. `offset`: the ground offset (terrain.ground)."""
    map_dir = Path(map_dir)
    p = plan(map_dir, offset, inputs.halls)
    want = sorted([(h.kind, h.x, h.y) for h in p.hazards] + [(pl.kind, pl.x, pl.y) for pl in p.plants])
    terrain = terrain_mod.load(map_dir, offset)
    placed, problems_edge = _border_problems(map_dir, placed_doodads(map_dir), terrain, inputs.cine_grass)
    have = sorted((kind, x, y) for kind, x, y, _z, _a in placed)
    problems = balance_problems(p.hazards, len(p.lanes)) + family_problems(p) + problems_edge
    if len(p.hazards) != config.HAZARD_TOTAL:
        problems.append(f"{len(p.hazards)} hazards placed, want {config.HAZARD_TOTAL}: {p.notes}")
    if want != have:
        problems.append(f"placed flora differs from the plan: {len(have)} placed, {len(want)} planned")
    problems += _ground_problems(p, placed, terrain)
    problems.extend(hazard_paint.paint_problems(map_dir, [(h.kind, h.x, h.y) for h in p.hazards]))
    problems += _footprint_problems(map_dir)
    problems += _water_problems(p, placed, terrain)
    if len(placed) > config.FLORA_CAP:
        problems.append(f"{len(placed)} flora props exceed the cap {config.FLORA_CAP}")
    problems += _grass_problems(p, placed)
    problems += _crush_problems(p, terrain, map_dir, inputs.cine_grass)
    problems += gates.check(map_dir, offset, inputs.halls)
    lookalikes = treevary.conflicts([t for _m, t in treevary.parse(document.read(map_dir, document.OBJECTS))])
    if lookalikes:
        problems.append(f"{len(lookalikes)} neighbouring tree pairs look alike (scale, rotation and variation)")
    problems += _fade_problems(map_dir, placed)
    problems.extend(
        f"lane {i} detour {d:.2f} over {config.LANE_DETOUR_MAX}"
        for i, d in enumerate(p.detour)
        if d > config.LANE_DETOUR_MAX or not math.isfinite(d)
    )
    return problems


def placed_ids(objects: str) -> dict[tuple[str, str], int]:
    """Doodad id by (type, "x,y") as doodad_xml writes them."""
    pattern = r'<ObjectDoodad Id="(\d+)"[^>]*? Position="([^,]+),([^,]+),[^"]*"[^>]*? Type="([^"]+)"'
    return {(t, f"{x},{y}"): int(i) for i, x, y, t in re.findall(pattern, objects)}


def placed_yaws(objects: str) -> dict[int, float]:
    """Doodad Rotation (radians) by id."""
    pattern = r'<ObjectDoodad Id="(\d+)"[^>]*? Rotation="([^"]+)"'
    return {int(i): float(r) for i, r in re.findall(pattern, objects)}


def crush_table(p: Plan, terrain: terrain_mod.Terrain, objects: str, cine_grass: Sequence[CineGrass]) -> str:
    """The galaxy crush table: plants, water spans and each doodad's facing."""
    rows = crush_rows(p, terrain, objects, cine_grass)
    return crush.galaxy(rows, crush.water_spans(terrain), placed_yaws(objects), heights.load(), crush.solids(objects))


def crush_rows(
    p: Plan, terrain: terrain_mod.Terrain, objects: str, cine_grass: Sequence[CineGrass]
) -> list[crush.Crushable]:
    """(kind, x, y, z, scale, doodad id) per plant; z is the placed doodad
    height. The id lets the crush fade the placed doodad (operator 2026-11-16)."""
    ids = placed_ids(objects)
    rows: list[crush.Crushable] = []
    for pl in p.plants:
        ident = ids.get((pl.kind, f"{pl.x:g},{pl.y:g}"))
        if ident is None:
            raise NoPlacedDoodad(pl)
        z = round(terrain_mod.ground_z(terrain, pl.x, pl.y) + lift_of(pl.kind, pl.scale), 3)
        rows.append((pl.kind, pl.x, pl.y, z, pl.scale, ident))
    rows.extend((CINE_GRASS, x, y, round(z, 3), scale, ident) for ident, x, y, z, scale in cine_grass)
    return rows
