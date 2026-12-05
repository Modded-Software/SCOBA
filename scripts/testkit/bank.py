"""Read and locate StarCraft II bank files."""

from __future__ import annotations

import time
import xml.etree.ElementTree as ET
from pathlib import Path

# One bank value, by its XML kind: int, fixed, flag, string or text.
BankValue = int | float | bool | str
# A bank section: its keys and their values.
BankSection = dict[str, BankValue]
# A whole bank: its sections by name.
BankData = dict[str, BankSection]
# One line of a game log section (the animation and frame logs): its
# key=value tokens, numbers as int. The keys differ from line to line.
LogRecord = dict[str, int | str]


def log_int(record: LogRecord, name: str) -> int | None:
    """An integer field of a log line; None when the line lacks it or holds text there."""
    value = record.get(name)
    return value if isinstance(value, int) else None


class BankUnreadable(RuntimeError):
    def __init__(self, path: Path, exc: Exception) -> None:
        super().__init__(f"cannot parse bank {path}: {exc}")


class NamelessEntry(ValueError):
    """A Section or Key element without its name attribute: the game always writes one."""

    def __init__(self, tag: str) -> None:
        super().__init__(f"a {tag} element has no name")


def _name(element: ET.Element) -> str:
    name = element.get("name")
    if name is None:
        raise NamelessEntry(element.tag)
    return name


class UnknownValueKind(ValueError):
    """A bank value of a kind the map never writes (int, fixed, flag, string, text only)."""

    def __init__(self, key: str, kinds: list[str]) -> None:
        super().__init__(f"key {key} holds a value of kind {kinds}, not int, fixed, flag, string or text")


class ValueMissing(ValueError):
    def __init__(self, key: str) -> None:
        super().__init__(f"key {key} has no Value element")


def _value(key: str, value: ET.Element) -> BankValue:
    """The value of one bank key."""
    number = value.get("int")
    if number is not None:
        return int(number)
    fixed = value.get("fixed")
    if fixed is not None:
        return float(fixed)
    flag = value.get("flag")
    if flag is not None:
        return flag == "1"
    for kind in ("string", "text"):
        text = value.get(kind)
        if text is not None:
            return text
    raise UnknownValueKind(key, sorted(value.attrib))


def _key(key: ET.Element) -> tuple[str, BankValue]:
    """One Key element: its name and its value."""
    name = _name(key)
    value = key.find("Value")
    if value is None:
        raise ValueMissing(name)
    return name, _value(name, value)


def read_bank(path: Path) -> BankData:
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError) as exc:
        raise BankUnreadable(path, exc) from exc
    data: BankData = {}
    try:
        for section in root.findall("Section"):
            data[_name(section)] = dict(_key(key) for key in section.findall("Key"))
    except (NamelessEntry, UnknownValueKind, ValueMissing) as exc:
        raise BankUnreadable(path, exc) from exc
    return data


def find_latest_bank(docs: Path, bank_name: str, started_at: float) -> Path | None:
    patterns = [f"Banks/{bank_name}.SC2Bank", f"Accounts/*/*/Banks/{bank_name}.SC2Bank"]
    candidates: list[Path] = []
    for pattern in patterns:
        candidates.extend(p for p in docs.glob(pattern) if p.stat().st_mtime >= started_at)
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def poll_bank(docs: Path, bank_name: str, label: str) -> BankData | None:
    """The bank as it is now; None before the first save, or while the game writes it (printed, with `label`)."""
    path = find_latest_bank(docs, bank_name, 0.0)
    if path is None:
        return None
    try:
        return read_bank(path)
    except BankUnreadable as error:
        # The game is writing the bank; the next poll reads it whole.
        print(f"{label}: bank mid-write ({error}); polling again", flush=True)
        return None


def delete_banks(docs: Path, bank_names: tuple[str, ...]) -> None:
    for name in bank_names:
        for pattern in (f"Banks/{name}.SC2Bank", f"Accounts/*/*/Banks/{name}.SC2Bank"):
            for path in docs.glob(pattern):
                path.unlink()


def wait_for_bank(docs: Path, bank_name: str, started_at: float, timeout_s: float) -> Path | None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        path = find_latest_bank(docs, bank_name, started_at)
        if path is not None:
            return path
        time.sleep(0.5)
    return None
