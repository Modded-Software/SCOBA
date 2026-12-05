"""The upscaler: the arc-upscale tool, through its job queue.

This module does three things: it hands a plane to `arc-upscale submit`, it
reads which folder of the tool's queue a job file is in, and it asks
`arc-upscale queue` whether a worker runs. The tool owns the queue, its
worker, its lock, its retries and its stall watch. Who starts the worker is
not this module's business.

A job is found again by the file name the tool gave it.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import subprocess
import time
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

from project_root import project_root

from .interfaces import DONE, FAILED, LOST, RUNNING, WAITING, JobState
from .registry import RUNNERS
from .steps import SCALE

ID = "arc"
ENV = "ARC_UPSCALE"
ROOT_ENV = "ARC_UPSCALE_ROOT"  # the tool's own setting for its project folder
CALLERS_PYTHON = (
    "VIRTUAL_ENV",
    "PYTHONPATH",
)  # settings of this program's Python, not of the tool's
# What decides the tool's pixels: its locked dependencies, its models, and how it runs them.
# Its queue and its command line are not in the list.
PIXEL_FILES = (
    "uv.lock",
    "arc_upscale/catalog.py",
    "arc_upscale/upscalers.py",
    "arc_upscale/upscaling.py",
)
# The tool's queue folders, in the order a job passes them, and what each means.
PLACES = (
    ("pending", WAITING),
    ("working/*", RUNNING),
    ("done", DONE),
    ("failed", FAILED),
)
# A job goes back from working/ to pending/ once, when a new worker starts. A look
# that passes the folders in order can miss that one move. The second look finds it.
LOOKS = 2
JOB_NAME = re.compile(r"[0-9a-f-]+\.json")
# The GPU of the worker. GPU 0 drives the desktop (R-HD-98, operator 2026-11-24: "move it to GPU1").
WORKER_GPU = 1

LOG = logging.getLogger(__name__)


class RunnerError(RuntimeError):
    """The tool is missing, refused a job, or answered what this module cannot read."""


class NoTool(RunnerError):
    def __init__(self, tool: Path) -> None:
        super().__init__(f"arc-upscale not found at {tool}; set {ENV} to its path, or run: make install-hdtex")


class NotComplete(RunnerError):
    def __init__(self, path: Path, root: Path) -> None:
        super().__init__(f"{path} is missing; the arc-upscale checkout at {root} is not complete")


class ToolFailed(RunnerError):
    def __init__(self, command: str, error: subprocess.CalledProcessError) -> None:
        super().__init__(
            f"arc-upscale {command} ended with exit status {error.returncode}: "
            f"stderr {error.stderr.strip()!r}, stdout {error.stdout.strip()!r}"
        )


class NotAnswer(RunnerError):
    def __init__(self, command: str, error: ValidationError, stdout: str) -> None:
        super().__init__(
            f"arc-upscale {command} did not give the answer this module reads ({error}): {stdout.strip()!r}"
        )


class OtherQueue(RunnerError):
    def __init__(self, command: str, queue: Path, stdout: str) -> None:
        super().__init__(f"arc-upscale {command} did not answer for the queue {queue}: {stdout.strip()!r}")


class NoJobName(RunnerError):
    def __init__(self, plane: Path, job: str) -> None:
        super().__init__(f"arc-upscale submit named no job file for {plane.name}: {job!r}")


class NotJobFile(RunnerError):
    def __init__(self, path: Path, error: ValidationError) -> None:
        super().__init__(f"the failed job {path} is not JSON: {error}")


class ToolAnswer(BaseModel):
    """What a command of the tool prints. Only the keys read here are named; the tool may print more."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    queue: str  # the queue folder it answered for


class Submitted(ToolAnswer):
    job: str  # the file name of the job


class QueueState(ToolAnswer):
    workers: list[int]  # the GPUs a worker runs on now


class FailedJob(BaseModel):
    """A job file of the failed folder. Only its error is read here."""

    model_config = ConfigDict(extra="ignore", frozen=True)

    error: str | None  # why the job failed; None: the tool wrote no reason


def _log_exit(command: list[str], status: int, start: float) -> None:
    LOG.info("%s: exit status %d after %.1f s", " ".join(command), status, time.monotonic() - start)


def find_tool() -> Path:
    """The arc-upscale script: ARC_UPSCALE, or the checkout next to this project."""
    value = os.environ.get(ENV)
    tool = Path(value) if value else project_root().parent / "upscale-on-arc" / "arc-upscale"
    if not tool.is_file():
        raise NoTool(tool)
    return tool.resolve()


class ArcRunner:
    id = ID

    def __init__(self) -> None:
        self.tool = find_tool()
        # The tool's project, by the tool's own rule: ARC_UPSCALE_ROOT, else the folder of the tool.
        named = os.environ.get(ROOT_ENV)
        self.root = Path(named) if named else self.tool.parent
        # The tool's default queue: one per host, so its lock keeps one worker per GPU.
        self.queue = self.root / "queue"

    def version(self) -> str:
        digest = hashlib.sha256()
        for name in PIXEL_FILES:
            path = self.root / name
            if not path.is_file():
                raise NotComplete(path, self.root)
            digest.update(name.encode())
            digest.update(path.read_bytes())
        return digest.hexdigest()

    def output(self, plane: Path, folder: Path) -> Path:
        """The file the tool writes for `plane` into `folder`."""
        return folder / f"{plane.stem}_{SCALE}x.png"

    def _ask[Answer: ToolAnswer](self, answer: type[Answer], *words: str) -> Answer:
        """Run one command of the tool that answers in JSON. Returns the answer."""
        # The caller's Python must not leak into the tool's own. The tool gets its
        # project folder from here, so it need not find it from its own path.
        env = {key: value for key, value in os.environ.items() if key not in CALLERS_PYTHON} | {
            ROOT_ENV: str(self.root)
        }
        command = [str(self.tool), *words]
        start = time.monotonic()
        try:
            result = subprocess.run(command, env=env, text=True, capture_output=True, check=True)
        except subprocess.CalledProcessError as error:
            _log_exit(command, error.returncode, start)
            raise ToolFailed(words[0], error) from error
        _log_exit(command, result.returncode, start)
        try:
            found = answer.model_validate_json(result.stdout)
        except ValidationError as error:
            raise NotAnswer(words[0], error, result.stdout) from error
        if Path(found.queue) != self.queue.resolve():
            raise OtherQueue(words[0], self.queue.resolve(), result.stdout)
        return found

    def submit(self, plane: Path, folder: Path, model: str, tiles: bool) -> str:
        # --tiling makes the edges match across the border: only for a texture that repeats.
        words = ["submit", "--json", str(plane), "-o", str(folder), "-m", model, *(["--tiling"] if tiles else [])]
        job = self._ask(Submitted, *words).job
        if not JOB_NAME.fullmatch(job):
            raise NoJobName(plane, job)
        LOG.info("job %s: %s with %s into %s", job, plane.name, model, folder)
        return job

    def state(self, job: str) -> JobState:
        """Which folder of the queue the job's file is in."""
        for _look in range(LOOKS):
            for place, state in PLACES:
                for path in self.queue.glob(f"{place}/{job}"):
                    if state != FAILED:
                        return JobState(state=state)
                    try:
                        error = FailedJob.model_validate_json(path.read_text()).error
                    except ValidationError as broken:
                        raise NotJobFile(path, broken) from broken
                    # No reason written: the state says FAILED with no words.
                    return JobState(state=FAILED, error="" if error is None else error)
        return JobState(
            state=LOST,
            error=f"job {job} is in no folder of the queue {self.queue}; somebody removed it",
        )

    def idle(self) -> str:
        workers = self._ask(QueueState, "queue", "--json").workers
        return "" if workers else f"no arc-upscale worker runs on the queue {self.queue}; the viewer starts one"

    def worker(self, log: Path) -> tuple[list[str], dict[str, str]]:
        return [str(self.tool), "worker", "-g", str(WORKER_GPU), "--log", str(log)], {ROOT_ENV: str(self.root)}


RUNNERS.add(ID, ArcRunner)
