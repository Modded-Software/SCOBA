"""Why an edit session cannot be opened, read, transferred or discarded (edits.py)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from pydantic import ValidationError

from . import photocraft
from .editrecords import DEPTH, FORMAT, MODE, PLANE_ORDER, SCRATCH_RECORD, SessionRecord
from .interfaces import Planes, Texture


class EditError(RuntimeError):
    """Why an edit session cannot be opened, read, transferred or discarded."""


class ScratchRefused(EditError):
    """Why a scratch cannot give every plane (R-PC-75)."""


class NotSessionName(EditError):
    def __init__(self, session: object) -> None:
        super().__init__(f"a session is named by 16 hex digits, not {session!r}")


class NoSession(EditError):
    def __init__(self, session: str) -> None:
        super().__init__(f"there is no edit session {session}")


class NotRecord(EditError):
    def __init__(self, path: Path, what: str, error: ValidationError | None = None) -> None:
        why = "" if error is None else f": {error}"
        super().__init__(f"{path} is not a {what} record in format {FORMAT}{why}")


class NeverChecked(EditError):
    def __init__(self, folder: Path) -> None:
        super().__init__(f"{folder} has no {SCRATCH_RECORD}: its scratch was never checked")


class OtherOrigin(EditError):
    def __init__(self, record: SessionRecord, dataset: str, origin: str) -> None:
        super().__init__(
            f"session {record.session} is of {record.origin}; {record.asset} of {dataset} lies at {origin}"
        )


class NoVariant(EditError):
    def __init__(self, asset: str, variant: str) -> None:
        super().__init__(f"{asset} has no variant {variant}")


class StaleInput(EditError):
    def __init__(self, variant: str) -> None:
        super().__init__(f"{variant} is stale: the original changed since it was made")


class SizeNotKept(EditError):
    def __init__(self, variant: str, sizes: list[int]) -> None:
        super().__init__(f"{variant} is not kept; its recipe is kept at {', '.join(map(str, sizes))}")


class NoPlanes(EditError):
    def __init__(self, asset: str, error: Exception) -> None:
        super().__init__(f"{asset} cannot be split into planes: {error}")


class NotPlane(EditError):
    def __init__(self, plane: np.ndarray) -> None:
        super().__init__(f"a plane is 8-bit grey or RGB, got {plane.dtype} {plane.shape}")


class NotOpaque(ScratchRefused):
    def __init__(self, plane: str, clear: int) -> None:
        super().__init__(f"the group {plane} has {clear} pixels that are not opaque; a plane covers the whole picture")


class NotWholeImage(ScratchRefused):
    def __init__(self, plane: str, path: Path, error: Exception) -> None:
        super().__init__(f"the picture of {plane} at {path} is not a whole image: {error}")


class ScratchSize(ScratchRefused):
    def __init__(self, info: photocraft.Info, record: SessionRecord) -> None:
        super().__init__(f"the scratch is {info.width}x{info.height}; the texture is {record.width}x{record.height}")


class ScratchMode(ScratchRefused):
    def __init__(self, info: photocraft.Info) -> None:
        super().__init__(
            f"the scratch is {info.mode} with {info.depth} bits a channel; a scratch is {MODE} with {DEPTH}"
        )


class GroupCount(ScratchRefused):
    def __init__(self, name: str, found: int, planes: list[str]) -> None:
        count = "missing" if not found else f"there {found} times"
        super().__init__(
            f"the group {name} is {count}; a scratch has one top-level group for each of {', '.join(planes)}"
        )


class EmptyGroup(ScratchRefused):
    def __init__(self, name: str) -> None:
        super().__init__(f"the group {name} holds no pixels")


class GroupSize(ScratchRefused):
    def __init__(self, name: str, shape: tuple[int, ...], record: SessionRecord) -> None:
        super().__init__(
            f"the group {name} renders at {shape[1]}x{shape[0]}; the texture is {record.width}x{record.height}"
        )


class OtherPlanes(EditError):
    def __init__(self, role: str | None, planes: Planes) -> None:
        super().__init__(
            f"the role {role} has the planes {', '.join(sorted(planes))}; a scratch lays out {', '.join(PLANE_ORDER)}"
        )


class NoReadBack(EditError):
    def __init__(self, asset: str, refused: str) -> None:
        super().__init__(f"the fresh scratch of {asset} cannot be read back: {refused}")


class RendererChanged(EditError):
    def __init__(self, name: str, asset: str, differing: int) -> None:
        super().__init__(
            f"the renderer does not give the plane {name} of {asset} back as it was built: "
            f"{differing} pixels differ; no session is made"
        )


class NotEditable(EditError):
    def __init__(self, texture: Texture) -> None:
        super().__init__(f"{texture.asset} cannot be edited: {texture.reason}")
