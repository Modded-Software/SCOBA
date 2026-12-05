"""Dump and summarize timestamped animation logs from test banks.

A diagnostic dump: it decides no check. A malformed key or a missing field
is listed in the report, never read as 0.
"""

from __future__ import annotations

import json
from collections import Counter
from itertools import pairwise
from pathlib import Path

from testkit.bank import BankData, BankSection, LogRecord, log_int

FRAME_FIELDS = (
    "ms",
    "seq",
    "up",
    "lo",
    "uc",
    "lc",
    "hold",
    "intent",
    "fwd",
    "back",
    "left",
    "right",
    "x",
    "y",
    "facing",
    "orders",
    "ucount",
    "lcount",
    "resets",
)
EVENT_FIELDS = ("ms", "seq", "kind", "clip", "flags", "ustate", "lstate", "ucount", "lcount", "resets")
KEY_PARTS = 3  # "p<player>_<ms>_<seq>"
TEXT_FIELDS = frozenset({"kind", "clip"})
IDLE_LOWER = 1  # the lower body state the log writes for idle
START_LABELS = (("upper_starts", "ucount"), ("lower_starts", "lcount"), ("resets", "resets"))


def _parse_key(key: str) -> tuple[int, int, int] | None:
    """(player, ms, seq) of a "p<player>_<ms>_<seq>" key; None for any other key."""
    parts = key.split("_")
    if len(parts) != KEY_PARTS or not parts[0].startswith("p"):
        return None
    numbers = (parts[0][1:], parts[1], parts[2])
    if not all(number.isdecimal() for number in numbers):
        return None
    return int(numbers[0]), int(numbers[1]), int(numbers[2])


def _parse_values(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for token in text.split():
        name, separator, value = token.partition("=")
        if separator:
            values[name] = value
    return values


def _record(key: str, parsed: tuple[int, int, int], text: str) -> LogRecord:
    player, key_ms, key_seq = parsed
    record: LogRecord = {"key": key, "player": player, "key_ms": key_ms, "key_seq": key_seq}
    for name, value in _parse_values(text).items():
        if name in TEXT_FIELDS:
            record[name] = value
            continue
        try:
            record[name] = int(value)
        except ValueError:
            record[name] = value
    return record


def _order(record: LogRecord) -> tuple[int, int, int]:
    """Sort by player, then the logged ms and seq; the key's own ms and seq stand for absent ones."""
    ms = log_int(record, "ms")
    seq = log_int(record, "seq")
    return (
        int(record["player"]),
        int(record["key_ms"]) if ms is None else ms,
        int(record["key_seq"]) if seq is None else seq,
    )


def _records(section: BankSection) -> tuple[list[LogRecord], list[str]]:
    """The parsed records, sorted, and the keys that are no log key."""
    records: list[LogRecord] = []
    malformed: list[str] = []
    for key, text in section.items():
        parsed = _parse_key(key)
        if parsed is None:
            malformed.append(key)
            continue
        records.append(_record(key, parsed, str(text)))
    return sorted(records, key=_order), sorted(malformed)


def _write_tsv(path: Path, records: list[LogRecord], fields: tuple[str, ...]) -> None:
    columns = ("player", *fields)
    lines = ["\t".join(columns)]
    lines.extend("\t".join(str(record.get(name, "")) for name in columns) for record in records)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, records: list[LogRecord]) -> None:
    lines = [json.dumps(record, sort_keys=True) for record in records]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _timed(frames: list[LogRecord]) -> list[tuple[int, int, int]]:
    """(ms, lo, up) of each frame that holds all three."""
    timed: list[tuple[int, int, int]] = []
    for frame in frames:
        ms, lo, up = log_int(frame, "ms"), log_int(frame, "lo"), log_int(frame, "up")
        if ms is not None and lo is not None and up is not None:
            timed.append((ms, lo, up))
    return timed


def _changes(frames: list[LogRecord]) -> list[str]:
    """Lower and upper state changes over frames that hold ms, lo and up."""
    timed = _timed(frames)
    lines: list[str] = []
    if len(timed) < len(frames):
        lines.append(f"  frames_missing_ms_lo_up={len(frames) - len(timed)}")
    if not timed:
        return lines
    times = [ms for ms, _, _ in timed]
    span_ms = max(times) - min(times)
    rate = len(timed) / max(span_ms, 1) * 1000.0
    lines.append(f"  frames={len(timed)} span_ms={span_ms} tick_hz={rate:.2f}")
    lower_changes = upper_changes = flaps = 0
    last_lower_change: int | None = None
    lower_dwell: list[int] = []
    for (_, lo_before, up_before), (moment, lower, upper) in pairwise(timed):
        if lower != lo_before:
            lower_changes += 1
            if last_lower_change is not None:
                lower_dwell.append(moment - last_lower_change)
            last_lower_change = moment
            if lower == IDLE_LOWER:
                flaps += 1
        if upper != up_before:
            upper_changes += 1
    lines.append(f"  lower_changes={lower_changes} upper_changes={upper_changes} idle_entries={flaps}")
    if lower_dwell:
        ordered = sorted(lower_dwell)
        lines.append(f"  lower_dwell_ms min={ordered[0]} median={ordered[len(ordered) // 2]} max={ordered[-1]}")
    lines.extend(_starts(frames[-1], span_ms))
    return lines


def _starts(final: LogRecord, span_ms: int) -> list[str]:
    """Clip start counters of the last frame; a missing counter reads "missing"."""
    shown = {label: log_int(final, name) for label, name in START_LABELS}
    lines = ["  " + " ".join(f"{label}={'missing' if n is None else n}" for label, n in shown.items())]
    upper, lower = shown["upper_starts"], shown["lower_starts"]
    if span_ms > 0 and upper is not None and lower is not None:
        seconds = span_ms / 1000.0
        lines.append(f"  upper_starts_per_s={upper / seconds:.2f} lower_starts_per_s={lower / seconds:.2f}")
    return lines


def _summary(frames: list[LogRecord], events: list[LogRecord], malformed: list[str]) -> str:
    lines: list[str] = []
    if malformed:
        lines.extend([f"malformed_keys={malformed}", ""])
    for player in sorted({int(item["player"]) for item in frames}):
        player_frames = [item for item in frames if int(item["player"]) == player]
        kinds = Counter(str(item["kind"]) for item in events if int(item["player"]) == player and "kind" in item)
        lines.append(f"player={player}")
        lines.extend(_changes(player_frames))
        if kinds:
            lines.append(f"  events={dict(sorted(kinds.items()))}")
        lines.append("")
    return "\n".join(lines)


def write_animlog(run_dir: Path, data: BankData) -> list[str]:
    """Write the dump files; give the keys that are no log key (the runner makes each a run error)."""
    frames, bad_frames = _records(data.get("frames", {}))
    events, bad_events = _records(data.get("events", {}))
    if frames:
        _write_tsv(run_dir / "animlog.tsv", frames, FRAME_FIELDS)
        _write_jsonl(run_dir / "animlog.jsonl", frames)
    if events:
        _write_tsv(run_dir / "animevents.tsv", events, EVENT_FIELDS)
        _write_jsonl(run_dir / "animevents.jsonl", events)
    malformed = bad_frames + bad_events
    if frames or events or malformed:
        (run_dir / "animreport.txt").write_text(_summary(frames, events, malformed), encoding="utf-8")
    return malformed
