"""The plan: every value the tool writes, with the stock value it came from."""

from __future__ import annotations

from records import Frozen


class Field(Frozen):
    """One line in a catalog entry: <tag attrs.../>.

    key: what makes the line the same field (tag, index, or the On kind).
    stock: the stock value it came from; why: the factor that made it.
    replace: the map's own line for this field is replaced (a derived value,
    such as the model file of a death model that the map reskins)."""

    tag: str
    attrs: tuple[tuple[str, str], ...]
    stock: str = ""
    why: str = ""
    replace: bool = False

    def attr(self, name: str) -> str | None:
        return dict(self.attrs).get(name)


class Entry(Frozen):
    """Fields for one catalog entry. parent: set for a new copy entry."""

    catalog: str
    cls: str
    id: str
    fields: tuple[Field, ...]
    parent: str = ""


class Death(Frozen):
    """A slow copy of one death model (R-USC-8)."""

    model: str
    source: str
    entry: str
    target: str
    stretch: int


class Skip(Frozen):
    """A linked entry left as it is, and why (R-USC-9)."""

    what: str
    reason: str


class Plan(Frozen):
    profiles_sha: str
    units: tuple[str, ...]
    legs: tuple[str, ...]
    entries: tuple[Entry, ...]
    footprints: tuple[tuple[str, str], ...]
    deaths: tuple[Death, ...]
    skipped: tuple[Skip, ...]
