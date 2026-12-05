"""Dump and analyze timestamped character frame probe data."""

from __future__ import annotations

import itertools
import json
import sys
from collections import Counter
from math import hypot
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

from testkit.bank import BankData, BankSection, LogRecord, log_int

FRAME_FIELDS = (
    "ms",
    "seq",
    "tick",
    "type",
    "up",
    "lo",
    "uc",
    "lc",
    "dir",
    "uclip",
    "lclip",
    "uq",
    "lq",
    "ulen",
    "urem",
    "uplayed",
    "uframe",
    "uframes",
    "ufms",
    "llen",
    "lrem",
    "lplayed",
    "lframe",
    "lframes",
    "lfms",
    "lfid",
    "lplay",
    "lqms",
    "x",
    "y",
    "xf",
    "yf",
    "z",
    "facing",
    "speed",
    "orders",
    "yaw",
    "pitch",
    "dist",
    "aim",
    "action",
    "alt",
    "hold",
    "resets",
    "fwd",
    "mt",
    "mtd",
    "mob",
    "a0",
    "a1",
    "a2",
    "a3",
    "a4",
    "a5",
)

EVENT_FIELDS = ("ms", "seq", "kind", "clip", "flags", "up", "lo")

SLIDE_DISTANCE = 5
SLIDE_ATTACHMENT_DELTA = 1.0
SPIKE_DISTANCE = 120.0
TELEPORT_DISTANCE = 50.0
GAP_MS = 500
CHURN_PER_S = 8.0
MIN_SPAN_S = 0.001  # a one-row player: its events per second over a near-zero span
MISSING = "missing"  # shown in the report for a field the log lacks
ATTACHMENT_LIMIT = 6
KEY_PLAYER_SEQ = 2  # "p<player>_<seq>"
KEY_PLAYER_MS_SEQ = 3  # "p<player>_<ms>_<seq>"
POINT_PARTS = 3  # "x,y,z"


TEXT_FIELDS = frozenset({"type", "uclip", "lclip", "kind", "clip", "uq", "lq"})


def _parse_key(key: str) -> LogRecord | None:
    """player, key_seq and (in "p<player>_<ms>_<seq>") key_ms of a log key; None for any other key."""
    parts = key.split("_")
    if len(parts) not in {KEY_PLAYER_SEQ, KEY_PLAYER_MS_SEQ} or not parts[0].startswith("p"):
        return None
    texts = [parts[0][1:], *parts[1:]]
    if not all(text.isdecimal() for text in texts):
        return None
    numbers = [int(text) for text in texts]
    if len(numbers) == KEY_PLAYER_SEQ:
        return {"key": key, "player": numbers[0], "key_seq": numbers[1]}
    return {"key": key, "player": numbers[0], "key_ms": numbers[1], "key_seq": numbers[2]}


def _parse_values(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for token in text.split():
        name, separator, value = token.partition("=")
        if separator:
            values[name] = value
    return values


def _point(value: str) -> tuple[float, float, float] | None:
    parts = value.split(",")
    if len(parts) != POINT_PARTS:
        return None
    try:
        return float(parts[0]), float(parts[1]), float(parts[2])
    except ValueError as exc:
        print(f"warning: invalid point {value!r}: {exc}", file=sys.stderr)
        return None


def _distance(first: tuple[float, float, float], second: tuple[float, float, float]) -> float:
    return hypot(first[0] - second[0], first[1] - second[1])


def _ms(record: LogRecord) -> int | None:
    """The line's ms field, else the ms in its key."""
    logged = log_int(record, "ms")
    return log_int(record, "key_ms") if logged is None else logged


def _seq(record: LogRecord) -> int:
    """The line's seq field, else the seq in its key (every parsed key has one)."""
    logged = log_int(record, "seq")
    return int(record["key_seq"]) if logged is None else logged


def _parse_line(record: LogRecord, text: str) -> LogRecord:
    for name, value in _parse_values(text).items():
        if name in TEXT_FIELDS or (name.startswith("a") and name[1:].isdigit()):
            record[name] = value
            continue
        try:
            record[name] = int(value)
        except ValueError:
            record[name] = value
    return record


def parse_log(section: BankSection) -> tuple[list[LogRecord], list[str]]:
    """The lines of a log section, and the keys left out: no log key, or no ms in the line or its key."""
    records: list[LogRecord] = []
    malformed: list[str] = []
    for key, text in section.items():
        parsed = _parse_key(key)
        record = None if parsed is None else _parse_line(parsed, str(text))
        if record is None or _ms(record) is None:
            malformed.append(key)
            continue
        records.append(record)
    return records, sorted(malformed)


def parse_section(section: BankSection) -> list[LogRecord]:
    """The well-formed lines; the runner reports the left-out keys as run errors (`write_framelog`)."""
    return parse_log(section)[0]


class ProbeFrame(BaseModel):
    """The frame probe fields the profiles assert on (gf_ProbeFrameText writes every one, every frame)."""

    model_config = ConfigDict(frozen=True, extra="ignore")

    player: int
    ms: int
    lo: int
    uclip: str
    ulen: int
    lframe: int
    lframes: int
    lfid: int
    xf: int
    yf: int
    orders: int
    pitch: int
    aim: int
    action: int
    fwd: int


def probe_frames(section: BankSection, player: int) -> tuple[list[ProbeFrame], list[str]]:
    """The player's frames in bank order, and the keys of rows that lack a field (each one an error)."""
    frames: list[ProbeFrame] = []
    broken: list[str] = []
    for record in parse_section(section):
        if record["player"] != player:
            continue
        try:
            frames.append(ProbeFrame.model_validate(record))
        except ValidationError as exc:
            broken.append(f"{record['key']}: {exc.error_count()} bad fields")
    return frames, broken


def _known_ms(item: LogRecord) -> int:
    """The ms of a parsed line: `parse_log` leaves out every line without one."""
    ms = _ms(item)
    if ms is None:
        raise UnparsedLine(str(item["key"]))
    return ms


class UnparsedLine(ValueError):
    def __init__(self, key: str) -> None:
        super().__init__(f"log line {key} has no ms: pass lines through parse_log first")


def frame_order(item: LogRecord) -> tuple[int, int, int]:
    return int(item["player"]), _seq(item), _known_ms(item)


def event_order(item: LogRecord) -> tuple[int, int, int]:
    return int(item["player"]), _known_ms(item), _seq(item)


def _write_tsv(path: Path, records: list[LogRecord], fields: tuple[str, ...]) -> None:
    columns = ("player", *fields)
    lines = ["\t".join(columns)]
    # A field the row lacks is an empty cell in the dump.
    lines.extend("\t".join(str(record.get(name, "")) for name in columns) for record in records)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, records: list[LogRecord]) -> None:
    lines = [json.dumps(record, sort_keys=True) for record in records]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _center_index(config: dict[str, str]) -> int | None:
    for index in range(ATTACHMENT_LIMIT):
        name = config.get(f"a{index}")
        if name is not None and "Center" in name:
            return index
    return None


def _attachment_points(record: LogRecord) -> list[tuple[int, tuple[float, float, float]]]:
    points: list[tuple[int, tuple[float, float, float]]] = []
    for index in range(ATTACHMENT_LIMIT):
        value = record.get(f"a{index}")
        if not isinstance(value, str):
            continue
        point = _point(value)
        if point is not None:
            points.append((index, point))
    return points


def _frame_anomalies(row: LogRecord, previous: LogRecord, counts: Counter[str]) -> None:
    """Frame advance and wrap of each clip slot; a slot without a clip (no frame count) is left out."""
    for slot in ("u", "l"):
        frames = log_int(row, f"{slot}frames")
        frame = log_int(row, f"{slot}frame")
        old = log_int(previous, f"{slot}frame")
        if frames is None or frame is None or old is None:
            counts["missing_frame_fields"] += 1
            continue
        # The probe writes -1 for a slot that plays no clip.
        if frames <= 0 or frame < 0 or old < 0:
            continue
        if frame == old:
            continue
        if frame > old:
            counts["frame_advance"] += 1
        else:
            counts["frame_wrap"] += 1


def _attachment_anomalies(previous: LogRecord, row: LogRecord, move: float, center: int | None) -> list[str]:
    """Slide: the body moved, its attachments did not. Spike: one attachment far from the centre one."""
    found: list[str] = []
    previous_points = dict(_attachment_points(previous))
    current_points = dict(_attachment_points(row))
    shared = sorted(set(previous_points) & set(current_points))
    if shared:
        attachment_delta = max(_distance(previous_points[index], current_points[index]) for index in shared)
        if move >= SLIDE_DISTANCE and attachment_delta < SLIDE_ATTACHMENT_DELTA:
            found.append("slide")
    if center is not None and center in current_points:
        far = (
            index != center and _distance(current_points[center], point) > SPIKE_DISTANCE
            for index, point in current_points.items()
        )
        if any(far):
            found.append("spike")
    return found


def _pair_anomalies(previous: LogRecord, row: LogRecord, center: int | None, counts: Counter[str]) -> None:
    """Count what is wrong between two neighbouring frames of one player."""
    delta_ms = _known_ms(row) - _known_ms(previous)
    if delta_ms < 0:
        counts["clock"] += 1
    if delta_ms > GAP_MS:
        counts["gap"] += 1
    x, y = log_int(row, "x"), log_int(row, "y")
    old_x, old_y = log_int(previous, "x"), log_int(previous, "y")
    if x is None or y is None or old_x is None or old_y is None:
        counts["missing_position"] += 1
    else:
        move = hypot(x - old_x, y - old_y)
        if move > TELEPORT_DISTANCE:
            counts["teleport"] += 1
        counts.update(_attachment_anomalies(previous, row, move, center))
    _frame_anomalies(row, previous, counts)
    for slot in ("uq", "lq"):
        if row.get(slot) == "fail" and previous.get(slot) != "fail":
            counts["metrics"] += 1


def analyze(
    records: list[LogRecord],
    events: list[LogRecord],
    config: dict[str, str],
) -> dict[str, int]:
    counts: Counter[str] = Counter()
    center = _center_index(config)
    per_player: dict[int, list[LogRecord]] = {}
    for record in records:
        per_player.setdefault(int(record["player"]), []).append(record)
    for player, rows in per_player.items():
        rows.sort(key=frame_order)
        for previous, row in itertools.pairwise(rows):
            _pair_anomalies(previous, row, center, counts)
        # Each player in per_player has a row; every row has an ms (parse_log).
        span_s = max((_known_ms(rows[-1]) - _known_ms(rows[0])) / 1000.0, MIN_SPAN_S)
        player_events = [item for item in events if int(item["player"]) == player]
        if len(player_events) / span_s > CHURN_PER_S:
            counts["churn"] += 1
    return dict(sorted(counts.items()))


def _summary(
    records: list[LogRecord],
    events: list[LogRecord],
    config: dict[str, str],
    anomalies: dict[str, int],
) -> str:
    lines = [f"{name}={config.get(name, MISSING)}" for name in ("hero", "model", "upper", "lower")]
    lines.extend(f"a{index}={config[f'a{index}']}" for index in range(ATTACHMENT_LIMIT) if config.get(f"a{index}"))
    for player in sorted({int(item["player"]) for item in records}):
        rows = sorted((item for item in records if int(item["player"]) == player), key=frame_order)
        lines.append(f"player={player}")
        lines.extend(_player_lines(rows, [item for item in events if int(item["player"]) == player]))
    lines.append(f"anomalies={anomalies}")
    return "\n".join(lines) + "\n"


def _tally(rows: list[LogRecord], name: str) -> dict[str, int]:
    """How often each value of a field shows; a row without the field counts as MISSING."""
    return dict(sorted(Counter(str(row.get(name, MISSING)) for row in rows).items()))


def _player_lines(rows: list[LogRecord], events: list[LogRecord]) -> list[str]:
    span_ms = _known_ms(rows[-1]) - _known_ms(rows[0])
    lines = [f"  rows={len(rows)} span_ms={span_ms}"]
    if span_ms > 0:
        lines.append(f"  sample_hz={len(rows) / (span_ms / 1000.0):.2f}")
    lines.append(f"  upper_states={_tally(rows, 'up')}")
    lines.append(f"  lower_states={_tally(rows, 'lo')}")
    lines.append(f"  upper_query={_tally(rows, 'uq')}")
    lines.append(f"  lower_query={_tally(rows, 'lq')}")
    lines.append(f"  events={_tally(events, 'kind')}")
    first, last = rows[0].get("lframe", MISSING), rows[-1].get("lframe", MISSING)
    lines.append(f"  lower_frame_first={first} lower_frame_last={last}")
    return lines


def write_framelog(run_dir: Path, data: BankData) -> list[str]:
    """Write the dump files; give the keys `parse_log` left out (the runner makes each a run error)."""
    frames, bad_frames = parse_log(data.get("frames", {}))
    events, bad_events = parse_log(data.get("events", {}))
    frames.sort(key=frame_order)
    events.sort(key=event_order)
    config = {str(key): str(value) for key, value in data.get("config", {}).items()}
    anomalies = analyze(frames, events, config)
    if frames:
        _write_tsv(run_dir / "framelog.tsv", frames, FRAME_FIELDS)
        _write_jsonl(run_dir / "framelog.jsonl", frames)
    if events:
        _write_tsv(run_dir / "frameevents.tsv", events, EVENT_FIELDS)
        _write_jsonl(run_dir / "frameevents.jsonl", events)
    if frames or events:
        (run_dir / "frameprobe.txt").write_text(
            _summary(frames, events, config, anomalies),
            encoding="utf-8",
        )
    return bad_frames + bad_events
