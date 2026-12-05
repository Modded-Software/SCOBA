import os
import sys
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path

import workpaths
from testkit.logs import texture_warning_lines

MAX_AGE = float(os.environ.get("SC2_LOG_MAX_AGE", "300"))
BANK_SINCE = float(os.environ.get("SC2_BANK_SINCE", "0"))
LOG_SINCE = float(os.environ.get("SC2_LOG_SINCE", "0"))


LOAD_FAILURES = ("failed to load map", "unable to load map", "map load failed", "map not found")
BANK_PATTERNS = ("Banks/SCOBA.SC2Bank", "Accounts/*/*/Banks/SCOBA.SC2Bank")
BANK_TRIES = 3  # the game may still be writing the bank
BANK_RETRY_SECONDS = 0.2

type Finding = tuple[Path, str]


def expected_stamp() -> str | None:
    """The stamp the run must show: SC2_EXPECT_STAMP, else the build stamp file, else none."""
    expected = os.environ.get("SC2_EXPECT_STAMP")
    if expected:
        return expected
    stamp_file = workpaths.path("SC2_BUILD_STAMP")
    if stamp_file.is_file():
        return stamp_file.read_text(encoding="utf-8").strip()
    return None


def mtime_of(path: Path) -> float | None:
    """The file's mtime; a file that cannot be read is reported and left out."""
    try:
        return path.stat().st_mtime
    except OSError as exc:
        sys.stderr.write(f"WARNING: cannot stat {path}: {exc}\n")
        return None


def recent_logs(log_dir: Path) -> list[Path]:
    now = time.time()
    candidates = []
    for path in log_dir.glob("*.txt"):
        mtime = mtime_of(path)
        if mtime is not None and mtime >= LOG_SINCE and now - mtime <= MAX_AGE:
            candidates.append(path)
    return candidates


def first_line(text: str, wanted: Callable[[str], bool]) -> str | None:
    return next((line for line in text.splitlines() if wanted(line)), None)


def script_error(text: str) -> bool:
    low = text.lower()
    return "Script compile error" in text or "Script load failed" in text or ("error" in low and "error parsing" in low)


def alert_error(line: str) -> bool:
    low = line.lower()
    return "scripterror" in low or "script error" in low


def log_errors(path: Path, text: str) -> list[Finding]:
    """The errors in one log, by the log's kind, then any map load failure."""
    errors: list[Finding] = []
    name = path.name
    if "ScriptError" in name and script_error(text):
        errors.append((path, text))
    alert = first_line(text, alert_error) if "Alerts" in name else None
    if alert is not None:
        errors.append((path, alert))
    if "Graphics" in name and texture_warning_lines(text):
        errors.append((path, "\n".join(texture_warning_lines(text))))
    low = text.lower()
    marker = next((m for m in LOAD_FAILURES if m in low), None)
    if marker is not None:
        errors.append((path, marker))
    return errors


def read_log(path: Path) -> str | None:
    """The log's text; a log that cannot be read is reported and left out."""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        sys.stderr.write(f"WARNING: cannot read {path}: {exc}\n")
        return None


def findings(candidates: list[Path]) -> tuple[list[Finding], list[str]]:
    errors: list[Finding] = []
    warnings = []
    for path in candidates:
        text = read_log(path)
        if text is None:
            continue
        errors += log_errors(path, text)
        text_error = first_line(text, lambda line: "TextError" in line) if "TextError" in path.name else None
        if text_error is not None:
            warnings.append(f"{path.name}: {text_error}")
    return errors, warnings


def parse_once(path: Path) -> ET.Element | None:
    """The bank's root, or None while the game is still writing it. The reason goes to stderr."""
    try:
        return ET.parse(path).getroot()
    except (ET.ParseError, OSError) as error:
        print(f"{path.name} not readable yet: {error}", file=sys.stderr)
        return None


def parse_bank(path: Path) -> ET.Element | None:
    """The bank's root, or None when it stays unreadable over BANK_TRIES tries."""
    for _ in range(BANK_TRIES):
        root = parse_once(path)
        if root is not None:
            return root
        time.sleep(BANK_RETRY_SECONDS)
    return None


def build_stamp(root: ET.Element) -> str | None:
    """The Debug/Build value of a bank."""
    for section in root.findall("Section"):
        if section.get("name") != "Debug":
            continue
        for key in section.findall("Key"):
            value = key.find("Value")
            if key.get("name") != "Build" or value is None:
                continue
            for stamp in (value.get("string"), value.get("text"), value.text):
                if stamp:
                    return stamp.strip()
    return None


def bank_stamp(docs: Path) -> tuple[str | None, Path] | None:
    """The newest readable bank since BANK_SINCE and its stamp (None: no stamp in it)."""
    found: list[tuple[float, Path]] = []
    for pattern in BANK_PATTERNS:
        for path in docs.glob(pattern):
            mtime = mtime_of(path)
            if mtime is not None and mtime >= BANK_SINCE:
                found.append((mtime, path))
    for _, path in sorted(found, key=lambda item: item[0], reverse=True):
        root = parse_bank(path)
        if root is not None:
            return build_stamp(root), path
    return None


def stamp_ok(runtime: tuple[str | None, Path] | None, expected: str | None, *, require_stamp: bool) -> bool:
    """The run's bank shows the expected stamp; with no bank, only when the stamp is not required."""
    if runtime is None:
        message = "runtime build stamp bank not found"
        if require_stamp:
            print(f"ERROR: {message}", file=sys.stderr)
            return False
        print(f"WARNING: {message}")
        return True
    stamp, path = runtime
    shown = "<missing>" if stamp is None else stamp
    print(f"runtime stamp: {shown} ({path})")
    if expected is not None and stamp != expected:
        print(f"ERROR: runtime stamp mismatch: expected {expected}, got {shown}", file=sys.stderr)
        return False
    return True


def main() -> int:
    require_stamp = "--require-stamp" in sys.argv
    expected = expected_stamp()
    docs = workpaths.path("SC2_DOCUMENTS")
    log_dir = docs / "GameLogs"
    if not log_dir.is_dir():
        print(f"ERROR: StarCraft II log dir not found: {log_dir}", file=sys.stderr)
        return 2
    candidates = recent_logs(log_dir)
    if not candidates:
        print("ERROR: no recent StarCraft II logs", file=sys.stderr)
        return 2
    errors, warnings = findings(candidates)
    for path, text in errors:
        print(f"ERROR: {path}")
        for line in text.splitlines():
            if line.strip():
                print(line)
        print()
    for warning in warnings:
        print(f"WARNING: {warning}")
    if not stamp_ok(bank_stamp(docs), expected, require_stamp=require_stamp):
        return 1
    if errors:
        return 1
    print("OK: no recent script errors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
