"""Shared assertion reporting for test profiles."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from .bank import BankData, BankValue
from .frames import FrameCollector

# What a check compares: a bank value, a number a profile worked out, or
# nothing (the key is absent).
Checked = BankValue | None
Status = Literal["PASS", "FAIL"]


def verdict(ok: bool) -> Status:
    return "PASS" if ok else "FAIL"


class CheckResult(BaseModel):
    """One check as summary.json and summary.txt list it."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    section: str
    tag: str
    key: str
    got: Checked
    want: Checked
    status: Status

    def line(self) -> str:
        return f"{self.section} {self.tag} {self.key}: {self.got} / {self.want} {self.status}"


class Change(BaseModel):
    """One key of a section at two tags: `before` and `after`."""

    model_config = ConfigDict(frozen=True)

    key: str
    before: str
    after: str


class Checks:
    def __init__(self, data: BankData) -> None:
        self.data = data
        self.failures = 0
        self.results: list[CheckResult] = []

    def value(self, section: str, tag: str, key: str) -> BankValue | None:
        return self.data.get(section, {}).get(tag + key)

    def num(self, section: str, tag: str, key: str) -> float | None:
        """The value as a number: an int, a fixed, or a flag as 0 or 1; None for text or nothing."""
        got = self.value(section, tag, key)
        if isinstance(got, bool):
            return int(got)
        return got if isinstance(got, (int, float)) else None

    def whole(self, section: str, tag: str, key: str) -> int | None:
        """The value as a whole number: an int, or a flag as 0 or 1; None for a fixed, text or nothing."""
        got = self.value(section, tag, key)
        return int(got) if isinstance(got, (bool, int)) else None

    def nums(self, section: str, reads: Iterable[tuple[str, str]]) -> list[float] | None:
        """The (tag, key) reads as numbers, in order; None when any one is missing or text."""
        out: list[float] = []
        for tag, key in reads:
            got = self.num(section, tag, key)
            if got is None:
                return None
            out.append(got)
        return out

    def text(self, section: str, tag: str, key: str) -> str | None:
        """The value as text; None for a number, a flag, or nothing."""
        got = self.value(section, tag, key)
        return got if isinstance(got, str) else None

    def raw(self, section: str, tag: str, keys: Iterable[str]) -> None:
        """Print banked values as they are, for the run log. No check."""
        values = " ".join(f"{key}={self.value(section, tag, key)}" for key in keys)
        print(f"{section} raw {tag}: {values}" if tag else f"{section} raw {values}")

    def need_text(self, section: str, tag: str, key: str) -> str | None:
        """The value as text; a missing or non-text value records a failed check and gives None."""
        got = self.text(section, tag, key)
        if got is None:
            self.report(section, f"{tag}{key} recorded as text", False, f"got={self.value(section, tag, key)}")
        return got

    def need_num(self, section: str, tag: str, key: str) -> float | None:
        """The value as a number; a missing or text value records a failed check and gives None."""
        got = self.num(section, tag, key)
        if got is None:
            self.report(section, f"{tag}{key} recorded as a number", False, f"got={self.value(section, tag, key)}")
        return got

    def add(self, result: CheckResult) -> None:
        """Record one result; a failed one counts."""
        self.results.append(result)
        if result.status == "FAIL":
            self.failures += 1

    def _record(self, section: str, tag: str, key: str, got: Checked, want: Checked) -> None:
        ok = got is None if want is None else got is not None and got == want
        print(f"{section} {tag} {key}: got={got} want={want} {verdict(ok)}")
        self.add(CheckResult(section=section, tag=tag, key=key, got=got, want=want, status=verdict(ok)))

    def report(self, section: str, name: str, ok: bool, detail: str) -> None:
        """One named result that is not a single banked value: a profile works it out."""
        print(f"{section} {name}: {detail} {verdict(ok)}")
        self.add(CheckResult(section=section, tag="", key=name, got=detail, want="", status=verdict(ok)))

    def named(self, name: str, ok: bool, detail: str) -> None:
        """One result named by itself, with no section: the name is its section."""
        print(f"{name}: {detail} {verdict(ok)}")
        self.add(CheckResult(section=name, tag="", key="", got=detail, want="", status=verdict(ok)))

    def run_errors(self, errors: Iterable[str]) -> None:
        """Errors the run's hooks met: each one a failed result (section `run`)."""
        for error in errors:
            print(f"{error} FAIL")
            self.add(CheckResult(section="run", tag="", key="error", got=error, want="", status="FAIL"))

    def eq(self, section: str, tag: str, key: str, want: Checked) -> None:
        self._record(section, tag, key, self.value(section, tag, key), want)

    def true(self, section: str, tag: str, key: str) -> None:
        self.eq(section, tag, key, True)

    def false(self, section: str, tag: str, key: str) -> None:
        self.eq(section, tag, key, False)

    def gt(self, section: str, tag: str, key: str, floor: float) -> None:
        got = self.num(section, tag, key)
        ok = got is not None and got > floor
        self._bound(section, tag, key, f">{floor}", ok)

    def at_least(self, section: str, tag: str, key: str, floor: float) -> None:
        got = self.num(section, tag, key)
        ok = got is not None and got >= floor
        self._bound(section, tag, key, f">={floor}", ok)

    def at_most(self, section: str, tag: str, key: str, ceiling: float) -> None:
        got = self.num(section, tag, key)
        ok = got is not None and got <= ceiling
        self._bound(section, tag, key, f"<={ceiling}", ok)

    def lt(self, section: str, tag: str, key: str, ceiling: float) -> None:
        got = self.num(section, tag, key)
        ok = got is not None and got < ceiling
        self._bound(section, tag, key, f"<{ceiling}", ok)

    def _bound(self, section: str, tag: str, key: str, want: str, ok: bool) -> None:
        """Record a range check with the raw bank value, so text or nothing shows as itself."""
        raw = self.value(section, tag, key)
        sign = "" if want.startswith(("<", ">")) else "="
        print(f"{section} {tag} {key}: got={raw} want{sign}{want} {verdict(ok)}")
        self.add(CheckResult(section=section, tag=tag, key=key, got=raw, want=want, status=verdict(ok)))

    def displacement(self, section: str, tag_a: str, tag_b: str, minimum: int = 2) -> None:
        """The hero moved at least `minimum` (x + y) between two tags. A missing position fails."""
        ax, ay = self.num(section, tag_a, "HeroX"), self.num(section, tag_a, "HeroY")
        bx, by = self.num(section, tag_b, "HeroX"), self.num(section, tag_b, "HeroY")
        got = None if ax is None or ay is None or bx is None or by is None else abs(bx - ax) + abs(by - ay)
        ok = got is not None and got >= minimum
        tag = f"{tag_a}->{tag_b}"
        print(f"{section} {tag} displacement: got={got} want>={minimum} {verdict(ok)}")
        self.add(
            CheckResult(section=section, tag=tag, key="displacement", got=got, want=f">={minimum}", status=verdict(ok))
        )

    def moved(self, section: str, change: Change, by: float) -> None:
        """The value at `change.after` is the one at `change.before` plus `by`. A missing value fails."""
        self._step(section, change, f"+{by}", lambda d: d == by)

    def rose(self, section: str, change: Change, floor: float) -> None:
        """The value rose by more than `floor` from `change.before` to `change.after`. A missing value fails."""
        self._step(section, change, f"+>{floor}", lambda d: d > floor)

    def _step(self, section: str, change: Change, want_step: str, fits: Callable[[float], bool]) -> None:
        before = self.num(section, change.before, change.key)
        after = self.num(section, change.after, change.key)
        ok = before is not None and after is not None and fits(after - before)
        tag = f"{change.before}->{change.after}"
        raw = self.value(section, change.after, change.key)
        want = f"{change.before}({before}){want_step}"
        print(f"{section} {tag} {change.key}: got={raw} want={want} {verdict(ok)}")
        self.add(CheckResult(section=section, tag=tag, key=change.key, got=raw, want=want, status=verdict(ok)))

    def damage(self, section: str, tag_before: str, tag_after: str) -> None:
        self._fell(section, tag_before, tag_after, "EnemyHp", "damage")

    def between(self, section: str, tag: str, key: str, low: float, high: float) -> None:
        got = self.num(section, tag, key)
        ok = got is not None and low <= got <= high
        self._bound(section, tag, key, f"{low}..{high}", ok)

    def decrease(self, section: str, tag_before: str, tag_after: str, key: str) -> None:
        self._fell(section, tag_before, tag_after, key, "decrease")

    def _fell(self, section: str, tag_before: str, tag_after: str, key: str, want: str) -> None:
        """The value is lower after than before."""
        before = self.num(section, tag_before, key)
        after = self.num(section, tag_after, key)
        ok = before is not None and after is not None and after < before
        tag = f"{tag_before}->{tag_after}"
        raw = self.value(section, tag_after, key)
        print(f"{section} {tag} {key}: before={before} after={raw} want {want} {verdict(ok)}")
        self.add(CheckResult(section=section, tag=tag, key=key, got=raw, want=want, status=verdict(ok)))

    def frame_diff(
        self,
        name: str,
        first: Path,
        second: Path,
        box: tuple[float, float, float, float],
        minimum: int,
    ) -> None:
        got = FrameCollector.difference(first, second, box)
        ok = got >= minimum
        print(f"{name} frameDiff: got={got} want>={minimum} {verdict(ok)}")
        self.add(CheckResult(section=name, tag="", key="frameDiff", got=got, want=f">={minimum}", status=verdict(ok)))
