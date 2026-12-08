"""The source layer (SPEC-BUILD 3.2): a clean copy of src/SCOBA.SC2Map.

Only the files git tracks or would track reach the build (R-BLD-10): an
ignored file in the source folder is local output, never map source.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .pipeline import BuildContext

BOOTSTRAP = "MapScript.galaxy"
BOOTSTRAP_INCLUDE = 'include "scripts/app/main"'


class SourceNotFound(RuntimeError):
    def __init__(self, source: Path) -> None:
        super().__init__(f"source not found: {source}")


class GitFailed(RuntimeError):
    def __init__(self, source: Path, why: str) -> None:
        super().__init__(f"git cannot list the source files of {source}: {why}")


class LostBootstrap(RuntimeError):
    def __init__(self, path: Path) -> None:
        super().__init__(f"{path} lost its scripts/app/main include; restore it from git")


def listed_files(source: Path) -> tuple[str, ...]:
    """The files of `source` that git tracks or would track, relative, in byte order."""
    if not source.is_dir():
        raise SourceNotFound(source)
    command = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "."]
    try:
        done = subprocess.run(command, cwd=source, capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise GitFailed(source, str(error)) from error
    names = {name for name in done.stdout.decode("utf-8").split("\0") if name}
    # A tracked file deleted in the work tree is listed too: it is no source.
    return tuple(sorted((name for name in names if (source / name).is_file()), key=lambda n: n.encode("utf-8")))


def copy_source(ctx: BuildContext) -> None:
    files = listed_files(ctx.source)
    if ctx.map_dir.exists():
        shutil.rmtree(ctx.map_dir)
    for name in files:
        target = ctx.map_dir / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ctx.source / name, target)
    ctx.files = files


def check_bootstrap(ctx: BuildContext) -> None:
    """The map script must start the app: a hand edit in the editor drops the include."""
    path = ctx.source / BOOTSTRAP
    if BOOTSTRAP_INCLUDE not in path.read_text(encoding="utf-8"):
        raise LostBootstrap(path)
