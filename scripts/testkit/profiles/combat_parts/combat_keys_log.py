"""Checks of the two input logs in combat group `keys`, section `key_combo`.

SPEC-POINT-AND-CLICK 5.8b. The game's edge log is
`systems/recorders/move_log_keys` of the shipped map. The host key log is
`testkit/host_keys.py`; it runs for the time of the host's sequence. Both
must show the sequence, edge for edge.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from testkit import host_keys
from testkit.bank import BankSection, BankValue
from testkit.checks import Checks
from testkit.profiles.bank_checks import _report

from .combat_keys_real import SECTION, SEQUENCE, Step, step_edge
from .combat_keys_stuck import entry_fields

# Name of the four keys in the game's edge log, by the host's key name.
GAME_NAMES = {"w": "W", "s": "S", "a": "A", "d": "D"}
# The game's key codes (c_keyW ... in the stock natives.galaxy): the any-key
# trigger names a key `k<code>`.
GAME_CODES = {"w": 35, "s": 31, "a": 13, "d": 16, "m": 25}
# Bits of S and D in the `raw` and `keys` fields of a recorder entry.
SD_BITS = "10"
# Least travel in the mark's window with two keys down. A walk: about 1.5.
MARK_TRAVEL = 0.5
# Least entries of the mark: the entry, 160 rows before, one `edges` entry.
MARK_ENTRIES = 162

_EDGE = re.compile(r"^\d+([du])([A-Z]\d?|k\d+)$")
# Taps of one key in a row: n downs and n ups with no other edge between.
_TAPS = re.compile(r"^\d+r(k\d+)\*(\d+)from\d+$")
# A decimal number as the recorder writes it.
_NUMBER = re.compile(r"-?\d+(\.\d+)?")
# X error lines shown in a host log finding.
SHOW_X_ERRORS = 4


def edge_counts(text: BankValue | None) -> dict[str, int]:
    """Edges of the game's log by name: dW, uW, dk35, uk35, dB1, ...; none without log text."""
    found: dict[str, int] = {}
    if not isinstance(text, str):
        return found
    for token in text.split():
        match = _EDGE.match(token)
        if match:
            name = match.group(1) + match.group(2)
            found[name] = found.get(name, 0) + 1
            continue
        match = _TAPS.match(token)
        if match:
            for edge in "du":
                found[edge + match.group(1)] = found.get(edge + match.group(1), 0) + int(match.group(2))
    return found


def _step_names(step: Step) -> list[str]:
    """The game log names of one step: d or u, then the key or button."""
    match step:
        case ("down" | "up" as op, str() as key):
            names = [f"{op[0]}k{GAME_CODES[key]}"]
            if key in GAME_NAMES:
                names.append(op[0] + GAME_NAMES[key])
            return names
        case ("press" | "release" as op, int() as number):
            return [("d" if op == "press" else "u") + f"B{number}"]
    return []


def sent_counts(steps: Sequence[Step] = SEQUENCE) -> dict[str, int]:
    """The edges the game's log must hold for the host's sequence."""
    want: dict[str, int] = {}
    for step in steps:
        for name in _step_names(step):
            want[name] = want.get(name, 0) + 1
    return want


def sent_host_counts(steps: Sequence[Step] = SEQUENCE) -> dict[str, list[int]]:
    """[downs, ups] the host key log must hold, by its own names."""
    want: dict[str, list[int]] = {}
    for step in steps:
        match step_edge(step):
            case ("key", str() as key, bool() as down):
                name = key
            case ("button", int() as number, bool() as down):
                name = f"B{number}"
            case _:
                continue
        want.setdefault(name, [0, 0])[0 if down else 1] += 1
    return want


def _pick(counts: dict[str, int], prefix: str) -> dict[str, int]:
    return {name: count for name, count in sorted(counts.items()) if name[1:].startswith(prefix)}


def check_edge_log(checks: Checks) -> None:
    values = checks.data.get(SECTION, {})
    text = values.get("moveEdges")
    print(f"{SECTION} raw game edge log (game ms, d or u, name): {text}")
    print(f"{SECTION} raw mark entry: {values.get('markText')}")
    got = edge_counts(text)
    want = sent_counts()

    # The game got every edge the host sent, by each of its three triggers.
    four = {name: count for name, count in sorted(got.items()) if name[1:] in GAME_NAMES.values()}
    four_want = {name: count for name, count in sorted(want.items()) if name[1:] in GAME_NAMES.values()}
    _report(checks, f"{SECTION} edge log: four keys as sent", four == four_want, f"seen={four} sent={four_want}")
    any_want = _pick(want, "k")
    any_got = {name: count for name, count in _pick(got, "k").items() if name in any_want}
    _report(
        checks, f"{SECTION} edge log: any-key edges as sent", any_got == any_want, f"seen={any_got} sent={any_want}"
    )
    _report(
        checks,
        f"{SECTION} edge log: button edges as sent",
        _pick(got, "B") == _pick(want, "B"),
        f"seen={_pick(got, 'B')} sent={_pick(want, 'B')}",
    )
    # Negative: no key the host did not send.
    other = {name: count for name, count in _pick(got, "k").items() if name not in any_want}
    _report(checks, f"{SECTION} edge log: no key the host did not send", bool(text) and not other, f"seen={other}")

    _check_mark(checks, values)


def _rise(checks: Checks, key: str) -> float | None:
    """key1 - key0 of the section; None if either is missing."""
    counts = checks.nums(SECTION, [("", key + "0"), ("", key + "1")])
    return None if counts is None else counts[1] - counts[0]


def _check_mark(checks: Checks, values: BankSection) -> None:
    """The real M with S and D down: one mark, with the keys, the travel,
    the 10 s of rows before and the edges."""
    marks = _rise(checks, "marks")
    _report(checks, f"{SECTION} one mark by the real M", marks == 1, f"got={marks} want=1")
    fields = entry_fields(values.get("markText"))
    held = (fields.get("raw"), fields.get("keys"))
    _report(
        checks,
        f"{SECTION} mark has S and D down",
        held == (SD_BITS, SD_BITS),
        f"raw={held[0]} keys={held[1]} want={SD_BITS}",
    )
    text = fields.get("travel")
    travel = float(text) if text is not None and _NUMBER.fullmatch(text) else None
    _report(
        checks,
        f"{SECTION} mark has the travel",
        travel is not None and travel >= MARK_TRAVEL,
        f"travel={travel} least={MARK_TRAVEL}",
    )
    entries = _rise(checks, "seq")
    _report(
        checks,
        f"{SECTION} mark wrote its rows and edges",
        entries is not None and entries >= MARK_ENTRIES,
        f"entries={entries} least={MARK_ENTRIES}",
    )


def check_host_log(lines: list[str], steps: Sequence[Step] = SEQUENCE, section: str = SECTION) -> list[str]:
    """Findings of the host key log of a sequence; none when it shows it."""
    errors: list[str] = []
    got = host_keys.counts(lines)
    want = sent_host_counts(steps)
    seen_text, sent_text = dict(sorted(got.items())), dict(sorted(want.items()))
    print(f"{section} raw host key log [downs, ups]: seen={seen_text} sent={sent_text}")
    focus = host_keys.focus_changes(lines)
    print(f"{section} raw host focus changes (ms, window, game): {focus}")
    if not any(game for _ms, _window, game in focus):
        errors.append(f"{section} host log: the game window never had the focus: changes={focus}")
    # The X server held every key and button the host sent, none else.
    if got != want:
        errors.append(f"{section} host log: key and button edges as sent: seen={seen_text} sent={sent_text}")
    left = [change for change in focus if not change[2]]
    if left:
        errors.append(f"{section} host log: the focus left the game window: {left}")
    x_errors = [line for line in lines if " xerror " in line]
    if x_errors:
        errors.append(f"{section} host log: X errors: {x_errors[:SHOW_X_ERRORS]}")
    return errors
