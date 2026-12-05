"""PhotoCraft's renderer, as the pipeline runs it (SPEC-PHOTOCRAFT 10).

    build    pictures -> one layered PSD: a group per picture, each with one layer `base`
    info     the size and the layer tree of a document
    render   each top-level layer of a document, composed alone, as a PNG

The renderer is `bin/photocraft-cli` of the install at PHOTOCRAFT_HOME
(`make install-photocraft`). Its `run` command, the one that composes
pixels, is always given `--no-gpu`, so nothing here needs a GPU or waits
for one. `info` reads the file only and has no such flag.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

import workpaths

ENV = "PHOTOCRAFT_HOME"
PROGRAM = Path("bin") / "photocraft-cli"
BASE = "base"  # the one layer of a group as it is built
GROUP = "Group"  # the kind `info` gives a group
PREFIX = "plane"  # of the files `render` has the renderer write
NO_GPU = "--no-gpu"
# One run on three 4096 by 4096 planes takes about 2 s (trial S8). A run this long hangs.
RUN_SECONDS = 600.0
SAID = 2000  # how much of the renderer's own words an error repeats


LAYER_FILE_PARTS = 3  # plane_<place>_<layer name>.png


class RendererError(RuntimeError):
    """The renderer is not installed, failed, or answered what cannot be read."""


class NotInstalled(RendererError):
    def __init__(self, path: Path) -> None:
        super().__init__(f"PhotoCraft's renderer is not installed: {path} is not there; run make install-photocraft")


class TimedOut(RendererError):
    def __init__(self, args: tuple[str, ...]) -> None:
        super().__init__(f"the renderer did not end in {RUN_SECONDS:.0f} s: {args[0]} {args[1]}")


class RunFailed(RendererError):
    def __init__(self, args: tuple[str, ...], code: int, said: str) -> None:
        super().__init__(f"the renderer failed ({code}) on {args[0]} {args[1]}: {said}")


class SameFileNames(RendererError):
    def __init__(self) -> None:
        super().__init__("the pictures of a document need file names that differ")


class NotInfo(RendererError):
    def __init__(self, document: Path, error: ValidationError) -> None:
        super().__init__(
            f"the renderer's answer for {document} names no width, height, mode, depth and layers: {error}"
        )


class NotLayerFile(RendererError):
    def __init__(self, path: Path, folder: Path) -> None:
        super().__init__(f"the renderer wrote {path.name} into {folder}, which is no layer's file")


class Layer(BaseModel):
    """One layer of a document, as `info` tells it. Keys the renderer adds and this module does not read are left."""

    model_config = ConfigDict(extra="ignore", frozen=True, strict=True)

    name: str
    kind: str  # GROUP, "Pixel", "Adjustment" and others
    # Top first. The renderer writes no `children` for what is no group: that layer has none.
    children: tuple[Layer, ...] = ()


class Info(BaseModel):
    """The size and the layers of a document, as `info` tells it."""

    model_config = ConfigDict(extra="ignore", frozen=True, strict=True)

    width: int
    height: int
    mode: str  # the colour mode, such as "Rgb"
    depth: int  # bits a channel
    layers: tuple[Layer, ...]  # the top-level layers, top first


def program() -> Path:
    path = workpaths.path(ENV) / PROGRAM
    if not path.is_file():
        raise NotInstalled(path)
    return path


def _run(*args: str) -> str:
    """One call of the renderer. Returns what it printed."""
    command = [str(program()), *args]
    try:
        done = subprocess.run(command, capture_output=True, text=True, check=True, timeout=RUN_SECONDS)
    except subprocess.TimeoutExpired as error:
        raise TimedOut(args) from error
    except subprocess.CalledProcessError as error:
        said = (error.stderr.strip() or error.stdout.strip())[-SAID:]
        raise RunFailed(args, error.returncode, said) from error
    return done.stdout


def cmd(command: str, **params: object) -> list[str]:
    """One command of the renderer with its values, as words of a `run` command line."""
    return ["--cmd", command, "--params", json.dumps(params)]


def build(pictures: list[tuple[str, Path]], document: Path) -> None:
    """Write `document`: one top-level group per picture, named as given, top group first, each with one layer `base`.

    `pictures`: (group name, image file). The files have one size and
    names that differ. The document gets that size. It is written under
    another name first and renamed, so nobody reads half of it.
    """
    lowest_first = list(reversed(pictures))
    if len({path.name for _name, path in pictures}) != len(pictures):
        raise SameFileNames
    steps = ["run", "--new", json.dumps({"width": 1, "height": 1})]
    steps += cmd(
        "file.scripts.loadFilesIntoStack",
        paths=[str(path) for _name, path in lowest_first],
    )
    for name, path in lowest_first:
        # Each loaded file is a layer with the file's name.
        steps += cmd("layer.select", name=path.name)
        steps += cmd("layer.setProps", name=BASE)
        steps += cmd("layer.groupLayers", name=name)
    # The suffix stays last: it names the format.
    scratch = document.with_name(f".{os.getpid()}.{document.name}")
    try:
        _run(*steps, "--out", str(scratch), NO_GPU)
        scratch.replace(document)
    finally:
        scratch.unlink(missing_ok=True)


def info(document: Path) -> Info:
    """The size and the layers of a document. A file the renderer cannot open is refused with its words."""
    said = _run("info", str(document), "--compact")
    try:
        return Info.model_validate_json(said)
    except ValidationError as error:
        raise NotInfo(document, error) from error


def render(document: Path, folder: Path) -> dict[int, Path]:
    """Each top-level layer of `document` as a PNG in the new folder `folder`, by its place from the top (0 first).

    A layer is composed alone, whether it is shown or hidden. A layer
    with no pixels of its own, such as an adjustment layer at the top
    level, gets no file and so no place in the answer.
    """
    folder.mkdir(parents=True)
    _run(
        "run",
        str(document),
        *cmd(
            "file.export.layersToFiles",
            dir=str(folder),
            format="png",
            visibleOnly=False,
            prefix=PREFIX,
        ),
        NO_GPU,
    )
    found: dict[int, Path] = {}
    for path in sorted(folder.iterdir()):
        # plane_<place, four digits>_<layer name>.png
        parts = path.name.split("_", 2)
        if len(parts) != LAYER_FILE_PARTS or parts[0] != PREFIX or not parts[1].isdigit():
            raise NotLayerFile(path, folder)
        found[int(parts[1])] = path
    return found
