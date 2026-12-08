"""The terrain layer (SPEC-BUILD 3.2): the 128 map's components doubled to 256.

Each function reads one component of the source map and writes its 256
form into the staging folder. The byte and grid helpers are in
`terrain_grid`.
"""

from __future__ import annotations

import functools
import re
import shutil
import struct
import tempfile
from pathlib import Path

import workpaths
from mapgen import loading_screen
from project_root import project_root
from terrain import ground

from .pipeline import BuildContext
from .terrain_grid import clone_cells, expect, read, upsample_grid, write

SCALE = 2
OLD_CELLS = 128
NEW_CELLS = 256
OLD_VERTS = 129
NEW_VERTS = 257
TEXTURE_WIDE_VERSION = 101  # t3SyncTextureInfo cells are 8 bytes from this version
TGA_TRUECOLOR = 2
TGA_DEPTH = 24


def calibrate_ground(ctx: BuildContext) -> None:
    """The terrain layer's last step: the ground offset, fitted once to the editor trees (terrain.ground)."""
    ctx.ground_offset = ground.calibrate(ctx.map_dir)
    print(f"ground offset: {ctx.ground_offset:.6f}", flush=True)


@functools.cache
def ground_offset(source: Path) -> float:
    """The ground offset of the map built from `source`, for readers outside the build.

    The same fit as `calibrate_ground`, on the same inputs: the source height
    map and Objects, doubled.
    """
    root = workpaths.path("SC2_TMP")
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ground-", dir=root) as tmp:
        work = Path(tmp)
        expand_heightmap(source / "t3HeightMap", work / "t3HeightMap")
        scale_xml_objects(source / "Objects", work / "Objects")
        shutil.copy2(source / "t3Terrain.xml", work / "t3Terrain.xml")
        return ground.calibrate(work)


def built_ground_offset() -> float:
    """The ground offset of the built map: the fit on the repository's source map."""
    return ground_offset(project_root() / "src" / "SCOBA.SC2Map")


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
