"""How far a request is, and whether one may be made.

While a request runs, the recipe's folder holds request.json: which
program, which step, which upscale folders (`requests.make` writes it).
Nobody stores "queued" or "upscaling" there: `read` asks the runner where
the jobs are. A request whose program is gone has failed.

The job that makes an upscale folder is named in the folder's job.json, so
two requests for one plane wait for one job.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from pydantic import ValidationError

from . import variants
from .doc import Frozen
from .interfaces import DONE, FAILED, RUNNING, Runner, Texture
from .roles import ROLES  # loading it registers the roles
from .store import GameStore, StoreError, origin_folder, read_json, write_json

FILE = "request.json"
LOG_FILE = "request.log"
JOB_FILE = "job.json"

QUEUED = "queued"
UPSCALING = "upscaling"
ENCODING = "encoding"
STAT_START = 19  # the field of /proc/<pid>/stat after the command that holds the start time


class RequestError(RuntimeError):
    """Why a request failed."""


class RequestNote(Frozen):
    """request.json of a recipe's folder while a request makes it (requests.make, edittransfer.py)."""

    pid: int
    started: int | None  # progress.started of the program
    since: float | None = None  # its start in seconds since 1970; absent in a note written before it was kept
    variant: str = ""  # the id it was asked as; absent for the transfer of an edit
    step: int
    steps: int
    phase: str  # UPSCALING or ENCODING
    jobs: list[str]  # the upscale folders it waits for
    failed: str  # why it failed; empty: it has not


class JobNote(Frozen):
    """job.json of an upscale folder: the job that was asked to fill it."""

    job: str


class RequestState(Frozen):
    """What a state says of an open request (TextureRequest in shared/textures.ts)."""

    state: str
    reason: str
    step: int
    steps: int
    planes: int
    done: int
    variant: str
    since: float | None
    log: str
    pid: int | None = None  # with `started`, names its program while it has not failed
    started: int | None = None


class NotNote(StoreError):
    def __init__(self, path: Path, error: ValidationError) -> None:
        super().__init__(f"{path} is not a request note: {error}")


def read_note(path: Path) -> RequestNote:
    try:
        return RequestNote.model_validate(read_json(path))
    except ValidationError as error:
        raise NotNote(path, error) from error


class Refused(RequestError):
    """A request refused or failed: why, and where it was (the asset, then the recipe or variant, ...)."""

    def __init__(self, reason: object, *where: str) -> None:
        super().__init__(f"{', '.join(where)}: {reason}")


class NoteWriter:
    """request.json of one request: each change is written, and `changed` is told (the state index)."""

    def __init__(self, path: Path, note: RequestNote, changed: Callable[[], None]) -> None:
        self.path = path
        self.note = note
        self.changed = changed

    def __call__(
        self,
        *,
        step: int | None = None,
        phase: str | None = None,
        jobs: list[str] | None = None,
        failed: str | None = None,
    ) -> None:
        given = {"step": step, "phase": phase, "jobs": jobs, "failed": failed}
        self.note = self.note.model_copy(update={key: value for key, value in given.items() if value is not None})
        write_json(self.path, self.note.model_dump(exclude_unset=True))
        self.changed()

    def at_step(self, step: int) -> StepNote:
        """The writer with its step fixed: what one step of a request reports through."""

        def write(*, phase: str | None = None, jobs: list[str] | None = None) -> None:
            self(step=step, phase=phase, jobs=jobs)

        return write


class StepNote(Protocol):
    """What one step of a request reports through (NoteWriter.at_step)."""

    def __call__(self, *, phase: str | None = None, jobs: list[str] | None = None) -> None: ...


def started(pid: int) -> int | None:
    """When the process began, in clock ticks since the host started. None: there is no such process.

    A process ID is given out again. The ID and this time together name one process.
    """
    path = Path(f"/proc/{pid}/stat")
    if not path.exists():
        return None
    return int(path.read_text().rsplit(")", 1)[1].split()[STAT_START])


class NotJobNote(StoreError):
    def __init__(self, path: Path, error: ValidationError) -> None:
        super().__init__(f"{path} is not a job note: {error}")


def job_of(folder: Path) -> str | None:
    """The job that was last asked to fill an upscale folder. None: nobody asked."""
    path = folder / JOB_FILE
    if not path.is_file():
        return None
    try:
        return JobNote.model_validate(read_json(path)).job
    except ValidationError as error:
        raise NotJobNote(path, error) from error


def asked(game: GameStore, origin: str) -> list[str]:
    """The recipes of an origin that somebody makes, or failed to make."""
    return sorted(path.parent.name for path in (game.variants / origin_folder(origin)).glob(f"*/{FILE}"))


def read(game: GameStore, runner: Callable[[], Runner], origin: str, recipe: str) -> RequestState | None:
    """The state of the request for one recipe. None: nobody makes it and nobody failed at it.

    A request that has not failed names its program by `pid` and `started`:
    whoever keeps the state can tell later that the program is gone.
    """
    folder = game.recipe_dir(origin, recipe)
    if not (folder / FILE).is_file():
        return None
    note = read_note(folder / FILE)
    where = RequestState(
        state=FAILED,
        reason=note.failed,
        step=note.step,
        steps=note.steps,
        planes=len(note.jobs),
        done=0,
        # The id it was asked as, for asking again; empty for the transfer of an edit.
        variant=note.variant,
        # Its start in seconds since 1970; None: a note written before it was kept.
        since=note.since,
        log=str(folder / LOG_FILE),
    )
    if note.failed:
        return where
    if started(note.pid) != note.started:
        return where.model_copy(update={"reason": gone(note.pid)})
    held = {"pid": note.pid, "started": note.started, "reason": ""}
    if note.phase == ENCODING:
        return where.model_copy(update={**held, "state": ENCODING})
    jobs = [job for job in map(job_of, map(Path, note.jobs)) if job is not None]
    found = [runner().state(job).state for job in jobs]
    states = set(found)
    return where.model_copy(
        update={**held, "state": UPSCALING if states & {RUNNING, DONE} else QUEUED, "done": found.count(DONE)}
    )


def gone(pid: int) -> str:
    """Why a request whose program is gone has failed."""
    return f"the program that made it (process {pid}) stopped before it was done; ask again"


def has_colour(texture: Texture) -> bool:
    """Whether the texture has a colour plane. A texture without a role has none."""
    return texture.role is not None and any(plane.colour for plane in ROLES.get(texture.role).planes)


def model_refusal(texture: Texture, recipe: str) -> str:
    """Why nobody can ask for `recipe` of this texture, whatever its size. Empty: one can."""
    if texture.role is None:
        return f"it cannot be upscaled: {texture.reason}"
    return variants.model_refusal(recipe, has_colour(texture))


def refusal(texture: Texture, recipe: str, longest: int) -> str:
    """Why nobody can ask for `recipe` of this texture with that longest side. Empty: one can.

    A refusal is a fact of the texture and the recipe. It is worked out
    when asked and never kept.
    """
    if texture.role is None:
        return f"it cannot be upscaled: {texture.reason}"
    return variants.refusal(recipe, longest, has_colour(texture))
