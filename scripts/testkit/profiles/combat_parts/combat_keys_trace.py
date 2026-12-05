"""The trace checks of section `key_combo` (combat_keys_real.py plays the keys).

The harness (galaxy/combat/combat_keys_real.galaxy) writes one row each game
loop. The checks read those rows: the host clock and the game clock are not
compared.
"""

from __future__ import annotations

import math

from pydantic import BaseModel, ConfigDict

from testkit.bank import BankSection
from testkit.checks import Checks
from testkit.profiles.bank_checks import _report

from .combat_keys_real import (
    KEYS,
    LEFT_BUTTON,
    MIDDLE_BUTTON,
    RIGHT_BUTTON,
    SD,
    SECTION,
    SEQUENCE,
    WA,
    sent_buttons,
    sent_edges,
)

# Rows after a key edge that are not judged: the hero turns and speeds up.
GRACE = 4
# Rows in a row that make a finding: 0.25 game seconds.
RUN = 4
# Least travel of one game loop of a walking hero. A walk is about 0.19.
STALL_STEP = 0.03
# Most degrees between the travel of one loop and the heading of the keys.
OFF_DEG = 30.0
# Most degrees between the mean travel of a pair and its heading.
MEAN_DEG = 20.0
# Least judged rows of each pair: about 2.5 game seconds of the 4 holds.
PAIR_ROWS = 40
# Least camera turn with keys down, degrees, summed over the rows.
TURNED_DEG = 40
# Least rows in aim with a key down.
AIM_ROWS = 4
# Rows shown after the first row of a finding.
SHOW_AFTER = 8
# Columns of a trace row.
ROW_FIELDS = 8
# Raw rows shown of a failed follow check.
SHOW_FIRST = 6

# (keys, script keys, flags, aim, move order, x100, y100, yaw)
type Row = tuple[int, int, int, int, int, int, int, int]


def trace_rows(values: BankSection) -> list[Row]:
    """Rows (keys, script keys, flags, aim, move order, x100, y100, yaw). A
    missing chunk adds no rows; the row count check shows it."""
    rows: list[Row] = []
    chunks = values.get("chunks")
    if not isinstance(chunks, int):
        return rows
    for index in range(chunks):
        text = values.get(f"trace{index}")
        if not isinstance(text, str):
            continue
        for item in text.split(";"):
            fields = item.split()
            if len(fields) == ROW_FIELDS:
                keys, script, flags, aim, order, x100, y100, yaw = (int(field) for field in fields)
                rows.append((keys, script, flags, aim, order, x100, y100, yaw))
    return rows


def key_heading(bits: int) -> float | None:
    """Degrees left of the camera yaw the keys ask for; None with no heading."""
    forward = (bits & 1) - ((bits >> 1) & 1)
    left = ((bits >> 2) & 1) - ((bits >> 3) & 1)
    if forward == 0 and left == 0:
        return None
    return math.degrees(math.atan2(left, forward))


def _angle_off(a: float, b: float) -> float:
    return abs((a - b + 180.0) % 360.0 - 180.0)


def _longest(marks: list[bool]) -> tuple[int, int]:
    """(length, first index) of the longest run of marked rows."""
    best = (0, -1)
    run = 0
    for index, mark in enumerate(marks):
        run = run + 1 if mark else 0
        if run > best[0]:
            best = (run, index - run + 1)
    return best


class Trace(BaseModel):
    """What the trace rows show."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rows: int
    script: list[int]  # rows where the script key state differs from the keys
    flags: list[int]  # rows where the direction flags differ from the keys
    stall: tuple[int, int]  # longest run of stalled rows: (length, first)
    off: tuple[int, int]  # longest run of rows off the heading: (length, first)
    travel: dict[int, list[float]]  # per key bits: summed (forward, left)
    judged: dict[int, int]  # per key bits: judged rows
    turned: int  # camera degrees with a key down
    aim_rows: int  # rows in aim with a key down


def analyse(rows: list[Row]) -> Trace:
    """What the rows show. Travel is judged against the keys the game saw."""
    count = len(rows)
    stall = [False] * count
    off = [False] * count
    travel: dict[int, list[float]] = {}
    judged: dict[int, int] = {}
    turned = 0
    aim_rows = 0
    for index in range(1, count):
        keys, _script, _flags, aim, _order, x100, y100, yaw = rows[index]
        before = rows[index - 1]
        if keys != 0:
            turned += round(_angle_off(yaw, before[7]))
            aim_rows += 1 if aim else 0
        want = key_heading(keys)
        settled = index >= GRACE and all(rows[index - back][0] == keys for back in range(1, GRACE + 1))
        if want is None or not settled:
            continue
        dx = (x100 - before[5]) / 100.0
        dy = (y100 - before[6]) / 100.0
        rad = math.radians(yaw)
        forward = dx * math.cos(rad) + dy * math.sin(rad)
        left = -dx * math.sin(rad) + dy * math.cos(rad)
        judged[keys] = judged.get(keys, 0) + 1
        total = travel.setdefault(keys, [0.0, 0.0])
        total[0] += forward
        total[1] += left
        if math.hypot(dx, dy) < STALL_STEP:
            stall[index] = True
        elif _angle_off(math.degrees(math.atan2(left, forward)), want) > OFF_DEG:
            off[index] = True
    return Trace(
        rows=count,
        script=[index for index, row in enumerate(rows) if row[1] != row[0]],
        flags=[index for index, row in enumerate(rows) if row[2] != row[0]],
        stall=_longest(stall),
        off=_longest(off),
        travel=travel,
        judged=judged,
        turned=turned,
        aim_rows=aim_rows,
    )


def _show(rows: list[Row], first: int, name: str) -> None:
    """Raw rows around a finding, so a failure shows what the engine did."""
    if first < 0:
        return
    start = max(0, first - GRACE)
    for index in range(start, min(len(rows), first + SHOW_AFTER)):
        keys, script, flags, aim, order, x100, y100, yaw = rows[index]
        print(
            f"{SECTION} raw {name} row {index}: keys={keys} script={script} flags={flags} aim={aim}"
            f" order={order} x100={x100} y100={y100} yaw={yaw}"
        )


def _pair_travel(checks: Checks, got: Trace, name: str, bits: int) -> None:
    want = key_heading(bits)
    rows = got.judged.get(bits, 0)
    forward, left = got.travel.get(bits, [0.0, 0.0])
    heading = math.degrees(math.atan2(left, forward)) if rows else None
    _report(checks, f"{SECTION} {name} held together", rows >= PAIR_ROWS, f"rows={rows} least={PAIR_ROWS}")
    ok = (
        heading is not None
        and want is not None
        and _angle_off(heading, want) <= MEAN_DEG
        and math.hypot(forward, left) >= rows * STALL_STEP
    )
    detail = (
        "no rows" if heading is None else f"forward={forward:.1f} left={left:.1f} heading={heading:.0f} want={want:.0f}"
    )
    _report(checks, f"{SECTION} {name} travels on the heading of both keys", ok, detail)


def _combo_edges(checks: Checks, values: BankSection) -> None:
    """The keys the game saw are the keys the host sent: none more, none less."""
    downs, ups = sent_edges()
    seen_downs = [values.get(f"downs{index}") for index in range(len(KEYS))]
    seen_ups = [values.get(f"ups{index}") for index in range(len(KEYS))]
    _report(checks, f"{SECTION} key downs as sent", seen_downs == downs, f"seen={seen_downs} sent={downs}")
    _report(checks, f"{SECTION} key ups as sent", seen_ups == ups, f"seen={seen_ups} sent={ups}")
    checks.eq(SECTION, "", "looseUps", 0)
    checks.eq(SECTION, "", "rawEnd", 0)
    checks.eq(SECTION, "", "scriptEnd", 0)


def _combo_trace(checks: Checks, rows: list[Row], got: Trace) -> None:
    # R-PNC-57: the script holds a key down for as long as it is down.
    for bad, key, name in (
        (got.script, "script", "script key state follows the keys"),
        (got.flags, "flags", "direction flags follow the keys"),
    ):
        _report(checks, f"{SECTION} {name}", not bad, f"rows off={len(bad)} first={bad[:SHOW_FIRST]}")
        _show(rows, bad[0] if bad else -1, key)
    _pair_travel(checks, got, "W+A", WA)
    _pair_travel(checks, got, "S+D", SD)
    for (length, first), key, name in (
        (got.stall, "stall", "no stall with a key down"),
        (got.off, "off", "no stretch off the heading of the keys"),
    ):
        _report(checks, f"{SECTION} {name}", length < RUN, f"longest={length} at row={first} most={RUN - 1}")
        if length >= RUN:
            _show(rows, first, key)
    # The arrangement: the aim and the camera turn took place.
    _report(
        checks,
        f"{SECTION} aim with a key down",
        got.aim_rows >= AIM_ROWS,
        f"rows={got.aim_rows} least={AIM_ROWS}",
    )
    _report(
        checks,
        f"{SECTION} camera turned with a key down",
        got.turned >= TURNED_DEG,
        f"degrees={got.turned} least={TURNED_DEG}",
    )


def _combo_buttons(checks: Checks) -> None:
    """The clicks took place: the harness counted the buttons the host sent."""
    counts = checks.nums(SECTION, [("", "clicks0"), ("", "clicks1")])
    clicks = None if counts is None else counts[1] - counts[0]
    _report(
        checks, f"{SECTION} mouse buttons as sent", clicks == sent_buttons(), f"seen={clicks} sent={sent_buttons()}"
    )
    sent_by = [
        sum(1 for step in SEQUENCE if step == ("press", button))
        for button in (LEFT_BUTTON, MIDDLE_BUTTON, RIGHT_BUTTON)
    ]
    print(f"{SECTION} raw button downs (left, middle, right): sent={sent_by}")
    checks.raw(SECTION, "", ("btnLeft", "btnMiddle", "btnRight"))


def check_combo(checks: Checks) -> None:
    values = checks.data.get(SECTION, {})
    rows = trace_rows(values)
    got = analyse(rows)
    print(f"{SECTION} raw key edges (game ms, d or u, key index): {values.get('edgeLog')}")
    print(
        f"{SECTION} raw: rows={got.rows} repeats={values.get('repeats')} judged={got.judged}"
        f" turned={got.turned} aimRows={got.aim_rows}"
    )
    checks.true(SECTION, "", "tpsOn")
    checks.true(SECTION, "", "started")
    _report(
        checks,
        f"{SECTION} trace complete",
        got.rows > 0 and got.rows == values.get("rows"),
        f"rows={got.rows} written={values.get('rows')}",
    )
    _combo_edges(checks, values)
    _combo_trace(checks, rows, got)
    _combo_buttons(checks)
    # The stuck recorder of the map (5.8b) heard the same keys: its key
    # state never differed from the script's, and the hero never stood.
    for key, name in (
        ("keyOffs", "recorder key state follows the real keys"),
        ("stucks", "no stuck entry with the keys down"),
    ):
        first = values.get(key + "0")
        last = values.get(key + "1")
        _report(checks, f"{SECTION} {name}", first is not None and last == first, f"before={first} after={last}")
    checks.false(SECTION, "cend", "MoveOrder")
    checks.false(SECTION, "", "tpsAfter")
