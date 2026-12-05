"""What each command of scripts/hd_textures.py prints (core/cli.py): one JSON object per command.

Keys are camelCase where a reader asks for it (doc.Shown). A field left
out where an answer is made is left out of the JSON too.
"""

from __future__ import annotations

from pydantic import Field

from .dataset import Reverted, SkinUpscale, Synced
from .doc import Frozen, Shown
from .editrecords import SessionState
from .limits import Missed
from .progress import RequestState
from .storerecords import FileMark, PackageRecord
from .view import OwnerState


class TextureRecipe(Shown):
    folder: str
    size: list[int]  # width, height at its own size
    variants: list[str]
    stale: bool
    stale_why: str
    problems: list[Missed]
    accepted: str
    models: dict[str, str | None]


class TextureStatus(Shown):
    asset: str
    origin: str
    kind: str
    judged: bool  # false: the role is not known yet; ask for the texture by --asset
    role: str | None
    reason: str
    tiles: bool
    grid: list[int]
    users: list[str]
    entries: list[str]
    recipes: dict[str, TextureRecipe]
    requests: dict[str, RequestState | None]  # None: done
    bake: str | None


class Status(Shown):
    game: str
    dataset: str
    factors: list[int]
    max_side: int
    models: list[str]
    textures: list[TextureStatus]
    owners: list[OwnerState]
    unused: list[str]
    gaps: dict[str, list[str]]


class StatesWritten(Shown):
    index: str
    states: bool


class IndexSynced(Synced):
    index: str


class MadeRequest(Shown):
    asset: str
    variant: str  # the id that serves the request
    asked: str  # the id it was asked as
    recipe: str
    files: dict[str, FileMark]


class FailedRequest(Shown):
    asset: str
    variant: str
    error: str


class Requested(Shown):
    made: list[MadeRequest]
    failed: list[FailedRequest]
    reverted: Reverted | None = None  # left out: the request was for no skin, or nothing was put back


class Removed(Shown):
    asset: str
    removed: str


class SkinTextures(Shown):
    textures: dict[str, str]


class SkinList(Shown):
    owner: str
    skins: dict[str, SkinTextures]
    skin: str = ""  # the skin a copy made; left out for the other actions


class SkinUpscaled(SkinUpscale):
    failed: list[FailedRequest]
    # Left out when the requests were deferred: none ran.
    reverted: list[Reverted] = Field(default_factory=list)


class OwnerBaked(Shown):
    owner: str
    skin: str
    textures: dict[str, str]


class TextureBaked(Shown):
    asset: str
    variant: str


class OwnerUnbaked(Shown):
    owner: str
    bake: None


class TextureUnbaked(Shown):
    asset: str
    bake: None


class PackageMade(PackageRecord):
    """A package in the store: its record, its folder, and what the game could not list."""

    target: str
    gaps: dict[str, list[str]]


class Code(Shown):
    code: str


class Worker(Shown):
    command: list[str]
    env: dict[str, str]


class Upscaler(Shown):
    id: str
    idle: str
    worker: Worker


class UpscalerAnswer(Shown):
    upscaler: Upscaler


class SessionAnswer(Shown):
    session: SessionState


class Failure(Frozen):
    error: str
