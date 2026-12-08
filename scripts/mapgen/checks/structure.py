"""Build check: the files of the map folder.

The files a map needs are there, every XML file parses, and the terrain,
the height map and the minimap have the size of the 256 map.
"""

from __future__ import annotations

import struct
import xml.etree.ElementTree as ET
from pathlib import Path

from terrain import sync_height

from .report import fail, fail_all, read

REQUIRED = [
    "MapScript.galaxy",
    "MapInfo",
    "t3Terrain.xml",
    "t3HeightMap",
    "t3CellFlags",
    "Minimap.tga",
    "Objects",
    "Regions",
    "ComponentList.SC2Components",
    "Base.SC2Data/GameData/UnitData.xml",
    "Base.SC2Data/GameData/ActorData.xml",
    "Base.SC2Data/GameData/AbilData.xml",
    "Base.SC2Data/GameData/BehaviorData.xml",
    "Base.SC2Data/GameData/ButtonData.xml",
    "Base.SC2Data/GameData/EffectData.xml",
    "Base.SC2Data/GameData/UpgradeData.xml",
    "Base.SC2Data/GameData/WeaponData.xml",
    "scripts/app/systems/aim_shooting.galaxy",
    "scripts/app/systems/combat_cooldown.galaxy",
]

# XML files with no .xml ending.
XML_FILES = [
    "Objects",
    "Regions",
    "Attributes",
    "Triggers",
    "DocumentInfo",
    "ComponentList.SC2Components",
    "Preload.xml",
    "BankList.xml",
]

TERRAIN_SIZE = (257, 257)
MINIMAP_SIZE = (256, 256)


def check_required(map_dir: Path) -> None:
    for name in REQUIRED:
        if not (map_dir / name).exists():
            fail(f"missing required file: {name}")


def check_xml(map_dir: Path) -> None:
    paths = {map_dir / name for name in XML_FILES}
    paths.update(map_dir.rglob("*.xml"))
    for path in sorted(paths):
        if not path.is_file():
            continue
        try:
            ET.parse(path)
        except ET.ParseError as exc:
            fail(f"invalid XML: {path.relative_to(map_dir)}: {exc}")


def check_dimensions(map_dir: Path, ground_baked: bool, offset: float) -> None:
    if 'dim="257 257 ' not in read(map_dir / "t3Terrain.xml"):
        fail("t3Terrain.xml does not declare 257x257")

    data = (map_dir / "t3HeightMap").read_bytes()
    magic, _version, sx, sy = struct.unpack_from("<4sIII", data, 0)
    if magic != b"HMAP" or (sx, sy) != TERRAIN_SIZE:
        fail(f"t3HeightMap is not HMAP 257x257: {magic!r} {sx}x{sy}")

    # Baked from the render ground (the finish layer's engine ground step).
    fail_all(sync_height.problems(map_dir, ground_baked, offset))

    mini = (map_dir / "Minimap.tga").read_bytes()
    width, height = struct.unpack_from("<HH", mini, 12)
    if (width, height) != MINIMAP_SIZE:
        fail(f"Minimap.tga is not 256x256: {width}x{height}")


def check_structure(map_dir: Path, ground_baked: bool, offset: float) -> None:
    """`ground_baked`: the finish layer's engine ground step ran. `offset`: the ground offset (terrain.ground)."""
    check_required(map_dir)
    check_xml(map_dir)
    check_dimensions(map_dir, ground_baked, offset)
