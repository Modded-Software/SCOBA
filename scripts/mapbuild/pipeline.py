"""The build pipeline (SPEC-BUILD 3.1): steps, layers, the run and its times.

A `Step` is one command on the staging folder. A `Layer` is an ordered group
of steps with one concern. The `Pipeline` runs the layers in order, prints a
marker line when a layer starts (the launch dialog follows them, R-BLD-30)
and the time of every step when it ends (R-BLD-5).
"""

from __future__ import annotations

import cProfile
import json
import os
import re
import shutil
import time
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import BaseModel, ConfigDict

if TYPE_CHECKING:
    from flora.build import CineGrass
    from mapgen.resources.build import Placed

    from .trace import Tracer


class BuildContext:
    """What the steps share: the folders, and what earlier steps found."""

    def __init__(self, source: Path, map_dir: Path) -> None:
        self.source = source
        self.map_dir = map_dir
        # The source files the source layer copied, relative, in byte order.
        self.files: tuple[str, ...] = ()
        # The stock models of the assets layer: CASC entry -> extracted file
        # (mapbuild/stock.py), and the folder that holds them.
        self.stock: dict[str, Path] = {}
        self.stock_dir: Path | None = None
        # The build stamp, once the package layer wrote it.
        self.stamp = ""
        # The whole map script, once the validate layer read it.
        self.script = ""
        # The render ground offset, fitted once at the end of the terrain layer (terrain.ground).
        self.ground_offset = 0.0
        # What each step returned, when a plain value (a count, a summary):
        # `layer/step` -> value. The build writes it beside the map (reports.STEPS).
        self.results: dict[str, bool | int | float | str] = {}
        # The resource step's line halls and zones (mapbuild/world.py).
        self.resources: Placed | None = None
        # The cinematic jungle grass placed; empty when the set is off.
        self.cine_grass: tuple[CineGrass, ...] = ()

    def close(self) -> None:
        """Remove the build's own temporary files. The build runs it, failed or not."""
        if self.stock_dir is not None:
            shutil.rmtree(self.stock_dir, ignore_errors=True)
            self.stock_dir = None
        self.stock = {}


def switched_off(switch: str) -> bool:
    """SC2_NO_<switch>=1 is set (R-BLD-4). A check of a switched step reads it too."""
    return os.environ.get(f"SC2_NO_{switch}") == "1"


class Step(BaseModel):
    """One command. `switch`: SC2_NO_<switch>=1 skips it (R-BLD-4).

    `reads` and `writes`: the map and source files the step touches, as glob
    patterns over the trace names (mapbuild/access.py). A write pattern
    covers reading the file too.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    run: Callable[[BuildContext], object]
    switch: str | None = None
    reads: tuple[str, ...] = ()
    writes: tuple[str, ...] = ()

    def __init__(
        self,
        name: str,
        run: Callable[[BuildContext], object],
        switch: str | None = None,
        reads: tuple[str, ...] = (),
        writes: tuple[str, ...] = (),
    ) -> None:
        super().__init__(name=name, run=run, switch=switch, reads=reads, writes=writes)

    def skipped(self) -> bool:
        return self.switch is not None and switched_off(self.switch)


class Layer(BaseModel):
    """An ordered group of steps with one concern."""

    model_config = ConfigDict(frozen=True)

    id: str
    title: str
    steps: tuple[Step, ...]

    def __init__(self, ident: str, title: str, steps: tuple[Step, ...]) -> None:
        super().__init__(id=ident, title=title, steps=steps)

    @property
    def marker(self) -> str:
        """The line that starts the layer in the build output."""
        return f"layer {self.id}: {self.title}"


class StepTime(BaseModel):
    model_config = ConfigDict(frozen=True)

    layer: str
    step: str
    seconds: float
    skipped: bool

    def __init__(self, layer: str, step: str, seconds: float, skipped: bool) -> None:
        super().__init__(layer=layer, step=step, seconds=seconds, skipped=skipped)


class UnknownLayer(ValueError):
    def __init__(self, layer: str, known: tuple[str, ...]) -> None:
        super().__init__(f"no layer {layer}; the layers are {', '.join(known)}")


class DuplicateName(ValueError):
    """Two layers, or two steps of `layer`, share a name."""

    def __init__(self, name: str, layer: str | None = None) -> None:
        where = "layers" if layer is None else f"steps in layer {layer}"
        super().__init__(f"two {where} named {name}")


def say(line: str) -> None:
    print(line, flush=True)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _run_step(step: Step, ctx: BuildContext, profile: Path | None) -> object:
    if profile is None:
        return step.run(ctx)
    profiler = cProfile.Profile()
    value = profiler.runcall(step.run, ctx)
    profiler.dump_stats(profile)
    return value


class Pipeline:
    """The layers in order. The one place of the build order (R-BLD-2)."""

    def __init__(self, layers: tuple[Layer, ...]) -> None:
        ids = [layer.id for layer in layers]
        for layer in layers:
            if ids.count(layer.id) > 1:
                raise DuplicateName(layer.id)
            names = [step.name for step in layer.steps]
            for name in names:
                if names.count(name) > 1:
                    raise DuplicateName(name, layer.id)
        self.layers = layers

    @property
    def ids(self) -> tuple[str, ...]:
        return tuple(layer.id for layer in self.layers)

    def through(self, last: str) -> Pipeline:
        """The layers up to and with `last`."""
        if last not in self.ids:
            raise UnknownLayer(last, self.ids)
        return Pipeline(self.layers[: self.ids.index(last) + 1])

    def run(self, ctx: BuildContext, profile: Path | None = None, tracer: Tracer | None = None) -> list[StepTime]:
        """Every step in order. `profile`: a folder for one cProfile file per step. `tracer`: records file access."""
        times: list[StepTime] = []
        for layer in self.layers:
            say(layer.marker)
            for step in layer.steps:
                if step.skipped():
                    say(f"  {layer.id}/{step.name}: skipped (SC2_NO_{step.switch}=1)")
                    times.append(StepTime(layer.id, step.name, 0.0, skipped=True))
                    continue
                if tracer is not None:
                    tracer.step = f"{layer.id}/{step.name}"
                start = time.perf_counter()
                try:
                    value = _run_step(
                        step, ctx, None if profile is None else profile / f"{layer.id}-{_slug(step.name)}.prof"
                    )
                except BaseException as error:
                    if not (isinstance(error, SystemExit) and error.code in (0, None)):
                        say(f"ERROR: the build failed in {layer.id}/{step.name}")
                    raise
                seconds = time.perf_counter() - start
                if isinstance(value, (bool, int, float, str)):
                    ctx.results[f"{layer.id}/{step.name}"] = value
                say(f"  {layer.id}/{step.name}: {seconds:.2f} s")
                times.append(StepTime(layer.id, step.name, seconds, skipped=False))
        return times


def layer_seconds(times: list[StepTime]) -> dict[str, float]:
    """Seconds per layer, in run order."""
    out: dict[str, float] = {}
    for item in times:
        out[item.layer] = out.get(item.layer, 0.0) + item.seconds
    return out


def summary(times: list[StepTime], total: float) -> str:
    lines = [f"build times ({total:.1f} s):"]
    lines.extend(f"  {layer:<10} {seconds:7.2f} s" for layer, seconds in layer_seconds(times).items())
    return "\n".join(lines)


def write_times(path: Path, times: list[StepTime], total: float) -> None:
    """The step times as JSON (R-BLD-5): the dialog estimates and SPEC-BUILD 6 read them."""
    record = {
        "total": round(total, 2),
        "layers": {layer: round(seconds, 2) for layer, seconds in layer_seconds(times).items()},
        "steps": [
            {"layer": t.layer, "step": t.step, "seconds": round(t.seconds, 3), "skipped": t.skipped} for t in times
        ],
    }
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
