"""XML reads for host tests: a missing element or attribute fails the test with its name, not with an
AttributeError on None."""

from __future__ import annotations

import xml.etree.ElementTree as ET


class NoChild(AssertionError):
    def __init__(self, parent: ET.Element, path: str) -> None:
        super().__init__(f"<{parent.tag} name={parent.get('name')!r} id={parent.get('id')!r}> has no {path}")


class NoAttr(AssertionError):
    def __init__(self, el: ET.Element, name: str) -> None:
        super().__init__(f"<{el.tag} name={el.get('name')!r} id={el.get('id')!r}> has no {name} attribute")


def child(parent: ET.Element, path: str) -> ET.Element:
    """parent.find(path); no such element fails the test."""
    found = parent.find(path)
    if found is None:
        raise NoChild(parent, path)
    return found


def attr(el: ET.Element, name: str) -> str:
    """el.get(name); no such attribute fails the test."""
    found = el.get(name)
    if found is None:
        raise NoAttr(el, name)
    return found


def val(parent: ET.Element, path: str) -> str:
    """The `val` attribute of parent.find(path), as layout files write a value."""
    return attr(child(parent, path), "val")
