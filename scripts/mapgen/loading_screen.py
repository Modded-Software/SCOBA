#!/usr/bin/env python3
"""Loading screen: its text and the wait for a key (REQ-LOADING-SCREEN).

The text lives in the source map, in the enUS and enGB GameStrings. This
module checks it: the fields, the two locales agree, no word of the old
texts is left, and every control the tip names is bound in the map script.
The game shows the copy in DocumentHeader: the build writes the fields
there from the GameStrings, and the check compares the two.

The wait for a key is one flag in MapInfo. The build sets it; a test map
clears it (testkit/map_builder), so a test run enters the game by itself.

MapInfo header, as the build has read it since 2026-11-07 (version 39 in
the source map): magic, version, an 8 byte check value, width, height,
then strings and numbers by version, then the u32 flags. The check value
is a sum over the description length, the size, the camera bounds and the
count of set flags: a changed flag needs a new check value.
"""

from __future__ import annotations

import re
import struct
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path

from records import Frozen

MAGIC = b"IpaM"
HASH_OFF = 8
SIZE_OFF = 16
WAIT_FOR_KEY = 0x02
DOC_MAGIC = b"H2CS"
DOC_VERSION = 8
DOC_DEPS_OFF = 0x2C

# enUS first: the tip is checked against the script in enUS, and every other
# tip against enUS. enGB holds the enUS text; the others a translation.
LOCALES = ("enUS", "enGB", "deDE", "esES", "esMX", "frFR", "itIT", "koKR", "plPL", "ptBR", "ruRU", "zhCN", "zhTW")
SAME_TEXT = {"enGB": "enUS"}
NAME = "SCOBA: StarCraft Online Battle Arena"
AUTHOR = "SCOBA"
TIP = "LoadingScreen/Tip"
# The custom loading layout MapInfo names (R-LOAD-8), as a DescIndex path.
LAYOUT = "UI/Layout/Custom/ScobaLoading.SC2Layout"
FIELDS = ("DocInfo/Name", "DocInfo/Author", "DocInfo/DescShort", "DocInfo/DescLong", TIP)
# Words of the texts before 2026-11-26 (R-LOAD-3).
STALE = (
    "Outbreak",
    "PAGE UP",
    "PAGE DOWN",
    "FPS",
    "RTS",
    "E, D, S and F",
    "G, R, T and A",
    "<CTRL> to zoom",
    "auto-attack",
    "Destroy all enemy structures",
    "Blizzard",
    "iWaNN",
    # Shift was the slow walk until 2026-12-05; it is the dash key now.
    "Shift (hold) - slow walk",
    "Hold Shift to walk",
)
_ORDER_KEY = (
    "TriggerAddEventKeyPressed(gt_OrderKey, c_playerAny, c_keyE, true, "
    "c_keyModifierStateIgnore, c_keyModifierStateRequire, c_keyModifierStateIgnore);"
)
_CANCEL_KEY = (
    "TriggerAddEventKeyPressed(gt_OrderCancel, c_playerAny, c_keyC, true, "
    "c_keyModifierStateIgnore, c_keyModifierStateRequire, c_keyModifierStateIgnore);"
)
_LEFT = "const int gv_mOUSECURSOR = c_mouseButtonLeft;"
_RIGHT = "const int gv_fIRE = c_mouseButtonRight;"
_MIDDLE = "const int gv_aBILITYCAMERA = c_mouseButtonMiddle;"
# Tip phrase -> the script lines that make it true (R-LOAD-4).
BINDINGS: dict[str, tuple[str, ...]] = {
    "W, A, S, D - move": (
        "const int gv_mOVEFORWARD = c_keyW;",
        "const int gv_mOVELEFT = c_keyA;",
        "const int gv_mOVEBACKWARD = c_keyS;",
        "const int gv_mOVERIGHT = c_keyD;",
    ),
    "Caps Lock - slow walk on or off": (
        "const int gv_sLOWWALK = c_keyCapsLock;",
        "gf_SlowWalkSet(lp_player, !gv_slowKey[lp_player]);",
    ),
    "Space - deploy at the start, then jump": (
        "const int gv_jUMP = c_keySpace;",
        "TriggerAddEventKeyPressed(gt_IntroDeploy, c_playerAny, c_keySpace, true,",
    ),
    "Z (hold) - zoom": ("const int gv_zOOM = c_keyZ;",),
    "Mouse wheel - camera distance": ("TriggerAddEventMouseWheel(gt_CameraFollowDistance, c_playerAny);",),
    "Ctrl+E - order mode": (_ORDER_KEY,),
    "Ctrl+C - leave it": (_CANCEL_KEY, "gf_OrderExit(lv_player);"),
    "Ctrl+C - cancel the attack": (_CANCEL_KEY, "gf_PncCancel(lv_player);"),
    "Left click - pick a target": (_LEFT,),
    "Right click - attack": (_RIGHT,),
    "Hold a mouse button and drag - turn the camera": (_LEFT, _RIGHT, _MIDDLE),
    "Right hold - aim": (_RIGHT, "gf_AimBegin(lp_player);"),
    "Left click while aiming - shoot": (_LEFT,),
    "Middle click - show or hide the cursor": (_MIDDLE, "gv_mOUSEMIDDLE[lp_player] = !gv_mOUSEMIDDLE[lp_player];"),
    "9 stat points per level": (
        "const int c_STAT_POINTS_PER_LEVEL = 9;",
        "gv_availableStatPoints[lp_player] += c_STAT_POINTS_PER_LEVEL;",
    ),
    "A new ability at levels 3, 6, 9, 12 and 15": (
        "if ((ModI(lp_numberToCheck, 3) == 0)) {",
        "(gv_lEVEL[lp_player] <= 15)",
    ),
    "At level 20, one ultimate from a skill tree with 3 points in it": (
        "(gv_lEVEL[lp_player] == 20)",
        # gf_SkillCanPick: an ultimate is refused below 3 skills in its tree.
        "const int c_SKILL_ULT_NEED = 3;",
        "if (gv_allocatedAbilityPoints[gf_SkillTree(lp_i)][lp_player] < c_SKILL_ULT_NEED) {",
    ),
}
# Tip phrase -> the button names it speaks of (Base.SC2Data ButtonData.xml).
BUTTONS: dict[str, tuple[str, ...]] = {
    "WASD / POINT & CLICK": ("Controls: WASD / Point &amp; Click",),
    "ACTIONS (TPS)": ("Controls: Actions",),
    "Attack button - Single or Auto": ("Attack: Single", "Attack: Auto"),
    "Chase button - Stand or Move": ("Chase: Stand", "Chase: Move"),
}
# What a translated tip keeps from enUS: key names, button labels, numbers.
# The map's buttons are English in every locale.
_TIP_TOKEN = re.compile(
    r"W, A, S, D|Z \(|Ctrl\+[A-Z]|Caps Lock|WASD / POINT & CLICK|ACTIONS \(TPS\)"
    r"|(?<![A-Za-z])(?:Shift|Space|Attack|Single|Auto|Chase|Stand|Move)(?![A-Za-z])|\d+"
)
# A key named in the tip outside the phrases above is not proven bound.
_KEY_WORD = re.compile(
    r"\b(Ctrl|Alt|Shift|Caps|Space|Tab|Esc|Enter|Page|Insert|Delete|Home|End|F\d{1,2})\b", re.IGNORECASE
)


class Header(Frozen):
    version: int
    desc_len: int
    bounds_off: int
    flags_off: int
    # The C string of the custom loading layout (version 35 on).
    layout_off: int


class NotMapInfo(SystemExit):
    def __init__(self) -> None:
        super().__init__("loading_screen: not a MapInfo file")


class NoLayoutField(SystemExit):
    def __init__(self, version: int) -> None:
        super().__init__(f"loading_screen: MapInfo version {version} has no custom loading layout")


class NoFlags(SystemExit):
    def __init__(self) -> None:
        super().__init__("loading_screen: MapInfo ends before its flags")


class NotDocumentHeader(SystemExit):
    def __init__(self) -> None:
        super().__init__("loading_screen: not a DocumentHeader of version 8")


class StringPastEnd(ValueError):
    def __init__(self) -> None:
        super().__init__("a string runs past the end")


class UnreadableDocumentHeader(SystemExit):
    def __init__(self, error: Exception) -> None:
        super().__init__(f"loading_screen: DocumentHeader cannot be read: {error}")


class BytesAfterStrings(SystemExit):
    def __init__(self, count: int) -> None:
        super().__init__(f"loading_screen: DocumentHeader has {count} bytes after its strings")


def _u32(data: bytes, pos: int) -> int:
    value: int = struct.unpack_from("<I", data, pos)[0]
    return value


def _skip_cstr(data: bytes, pos: int) -> int:
    return data.index(0, pos) + 1


def _skip_sized(data: bytes, pos: int) -> int:
    size: int = struct.unpack_from("<H", data, pos)[0]
    return pos + 2 + size


def _skip_u32(_data: bytes, pos: int) -> int:
    return pos + 4


def _skip_24(_data: bytes, pos: int) -> int:
    return pos + 24


type Skip = Callable[[bytes, int], int]
CUSTOM = 2  # a locale mode or preview type naming a custom file, as a C string
PREVIEW_VERSION = 22  # first MapInfo version with a preview type
LAYOUT_VERSION = 35  # first MapInfo version with a custom loading layout
LAYOUT_SIZED_VERSION = 39  # first MapInfo version with a sized field after the layout
# The fields between the preview and the description, in file order: (first version, skip).
BEFORE_DESCRIPTION: tuple[tuple[int, Skip], ...] = (
    (28, _skip_cstr),
    (37, _skip_cstr),
    (29, _skip_u32),
    (11, _skip_u32),
    (3, _skip_cstr),
)
# The fields between the camera bounds and the layout, in file order.
AFTER_BOUNDS: tuple[tuple[int, Skip], ...] = (
    (19, _skip_u32),
    (14, _skip_u32),
    (14, _skip_cstr),
    (23, _skip_sized),
    (20, _skip_24),
)


def _skipped(data: bytes, pos: int, version: int, fields: tuple[tuple[int, Skip], ...]) -> int:
    for first, skip in fields:
        if version >= first:
            pos = skip(data, pos)
    return pos


def _description_at(data: bytes, version: int) -> int:
    pos = SIZE_OFF + 8
    locale_mode = _u32(data, pos)
    pos += 4
    if locale_mode == CUSTOM:
        pos = _skip_cstr(data, pos)
    if version >= PREVIEW_VERSION:
        preview_type = _u32(data, pos)
        pos += 4
        if preview_type == CUSTOM:
            pos = _skip_cstr(data, pos)
    return _skipped(data, pos, version, BEFORE_DESCRIPTION)


def header(data: bytes) -> Header:
    """Where the description, the camera bounds and the flags are."""
    if data[:4] != MAGIC:
        raise NotMapInfo
    version = _u32(data, 4)
    pos = _description_at(data, version)
    desc_end = data.index(0, pos)
    desc_len = desc_end - pos
    bounds_off = desc_end + 1
    pos = _skipped(data, bounds_off + 16, version, AFTER_BOUNDS)
    if version < LAYOUT_VERSION:
        raise NoLayoutField(version)
    layout_off = pos
    pos = _skip_sized(data, _skip_cstr(data, pos))
    if version >= LAYOUT_SIZED_VERSION:
        pos = _skip_sized(data, pos)
    if pos + 4 > len(data):
        raise NoFlags
    return Header(version=version, desc_len=desc_len, bounds_off=bounds_off, flags_off=pos, layout_off=layout_off)


def map_hash(data: bytes) -> int:
    """The check value of the header as it stands."""
    at = header(data)
    width, height = struct.unpack_from("<II", data, SIZE_OFF)
    left, bottom, right, top = struct.unpack_from("<4i", data, at.bounds_off)
    flags = _u32(data, at.flags_off)
    dx, dy = right - left, top - bottom
    value: int = at.desc_len + 7 * height + 2 * (dx * dx + dy * dy) + 3 * width - flags.bit_count() - 17
    return value


def layout(data: bytes) -> str:
    """The custom loading layout MapInfo names; empty: none."""
    at = header(data).layout_off
    return data[at : data.index(0, at)].decode("utf-8")


def set_layout(data: bytes, path: str) -> bytes:
    """The same MapInfo naming another custom loading layout.

    The check value does not cover the path, so it stays.
    """
    at = header(data).layout_off
    end = data.index(0, at)
    return data[:at] + path.encode("utf-8") + data[end:]


def wait_for_key(data: bytes) -> bool:
    return bool(_u32(data, header(data).flags_off) & WAIT_FOR_KEY)


def set_wait_for_key(data: bytes, on: bool) -> bytes:
    """The same MapInfo with the flag on or off and its check value redone."""
    out = bytearray(data)
    at = header(data)
    flags = _u32(data, at.flags_off)
    flags = flags | WAIT_FOR_KEY if on else flags & ~WAIT_FOR_KEY
    struct.pack_into("<I", out, at.flags_off, flags)
    struct.pack_into("<Q", out, HASH_OFF, map_hash(bytes(out)))
    return bytes(out)


def read_strings(map_dir: Path, locale: str) -> dict[str, str]:
    path = map_dir / f"{locale}.SC2Data" / "LocalizedData" / "GameStrings.txt"
    out = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.partition("=")
        if sep:
            out[key] = value
    return out


class HeaderEntry(Frozen):
    key: str
    locale: str
    value: str


def _entries(data: bytes, pos: int, count: int) -> tuple[list[HeaderEntry], int]:
    """`count` strings from pos, and where they end."""
    entries = []
    for _ in range(count):
        size: int = struct.unpack_from("<H", data, pos)[0]
        key = data[pos + 2 : pos + 2 + size].decode("utf-8")
        pos += 2 + size
        locale = data[pos : pos + 4][::-1].decode("ascii")
        size = struct.unpack_from("<H", data, pos + 4)[0]
        value = data[pos + 6 : pos + 6 + size].decode("utf-8")
        if pos + 6 + size > len(data):
            raise StringPastEnd
        pos += 6 + size
        entries.append(HeaderEntry(key=key, locale=locale, value=value))
    return entries, pos


def read_document_header(data: bytes) -> tuple[bytes, list[HeaderEntry]]:
    """The part before the strings, and the strings in file order.

    DocumentHeader version 8: magic, version, ..., at DOC_DEPS_OFF the u32
    count of dependencies, each a C string, then the u32 count of strings.
    Each string: u16 key length, key, the locale reversed (`SUne` is enUS),
    u16 value length, value. The strings run to the end of the file. The
    game shows these on the loading screen, not GameStrings.txt alone.
    """
    if data[:4] != DOC_MAGIC or _u32(data, 4) != DOC_VERSION:
        raise NotDocumentHeader
    try:
        pos = DOC_DEPS_OFF + 4
        for _ in range(_u32(data, DOC_DEPS_OFF)):
            pos = _skip_cstr(data, pos)
        count = _u32(data, pos)
        prefix = data[:pos]
        entries, pos = _entries(data, pos + 4, count)
    except (struct.error, ValueError) as error:
        raise UnreadableDocumentHeader(error) from error
    if pos != len(data):
        raise BytesAfterStrings(len(data) - pos)
    return prefix, entries


def write_document_header(prefix: bytes, entries: Sequence[HeaderEntry]) -> bytes:
    out = bytearray(prefix)
    out += struct.pack("<I", len(entries))
    for entry in entries:
        key = entry.key.encode("utf-8")
        value = entry.value.encode("utf-8")
        out += struct.pack("<H", len(key)) + key + entry.locale.encode("ascii")[::-1]
        out += struct.pack("<H", len(value)) + value
    return bytes(out)


def sync_document_header(data: bytes, strings: dict[str, dict[str, str]]) -> bytes:
    """The same DocumentHeader with the fields of LOCALES taken from their GameStrings."""
    prefix, entries = read_document_header(data)
    wanted = {(field, locale): strings[locale][field] for locale in LOCALES for field in FIELDS}
    out = []
    for entry in entries:
        # An entry the GameStrings do not set keeps its value.
        value = wanted.pop((entry.key, entry.locale), entry.value)
        out.append(HeaderEntry(key=entry.key, locale=entry.locale, value=value))
    out += [HeaderEntry(key=key, locale=locale, value=value) for (key, locale), value in wanted.items()]
    return write_document_header(prefix, out)


def check_document_header(data: bytes, strings: dict[str, dict[str, str]]) -> list[str]:
    """R-LOAD-1 to 3 for the copy the game shows."""
    errors = []
    got = {(e.key, e.locale): e.value for e in read_document_header(data)[1]}
    for locale in LOCALES:
        for field in FIELDS:
            value = got.get((field, locale))
            if value != strings[locale].get(field):
                errors.append(f"DocumentHeader {locale} {field} differs from GameStrings")
            if value is not None:
                errors.extend(f"DocumentHeader {locale} {field}: old text {word!r}" for word in STALE if word in value)
    return errors


def script_text(map_dir: Path) -> str:
    parts = [p.read_text(encoding="utf-8", errors="replace") for p in sorted((map_dir / "scripts").rglob("*.galaxy"))]
    return "\n".join(parts).replace("\r\n", "\n")


def tip_tokens(tip: str) -> Counter[str]:
    """The key names, button labels and numbers of a tip, and its line count."""
    tokens = Counter(m.group(0) for m in _TIP_TOKEN.finditer(tip))
    tokens["<n/>"] = tip.count("<n/>")
    return tokens


def _field_errors(locale: str, got: dict[str, str]) -> list[str]:
    """Every field there, none with old text; the name and the author exact."""
    errors = []
    for field in FIELDS:
        value = got.get(field)
        if value is None or not value.strip():
            errors.append(f"{locale} {field}: missing or empty")
        if value is not None:
            errors.extend(f"{locale} {field}: old text {word!r}" for word in STALE if word in value)
    if got.get("DocInfo/Name") != NAME:
        errors.append(f"{locale} DocInfo/Name: {got.get('DocInfo/Name')!r}, want {NAME!r}")
    if got.get("DocInfo/Author") != AUTHOR:
        errors.append(f"{locale} DocInfo/Author: {got.get('DocInfo/Author')!r}, want {AUTHOR!r}")
    return errors


def _translation_errors(locale: str, strings: dict[str, dict[str, str]]) -> list[str]:
    """A locale against enUS: the same text where SAME_TEXT says so, else translated with the same tokens."""
    got = strings[locale]
    first = strings[LOCALES[0]]
    if locale in SAME_TEXT:
        same = strings[SAME_TEXT[locale]]
        return [
            f"{field}: {locale} differs from {SAME_TEXT[locale]}"
            for field in FIELDS
            if got.get(field) != same.get(field)
        ]
    errors = [
        f"{locale} {field}: the enUS text, not translated"
        for field in ("DocInfo/DescShort", "DocInfo/DescLong", TIP)
        if got.get(field) == first.get(field)
    ]
    if TIP in got and TIP in first and tip_tokens(got[TIP]) != tip_tokens(first[TIP]):
        errors.append(f"{locale} {TIP}: keys, labels, numbers or lines differ from enUS")
    return errors


def check_text(strings: dict[str, dict[str, str]]) -> list[str]:
    """R-LOAD-1 to 3: locale -> its strings."""
    errors = []
    for locale in LOCALES:
        errors += _field_errors(locale, strings[locale])
        if locale != LOCALES[0]:
            errors += _translation_errors(locale, strings)
    return errors


def check_bindings(tip: str, script: str, buttons: str) -> list[str]:
    """R-LOAD-4: the tip names only what the map binds."""
    errors = []
    rest = tip
    for table, source, where in ((BINDINGS, script, "script"), (BUTTONS, buttons, "button data")):
        for phrase, lines in table.items():
            if phrase not in tip:
                errors.append(f"tip: phrase missing: {phrase!r}")
            rest = rest.replace(phrase, "")
            errors.extend(f"tip: {phrase!r} has no {where} line {line!r}" for line in lines if line not in source)
    errors.extend(
        f"tip: key {word!r} named outside the checked phrases"
        for word in sorted({m.group(0) for m in _KEY_WORD.finditer(rest)})
    )
    return errors


def check(map_dir: Path) -> list[str]:
    """Validator: the text, its bindings and the wait for a key (R-LOAD-1 to 5)."""
    strings = {locale: read_strings(map_dir, locale) for locale in LOCALES}
    errors = check_text(strings)
    buttons = (map_dir / "Base.SC2Data" / "GameData" / "ButtonData.xml").read_text(encoding="utf-8")
    tip = strings[LOCALES[0]].get(TIP)
    if tip is not None:  # a missing tip is reported by check_text
        errors += check_bindings(tip, script_text(map_dir), buttons)
    errors += check_document_header((map_dir / "DocumentHeader").read_bytes(), strings)
    data = (map_dir / "MapInfo").read_bytes()
    if not wait_for_key(data):
        errors.append("MapInfo: the wait for a key is off")
    stored = struct.unpack_from("<Q", data, HASH_OFF)[0]
    if stored != map_hash(data):
        errors.append(f"MapInfo: check value {stored}, want {map_hash(data)}")
    return errors
