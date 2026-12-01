"""Reading Galaxy source in host tests.

A host test pins what the checks stand on to the map's and the harness's
source: the value of a constant, the body of a function. The build does not
compile Galaxy, so these read the text.
"""

from __future__ import annotations

import re
from pathlib import Path


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def constant(text: str, kind: str, name: str) -> str:
    """The value of one `const <kind> <name> = <value>;` line, without quotes."""
    match = re.search(rf"^const {kind} {re.escape(name)} = (.+?);", text, re.MULTILINE)
    if not match:
        raise AssertionError(f"no const {kind} {name}")
    return match.group(1).strip('"')


def body(text: str, head: str) -> str:
    """One function, from its head line to its closing brace at column 0."""
    start = text.find(head)
    if start < 0:
        raise AssertionError(f"no function {head}")
    end = text.find("\n}\n", start)
    if end < 0:
        raise AssertionError(f"no end of {head}")
    return text[start:end]
