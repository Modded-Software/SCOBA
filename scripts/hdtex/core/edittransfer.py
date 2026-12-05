"""The transfer of an edit: the session's rendered planes become a new variant of the texture (SPEC-PHOTOCRAFT 10).

The new variant is its input's id, the step `edit` with 12 hex digits of a
hash of the planes, and the input's size: `pbrify@2048+edit3fa9c1d2aa10@2048`.
Equal planes give one id, so one variant (R-PC-54). The input, the
original, every skin and every bake stay as they are (R-PC-51).

A transfer is a request with no runner job (R-PC-57, R-PC-59): while it
runs, the recipe's folder holds request.json as for `requests.make`, and
each change goes to the state index. A failure leaves the reason there and
no variant.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from pathlib import Path

import numpy as np

from . import edits, encode, results, variants
from .dataset import Dataset
from .doc import Frozen
from .editerrors import EditError
from .editrecords import ScratchRecord, SessionRecord, SessionState, Transfer
from .edits import BASE_DIR, RENDERED_DIR, SESSION
from .interfaces import Planes, Texture
from .progress import ENCODING, FILE, NoteWriter, RequestNote, started
from .roles import role_of
from .store import plane_key, write_json
from .storerecords import EditMark, Entry, EntryBody, FileMark, OriginalMark

LOG = logging.getLogger(__name__)
RGB = 3  # channels of a plane the role keeps in colour


class Edit(Frozen):
    """One edit to transfer: its session's record and check, and what changed."""

    record: SessionRecord
    said: ScratchRecord
    changed: list[str]  # the planes the person changed
    digest: str  # planes_digest


class MadeVariant(Frozen):
    asset: str
    variant: str
    recipe: str
    files: dict[str, FileMark]


class Transferred(Frozen):
    """What a transfer answers: the variant it made, none failed, and the session's state."""

    made: list[MadeVariant]
    failed: list[str]
    session: SessionState


class NotRecorded(EditError):
    def __init__(self, source: Path) -> None:
        super().__init__(f"{source} is not the picture the session recorded; check the session again")


class InputGone(EditError):
    def __init__(self, variant: str, asset: str) -> None:
        super().__init__(f"{variant} of {asset} is gone")


class NotTransferable(EditError):
    def __init__(self, asset: str, reason: str) -> None:
        super().__init__(f"the edit of {asset} cannot be transferred: {reason}")


class NothingChanged(EditError):
    def __init__(self, asset: str) -> None:
        super().__init__(f"the edit of {asset} changes no plane: there is nothing to transfer")


class TransferFailed(EditError):
    def __init__(self, asset: str, recipe: str, reason: str) -> None:
        super().__init__(f"{asset}, {recipe}: {reason}")


def planes_digest(record: SessionRecord, said: ScratchRecord) -> str:
    """The hash that names an edit: every plane's name and rendered pixel hash, in the session's order."""
    listed = [[name, said.planes[name]] for name in record.planes]
    return hashlib.sha256(json.dumps(listed).encode()).hexdigest()


def _planes(dataset: Dataset, edit: Edit) -> Planes:
    """The planes of the edited variant: a changed one as rendered, the others as the input has them (R-PC-52).

    Each is read from the session's files and checked against its
    recorded hash. A plane the role keeps as one channel becomes the mean
    of its three: a one-channel plane painted in colour has no other
    meaning there.
    """
    record = edit.record
    folder = edits.session_dir(dataset.game, record.session)
    planes: Planes = {}
    for name in record.planes:
        source = folder / (RENDERED_DIR if name in edit.changed else BASE_DIR) / f"{name}.png"
        want = edit.said.planes[name] if name in edit.changed else record.bases[name]
        rgb = edits.read_rgb(source, name)
        if plane_key(rgb) != want:
            raise NotRecorded(source)
        planes[name] = rgb if record.channels[name] == RGB else np.rint(rgb.mean(axis=2)).astype(np.uint8)
    return planes


def _input_models(dataset: Dataset, texture: Texture, record: SessionRecord) -> dict[str, str | None]:
    """The model of each plane of the input variant. The original's planes have none."""
    if record.variant == variants.ORIGINAL:
        return dict.fromkeys(record.planes)
    recipe, _size = variants.split(record.variant)
    entry = dataset.game.entry(texture.origin, recipe)
    if entry is None:
        raise InputGone(record.variant, texture.asset)
    return {name: entry.models.get(name) for name in record.planes}


def _encode(dataset: Dataset, texture: Texture, edit: Edit, recipe: str, original: bytes) -> Entry:
    """Join, encode and keep the edited variant, at its one size. Returns its entry."""
    game = dataset.game
    record = edit.record
    role = role_of(texture)
    planes = _planes(dataset, edit)
    # No source: the result is not matched to the original's coarse content. That would take a part of the edit back.
    # Joined across the border only for a texture that tiles (R-HD-91).
    matching = encode.Matching(reference=None, matched=False, tiles=texture.tiles)
    encoded = encode.encode(original, role, planes, matching)
    own = max(encoded.size)
    models = _input_models(dataset, texture, record)
    body = EntryBody(
        role=role.name,
        codec=encoded.format,
        grid=list(texture.grid),
        original=OriginalMark(sha256=hashlib.sha256(original).hexdigest(), size=list(encoded.source_size)),
        size=list(encoded.size),
        mips=encoded.mips,
        planes={name: game.put_plane(plane) for name, plane in planes.items()},
        models={name: variants.EDIT if name in edit.changed else models[name] for name in record.planes},
        runner=None,  # no upscaler made it
        encoder=encode.ENCODER_VERSION,
        numbers=encoded.numbers,
        tiles=texture.tiles,
        # A variant whose entry names a changed plane is user-made (R-PC-80).
        edit=EditMark(input=record.variant, changed=edit.changed, hash=edit.digest, session=record.session),
    )
    return game.write_recipe(texture.origin, recipe, body, {own: encoded.file(own)})


def transfer(dataset: Dataset, session: str) -> Transferred:
    """Make the edited variant of a session. Returns its id, its entry's files and the session's state.

    Refused, with nothing made: a stale session (R-PC-35), a scratch that
    cannot give every plane (R-PC-53), a scratch with no changed plane.
    The scratch is checked first when it is not the file the last check read.
    """
    game = dataset.game
    folder = edits.session_dir(game, session)
    record = edits.read_record(game, session)
    texture = edits.texture_of(dataset, record)
    if reason := edits.stale_reason(dataset, texture, record):
        raise NotTransferable(texture.asset, reason)
    said = edits.read_said(folder)
    if not edits.checked(folder, said):
        said = edits.check_folder(folder, record)
    if said.refused:
        raise NotTransferable(texture.asset, said.refused)
    changed = edits.changed_planes(record, said)
    if not changed:
        raise NothingChanged(texture.asset)
    edit = Edit(record=record, said=said, changed=changed, digest=planes_digest(record, said))
    original = dataset.original(texture)
    # An edit kept for another original stays as it is; this one gets a revision beside it (R-HD-158).
    variant = results.served(
        dataset.made(texture), variants.edited(record.variant, edit.digest, max(record.width, record.height))
    )
    recipe, _size = variants.split(variant)
    kept = game.entry(texture.origin, recipe)
    if kept is None:
        kept = _noted(dataset, texture, edit, recipe, original)
    this = Transfer(variant=variant, planes=said.planes)
    if not record.transfers or record.transfers[-1] != this:
        record = record.model_copy(update={"transfers": [*record.transfers, this]})
        write_json(folder / SESSION, record.model_dump())
    dataset.changed(texture)
    return Transferred(
        made=[MadeVariant(asset=texture.asset, variant=variant, recipe=recipe, files=kept.files)],
        failed=[],
        session=edits.state(dataset, session),
    )


def _noted(dataset: Dataset, texture: Texture, edit: Edit, recipe: str, original: bytes) -> Entry:
    """`_encode`, shown as a request while it runs.

    request.json is in the recipe's folder, and the index is written at each change.
    """
    folder = dataset.game.recipe_dir(texture.origin, recipe)
    steps = len(variants.parse_recipe(recipe))
    note = RequestNote(
        pid=os.getpid(),
        started=started(os.getpid()),
        since=time.time(),
        step=steps,
        steps=steps,
        phase=ENCODING,
        jobs=[],
        failed="",
    )
    write = NoteWriter(folder / FILE, note, lambda: dataset.changed(texture))
    write()
    try:
        entry = _encode(dataset, texture, edit, recipe, original)
    except BaseException as error:
        # Whatever stops the transfer is written down where the next reader looks.
        reason = str(error) if isinstance(error, EditError) else f"{type(error).__name__}: {error}"
        LOG.exception("transfer of %s to %s failed: %s", texture.asset, recipe, reason)
        write(failed=reason)
        if isinstance(error, EditError) or not isinstance(error, Exception):
            raise  # refused as said, or the program is being stopped
        raise TransferFailed(texture.asset, recipe, reason) from error
    (folder / FILE).unlink()
    return entry
