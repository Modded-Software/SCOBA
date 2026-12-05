"""Run a program in a host test and keep how it ended as data.

The tests assert on the exit status and quote the output, the failing cases
too. A non-zero status is the result under test here, not an error of the
test.
"""

from __future__ import annotations

import subprocess
from collections.abc import Mapping, Sequence

from records import Frozen


class Exited(Frozen):
    """How a program ended: its exit status and what it printed."""

    returncode: int
    stdout: str
    stderr: str


class Run(Frozen):
    """Where and how long a program runs: its environment (None: this process's) and its timeout in seconds."""

    env: Mapping[str, str] | None = None
    timeout: float | None = None


DEFAULT = Run()


def exited(command: Sequence[str], run: Run = DEFAULT) -> Exited:
    """Run `command` to its end. A non-zero status comes back in the result; a timeout raises."""
    try:
        done = subprocess.run(
            list(command), env=run.env, text=True, capture_output=True, timeout=run.timeout, check=True
        )
    except subprocess.CalledProcessError as error:
        ended = Exited(returncode=error.returncode, stdout=error.stdout, stderr=error.stderr)
    else:
        ended = Exited(returncode=done.returncode, stdout=done.stdout, stderr=done.stderr)
    return ended
