"""What the host tests of the upgrades checks share: a run of one check on
made bank rows, the names of what failed, and the rows a correct game banks
for the reads every group uses (gf_UgState)."""

from __future__ import annotations

import contextlib
import io
import unittest

from testkit.checks import Checks
from testkit.profiles.upgrades.upgrades_base import (ROW_AMMO, ROW_ARMOR, ROW_BLAST, ROW_BURN, ROW_ENERGY, ROW_STUN,
                                                     STATE_KEYS, ranks_word)


def run(check, data: dict) -> Checks:
    """One check on the sections of a bank. What it prints is dropped."""
    checks = Checks(data)
    with contextlib.redirect_stdout(io.StringIO()):
        check(checks)
    return checks


def run_section(check, name: str, rows: dict) -> Checks:
    return run(check, {name: rows})


def failed(checks: Checks) -> list[str]:
    return [f"{row['tag']}{row['key']}" for row in checks.results if row["status"] == "FAIL"]


def tagged(rows: dict[str, dict], /, **values) -> dict:
    """One bank section: the rows of each tag as `tag + key`, and the values with no tag."""
    out = dict(values)
    for tag, row in rows.items():
        out.update({tag + key: value for key, value in row.items()})
    return out


def state(ranks: dict[int, int] | None = None, on: dict[int, int] | None = None, minerals: int = 100,
          vespene: int = 100, level: int = 1, last: int = 0, buys: int = 0) -> dict:
    """One gf_UgState row of a correct game. `on`: the ranks that act (all of them on Tosh)."""
    ranks = ranks or {}
    on = ranks if on is None else on
    row = {
        "Minerals": minerals, "Vespene": vespene, "Level": level,
        "Ranks": ranks_word(ranks), "RanksOn": ranks_word(on),
        "TechArmor": on.get(ROW_ARMOR, 0), "TechEnergy": on.get(ROW_ENERGY, 0), "TechAmmo": on.get(ROW_AMMO, 0),
        "TechStun": on.get(ROW_STUN, 0), "TechBlast": on.get(ROW_BLAST, 0), "TechBurn": on.get(ROW_BURN, 0),
        "Last": last, "Buys": buys, "TechMissing": 0,
    }
    if set(row) != set(STATE_KEYS):
        raise AssertionError(set(row) ^ set(STATE_KEYS))
    return row


class SectionCase(unittest.TestCase):
    """A scenario's check against its section. A subclass names both and gives the correct rows."""

    section = ""

    def check(self, checks) -> None:
        raise NotImplementedError

    def rows(self) -> dict:
        raise NotImplementedError

    def fails(self, **edits) -> list[str]:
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
