"""Make the variants of a recipe on request.

`make` runs in the program that was asked. It hands each plane to the
runner, waits, joins, encodes, and keeps the variants. While it runs, the
recipe's folder holds request.json: which program, which step, which
upscale folders. request.log beside it holds every step with its time, and
the trace of a failure. `progress` reads how far a request is.

Each change of a request's state is written to the state index, for every
dataset that holds the texture (SPEC-HD-TEXTURES 4.9).
"""

from __future__ import annotations

import hashlib
import logging
import os
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from . import dds, encode, keptrecipe, results, steps, variants
from .dataset import Dataset
from .doc import Arrays, Frozen
from .interfaces import DONE, FAILED, RUNNING, WAITING, Planes, Role, Runner, Texture
from .keptrecipe import Held, Work
from .progress import (
    ENCODING,
    FILE,
    JOB_FILE,
    LOG_FILE,
    UPSCALING,
    JobNote,
    NoteWriter,
    Refused,
    RequestError,
    RequestNote,
    StepNote,
    job_of,
    model_refusal,
    refusal,
    started,
)
from .requesterrors import (
    AboveCap,
    BrokenOutputs,
    CapUnreadable,
    EditMissing,
    JobGone,
    KeptStep,
    NoSteps,
    OriginalNotMade,
    OriginalUnreadable,
    Traced,
    UpscalerFailed,
    WaitedIdle,
    WroteNothing,
)
from .roles import role_of
from .store import StoreError, file_sha256, read_plane, write_json
from .storerecords import Entry, EntryBody, OriginalMark

BROKEN = ".broken"  # added to the name of an output that is no whole image
POLL_SECONDS = 1.0
# Jobs that wait while no worker runs fail the request after this long. A worker
# that is starting has the time to take its lock.
IDLE_LIMIT_SECONDS = 30.0
IDLE_LOOK_SECONDS = 10.0  # how often a request whose jobs all wait asks for a worker

LOG = logging.getLogger(__name__)

Wait = Callable[[float], None]


class StepMade(Arrays):
    """What one step made of every plane of a texture."""

    planes: Planes  # the planes after it
    models: dict[str, str | None]  # the model of each; None: the plane was not upscaled
    runner: str  # the upscaler version


class Upscale(Frozen):
    """One plane handed to the upscaler: its file, the folder its output goes to, and how."""

    source: Path
    folder: Path
    output: Path
    model: str
    tiles: bool


class Driver:
    """What drives a request: the upscaler, how it waits, and the note it writes (request.json).

    A plain class: a runner is any object of the Runner protocol.
    """

    def __init__(self, runner: Runner, wait: Wait, note: NoteWriter) -> None:
        self.runner = runner
        self.wait = wait
        self.note = note


def _look(runner: Runner, jobs: dict[str, Path], seen: dict[str, str]) -> tuple[list[str], bool]:
    """The state of each open job, and whether one moved since the look before. Raise when one failed or is lost."""
    open_jobs = []
    moved = False
    for job, output in jobs.items():
        found = runner.state(job)
        if seen.get(job) != found.state:
            LOG.info("job %s for %s: %s%s", job, output.name, found.state, f": {found.error}" if found.error else "")
            seen[job] = found.state
            moved = True
        if found.state in (WAITING, RUNNING):
            open_jobs.append(found.state)
        elif found.state == FAILED:
            raise UpscalerFailed(output, job, found.error)
        elif found.state != DONE:
            raise JobGone(found.error)
        elif not output.is_file():
            raise WroteNothing(job, output)
    return open_jobs, moved


def _wait(runner: Runner, jobs: dict[str, Path], wait: Wait, changed: Callable[[], None]) -> None:
    """Return when every job is done and its output is there. Raise when one failed, is lost, or none can start.

    `changed` is called when a job's state is another than at the look before.
    """
    seen: dict[str, str] = {}
    quiet = 0.0  # seconds since a job of this request ran, or a worker was seen
    look_at = 0.0
    while True:
        open_jobs, moved = _look(runner, jobs, seen)
        if moved:
            changed()
        if not open_jobs:
            return
        if RUNNING in open_jobs:
            quiet = look_at = 0.0
        elif quiet >= look_at:
            reason = runner.idle()
            LOG.info("%d jobs wait for %.0f s: %s", len(open_jobs), quiet, reason or "a worker runs")
            if not reason:
                quiet = 0.0
            elif quiet >= IDLE_LIMIT_SECONDS:
                raise WaitedIdle(len(open_jobs), quiet, reason)
            look_at = quiet + IDLE_LOOK_SECONDS
        wait(POLL_SECONDS)
        quiet += POLL_SECONDS


def _ask(runner: Runner, asked: Upscale) -> str | None:
    """See that `asked.output` is made. Returns the job to wait for. None: the output is there."""
    output = asked.output
    job = job_of(asked.folder)
    before = runner.state(job) if job is not None else None
    if before is not None and before.state in (WAITING, RUNNING):
        LOG.info("%s: job %s is asked for already and is %s", output.name, job, before.state)
        return job
    if output.is_file():
        LOG.info("%s: it is there", output.name)
        return None
    if before is not None:
        LOG.info(
            "%s: asked again; job %s before it is %s%s",
            output.name,
            job,
            before.state,
            f": {before.error}" if before.error else "",
        )
    job = runner.submit(asked.source, asked.folder, asked.model, asked.tiles)
    write_json(asked.folder / JOB_FILE, JobNote(job=job).model_dump())
    return job


def _set_aside(output: Path, error: StoreError) -> str:
    """Move an output that is no whole image out of the way, and say what it was."""
    aside = output.with_name(output.name + BROKEN)
    said = f"{error} ({output.stat().st_size} bytes, sha256 {file_sha256(output)}); kept as {aside.name}"
    output.replace(aside)
    return said


def _read_output(output: Path) -> np.ndarray | str:
    """The upscaler's output of one plane; or, for a broken file, what it was, once it is set aside."""
    try:
        return read_plane(output)
    except StoreError as error:
        return _set_aside(output, error)


def _read_outputs(outputs: dict[str, Path]) -> Planes:
    """The upscaler's output of each plane. Each broken one is set aside and named; then they fail the request."""
    read = {name: _read_output(output) for name, output in outputs.items()}
    broken = [found for found in read.values() if isinstance(found, str)]
    if broken:
        raise BrokenOutputs(broken)
    return {name: found for name, found in read.items() if not isinstance(found, str)}


def _step(work: Work, driver: Driver, model: variants.Model, planes: Planes, note: StepNote) -> StepMade:
    """One step on every plane of a texture. Returns the planes after it and the model of each."""
    game, texture, runner = work.game, work.texture, driver.runner
    role = role_of(texture)
    version = runner.version()
    outputs: dict[str, Path] = {}
    folders: list[str] = []
    jobs: dict[str, Path] = {}
    models: dict[str, str | None] = {}
    for plane in role.planes:
        given = steps.prepare(planes[plane.name], plane.colour, texture.grid)
        models[plane.name] = None if given is None else model.model_for(plane)
        if given is None:
            continue
        source = game.plane_path(game.put_plane(given))
        folder = game.upscale_dir(source.stem, model.model_for(plane), version, texture.tiles)
        outputs[plane.name] = runner.output(source, folder)
        folders.append(str(folder))
        asked = Upscale(
            source=source, folder=folder, output=outputs[plane.name], model=model.model_for(plane), tiles=texture.tiles
        )
        job = _ask(runner, asked)
        if job is not None:
            jobs[job] = outputs[plane.name]
    note(phase=UPSCALING, jobs=folders)
    _wait(runner, jobs, driver.wait, note)
    note(phase=ENCODING, jobs=folders)
    upscaled = _read_outputs(outputs)
    made = {
        plane.name: steps.conclude(planes[plane.name], upscaled.get(plane.name), plane.colour, texture.grid)
        for plane in role.planes
    }
    return StepMade(planes=made, models=models, runner=version)


class Reference(Arrays):
    """The nearest person's edit among the steps before: what a model's variant is matched to and
    measured against, in place of the original (R-PC-83). No planes: no step before is an edit."""

    planes: Planes | None
    id: str  # its variant id; empty: the original


ORIGINAL_REFERENCE = Reference(planes=None, id="")


def _made_step(work: Work, step: StepMade, prefix: str, wanted: int, reference: Reference) -> Entry:
    """Encode and keep what one step made, at the size `wanted`."""
    game, texture = work.game, work.texture
    role = role_of(texture)
    matching = encode.Matching(reference=reference.planes, matched=True, tiles=texture.tiles)
    encoded = encode.encode(work.original, role, step.planes, matching)
    body = EntryBody(
        # The variant its numbers compare with; empty: the original.
        reference=reference.id,
        role=role.name,
        codec=encoded.format,
        grid=list(texture.grid),
        original=OriginalMark(sha256=work.sha256, size=list(encoded.source_size)),
        size=list(encoded.size),
        mips=encoded.mips,
        planes={name: game.put_plane(plane) for name, plane in step.planes.items()},
        models=step.models,
        runner=step.runner,
        encoder=encode.ENCODER_VERSION,
        tiles=texture.tiles,
        numbers=encoded.numbers,
    )
    return keptrecipe.keep(work, prefix, body, {wanted: encoded.file(wanted)})


def _revision_beside(work: Work, recipe: str, size: int, reference: Reference) -> Entry | None:
    """A free revision whose plain recipe is kept and sound: the size is a new variant beside it,
    encoded from the kept planes, no job (R-HD-86). The kept entry is not touched. None: it is no such revision."""
    plain, rev = variants.revision_of(recipe)
    if rev <= 1:
        return None
    plain_kept = work.game.entry(work.texture.origin, plain)
    if (
        plain_kept is None
        or plain_kept.original.sha256 != work.sha256
        or results.edges_off(plain_kept, work.texture.tiles)
    ):
        return None
    return keptrecipe.beside(work, plain_kept, recipe, size, reference.planes)


def _check_kept(work: Work, kept: Entry, index: int, prefix: str, last: bool) -> None:
    """Refuse a kept step that does not serve the request.

    A kept recipe is never made again (R-HD-158). `make` picked a last step that serves the request, and
    refused a stale step before it; a step before the last is taken as it is kept (R-HD-159).
    """
    if kept.original.sha256 != work.sha256 or (last and results.edges_off(kept, work.texture.tiles)):
        raise KeptStep(index, prefix)
    LOG.info("step %d, %s: its recipe is kept", index + 1, prefix)


def _step_input(role: Role, planes: Planes, recipe_steps: Sequence[variants.Step], index: int) -> Planes:
    """The input of a step: of the first the original, of a later one the variant of the recipe before it
    at the size the recipe names."""
    if not index:
        return planes
    given = recipe_steps[index - 1].given()
    return {plane.name: steps.fit(planes[plane.name], given, plane.colour) for plane in role.planes}


def _make(work: Work, driver: Driver, recipe: str, size: int) -> Entry:
    """Make `recipe` at `size`, and each recipe before it at the size the id names. Returns the entry of `recipe`."""
    game, texture, note = work.game, work.texture, driver.note
    recipe_steps = variants.parse_recipe(recipe)
    role = role_of(texture)
    planes = role.split(encode.read_texture(work.original)[1])
    reference = ORIGINAL_REFERENCE
    for index, prefix in enumerate(variants.prefixes(recipe)):
        kept = game.entry(texture.origin, prefix)
        last = prefix == recipe
        if kept is not None:
            _check_kept(work, kept, index, prefix, last)
            if last:
                if not keptrecipe.holds(kept, size):
                    note(step=index + 1, phase=ENCODING, jobs=[])
                return keptrecipe.with_size(work, kept, size, reference.planes)
            held = Held(game=game, texture=texture, recipe=prefix, kept=kept)
            planes = keptrecipe.planes(held, recipe_steps[index].given())
            if results.user_made(kept):
                reference = Reference(planes=planes, id=variants.variant_id(prefix, max(kept.size)))
            continue
        if last:
            revised = _revision_beside(work, recipe, size, reference)
            if revised is not None:
                note(step=index + 1, phase=ENCODING, jobs=[])
                return revised
        if recipe_steps[index].edit:
            # No model makes an edit: only its transfer does.
            raise EditMissing(index, prefix)
        planes = _step_input(role, planes, recipe_steps, index)
        LOG.info("step %d, %s: upscaling", index + 1, prefix)
        step = _step(work, driver, recipe_steps[index].model, planes, note.at_step(index + 1))
        planes = step.planes
        LOG.info("step %d, %s: encoding", index + 1, prefix)
        # One size is kept: the one asked for, and of a step before the last the one the id names (R-HD-123).
        entry = _made_step(work, step, prefix, size if last else recipe_steps[index].given(), reference)
        if last:
            # Another request kept the recipe meanwhile, at another size: this one's is added to it.
            return keptrecipe.with_size(work, entry, size, reference.planes)
    raise NoSteps(recipe)


@contextmanager
def _logged(path: Path) -> Iterator[None]:
    """While it is open, every line the core logs goes to the end of `path`, with its time and its process."""
    path.parent.mkdir(parents=True, exist_ok=True)
    core = logging.getLogger(__package__)
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(process)d %(name)s: %(message)s"))
    level = core.level
    core.addHandler(handler)
    core.setLevel(logging.INFO)
    try:
        yield
    finally:
        core.setLevel(level)
        core.removeHandler(handler)
        handler.close()


def _longest(texture: Texture, original: bytes) -> int:
    try:
        header = dds.parse(original)
    except dds.DdsError as error:
        raise OriginalUnreadable(texture, error) from error
    return max(header.width, header.height)


def _cap() -> int:
    try:
        return variants.max_side()
    except variants.VariantError as error:
        raise CapUnreadable(error) from error


def by_factor(dataset: Dataset, texture: Texture, given: str, model: str, factor: int) -> str:
    """The variant `factor` times its input's side asks for, at most the largest side (R-HD-123)."""
    try:
        recipe = variants.extended(given, model)
    except variants.VariantError as error:
        raise Refused(error, texture.asset) from error
    if reason := model_refusal(texture, recipe):
        raise Refused(reason, texture.asset, recipe)
    longest = _longest(texture, dataset.original(texture))
    if reason := refusal(texture, recipe, longest):
        raise Refused(reason, texture.asset, recipe)
    side, reason = variants.factor_side(recipe, factor, longest, _cap())
    if reason:
        raise Refused(reason, texture.asset, recipe, f"{factor}x")
    return variants.variant_id(recipe, side)


def make(
    dataset: Dataset,
    runner: Runner,
    texture: Texture,
    variant: str,
    wait: Wait = time.sleep,
) -> Entry:
    """Make a variant of a texture: its recipe, at the size asked for, and the recipes before it. Returns the entry
    of the recipe that serves the request.

    Its size is at most the largest side (variants.max_side, R-HD-123).
    A request keeps the file of the size it asks for; each size of a recipe
    is its own variant beside the kept ones (R-HD-86, operator 2026-11-29,
    A3). The keep-one-size choice was the agent's, not R-HD-123's; it is
    now R-HD-86's rule. A recipe that is kept and lacks the size makes a
    new variant of that size with no job (`keptrecipe.with_size`).

    A kept variant is never made again (R-HD-158). One that is sound is
    the answer. One that is stale, or has edges of the other rule, stays
    as it is: the request makes the next revision beside it, or finds a
    revision that is sound (results.served). The entry's `recipe` names
    which. A kept step before the last is the input as it is (R-HD-159); a
    stale one refuses the request.

    A refused request leaves nothing. A failure leaves the reason in
    request.json, its trace in request.log, and no variant; the planes
    that were upscaled stay.

    Every change of its state goes to the state index: `note` writes it.
    """
    recipe, size = variants.split(variant)
    if not recipe:
        raise OriginalNotMade(texture)
    if reason := model_refusal(texture, recipe):
        raise Refused(reason, texture.asset, recipe)
    original = dataset.original(texture)
    longest = _longest(texture, original)
    cap = _cap()
    if size > cap:
        raise AboveCap(texture, variant, size, cap)
    if reason := refusal(texture, recipe, longest) or variants.size_refusal(recipe, size, longest):
        raise Refused(reason, texture.asset, variant)
    made = dataset.made(texture)
    if reason := keptrecipe.input_refusal(made, recipe):
        raise Refused(reason, texture.asset, variant)
    serving = results.served(made, variant)
    recipe, size = variants.split(serving)
    if recipe in made and (reason := keptrecipe.size_refusal(made[recipe].entry, size)):
        raise Refused(reason, texture.asset, serving)
    work = Work(game=dataset.game, texture=texture, original=original, sha256=hashlib.sha256(original).hexdigest())
    return _run(dataset, work, runner, serving, wait)


def _run(dataset: Dataset, work: Work, runner: Runner, variant: str, wait: Wait) -> Entry:
    """Run the request of the variant that serves it (`results.served`): write its state, make it, clear the state."""
    texture = work.texture
    recipe, size = variants.split(variant)
    folder = dataset.game.recipe_dir(texture.origin, recipe)
    said = RequestNote(
        pid=os.getpid(),
        started=started(os.getpid()),
        since=time.time(),
        variant=variant,
        step=1,
        steps=len(variants.parse_recipe(recipe)),
        phase=UPSCALING,
        jobs=[],
        failed="",
    )
    note = NoteWriter(folder / FILE, said, lambda: dataset.changed(texture))
    note()
    with _logged(folder / LOG_FILE):
        LOG.info("request: %s, %s, in dataset %s", texture.asset, recipe, dataset.name)
        start = time.monotonic()
        try:
            entry = _make(work, Driver(runner, wait, note), recipe, size)
        except BaseException as error:
            # Whatever stops the request is written down where the next reader looks, with its trace.
            reason = str(error) if isinstance(error, RequestError) else f"{type(error).__name__}: {error}"
            LOG.exception("failed after %.1f s: %s", time.monotonic() - start, reason)
            note(failed=reason)
            if not isinstance(error, Exception):
                raise  # the program is being stopped
            raise Traced(texture, recipe, reason, folder / LOG_FILE) from error
        LOG.info("done after %.1f s", time.monotonic() - start)
    # Another request of the same recipe may have ended first and removed it.
    (folder / FILE).unlink(missing_ok=True)
    dataset.changed(texture)
    return entry
