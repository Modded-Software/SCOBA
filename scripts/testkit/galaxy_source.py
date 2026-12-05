"""Reading Galaxy source in host tests.

A host test pins what the checks stand on to the map's and the harness's
source: the value of a constant, the body of a function. The build does not
compile Galaxy, so these read the text.
"""

from __future__ import annotations

import re
from pathlib import Path


class SourceMissing(AssertionError):
    """The Galaxy text lacks what a host test stands on (an AssertionError: the test fails)."""

    def __init__(self, what: str) -> None:
        super().__init__(what)


class NoConstant(SourceMissing):
    def __init__(self, kind: str, name: str) -> None:
        super().__init__(f"no const {kind} {name}")


class NoFunction(SourceMissing):
    def __init__(self, head: str) -> None:
        super().__init__(f"no function {head}")


class NoFunctionEnd(SourceMissing):
    def __init__(self, head: str) -> None:
        super().__init__(f"no end of {head}")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def constant(text: str, kind: str, name: str) -> str:
    """The value of one `const <kind> <name> = <value>;` line, without quotes."""
    match = re.search(rf"^const {kind} {re.escape(name)} = (.+?);", text, re.MULTILINE)
    if not match:
        raise NoConstant(kind, name)
    return match.group(1).strip('"')


def body(text: str, head: str) -> str:
    """One function, from its head line to its closing brace at column 0."""
    start = text.find(head)
    if start < 0:
        raise NoFunction(head)
    end = text.find("\n}\n", start)
    if end < 0:
        raise NoFunctionEnd(head)
    return text[start:end]
