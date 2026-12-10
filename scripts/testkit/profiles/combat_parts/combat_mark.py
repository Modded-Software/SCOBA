"""Group `mark`: the stuck marker, key M (systems/recorders/move_log_mark, operator 2026-12-10).

One mark on open ground, one beside a Sunken Colony. Each must add one
numbered section to bank SCOBAMARKS with the hero's position, the move log
state, a 17-row pathing grid, 16 rays and the units near.
"""

from __future__ import annotations

from testkit.checks import Checks
from testkit.profiles.bank_checks import _report

GRID_ROWS = 17
RAYS = 16


def _one(checks: Checks, section: str) -> None:
    checks.raw(section, "", ["seqBefore", "seq", "pos", "posSource", "heroPos", "ray1000", "units", "blocked"])
    checks.raw(section, "", [f"g{100 + j}" for j in range(GRID_ROWS)])
    checks.true(section, "", "hasSection")
    checks.true(section, "", "hasState")
    checks.eq(section, "", "gridRows", GRID_ROWS)
    checks.eq(section, "", "rays", RAYS)
    pos, hero = checks.text(section, "", "pos"), checks.text(section, "", "heroPos")
    _report(checks, f"{section} mark at the hero", pos is not None and pos == hero, f"mark={pos} hero={hero}")


def check_mark(checks: Checks) -> None:
    _one(checks, "mark_open")
    _one(checks, "mark_sunken")
    seq_open, seq_sunken = checks.whole("mark_open", "", "seq"), checks.whole("mark_sunken", "", "seq")
    ok = seq_open is not None and seq_sunken == seq_open + 1
    _report(checks, "marks are numbered on", ok, f"open={seq_open} sunken={seq_sunken}")
    # The Sunken: listed, and its cells are blocked. Negative: neither on open ground.
    checks.true("mark_sunken", "", "sunkenListed")
    checks.gt("mark_sunken", "", "blocked", 0)
    checks.false("mark_open", "", "sunkenListed")
    # The recorder's shake entry: steady keys + long path + no net travel.
    for section in ("mark_shook", "mark_shook_keys", "mark_shook_walk"):
        checks.raw(section, "", ["last"])
    checks.eq("mark_shook", "", "shooks", 1)
    checks.eq("mark_shook", "", "stucks", 0)
    last = checks.text("mark_shook", "", "last") or ""
    _report(checks, "shake entry carries the net travel", "net=" in last, f"last={last[:80]}")
    # Negative: changing keys and a plain walk write no shake, no stand.
    checks.eq("mark_shook_keys", "", "shooks", 0)
    checks.eq("mark_shook_walk", "", "shooks", 0)
    checks.eq("mark_shook_walk", "", "stucks", 0)
