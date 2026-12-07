#!/usr/bin/env python3
"""Double a 128x128 SC2 map into a uniform 256x256 component folder."""

from __future__ import annotations

import argparse
import logging
import os
import re
import shutil
import struct
from pathlib import Path

import workpaths
from attack_cooldown_link import apply as apply_attack_cooldown_link
from bootstrap_galaxy import write_bootstrap
from character_anim_assets import generate as generate_character_anim
from cinematic_expansion import clear as cine_clear
from cinematic_expansion import grass as cine_grass
from doodad_occlusion import disable_doodad_occlusion, disable_unit_silhouettes
from expand_helpers import (
    clone_cells,
    expand_fluff,
    expand_texture_masks,
    expand_vertcol,
    expand_water,
    expect,
    import_audio,
    read,
    upsample_grid,
    write,
)
from flora.build import apply_flora
from flora.lift import lift_doodads, sink_trees
from footfall.fx import generate as generate_footfall_fx
from hdtex.sc2.game import package_map as package_hd_textures
from hdtex.sc2.model_backfaces import generate as generate_back_faces
from mapgen import loading_screen
from mapgen.cine_dot import apply as apply_cine_dot
from mapgen.footprints.build import apply_scaled_footprints
from mapgen.hurt_textures import apply as apply_hurt_textures
from mapgen.melee_map import apply as apply_melee_map
from mapgen.player_slots import apply as apply_player_slots
from mapgen.resources.build import apply as apply_resources
from mapgen.rimfalls.build import apply_rim_falls
from mapgen.spore_scale import (
    scale_psi_destroyer,
    scale_spores,
    slow_psi_destroyer_animations,
)
from mapgen.squad_attack_status import apply as apply_squad_attack_status
from mapgen.unitscale.apply import apply as apply_unit_scale
from mapgen.waterfeatures.build import apply_water_features
from mapgen.zone_flag import apply as apply_zone_flag
from project_root import project_root
from props_expand import expand_props
from skybox_flip import generate as generate_skybox_flip
from slow_death_assets import generate as generate_slow_deaths
from strip_gui_triggers import strip_triggers
from terrain import sync_height
from water_splashes import apply as apply_water_splashes

SCALE = 2
OLD_CELLS = 128
NEW_CELLS = 256
OLD_VERTS = 129
NEW_VERTS = 257
TEXTURE_WIDE_VERSION = 101  # t3SyncTextureInfo cells are 8 bytes from this version
TGA_TRUECOLOR = 2
TGA_DEPTH = 24


class SourceNotFound(SystemExit):
    def __init__(self, src: Path) -> None:
        super().__init__(f"source not found: {src}")


def expand_heightmap(src: Path, dst: Path) -> None:
    data = read(src)
    magic, version, sx, sy = struct.unpack_from("<4sIII", data, 0)
    expect(magic == b"HMAP", src, "magic")
    expect(sx == OLD_VERTS and sy == OLD_VERTS, src, "size")
    records = [struct.unpack_from("<HHH", data, 32 + i * 6) for i in range(sx * sy)]
    base = upsample_grid([r[0] for r in records], sx, NEW_VERTS)
    adj = upsample_grid([r[1] for r in records], sy, NEW_VERTS)
    out = bytearray(32 + NEW_VERTS * NEW_VERTS * 6)
    struct.pack_into("<4sIII", out, 0, magic, version, NEW_VERTS, NEW_VERTS)
    for y in range(NEW_VERTS):
        for x in range(NEW_VERTS):
            i = y * NEW_VERTS + x
            old = min(y // 2, OLD_VERTS - 1) * OLD_VERTS + min(x // 2, OLD_VERTS - 1)
            struct.pack_into(
                "<HHH",
                out,
                32 + i * 6,
                max(0, min(65535, round(base[i]))),
                max(0, min(65535, round(adj[i]))),
                records[old][2],
            )
    write(dst, bytes(out))


def expand_sync_heightmap(src: Path, dst: Path) -> None:
    data = read(src)
    magic, version, sx, sy = struct.unpack_from("<4sIII", data, 0)
    expect(magic == b"SMAP", src, "magic")
    expect(sx == OLD_VERTS and sy == OLD_VERTS, src, "size")
    count = sx * sy
    primary = list(struct.unpack_from("<" + "H" * count, data, 64))
    off = 64 + count * 2
    secondary = data[off : off + count]
    tertiary = data[off + count : off + count * 2]
    expect(len(tertiary) == count, src, f"layer sizes {len(secondary)}, {len(tertiary)}")
    new_primary = upsample_grid(primary, sx, NEW_VERTS)
    out = bytearray(64 + NEW_VERTS * NEW_VERTS * 4)
    out[:64] = data[:64]
    struct.pack_into("<4sIII", out, 0, magic, version, NEW_VERTS, NEW_VERTS)
    for i, value in enumerate(new_primary):
        struct.pack_into("<H", out, 64 + i * 2, max(0, min(65535, round(value))))

    def up8(grid: bytes, old_n: int) -> bytes:
        out8 = bytearray(NEW_VERTS * NEW_VERTS)
        for y in range(NEW_VERTS):
            oy = min(y // 2, old_n - 1)
            row = oy * old_n
            base = y * NEW_VERTS
            for x in range(NEW_VERTS):
                out8[base + x] = grid[row + min(x // 2, old_n - 1)]
        return bytes(out8)

    nsec = up8(secondary, sx)
    nter = up8(tertiary, sy)
    noff = 64 + NEW_VERTS * NEW_VERTS * 2
    out[noff : noff + len(nsec)] = nsec
    out[noff + len(nsec) : noff + len(nsec) + len(nter)] = nter
    write(dst, bytes(out))


def expand_cell_flags(src: Path, dst: Path) -> None:
    data = read(src)
    magic, version = struct.unpack_from("<4sI", data, 0)
    w, h = struct.unpack_from("<II", data, 24)
    expect(magic == b"LFCT", src, "magic")
    expect(w == OLD_CELLS and h == OLD_CELLS, src, "size")
    grid = data[32 : 32 + w * h]
    out = bytearray(32 + NEW_CELLS * NEW_CELLS)
    struct.pack_into("<4sI", out, 0, magic, version)
    struct.pack_into("<II", out, 24, NEW_CELLS, NEW_CELLS)
    out[32:] = clone_cells(grid, w, h, 1)
    write(dst, bytes(out))


def expand_cell_attributes(src: Path, dst: Path) -> None:
    data = read(src)
    expect(len(data) == 4 + OLD_CELLS * OLD_CELLS, src, "size")
    bit_count = struct.unpack_from("<I", data, 0)[0]
    expect(bit_count == OLD_CELLS * OLD_CELLS * 8, src, "bit count")
    out = bytearray(4 + NEW_CELLS * NEW_CELLS)
    struct.pack_into("<I", out, 0, NEW_CELLS * NEW_CELLS * 8)
    out[4:] = clone_cells(data[4:], OLD_CELLS, OLD_CELLS, 1)
    write(dst, bytes(out))


def expand_cliff_level(src: Path, dst: Path) -> None:
    data = read(src)
    w, h = struct.unpack_from("<II", data, 8)
    expect(w == OLD_CELLS and h == OLD_CELLS, src, "size")
    out = bytearray(32 + NEW_CELLS * NEW_CELLS * 2)
    out[:32] = data[:32]
    struct.pack_into("<II", out, 8, NEW_CELLS, NEW_CELLS)
    out[32:] = clone_cells(data[32:], w, h, 2)
    write(dst, bytes(out))


def expand_sync_texture_info(src: Path, dst: Path) -> None:
    data = read(src)
    magic, version, w, h, sets = struct.unpack_from("<4sIIII", data, 0)
    expect(magic == b"RTXT", src, "magic")
    expect(w == OLD_CELLS and h == OLD_CELLS, src, "size")
    pos = 20
    for _ in range(sets * 8):
        pos = data.index(0, pos) + 1
    names = data[20:pos]
    cell_size = 8 if version >= TEXTURE_WIDE_VERSION else 4
    body = data[pos:]
    expect(len(body) == w * h * cell_size, src, "body size")
    out = bytearray(20 + len(names) + NEW_CELLS * NEW_CELLS * cell_size)
    struct.pack_into("<4sIIII", out, 0, magic, version, NEW_CELLS, NEW_CELLS, sets)
    out[20 : 20 + len(names)] = names
    out[20 + len(names) :] = clone_cells(body, w, h, cell_size)
    write(dst, bytes(out))


def expand_mapinfo(src: Path, dst: Path) -> None:
    data = bytearray(read(src))
    at = loading_screen.header(bytes(data))
    width, height = struct.unpack_from("<II", data, loading_screen.SIZE_OFF)
    expect(width == OLD_CELLS and height == OLD_CELLS, src, "size")
    struct.pack_into("<II", data, loading_screen.SIZE_OFF, NEW_CELLS, NEW_CELLS)
    struct.pack_into("<4i", data, at.bounds_off, 2, 3, 254, 254)
    # The built map waits for a key on its loading screen (REQ-LOADING-SCREEN
    # R-LOAD-5, operator 2026-11-26; the build cleared the flag before). The
    # check value is redone with the flag.
    waited = loading_screen.set_wait_for_key(bytes(data), True)
    # The text in two columns: the custom loading layout (R-LOAD-8).
    write(dst, loading_screen.set_layout(waited, loading_screen.LAYOUT))


def expand_document_header(map_dir: Path) -> None:
    # The game shows the loading screen text of DocumentHeader. It takes the
    # fields of every locale from its GameStrings (REQ-LOADING-SCREEN R-LOAD-7).
    strings = {locale: loading_screen.read_strings(map_dir, locale) for locale in loading_screen.LOCALES}
    path = map_dir / "DocumentHeader"
    write(path, loading_screen.sync_document_header(read(path), strings))


def scale_xml_objects(src: Path, dst: Path) -> None:
    text = src.read_text(encoding="utf-8")
    pattern = re.compile(r'Position="([^"]+)"')

    def repl(match: re.Match[str]) -> str:
        parts = match.group(1).split(",")
        parts[0] = format(float(parts[0]) * SCALE, ".10g")
        parts[1] = format(float(parts[1]) * SCALE, ".10g")
        return 'Position="' + ",".join(parts) + '"'

    dst.write_text(pattern.sub(repl, text), encoding="utf-8")


def scale_xml_regions(src: Path, dst: Path) -> None:
    text = src.read_text(encoding="utf-8")
    center = re.compile(r'<center value="([^"]+)"/>')
    radius = re.compile(r'<radius value="([^"]+)"/>')

    def center_repl(match: re.Match[str]) -> str:
        x, y = match.group(1).split(",")
        return '<center value="{},{}"/>'.format(
            format(float(x) * SCALE, ".10g"),
            format(float(y) * SCALE, ".10g"),
        )

    def radius_repl(match: re.Match[str]) -> str:
        return '<radius value="{}"/>'.format(format(float(match.group(1)) * SCALE, ".10g"))

    text = center.sub(center_repl, text)
    text = radius.sub(radius_repl, text)
    dst.write_text(text, encoding="utf-8")


def write_pathing_info(dst: Path) -> None:
    out = bytearray(32 + NEW_CELLS * NEW_CELLS * 2)
    struct.pack_into("<4sIII", out, 0, b"PATH", 100, NEW_CELLS, NEW_CELLS)
    write(dst, bytes(out))


def expand_terrain_xml(src: Path, dst: Path) -> None:
    text = src.read_text(encoding="utf-8")
    text = re.sub(r'dim="\d+ \d+ "', 'dim="257 257 "', text, count=1)
    text = re.sub(
        r"<blockTextureSetList num=\"\d+\">.*?</blockTextureSetList>",
        lambda _: block_texture_sets(),
        text,
        flags=re.DOTALL,
    )
    text = re.sub(
        r"<cliffCellList num=\"\d+\" numOccupied=\"\d+\">.*?</cliffCellList>",
        lambda _: cliff_cells(src),
        text,
        flags=re.DOTALL,
    )
    dst.write_text(text, encoding="utf-8")


def block_texture_sets() -> str:
    lines = ['        <blockTextureSetList num="1024">']
    for y in range(32):
        for x in range(32):
            i = y * 32 + x
            lines.append(f'            <blockTextureSet i="{i}" tileSet="0"/>')
    lines.append("        </blockTextureSetList>")
    return "\n".join(lines)


def cliff_cells(src: Path) -> str:
    text = src.read_text(encoding="utf-8")
    cells = {}
    for match in re.finditer(r'<cc i="(\d+)" f="(\d+)" cid="(\d+)" cvar="(\d+)"/>', text):
        cells[int(match.group(1))] = match.groups()[1:]
    out = []
    for y in range(128):
        for x in range(128):
            src_index = (y // 2) * 64 + (x // 2)
            if src_index in cells:
                i = y * 128 + x
                f, cid, cvar = cells[src_index]
                out.append(f'            <cc i="{i}" f="{f}" cid="{cid}" cvar="{cvar}"/>')
    lines = [f'        <cliffCellList num="16384" numOccupied="{len(out)}">']
    lines.extend(out)
    lines.append("        </cliffCellList>")
    return "\n".join(lines)


def expand_minimap(src: Path, dst: Path) -> None:
    data = read(src)
    id_len, cmap, image_type = data[0], data[1], data[2]
    expect(image_type == TGA_TRUECOLOR, src, "image type")
    width, height = struct.unpack_from("<HH", data, 12)
    depth = data[16]
    expect(width == OLD_CELLS and height == OLD_CELLS, src, "size")
    expect(depth == TGA_DEPTH, src, "depth")
    offset = 18 + id_len + cmap
    pixel_size = 3
    old = data[offset : offset + width * height * pixel_size]
    footer = data[offset + width * height * pixel_size :]
    new_w = width * SCALE
    new_h = height * SCALE
    out = bytearray(data[:offset])
    struct.pack_into("<HH", out, 12, new_w, new_h)
    for y in range(new_h):
        sy = y // SCALE
        for x in range(new_w):
            sx = x // SCALE
            p = (sy * width + sx) * pixel_size
            out += old[p : p + pixel_size]
    out += footer
    write(dst, bytes(out))


def switched_on(name: str) -> bool:
    """A build step runs unless SC2_NO_<name> is "1"."""
    return os.environ.get(f"SC2_NO_{name}") != "1"


def expand_terrain(src: Path, dst: Path) -> None:
    """The 128 map's components, doubled to 256."""
    (dst / "t3SyncHeightMap").unlink(missing_ok=True)
    expand_mapinfo(src / "MapInfo", dst / "MapInfo")
    expand_document_header(dst)
    apply_player_slots(dst)
    expand_terrain_xml(src / "t3Terrain.xml", dst / "t3Terrain.xml")
    expand_heightmap(src / "t3HeightMap", dst / "t3HeightMap")
    expand_cell_flags(src / "t3CellFlags", dst / "t3CellFlags")
    for path in sorted(src.glob("CellAttribute_*")):
        expand_cell_attributes(path, dst / path.name)
    expand_cliff_level(src / "t3SyncCliffLevel", dst / "t3SyncCliffLevel")
    expand_sync_texture_info(src / "t3SyncTextureInfo", dst / "t3SyncTextureInfo")
    expand_texture_masks(src / "t3TextureMasks", dst / "t3TextureMasks")
    expand_vertcol(src / "t3VertCol", dst / "t3VertCol")
    expand_fluff(src / "t3FluffDoodad", dst / "t3FluffDoodad")
    shutil.copy2(src / "t3HardTile", dst / "t3HardTile")
    expand_water(src / "t3Water", dst / "t3Water")
    scale_xml_objects(src / "Objects", dst / "Objects")
    scale_xml_regions(src / "Regions", dst / "Regions")


def add_content(src: Path, dst: Path) -> None:
    """Scripts, minimap, markers and the generated models and sounds."""
    apply_melee_map(dst)
    strip_triggers(dst)
    write_bootstrap(dst)
    expand_minimap(src / "Minimap.tga", dst / "Minimap.tga")
    # R-CINE-12: the disc texture of the cinematic crosshair's dots.
    apply_cine_dot(dst)
    # R-ZONE-10: the flag of the zone markers on the minimap.
    apply_zone_flag(dst)
    # R-HURT-9: the blood, crack and arc textures of the damage indicators.
    apply_hurt_textures(dst)
    if switched_on("WATER_SPLASHES"):
        apply_water_splashes(dst)
    apply_attack_cooldown_link(dst)
    # R-SQUAD-10: the Attack button on every melee unit, shown only while
    # the unit is a driven squad member.
    apply_squad_attack_status(dst)
    # REQ-UNIT-SCALE: scaled Terran buildings. Before the footprint step,
    # which measures the hall legs at the scale written here.
    apply_unit_scale(dst)
    for generate in (
        generate_character_anim,
        generate_slow_deaths,
        generate_skybox_flip,
        generate_footfall_fx,
        generate_back_faces,
        import_audio,
    ):
        generate(dst, False)


def place(dst: Path) -> None:
    """Props, water features, spores, resources, rim falls, footprints, flora."""
    if switched_on("PROPS"):
        expand_props(dst)
    # REQ-WATER-FEATURES: positions are in 256-map units by now. Before
    # resources, footprints and flora: the step carves the ground they read.
    if switched_on("WATER_FEATURES"):
        apply_water_features(dst)
    if switched_on("SPORES"):
        scale_spores(dst)
    # R-BASE-31: resource lines first (all trees and units are in place by
    # now), then tree blockers at the fitted tree spots, then flora.
    apply_resources(dst)
    # REQ-RIM-FALLS: after the water features (their pools are kept clear)
    # and the resources (geysers are kept clear, operator 2026-11-20), before
    # footprints and flora: the step cuts the ground they read.
    if switched_on("RIM_FALLS"):
        apply_rim_falls(dst)
    # R-INTRO-17: before footprints and flora. Flora plans from the trees
    # and its validator re-plans from the built map, so both see the same
    # trees. The seeded scatter re-rolls (operator 2026-11-21: accepted).
    # The cinematic set (tree clearing + jungle grass) is optional, default
    # on, and runs on its own too: make cinematic-expansion. The clearing
    # goes before footprints, the grass after them (the scene reads them).
    if switched_on("CINEMATIC_EXPANSION"):
        cine_clear(dst)
    apply_scaled_footprints(dst)
    if switched_on("CINEMATIC_EXPANSION"):
        cine_grass(dst)
    if switched_on("FLORA"):
        apply_flora(dst)


def finish(src: Path, dst: Path) -> None:
    """Occlusion off, the late model steps, the texture bakes, the ground."""
    # Occlusion is disabled after every step that places doodads: a doodad
    # model added later would fade when it hides a unit. The texture store's
    # bakes go in after every step that makes or changes a model or a
    # catalog (R-HD-101).
    for step in (
        lift_doodads,
        sink_trees,
        disable_doodad_occlusion,
        disable_unit_silhouettes,
        scale_psi_destroyer,
        slow_psi_destroyer_animations,
        package_hd_textures,
    ):
        step(dst)
    # Engine ground from the render mesh (terrain/sync_height.py), last:
    # the ground calibration reads the final trees and lift markers.
    if sync_height.enabled():
        sync_height.bake(src, dst)


def swap_in(dst: Path, final: Path) -> None:
    """Replace the built map with the fresh build."""
    old = workpaths.path("SC2_OUT") / ".build-old"
    if old.exists():
        shutil.rmtree(old)
    if final.exists():
        final.rename(old)
    dst.rename(final)
    if old.exists():
        shutil.rmtree(old)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Build into this folder without swapping")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
    root = project_root()
    src = root / "src" / "SCOBA.SC2Map"
    final = workpaths.path("SC2_BUILT_MAP")
    dst = args.out if args.out is not None else workpaths.path("SC2_OUT") / ".build-tmp"
    if not src.is_dir():
        raise SourceNotFound(src)
    if dst.exists():
        shutil.rmtree(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dst)
    expand_terrain(src, dst)
    add_content(src, dst)
    place(dst)
    finish(src, dst)
    if args.out is None:
        swap_in(dst, final)
        dst = final
    print(dst)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
