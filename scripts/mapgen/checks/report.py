"""What the build checks share: the one way to fail, and the reads of a map.

A check either calls `fail` at its first fault or returns its faults as a
list of texts. `fail_all` ends the program on the first text of such a list.

The package holds the build checks of scripts/validate-map.py, one module
per subject: `structure` the map's files, `hero_data` the hero control
data, `animation` the clip names, `script` the map script, `upgrades` and
`upgrade_data` the Upgrades panel and its data.
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from pathlib import Path
from typing import NoReturn

GAMEDATA = Path("Base.SC2Data") / "GameData"


def fail(message: str) -> NoReturn:
    print(f"ERROR: {message}", file=sys.stderr)
    raise SystemExit(1)


def fail_all(problems: Iterable[str]) -> None:
    for problem in problems:
        fail(problem)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def galaxy_text(map_dir: Path) -> str:
    """The whole map script: MapScript.galaxy and every file below scripts/."""
    galaxy = [read(map_dir / "MapScript.galaxy")]
    for path in sorted((map_dir / "scripts").rglob("*.galaxy")):
        galaxy.append(read(path))
    return "\n".join(galaxy)


def catalog(map_dir: Path, name: str) -> ET.Element:
    """The root of one game data file, as `UnitData.xml`."""
    return ET.parse(map_dir / GAMEDATA / name).getroot()


def ids_of(root: ET.Element, tag: str) -> set[str]:
    return {element.get("id") for element in root.iter(tag) if element.get("id")}


def entry(root: ET.Element, tag: str, entry_id: str) -> ET.Element | None:
    """The first `tag` entry with that id, at any depth."""
    for candidate in root.iter(tag):
        if candidate.get("id") == entry_id:
            return candidate
    return None
