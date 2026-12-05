"""The skins of one owner in one dataset (SPEC-HD-TEXTURES 4.6, R-HD-130 to 136).

A skin is a name and a variant id per asset. A skin stands alone: it
names no other skin.
`original` names nothing and is not in the file: every texture shows its
original. A skin made without a name is called New Skin 1, New Skin 2 and
so on (`next_new`, R-HD-137); it is stored and saved as any other.
One file per owner, in the dataset's folder of the store. Only this
module writes it.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from pathlib import Path

from . import variants
from .doc import Frozen
from .store import read_json, write_json

FORMAT = 1
FOLDER = "skins"
ORIGINAL_SKIN = "original"
NEW_PREFIX = "New Skin"
NUMBERED = re.compile(r"new skin ([0-9]+)")


class NameCase(Frozen):
    name: str
    ok: bool


class NameRule(Frozen):
    """skin_names.json: the name rule, with the names it is tested against."""

    about: str
    pattern: str
    names: list[NameCase]


# The name rule lives once, in skin_names.json (D43): words of letters, digits,
# '-' or '_', one space between them, 1 to 40 characters. The viewer uses the
# same pattern, proven equal by its unit test.
NAME = re.compile(NameRule.model_validate(read_json(Path(__file__).parent / "skin_names.json")).pattern)
OWNER = re.compile(r"(unit|actor|model):(.+)")


class SkinError(ValueError):
    """A skin change or a skin file is not valid."""


class NotOwner(SkinError):
    def __init__(self, owner: object) -> None:
        super().__init__(f"an owner is unit:<id>, actor:<id> or model:<file>; got {owner!r}")


class NotSkinName(SkinError):
    def __init__(self, name: object) -> None:
        super().__init__(
            f"a skin name is 1 to 40 letters, digits, '-' or '_', with one space between words; got {name!r}"
        )


class OriginalNamed(SkinError):
    def __init__(self, name: str) -> None:
        super().__init__(f"{name!r} is the Original skin: it names nothing and cannot be made, changed or removed")


class NameTaken(SkinError):
    def __init__(self, other: str) -> None:
        super().__init__(f"there is a skin {other!r} already")


class NoSkin(SkinError):
    def __init__(self, name: str, listed: list[str] | None = None) -> None:
        tail = f"; skins: {', '.join(listed)}" if listed is not None else ""
        super().__init__(f"there is no skin {name!r}{tail}")


class SkinAt(SkinError):
    """Where in a skin file or change, and what is wrong there."""

    def __init__(self, where: object, what: object) -> None:
        super().__init__(f"{where}: {what}")


class NotSkinFile(SkinError):
    def __init__(self, owner: str) -> None:
        super().__init__(f"not a skin file of {owner} in format {FORMAT}")


class NotOwnerTexture(SkinError):
    def __init__(self, asset: str) -> None:
        super().__init__(f"{asset} is no texture of this owner")


class Skin(Frozen):
    name: str
    textures: dict[str, str]  # asset -> variant id


def check_owner(owner: object) -> str:
    if not isinstance(owner, str) or not OWNER.fullmatch(owner):
        raise NotOwner(owner)
    return owner


def check_name(name: object) -> str:
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise NotSkinName(name)
    if name.lower() == ORIGINAL_SKIN:
        raise OriginalNamed(name)
    return name


def next_new(skins: dict[str, Skin]) -> str:
    """The name of the next skin made without one: New Skin N, N one above the highest in use (from 1)."""
    numbers = [int(found.group(1)) for name in skins if (found := NUMBERED.fullmatch(name.lower()))]
    return f"{NEW_PREFIX} {max(numbers, default=0) + 1}"


def _taken(skins: dict[str, Skin], name: str, but: str | None = None) -> None:
    """Refuse a name another skin of the owner holds; names are unique ignoring case (R-HD-138)."""
    for other in skins:
        if other != but and other.lower() == name.lower():
            raise NameTaken(other)


def file_of(folder: Path, owner: str) -> Path:
    """The skin file of an owner: readable, and a hash of all of it."""
    kind, _, key = check_owner(owner).partition(":")
    tail = re.sub(r"[^a-z0-9_.-]+", "_", key.lower().replace("/", "\\").rsplit("\\", 1)[-1]).strip("._-") or kind
    return folder / FOLDER / f"{kind}-{tail[:60]}-{hashlib.sha256(owner.encode()).hexdigest()[:16]}.json"


def _skin(name: str, value: object, where: str) -> Skin:
    if not isinstance(value, dict):
        raise SkinAt(where, "not an object")
    if unknown := sorted(set(value) - {"textures"}):
        raise SkinAt(f"{where}.{unknown[0]}", "unknown key")
    if "textures" not in value:
        raise SkinAt(f"{where}.textures", "missing")
    textures = value["textures"]
    if not isinstance(textures, dict):
        raise SkinAt(f"{where}.textures", "not an object")
    for asset, variant in textures.items():
        _check_variant(f"{where}.textures.{asset}", variant)
    return Skin(name=check_name(name), textures=dict(textures))


def _check_variant(where: str, variant: object) -> None:
    try:
        variants.split(variant)
    except variants.VariantError as error:
        raise SkinAt(where, error) from error


def _parse(value: object, owner: str) -> dict[str, Skin]:
    """The skins a skin file's content holds."""
    if not isinstance(value, dict) or value.get("format") != FORMAT or value.get("owner") != owner:
        raise NotSkinFile(owner)
    if unknown := sorted(set(value) - {"format", "owner", "skins"}):
        raise SkinAt(unknown[0], "unknown key")
    if "skins" not in value:
        raise SkinAt("skins", "missing")
    found = value["skins"]
    if not isinstance(found, dict):
        raise SkinAt("skins", "not an object")
    loaded: dict[str, Skin] = {}
    for name, skin in found.items():
        _taken(loaded, name)
        loaded[name] = _skin(name, skin, f"skins.{name}")
    return loaded


def load(folder: Path, owner: str) -> dict[str, Skin]:
    """The skins of an owner, by name. No file: none but Original."""
    path = file_of(folder, owner)
    if not path.is_file():
        return {}
    try:
        return _parse(read_json(path), owner)
    except SkinError as error:
        raise SkinAt(path, error) from error


def save(folder: Path, owner: str, skins: dict[str, Skin]) -> None:
    path = file_of(folder, owner)
    if not skins:
        path.unlink(missing_ok=True)
        return
    write_json(path, {
        "format": FORMAT,
        "owner": owner,
        "skins": {name: {"textures": dict(sorted(skin.textures.items()))} for name, skin in sorted(skins.items())},
    })  # fmt: skip


def owners(folder: Path) -> list[str]:
    """Every owner with a skin file in a dataset's folder. A file that names no owner is refused."""
    found = []
    for path in sorted((folder / FOLDER).glob("*.json")):
        value = read_json(path)
        if not isinstance(value, dict) or not isinstance(value.get("owner"), str):
            raise SkinAt(path, "not a skin file: it names no owner")
        found.append(value["owner"])
    return found


def textures_of(skins: dict[str, Skin], name: str) -> dict[str, str]:
    """What a skin names. Original names nothing."""
    if name == ORIGINAL_SKIN:
        return {}
    if name not in skins:
        raise NoSkin(name, [ORIGINAL_SKIN, *sorted(skins)])
    return dict(skins[name].textures)


def made(skins: dict[str, Skin], name: str, textures: dict[str, str]) -> dict[str, Skin]:
    """The skins with a new one naming `textures`."""
    _taken(skins, check_name(name))
    return {**skins, name: Skin(name=name, textures=dict(textures))}


def copied(skins: dict[str, Skin], source: str, name: str) -> dict[str, Skin]:
    """The skins with a new one naming what `source` names now (R-HD-133)."""
    return made(skins, name, textures_of(skins, source))


def renamed(skins: dict[str, Skin], name: str, new: str) -> dict[str, Skin]:
    if check_name(name) not in skins:
        raise NoSkin(name)
    _taken(skins, check_name(new), but=name)
    found = {key: skin for key, skin in skins.items() if key != name}
    found[new] = skins[name].model_copy(update={"name": new})
    return found


def deleted(skins: dict[str, Skin], name: str) -> dict[str, Skin]:
    """The skins without one. A baked skin is not deleted here: see skinbakes.delete (R-HD-136)."""
    if check_name(name) not in skins:
        raise NoSkin(name)
    return {key: skin for key, skin in skins.items() if key != name}


class Allowed(Frozen):
    """What a skin of an owner may name.

    `assets`: the textures of the owner (R-HD-135). `refusal(asset,
    variant)`: why the texture cannot name the variant; empty: it can.
    """

    assets: frozenset[str]
    refusal: Callable[[str, str], str]


def with_texture(
    skins: dict[str, Skin], name: str, asset: str, variant: str | None, allowed: Allowed
) -> dict[str, Skin]:
    """The skins with one texture of one skin set, or cleared with None."""
    if check_name(name) not in skins:
        raise NoSkin(name)
    textures = dict(skins[name].textures)
    if variant is None:
        textures.pop(asset, None)
    else:
        if asset not in allowed.assets:
            raise NotOwnerTexture(asset)
        if reason := allowed.refusal(asset, variant):
            raise SkinAt(asset, reason)
        textures[asset] = variant
    return {**skins, name: skins[name].model_copy(update={"textures": textures})}
