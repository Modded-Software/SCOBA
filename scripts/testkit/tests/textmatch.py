"""Regex reads for host tests: a missing match fails the test with the pattern, not with an AttributeError on None."""

from __future__ import annotations

import re


class NoMatch(AssertionError):
    def __init__(self, pattern: str) -> None:
        super().__init__(f"no match for {pattern!r}")


class NothingToEdit(AssertionError):
    """A test's edit of a copied file found no text to change."""

    def __init__(self, where: object, old: str) -> None:
        super().__init__(f"{where}: no '{old}' to edit")


def must(found: re.Match[str] | None, pattern: str = "") -> re.Match[str]:
    """The match, or a failure naming the pattern."""
    if found is None:
        raise NoMatch(pattern)
    return found


def must_search(pattern: str, text: str, flags: int = 0) -> re.Match[str]:
    """re.search that fails the test when nothing matches."""
    return must(re.search(pattern, text, flags), pattern)
