"""What each build step reads and writes, measured (SPEC-BUILD 7, R0).

On by default; `SC2_BUILD_TRACE=0` turns it off. It costs no measurable
build time. A Python audit hook records every file a step opens, lists,
removes or renames, by the step that runs. The record goes to
`$SC2_OUT/build-trace.json`; the host suite holds it against the steps'
declarations (mapbuild/access.py). Files opened by other processes (the
storage extractor, a process pool) are not seen.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from pydantic import BaseModel, Field

from . import reports

ENV = "SC2_BUILD_TRACE"
FILE = "build-trace.json"
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND


class UnknownKind(ValueError):
    def __init__(self, kind: str) -> None:
        super().__init__(f"no access kind {kind}")


class Access(BaseModel):
    reads: set[str] = Field(default_factory=set)
    writes: set[str] = Field(default_factory=set)
    lists: set[str] = Field(default_factory=set)
    removes: set[str] = Field(default_factory=set)

    def add(self, kind: str, name: str) -> None:
        """Record `name` under `kind` (reads, writes, lists or removes)."""
        if kind == "reads":
            self.reads.add(name)
        elif kind == "writes":
            self.writes.add(name)
        elif kind == "lists":
            self.lists.add(name)
        elif kind == "removes":
            self.removes.add(name)
        else:
            raise UnknownKind(kind)


def _writes(mode: object, flags: object) -> bool:
    if isinstance(mode, str):
        return any(letter in mode for letter in "wax+")
    return isinstance(flags, int) and bool(flags & WRITE_FLAGS)


def _targets(event: str, args: tuple[object, ...]) -> list[tuple[str, object]]:
    """(kind, raw path) pairs an audit event touches: kind is an Access field."""
    if event == "open":
        return [("writes" if _writes(args[1], args[2]) else "reads", args[0])]
    if event in ("os.listdir", "os.scandir"):
        return [("lists", args[0] if args else ".")]
    if event in ("os.remove", "os.rmdir", "shutil.rmtree"):
        return [("removes", args[0])]
    if event == "os.rename":
        return [("removes", args[0]), ("writes", args[1])]
    return []


class Tracer:
    """Records file access by step. One per build; the hook stays, idle, after it."""

    def __init__(self, map_dir: Path, source: Path) -> None:
        self.roots = {
            "map": str(map_dir.resolve()),
            "src": str(source.resolve()),
            "rep": str(reports.folder(map_dir).resolve()),
        }
        self.step: str | None = None
        self.steps: dict[str, Access] = {}

    def name(self, raw: object) -> str | None:
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", "replace")
        if not isinstance(raw, (str, os.PathLike)):
            return None
        text = os.path.abspath(os.fspath(raw))
        for label, root in self.roots.items():
            if text == root or text.startswith(root + os.sep):
                return f"{label}:{os.path.relpath(text, root)}"
        if "/site-packages/" in text or text.startswith(sys.base_prefix) or text.endswith((".py", ".pyc")):
            return None  # the interpreter and the code: not data
        return f"out:{text}"

    def access(self) -> Access:
        assert self.step is not None
        return self.steps.setdefault(self.step, Access())

    def hook(self, event: str, args: tuple[object, ...]) -> None:
        if self.step is None:
            return
        for kind, raw in _targets(event, args):
            name = self.name(raw)
            if name is not None:
                self.access().add(kind, name)

    def record(self) -> dict[str, dict[str, list[str]]]:
        return {
            step: {
                "reads": sorted(access.reads),
                "writes": sorted(access.writes),
                "lists": sorted(access.lists),
                "removes": sorted(access.removes),
            }
            for step, access in self.steps.items()
        }

    def write(self, path: Path) -> None:
        self.step = None
        # The steps in build order: the report finds each file's writer by it.
        path.write_text(json.dumps(self.record(), indent=1) + "\n", encoding="utf-8")


_ACTIVE: list[Tracer] = []


def _hook(event: str, args: tuple[object, ...]) -> None:
    if _ACTIVE:
        _ACTIVE[-1].hook(event, args)


def start(map_dir: Path, source: Path) -> Tracer | None:
    """A tracer, or None when SC2_BUILD_TRACE=0."""
    if os.environ.get(ENV) == "0":
        return None
    if not _ACTIVE:
        sys.addaudithook(_hook)
    tracer = Tracer(map_dir, source)
    _ACTIVE.append(tracer)
    return tracer


def stop(tracer: Tracer) -> None:
    tracer.step = None
    _ACTIVE.remove(tracer)
