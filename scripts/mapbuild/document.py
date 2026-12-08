"""The map's text documents: one place that reads and writes them (SPEC-BUILD 7, R1).

`Objects`, `Preload.xml` and the catalogs are UTF-8 text that many steps
edit. Every step reads and writes them here:

- `read(map_dir, name)`: the text, line endings as LF. A document is read
  from disk once and kept while its file is unchanged (same size and
  modification time), so a chain of steps loads it once.
- `write(map_dir, name, text)`: the one writer. LF on disk; the package
  layer sets the shipped line endings (R-BLD-12).
- `edit(map_dir, name, change)`: read, change, write when the text differs.
- `read_catalog(map_dir, name)`: a catalog's text, `EMPTY_CATALOG` when the
  map has none yet.

A file changed by another writer (a test, an operator tool) is read again:
the cache key is the file's stat, not the call.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

OBJECTS = "Objects"
PRELOAD = "Preload.xml"
GAME_DATA = Path("Base.SC2Data") / "GameData"
ACTORS = str(GAME_DATA / "ActorData.xml")
MODELS = str(GAME_DATA / "ModelData.xml")
UNITS = str(GAME_DATA / "UnitData.xml")
EMPTY_CATALOG = '<?xml version="1.0" encoding="us-ascii"?>\n<Catalog>\n</Catalog>\n'

type Key = tuple[int, int]  # size, modification time in ns

_CACHE: dict[Path, tuple[Key, str]] = {}


def _key(path: Path) -> Key:
    stat = os.stat(path)
    return stat.st_size, stat.st_mtime_ns


def read(map_dir: Path, name: str) -> str:
    """The document's text with LF line endings."""
    path = Path(map_dir) / name
    key = _key(path)
    hit = _CACHE.get(path)
    if hit is not None and hit[0] == key:
        return hit[1]
    text = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    _CACHE[path] = (key, text)
    return text


def read_catalog(map_dir: Path, name: str) -> str:
    """A game data catalog's text; an empty catalog when the map has none yet."""
    if not (Path(map_dir) / name).is_file():
        return EMPTY_CATALOG
    return read(map_dir, name)


def write(map_dir: Path, name: str, text: str) -> None:
    """Write the document with LF line endings; later reads get `text` without a disk read."""
    path = Path(map_dir) / name
    text = text.replace("\r\n", "\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    _CACHE[path] = (_key(path), text)


def edit(map_dir: Path, name: str, change: Callable[[str], str]) -> bool:
    """Apply `change` to the document; write it when the text differs. True when it was written."""
    old = read(map_dir, name)
    new = change(old)
    if new == old:
        return False
    write(map_dir, name, new)
    return True
