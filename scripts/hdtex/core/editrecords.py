"""The records of an edit session (edits.py): session.json, scratch.json, and what a reader shows."""

from __future__ import annotations

from .doc import Frozen

SCRATCH_RECORD = "scratch.json"
FORMAT = 1  # of session.json and scratch.json
# The groups of a scratch, top first: the editor opens showing the colour.
PLANE_ORDER = ("color", "normal", "data", "alpha")
MODE, DEPTH = "Rgb", 8  # what `info` says of a scratch as it is built


class InputMark(Frozen):
    """The file a session opened: its hash and length."""

    sha256: str
    bytes: int


class Transfer(Frozen):
    """One transfer of a session: the variant it made and the rendered planes it took."""

    variant: str
    planes: dict[str, str]  # plane -> pixel hash


class SessionRecord(Frozen):
    """session.json: what was opened, each base's pixel hash, each transfer."""

    format: int
    session: str
    origin: str
    asset: str
    dataset: str
    variant: str  # the input variant
    input: InputMark
    role: str
    planes: list[str]  # in the scratch's order
    channels: dict[str, int]  # plane -> 1 or 3
    width: int
    height: int
    bases: dict[str, str]  # plane -> pixel hash of its base
    transfers: list[Transfer]


class ScratchRecord(Frozen):
    """scratch.json: what the last check read of the scratch."""

    format: int
    bytes: int  # of the scratch when it was read; 0: there was none
    changed: str  # its time in nanoseconds, as text; empty: there was none
    planes: dict[str, str]  # plane -> pixel hash of its rendered group
    left_out: list[str]  # top-level layers that are no plane's group
    refused: str  # why the scratch cannot give every plane; empty: it can


class SessionState(Frozen):
    """One session as a reader shows it."""

    session: str
    asset: str
    origin: str
    variant: str
    size: list[int]  # width, height
    planes: list[str]
    state: str  # STALE, UNCHANGED, TRANSFERRED or EDITED
    reason: str
    changed: list[str]
    left_out: list[str]
    checked: bool
    transfers: list[str]
    scratch: str


class Discarded(Frozen):
    session: str
    discarded: bool
