"""Build instrumented test maps from declarative profile specifications."""

from __future__ import annotations

import shutil
import struct
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field

from mapgen import loading_screen

from .profiles.registry import PROFILE_BANKS, PROFILE_MAPS, profile_output

CELL_HEADER = 4  # CellAttribute_*: a uint32 bit count before the cells
FLAGS_HEADER = 32  # t3CellFlags header bytes
MAP_CELLS = 256
PATH_BORDER = 2  # cells of unpathable border the add_pathing option writes
CLIP_METRICS_BANK = "SCOBACLIPMETRICS"


class TestMapSpec(BaseModel):
    """How one profile's test map is built from the expanded map."""

    __test__: ClassVar[bool] = False  # not a pytest test class
    model_config = ConfigDict(extra="forbid", frozen=True)

    profile: str
    source: Path
    output: Path
    bank_names: tuple[str, ...]
    galaxy_files: tuple[Path, ...]
    galaxy_includes: tuple[str, ...]
    init_calls: tuple[str, ...]
    options: Mapping[str, bool] = Field(default_factory=dict)
    # Edits the copied profile map before the harness goes in. Test data only.
    patch: Callable[[Path], None] | None = None


class MapBuildError(SystemExit):
    """A test map cannot be built; the message names why."""


class NoMainEntry(MapBuildError):
    """main.galaxy has no `void main ()` to put the harness in."""

    def __init__(self) -> None:
        super().__init__("main.galaxy: main entry point not found")


class MainNotClosed(MapBuildError):
    """main.galaxy's main function has no closing brace."""

    def __init__(self) -> None:
        super().__init__("main.galaxy: main function is not closed")


class NoMainFile(MapBuildError):
    """The copied map has no module entry point."""

    def __init__(self, path: Path) -> None:
        super().__init__(f"missing module entry point: {path}")


class SwitchNotOnce(MapBuildError):
    """A feature switch the harness turns off is not in its file exactly once."""

    def __init__(self, path: Path, line: str) -> None:
        super().__init__(f"{path}: expected one '{line}'")


class BadProfileSpec(MapBuildError):
    """A profile's spec disagrees with the registry or names a missing map."""

    def __init__(self, profile: str, why: str) -> None:
        super().__init__(f"profile {profile}: {why}")


def patch_mapinfo(path: Path) -> None:
    """A test map enters the game by itself: the built map waits for a key
    (REQ-LOADING-SCREEN R-LOAD-5), and a run has nobody to press one."""
    path.write_bytes(loading_screen.set_wait_for_key(path.read_bytes(), False))


def patch_banklist(path: Path, bank_names: tuple[str, ...]) -> None:
    text = path.read_text()
    for name in bank_names:
        if f'<Bank Name="{name}"' in text:
            continue
        text = text.replace("</BankList>", f'    <Bank Name="{name}" Player="1"/>\n</BankList>')
    path.write_text(text)


def patch_map_options(root: Path, options: Mapping[str, bool]) -> None:
    if options.get("zero_pnp"):
        for path in root.glob("CellAttribute_*"):
            data = bytearray(path.read_bytes())
            if len(data) <= CELL_HEADER:
                continue
            struct.pack_into("<I", data, 0, (len(data) - CELL_HEADER) * 8)
            data[CELL_HEADER:] = b"\x00" * (len(data) - CELL_HEADER)
            path.write_bytes(bytes(data))
    if options.get("add_pathing"):
        n = MAP_CELLS
        edge = n - PATH_BORDER
        body = bytearray(n * n * 2)
        for y in range(n):
            for x in range(n):
                v = 0x23 if (min(x, y) < PATH_BORDER or max(x, y) >= edge) else 0
                struct.pack_into("<H", body, (y * n + x) * 2, v)
        header = struct.pack("<4sIII", b"PATH", 100, n, n) + b"\x00" * 16
        (root / "t3SyncPathingInfo").write_bytes(header + bytes(body))
    if options.get("zero_flags"):
        path = root / "t3CellFlags"
        data = bytearray(path.read_bytes())
        data[FLAGS_HEADER:] = b"\x00" * (len(data) - FLAGS_HEADER)
        path.write_bytes(bytes(data))


def _insert_includes(text: str, includes: tuple[str, ...]) -> str:
    marker = "\nvoid main ()"
    if marker not in text:
        raise NoMainEntry
    block = "".join(f'\ninclude "{name}"' for name in includes)
    return text.replace(marker, block + marker, 1)


def _insert_init_calls(text: str, calls: tuple[str, ...]) -> str:
    start = text.find("void main () {")
    if start < 0:
        raise NoMainEntry
    pos = text.find("{", start) + 1
    depth = 1
    while pos < len(text) and depth:
        if text[pos] == "{":
            depth += 1
        elif text[pos] == "}":
            depth -= 1
        pos += 1
    if depth:
        raise MainNotClosed
    end = pos - 1
    block = "".join(f"    {call}\n" for call in calls)
    return text[:end] + block + text[end:]


INTRO_FILE = Path("scripts") / "app" / "core" / "intro.galaxy"
INTRO_ON = "const bool c_INTRO_ENABLED = true;"
INTRO_OFF = "const bool c_INTRO_ENABLED = false;"
INTRO_PROFILES = ("intro", "dropview")  # dropview: the deploy as in game


def patch_intro(root: Path, profile: str) -> None:
    """Intro off for every profile but intro (SPEC-INTRO 3.11)."""
    path = root / INTRO_FILE
    text = path.read_text(encoding="utf-8")
    if text.count(INTRO_ON) != 1:
        raise SwitchNotOnce(INTRO_FILE, INTRO_ON)
    if profile not in INTRO_PROFILES:
        path.write_text(text.replace(INTRO_ON, INTRO_OFF), encoding="utf-8")


BASE_AI_FILE = Path("scripts") / "app" / "core" / "base_ai.galaxy"
BASE_AI_ON = "const bool c_BASE_AI_ENABLED = true;"
BASE_AI_OFF = "const bool c_BASE_AI_ENABLED = false;"


def patch_base_ai(root: Path) -> None:
    """Map-init base AI off in every profile (SPEC-BASE-AI 6); a harness
    that needs bases builds them itself."""
    path = root / BASE_AI_FILE
    text = path.read_text(encoding="utf-8")
    if text.count(BASE_AI_ON) != 1:
        raise SwitchNotOnce(BASE_AI_FILE, BASE_AI_ON)
    path.write_text(text.replace(BASE_AI_ON, BASE_AI_OFF), encoding="utf-8")


HERO_SAVE_FILE = Path("scripts") / "app" / "core" / "hero_save.galaxy"
HERO_SAVE_ON = "const bool c_HERO_SAVE_ENABLED = true;"
HERO_SAVE_OFF = "const bool c_HERO_SAVE_ENABLED = false;"


def patch_hero_save(root: Path) -> None:
    """The hero save off in every profile (SPEC-PROGRESSION 8): a test run
    reads no save of a played game and writes none. The progress harness
    turns it on for its own bank."""
    path = root / HERO_SAVE_FILE
    text = path.read_text(encoding="utf-8")
    if text.count(HERO_SAVE_ON) != 1:
        raise SwitchNotOnce(HERO_SAVE_FILE, HERO_SAVE_ON)
    path.write_text(text.replace(HERO_SAVE_ON, HERO_SAVE_OFF), encoding="utf-8")


def build_instrumented_map(spec: TestMapSpec) -> Path:
    if spec.profile not in PROFILE_MAPS:
        raise BadProfileSpec(spec.profile, "unknown test profile")
    expected = profile_output(spec.profile)
    if spec.output != expected:
        raise BadProfileSpec(spec.profile, f"must write {expected}")
    if tuple(PROFILE_BANKS.get(spec.profile, ())) != tuple(spec.bank_names):
        raise BadProfileSpec(spec.profile, "bank names do not match registry")
    if not spec.source.is_dir():
        raise BadProfileSpec(spec.profile, f"missing expanded map: {spec.source}")
    if spec.output.exists():
        shutil.rmtree(spec.output)
    shutil.copytree(spec.source, spec.output)
    patch_map_options(spec.output, spec.options)
    patch_intro(spec.output, spec.profile)
    patch_base_ai(spec.output)
    patch_hero_save(spec.output)
    if spec.patch is not None:
        spec.patch(spec.output)
    # wait_for_key: the map keeps the built map's wait (profile loadwait).
    if not spec.options.get("wait_for_key"):
        patch_mapinfo(spec.output / "MapInfo")
    patch_banklist(spec.output / "BankList.xml", (*spec.bank_names, CLIP_METRICS_BANK))
    harness_root = spec.output / "scripts" / "test" / spec.profile
    harness_root.mkdir(parents=True, exist_ok=True)
    for source in spec.galaxy_files:
        shutil.copy2(source, harness_root / source.name)
    main_path = spec.output / "scripts" / "app" / "main.galaxy"
    if not main_path.is_file():
        raise NoMainFile(main_path)
    text = main_path.read_text(encoding="utf-8")
    text = _insert_includes(text, spec.galaxy_includes)
    text = _insert_init_calls(text, spec.init_calls)
    main_path.write_text(text, encoding="utf-8")
    return spec.output
