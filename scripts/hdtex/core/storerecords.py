"""The records the texture store keeps: entries of kept recipes, and package records."""

from __future__ import annotations

from .doc import Frozen, Json
from .limits import Numbers


class FileMark(Frozen):
    """One kept file of a recipe: the hash and length of its bytes."""

    sha256: str
    bytes: int


class OriginalMark(Frozen):
    """The original a recipe was made of."""

    sha256: str
    size: list[int]  # width, height


class EditMark(Frozen):
    """What a person's edit made a variant of (edittransfer.py)."""

    input: str  # the variant the session edited
    changed: list[str]  # the planes the person changed
    hash: str  # of the rendered planes (edittransfer.planes_digest)
    session: str


class EntryBody(Frozen):
    """What one step made of a texture, before the store names it: the body of an entry."""

    role: str
    codec: str
    grid: list[int]
    original: OriginalMark
    size: list[int]  # width, height at its own size
    mips: int
    planes: dict[str, str]  # plane name -> plane key; empty: kept without planes
    models: dict[str, str | None]  # plane name -> model; None: the original's plane
    runner: str | None  # the upscaler version; None: no upscaler made it
    encoder: int
    numbers: Numbers
    tiles: bool  # its edges were made to match across the border (results.TILES)
    reference: str | None = None  # the variant its numbers compare with; absent: the original
    edit: EditMark | None = None  # absent: no person made it
    accepted: str | None = None  # why its problems do not refuse a bake; a person writes it
    moved_from: str | None = None  # the folder an older layout kept it in


class Entry(EntryBody):
    """A kept recipe's entry.json: what was made, and the files it is kept at."""

    format: int
    origin: str
    recipe: str
    files: dict[str, FileMark]  # longest side -> its file

    def body(self, **changes: object) -> EntryBody:
        """What was made, without the store's own keys and the acceptance mark: the start of a new entry."""
        kept = self.model_dump(exclude_unset=True, exclude={"format", "origin", "recipe", "files", "accepted"})
        return EntryBody.model_validate({**kept, **changes})

    def written(self) -> dict[str, Json]:
        """The entry as its file holds it: every key it was given, and no other."""
        found: dict[str, Json] = self.model_dump(mode="json", exclude_unset=True)
        return found


class PackedFile(Frozen):
    """One file a package holds (package.py)."""

    asset: str
    variant: str
    sha256: str
    path: str  # in the package


class PackedOwner(Frozen):
    """An owner's bake as the package holds it."""

    skin: str
    textures: dict[str, str]  # asset -> variant


class PackedTexture(Frozen):
    """A texture's own bake as the package holds it."""

    variant: str
    sha256: str
    path: str


class PackageRecord(Frozen):
    """What the last package of a dataset held: package.json of its folder."""

    format: int
    files: list[PackedFile]
    owners: dict[str, PackedOwner]
    textures: dict[str, PackedTexture]
    unused: list[str]
