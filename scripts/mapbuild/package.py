"""The package layer (SPEC-BUILD 3.2): the bytes of the shipped map.

The stamp goes into the map script first, then every text file gets CRLF
line endings (R-BLD-12), then `BuildStamp.txt` and the manifest, which
hashes every file.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys
from pathlib import Path

from project_root import project_root

from .pipeline import BuildContext

STAMP_GALAXY = Path("scripts") / "app" / "core" / "build_stamp.galaxy"
STAMP_CONST = "const string c_SCOBA_BUILD_STAMP = "
STAMP_FILE = "BuildStamp.txt"
MANIFEST = "BuildManifest.txt"
# The text files of a map. Their suffixes, as the game spells them.
TEXT_SUFFIXES = (".xml", ".galaxy", ".SC2Layout", ".SC2Style", ".txt")


class NoStampConstant(RuntimeError):
    def __init__(self, path: Path) -> None:
        super().__init__(f"build stamp constant not found in {path}")


def source_digest(source: Path, files: tuple[str, ...]) -> str:
    """16 hex digits over the copied source files, their names and bytes."""
    digest = hashlib.sha256()
    for name in files:
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update((source / name).read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()[:16]


def git_revision(root: Path) -> str:
    try:
        done = subprocess.run(
            ["git", "rev-parse", "--short=12", "HEAD"], cwd=root, capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"WARNING: git revision unavailable: {error}", file=sys.stderr)
        return "nogit"
    revision = done.stdout.strip()
    if not revision:
        print("WARNING: git rev-parse printed no revision", file=sys.stderr)
        return "nogit"
    return revision


def write_stamp(ctx: BuildContext) -> None:
    """The stamp into the map script's constant (the game shows it)."""
    ctx.stamp = f"{git_revision(project_root())}-{source_digest(ctx.source, ctx.files)}"
    path = ctx.map_dir / STAMP_GALAXY
    pattern = rf"^{re.escape(STAMP_CONST)}.*$"
    line = f'{STAMP_CONST}"{ctx.stamp}";'
    text, count = re.subn(pattern, line, path.read_text(encoding="utf-8"), count=1, flags=re.MULTILINE)
    if count != 1:
        raise NoStampConstant(path)
    path.write_text(text, encoding="utf-8")
    print(f"stamp: {ctx.stamp}", flush=True)


def crlf(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n").replace(b"\r", b"\n").replace(b"\n", b"\r\n")


def text_files(map_dir: Path) -> list[Path]:
    return sorted(path for path in map_dir.rglob("*") if path.is_file() and path.name.endswith(TEXT_SUFFIXES))


def normalize_line_endings(ctx: BuildContext) -> None:
    """CRLF in every text file: the editor's own line ending."""
    for path in text_files(ctx.map_dir):
        data = path.read_bytes()
        fixed = crlf(data)
        if fixed != data:
            path.write_bytes(fixed)


def write_stamp_file(ctx: BuildContext) -> None:
    """The stamp beside the map, for the launcher and the test runs."""
    (ctx.map_dir / STAMP_FILE).write_text(ctx.stamp + "\n", encoding="utf-8")


def manifest_text(map_dir: Path) -> str:
    """`sha256  path` per file, in byte order of the path (the same map gives the same text on every disk)."""
    names = sorted(
        (path.relative_to(map_dir).as_posix() for path in map_dir.rglob("*") if path.is_file()),
        key=lambda name: name.encode("utf-8"),
    )
    lines = [
        f"{hashlib.sha256((map_dir / name).read_bytes()).hexdigest()}  {name}\n" for name in names if name != MANIFEST
    ]
    return "".join(lines)


def write_manifest(ctx: BuildContext) -> None:
    (ctx.map_dir / MANIFEST).write_text(manifest_text(ctx.map_dir), encoding="utf-8", newline="\n")
