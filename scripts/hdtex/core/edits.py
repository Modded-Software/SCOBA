"""Edit sessions: a variant of a texture as a layered scratch a person edits (SPEC-PHOTOCRAFT 8, 10).

    <game>/edits/<session>/
        session.json          what was opened, each base's pixel hash, each transfer
        base/<plane>.png      each plane as it was opened, 8-bit RGB; never written again
        scratch.psd           the scratch: one top-level group per plane
        rendered/<plane>.png  each plane group as the renderer last wrote it
        scratch.json          what the check last read of the scratch

    open_session  make the session of a texture and a variant, or answer the one that is there
    check         render the scratch's plane groups and record their pixel hashes
    state         stale, unchanged, transferred or edited, from the files
    discard       remove the session

The transfer of an edit to a new variant is `edittransfer`. Nothing here
runs a model or needs a GPU: the renderer is PhotoCraft's own, without one
(`photocraft`).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from pathlib import Path

import numpy as np
from PIL import Image
from pydantic import ValidationError

from . import dds, encode, photocraft, variants
from .dataset import Dataset
from .editerrors import (
    EditError,
    EmptyGroup,
    GroupCount,
    GroupSize,
    NeverChecked,
    NoPlanes,
    NoReadBack,
    NoSession,
    NotEditable,
    NotOpaque,
    NotPlane,
    NotRecord,
    NotSessionName,
    NotWholeImage,
    NoVariant,
    OtherOrigin,
    OtherPlanes,
    RendererChanged,
    ScratchMode,
    ScratchRefused,
    ScratchSize,
    SizeNotKept,
    StaleInput,
)
from .editrecords import (
    DEPTH,
    FORMAT,
    MODE,
    PLANE_ORDER,
    SCRATCH_RECORD,
    Discarded,
    InputMark,
    ScratchRecord,
    SessionRecord,
    SessionState,
)
from .interfaces import GameError, Planes, Texture
from .roles import RoleError, role_of
from .store import GameStore, file_sha256, plane_key, read_json, write_json

EDITS = "edits"
SESSION = "session.json"
SCRATCH = "scratch.psd"
BASE_DIR = "base"
RENDERED_DIR = "rendered"
SESSION_ID = re.compile(r"[0-9a-f]{16}")

STALE, UNCHANGED, TRANSFERRED, EDITED = "stale", "unchanged", "transferred", "edited"


OPAQUE = 255  # the alpha of a pixel that covers what is below it
RGB_NDIM = 3  # axes of an RGB plane: rows, columns, channels
GREY_NDIM = 2  # axes of a one-channel plane
GREY_CHANNELS, RGB_CHANNELS = 1, 3  # what session.json records of a plane


def session_id(origin: str, variant: str) -> str:
    """One origin and one input variant have one session, whichever plane's tile opened it (R-PC-30)."""
    return hashlib.sha256(json.dumps([origin, variant]).encode()).hexdigest()[:16]


def session_dir(game: GameStore, session: object) -> Path:
    if not isinstance(session, str) or not SESSION_ID.fullmatch(session):
        raise NotSessionName(session)
    return game.root / EDITS / session


def read_record(game: GameStore, session: str) -> SessionRecord:
    """session.json of a session that is there."""
    path = session_dir(game, session) / SESSION
    if not path.is_file():
        raise NoSession(session)
    try:
        record = SessionRecord.model_validate(read_json(path))
    except ValidationError as error:
        raise NotRecord(path, "session", error) from error
    if record.format != FORMAT:
        raise NotRecord(path, "session")
    return record


def read_said(folder: Path) -> ScratchRecord:
    """scratch.json: what the last check read."""
    path = folder / SCRATCH_RECORD
    if not path.is_file():
        raise NeverChecked(folder)
    try:
        said = ScratchRecord.model_validate(read_json(path))
    except ValidationError as error:
        raise NotRecord(path, "scratch", error) from error
    if said.format != FORMAT:
        raise NotRecord(path, "scratch")
    return said


def texture_of(dataset: Dataset, record: SessionRecord) -> Texture:
    """The session's texture in this dataset. Datasets that share the origin share the session."""
    texture = dataset.texture(record.asset)
    if texture.origin != record.origin:
        raise OtherOrigin(record, dataset.name, texture.origin)
    return texture


def input_file(dataset: Dataset, texture: Texture, variant: str) -> Path:
    """The file of a variant of a texture. What is no kept, fresh variant of it is refused."""
    if variant == variants.ORIGINAL:
        return dataset.adapter.original(dataset.name, texture)
    recipe, size = variants.split(variant)
    made = dataset.made(texture).get(recipe)
    if made is None:
        raise NoVariant(texture.asset, variant)
    if made.stale:
        raise StaleInput(variant)
    if not made.holds(size):
        raise SizeNotKept(variant, made.sizes())
    return dataset.game.variant_file(texture.origin, recipe, size)


def stale_reason(dataset: Dataset, texture: Texture, record: SessionRecord) -> str:
    """Why the session's input is not the file that was opened (R-PC-35). Empty: it is."""
    try:
        path = input_file(dataset, texture, record.variant)
        found = file_sha256(path)
    except (EditError, GameError, OSError, variants.VariantError) as error:
        return f"its input is gone: {error}"
    if found != record.input.sha256:
        return f"{record.variant} is another file now than the one that was opened"
    return ""


def _split(texture: Texture, data: bytes) -> Planes:
    """The planes of a texture file, as its role splits them."""
    role = role_of(texture)
    try:
        _header, rgba = encode.read_texture(data)
        return role.split(rgba)
    except (dds.DdsError, RoleError) as error:
        raise NoPlanes(texture.asset, error) from error


def as_rgb(plane: np.ndarray) -> np.ndarray:
    """A plane as 8-bit RGB (SPEC-PHOTOCRAFT D11): a one-channel plane is that channel three times."""
    if plane.dtype != np.uint8 or (plane.ndim, plane.shape[2:]) not in ((2, ()), (3, (3,))):
        raise NotPlane(plane)
    if plane.ndim == RGB_NDIM:
        return plane
    out: np.ndarray = np.repeat(plane[:, :, None], 3, axis=2)
    return out


def read_rgb(path: Path, plane: str) -> np.ndarray:
    """A picture of a plane as 8-bit RGB. One with a pixel that is not opaque is refused, with the count."""
    try:
        with Image.open(path) as image:
            if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
                rgba = np.asarray(image.convert("RGBA"))
                clear = int((rgba[:, :, 3] < OPAQUE).sum())
                if clear:
                    raise NotOpaque(plane, clear)
                return rgba[:, :, :3].copy()
            return np.asarray(image.convert("RGB")).copy()
    except (OSError, SyntaxError) as error:
        raise NotWholeImage(plane, path, error) from error


def _places(info: photocraft.Info, record: SessionRecord) -> dict[str, int]:
    """Where each plane's group lies among the top-level layers. A scratch that is not laid out as built is refused."""
    if (info.width, info.height) != (record.width, record.height):
        raise ScratchSize(info, record)
    if (info.mode, info.depth) != (MODE, DEPTH):
        raise ScratchMode(info)
    places: dict[str, int] = {}
    for name in record.planes:
        found = [
            place for place, layer in enumerate(info.layers) if layer.kind == photocraft.GROUP and layer.name == name
        ]
        if len(found) != 1:
            raise GroupCount(name, len(found), record.planes)
        places[name] = found[0]
    return places


def _render(folder: Path, record: SessionRecord) -> tuple[dict[str, str], list[str]]:
    """Render the scratch's plane groups into rendered/.

    Returns each plane's pixel hash and the names of the layers left out.
    A top-level layer that is no plane's group belongs to no plane: it is
    left out and named (R-PC-76). A group is composed alone, so such a
    layer changes no plane.
    """
    scratch = folder / SCRATCH
    info = photocraft.info(scratch)
    places = _places(info, record)
    kept = set(places.values())
    left_out = [layer.name for place, layer in enumerate(info.layers) if place not in kept]
    fresh = folder / f".{RENDERED_DIR}.{os.getpid()}"
    if fresh.exists():
        shutil.rmtree(fresh)
    try:
        files = photocraft.render(scratch, fresh)
        hashes: dict[str, str] = {}
        for name, place in places.items():
            if place not in files:
                raise EmptyGroup(name)
            pixels = read_rgb(files[place], name)
            if pixels.shape[:2] != (record.height, record.width):
                raise GroupSize(name, pixels.shape, record)
            hashes[name] = plane_key(pixels)
            files[place].replace(fresh / f"{name}.png")
        for place, path in files.items():
            if place not in kept:
                path.unlink()
        rendered = folder / RENDERED_DIR
        if rendered.exists():
            shutil.rmtree(rendered)
        fresh.replace(rendered)
    finally:
        if fresh.exists():
            shutil.rmtree(fresh)
    return hashes, left_out


def check_folder(folder: Path, record: SessionRecord) -> ScratchRecord:
    """Read the scratch of a session folder and write scratch.json. Returns what was written.

    The scratch's size and time are taken before it is read: a scratch
    that changes meanwhile differs from the record, and is checked again.
    The time is kept as text: it has more digits than a JSON number keeps
    in every reader.
    """
    photocraft.program()  # a missing renderer is no fact of the scratch
    scratch = folder / SCRATCH
    said = ScratchRecord(format=FORMAT, bytes=0, changed="", planes={}, left_out=[], refused="")
    if not scratch.is_file():
        said = said.model_copy(update={"refused": f"the scratch is not there: {scratch}"})
    else:
        stat = scratch.stat()
        said = said.model_copy(update={"bytes": stat.st_size, "changed": str(stat.st_mtime_ns)})
        try:
            planes, left_out = _render(folder, record)
            said = said.model_copy(update={"planes": planes, "left_out": left_out})
        except (ScratchRefused, photocraft.RendererError) as error:
            said = said.model_copy(update={"refused": str(error)})
    write_json(folder / SCRATCH_RECORD, said.model_dump())
    return said


def checked(folder: Path, said: ScratchRecord) -> bool:
    """Whether the scratch is the file the last check read: by its size and time."""
    scratch = folder / SCRATCH
    if not scratch.is_file():
        return (said.bytes, said.changed) == (0, "")
    stat = scratch.stat()
    return (said.bytes, said.changed) == (stat.st_size, str(stat.st_mtime_ns))


def verdict(record: SessionRecord, said: ScratchRecord) -> str:
    """UNCHANGED, TRANSFERRED or EDITED, from the recorded hashes. Stale is judged before it (`state`)."""
    if said.refused:
        return EDITED
    if said.planes == record.bases:
        return UNCHANGED
    transfers = record.transfers
    if transfers and said.planes == transfers[-1].planes:
        return TRANSFERRED
    return EDITED


def changed_planes(record: SessionRecord, said: ScratchRecord) -> list[str]:
    """The planes whose rendered pixels are not their base's, in the session's order.

    Empty when the scratch is refused.
    """
    return [name for name in record.planes if name in said.planes and said.planes[name] != record.bases[name]]


def state(dataset: Dataset, session: str) -> SessionState:
    """One session as a reader shows it.

    It runs no check: `checked` false says the scratch changed since the last one.
    """
    folder = session_dir(dataset.game, session)
    record = read_record(dataset.game, session)
    said = read_said(folder)
    stale = stale_reason(dataset, texture_of(dataset, record), record)
    return SessionState(
        session=session,
        asset=record.asset,
        origin=record.origin,
        variant=record.variant,
        size=[record.width, record.height],
        planes=record.planes,
        state=STALE if stale else verdict(record, said),
        reason=stale or said.refused,
        changed=changed_planes(record, said),
        left_out=said.left_out,
        checked=checked(folder, said),
        transfers=[one.variant for one in record.transfers],
        scratch=str(folder / SCRATCH),
    )


def check(dataset: Dataset, session: str) -> SessionState:
    """Render the session's scratch, record it, and answer the session's state."""
    check_folder(session_dir(dataset.game, session), read_record(dataset.game, session))
    return state(dataset, session)


def _differing(folder: Path, name: str, base: np.ndarray) -> int:
    rendered = read_rgb(folder / RENDERED_DIR / f"{name}.png", name)
    return int((rendered != base).any(axis=2).sum())


def _make(dataset: Dataset, texture: Texture, role: str, variant: str, folder: Path) -> None:
    """Build a session folder under another name, then rename it: a failed open leaves no session."""
    photocraft.program()
    path = input_file(dataset, texture, variant)
    data = path.read_bytes()
    planes = _split(texture, data)
    names = [name for name in PLANE_ORDER if name in planes]
    if set(names) != set(planes):
        raise OtherPlanes(texture.role, planes)
    height, width = planes[names[0]].shape[:2]
    fresh = folder.with_name(f".{folder.name}.{os.getpid()}")
    if fresh.exists():
        shutil.rmtree(fresh)
    (fresh / BASE_DIR).mkdir(parents=True)
    try:
        bases: dict[str, np.ndarray] = {name: as_rgb(planes[name]) for name in names}
        for name, rgb in bases.items():
            Image.fromarray(rgb).save(fresh / BASE_DIR / f"{name}.png", format="PNG")
        photocraft.build([(name, fresh / BASE_DIR / f"{name}.png") for name in names], fresh / SCRATCH)
        record = SessionRecord(
            format=FORMAT,
            session=folder.name,
            origin=texture.origin,
            asset=texture.asset,
            dataset=dataset.name,
            variant=variant,
            input=InputMark(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data)),
            role=role,
            planes=names,
            channels={name: GREY_CHANNELS if planes[name].ndim == GREY_NDIM else RGB_CHANNELS for name in names},
            width=width,
            height=height,
            bases={name: plane_key(rgb) for name, rgb in bases.items()},
            transfers=[],
        )
        said = check_folder(fresh, record)
        if said.refused:
            raise NoReadBack(texture.asset, said.refused)
        # No tolerance (R-PC-42): a renderer that changes a pixel on the way would show every session as edited.
        for name in names:
            if said.planes[name] != record.bases[name]:
                raise RendererChanged(name, texture.asset, _differing(fresh, name, bases[name]))
        write_json(fresh / SESSION, record.model_dump())
        folder.parent.mkdir(parents=True, exist_ok=True)
        try:
            fresh.rename(folder)
        except OSError:
            # Another open of the same session was first: its folder is the session.
            if not (folder / SESSION).is_file():
                raise
    finally:
        if fresh.exists():
            shutil.rmtree(fresh)


def open_session(dataset: Dataset, texture: Texture, variant: str) -> SessionState:
    """The session of a texture and one of its variants. Returns its state.

    Made when it is not there, else left as it is.
    """
    if texture.role is None:
        raise NotEditable(texture)
    session = session_id(texture.origin, variant)
    folder = session_dir(dataset.game, session)
    if not (folder / SESSION).is_file():
        _make(dataset, texture, texture.role, variant, folder)
    return state(dataset, session)


def discard(game: GameStore, session: str) -> Discarded:
    """Remove a session's folder. The variants its transfers made stay (R-PC-32)."""
    folder = session_dir(game, session)
    if not (folder / SESSION).is_file():
        raise NoSession(session)
    shutil.rmtree(folder)
    return Discarded(session=session, discarded=True)
