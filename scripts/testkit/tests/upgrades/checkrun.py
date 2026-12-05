"""What the host tests of the upgrades checks share: a run of one check on
made bank rows, the names of what failed, and the rows a correct game banks
for the reads every group uses (gf_UgState)."""

from __future__ import annotations

import contextlib
import io
import unittest
from collections.abc import Callable

from pydantic import Field

from records import Frozen
from testkit.bank import BankData, BankSection, BankValue
from testkit.checks import Checks
from testkit.profiles.upgrades.upgrades_base import (
    ROW_AMMO,
    ROW_ARMOR,
    ROW_BLAST,
    ROW_BURN,
    ROW_ENERGY,
    ROW_STUN,
    STATE_KEYS,
    ranks_word,
)

Check = Callable[[Checks], None]


def run(check: Check, data: BankData) -> Checks:
    """One check on the sections of a bank. What it prints is dropped."""
    checks = Checks(data)
    with contextlib.redirect_stdout(io.StringIO()):
        check(checks)
    return checks


def run_section(check: Check, name: str, rows: BankSection) -> Checks:
    return run(check, {name: rows})


def failed(checks: Checks) -> list[str]:
    return [f"{row.tag}{row.key}" for row in checks.results if row.status == "FAIL"]


def tagged(rows: BankData, /, **values: BankValue) -> BankSection:
    """One bank section: the rows of each tag as `tag + key`, and the values with no tag."""
    out: BankSection = dict(values)
    for tag, row in rows.items():
        out.update({tag + key: value for key, value in row.items()})
    return out


class NotText(AssertionError):
    def __init__(self, key: str, value: BankValue) -> None:
        super().__init__(f"{key} is no text: {value!r}")


def text_of(rows: BankSection, key: str) -> str:
    """A text value of the rows; any other value fails."""
    value = rows[key]
    if not isinstance(value, str):
        raise NotText(key, value)
    return value


class State(Frozen):
    """One gf_UgState row of a correct game. `ranks`: rank by row, a row not in it has none.
    `on`: the ranks that act; None: all of them (Tosh)."""

    ranks: dict[int, int] = Field(default_factory=dict)
    on: dict[int, int] | None = None
    minerals: int = 100
    vespene: int = 100
    level: int = 1
    last: int = 0
    buys: int = 0

    def row(self) -> BankSection:
        on = self.ranks if self.on is None else self.on
        row: BankSection = {
            "Minerals": self.minerals,
            "Vespene": self.vespene,
            "Level": self.level,
            "Ranks": ranks_word(self.ranks),
            "RanksOn": ranks_word(on),
            "TechArmor": on.get(ROW_ARMOR, 0),
            "TechEnergy": on.get(ROW_ENERGY, 0),
            "TechAmmo": on.get(ROW_AMMO, 0),
            "TechStun": on.get(ROW_STUN, 0),
            "TechBlast": on.get(ROW_BLAST, 0),
            "TechBurn": on.get(ROW_BURN, 0),
            "Last": self.last,
            "Buys": self.buys,
            "TechMissing": 0,
        }
        if set(row) != set(STATE_KEYS):
            raise AssertionError(set(row) ^ set(STATE_KEYS))
        return row


class SectionCase(unittest.TestCase):
    """A scenario's check against its section. A subclass names both and gives the correct rows."""

    section = ""

    def check(self, checks: Checks) -> None:
        raise NotImplementedError

    def rows(self) -> BankSection:
        raise NotImplementedError

    def fails(self, **edits: BankValue) -> list[str]:
        """What fails with the correct rows and these values in their place."""
        rows = self.rows()
        rows.update(edits)
        return failed(run_section(self.check, self.section, rows))

    def passes(self, least: int) -> None:
        """The correct rows pass with at least `least` results; no rows fail."""
        checks = run_section(self.check, self.section, self.rows())
        self.assertEqual(failed(checks), [])
        self.assertGreaterEqual(len(checks.results), least)
        self.assertGreater(run_section(self.check, self.section, {}).failures, 0)
