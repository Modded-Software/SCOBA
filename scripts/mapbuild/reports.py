"""The build's reports, beside the map and never in it (SPEC-BUILD 7, R3).

A step's report is output for people and for tools that run after the
build. It goes to the folder `<map folder>.reports` beside the map folder:
`.build-tmp.reports` while the build runs, `SCOBA256.SC2Map.reports` once
the publish layer moved it with the map. The game never sees it.

A later step of the same build takes the values it needs from the build
context, not from a report.
"""

from __future__ import annotations

import shutil
from pathlib import Path

SUFFIX = ".reports"
# What each step returned (BuildContext.results), as JSON.
STEPS = "steps.json"


def folder(map_dir: Path) -> Path:
    map_dir = Path(map_dir)
    return map_dir.with_name(map_dir.name + SUFFIX)


def path(map_dir: Path, name: str) -> Path:
    return folder(map_dir) / name


def write(map_dir: Path, name: str, text: str) -> Path:
    """Write the report `name` of the map in `map_dir`. Returns its path."""
    target = path(map_dir, name)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


def read(map_dir: Path, name: str) -> str:
    return path(map_dir, name).read_text(encoding="utf-8")


def clear(map_dir: Path) -> None:
    """No report of an earlier build stays beside a new one."""
    shutil.rmtree(folder(map_dir), ignore_errors=True)


def move(old_map: Path, new_map: Path) -> None:
    """The reports of `old_map` become those of `new_map` (the publish swap)."""
    clear(new_map)
    if folder(old_map).exists():
        folder(old_map).rename(folder(new_map))
