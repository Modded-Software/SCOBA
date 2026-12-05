"""Progression checks, group `wallet`.

Minerals and gas in the hero save (R-PROG-54, R-PROG-55). Engine state: the
player's minerals and gas. The `File` keys are what the save bank held,
read back in the game. Script state: whether the wallet came from a save,
whether it differs from what the save knows, the write and load counts.

Not proven here: that the file is on disk in the next game. That is the
operator's check across two games.
Harness: testkit/galaxy/progress/progress_wallet.galaxy.
"""

from __future__ import annotations

from testkit.checks import Change, Checks

from .progress_base import Scope
from .progress_base import report as _ok
from .progress_base import step as _step

START = (100, 100)  # c_WALLET_START_MINERALS, c_WALLET_START_VESPENE
SAVED = (250, 75)  # c_PGW_SAVED_MINERALS, c_PGW_SAVED_VESPENE
SPENT = (300, 75)  # c_PGW_SPENT_MINERALS, c_PGW_SAVED_VESPENE
OTHER = (5, 5)  # c_PGW_OTHER: no start value and no saved one
BELOW = (-50, -1)  # the edited file of wallet_old
RAW_KEYS = (
    "Minerals",
    "Vespene",
    "FromSave",
    "Changed",
    "Writes",
    "Loads",
    "FileThere",
    "FileHasKeys",
    "FileMinerals",
    "FileVespene",
)


def _raw(checks: Checks, s: str, rows: tuple[str, ...]) -> None:
    for t in rows:
        print(f"{s} raw {t}: " + " ".join(f"{key}={checks.value(s, t, key)}" for key in RAW_KEYS))


def _wallet(checks: Checks, s: str, t: str, want: tuple[int, int], name: str) -> None:
    """The player's minerals and gas at one row. A missing row fails."""
    got = (checks.num(s, t, "Minerals"), checks.num(s, t, "Vespene"))
    _ok(checks, s, name, got == want, f"{t} wallet={got} want={want}")


def _file(checks: Checks, s: str, t: str, want: tuple[int, int], name: str) -> None:
    """The save file holds a wallet, and it is this one."""
    got = (checks.num(s, t, "FileMinerals"), checks.num(s, t, "FileVespene"))
    ok = checks.value(s, t, "FileThere") is True and checks.value(s, t, "FileHasKeys") is True and got == want
    _ok(
        checks,
        s,
        name,
        ok,
        f"{t} file={got} want={want} there={checks.value(s, t, 'FileThere')} keys={checks.value(s, t, 'FileHasKeys')}",
    )


def _writes(before: str, after: str) -> Change:
    return Change(key="Writes", before=before, after=after)


def check_wallet_write(checks: Checks) -> None:
    """R-PROG-54: the wallet is in each write, and a wallet change is progress for the periodic write."""
    s = "wallet_write"
    at = Scope(checks=checks, s=s)
    _raw(checks, s, ("t0", "changed", "written", "idle", "spent", "flushed"))
    _wallet(checks, s, "t0", START, "the start wallet")
    checks.false(s, "t0", "FileThere")
    checks.false(s, "t0", "Changed")
    _wallet(checks, s, "changed", SAVED, "the wallet was changed")
    checks.true(s, "changed", "Changed")
    # Negative: a wallet change alone is not written at once.
    _step(at, _writes("t0", "changed"), 0, "a wallet change is not written at once")
    checks.false(s, "changed", "FileThere")
    checks.true(s, "", "wrote")
    _step(at, _writes("changed", "written"), 1, "one write")
    _file(checks, s, "written", SAVED, "the write holds the wallet")
    checks.false(s, "written", "Changed")
    # Negative: no change, and the periodic write writes nothing.
    _step(at, _writes("written", "idle"), 0, "no change: the periodic write writes nothing")
    _wallet(checks, s, "spent", SPENT, "the wallet was changed again")
    checks.true(s, "spent", "Changed")
    _file(checks, s, "spent", SAVED, "the file still holds the wallet of the last write")
    _step(at, _writes("spent", "flushed"), 1, "a changed wallet: the periodic write writes")
    _file(checks, s, "flushed", SPENT, "the periodic write holds the new wallet")
    checks.false(s, "flushed", "Changed")


def check_wallet_load(checks: Checks) -> None:
    """R-PROG-54: the saved wallet comes back with the load, and nothing goes over it."""
    s = "wallet_load"
    at = Scope(checks=checks, s=s)
    _raw(checks, s, ("saved", "early", "back", "kept"))
    _file(checks, s, "saved", SAVED, "a save with a wallet")
    # Negative (R-PROG-55): before the load, the new game's wallet is not written over the save.
    _wallet(checks, s, "early", OTHER, "a new game's wallet before the load")
    checks.false(s, "", "earlyWrote")
    _step(at, _writes("saved", "early"), 0, "no write before the load")
    _file(checks, s, "early", SAVED, "the save is as it was")
    checks.false(s, "early", "FromSave")
    checks.true(s, "", "loaded")
    _step(at, Change(key="Loads", before="early", after="back"), 1, "one load")
    _wallet(checks, s, "back", SAVED, "the load brings the saved wallet")
    checks.true(s, "back", "FromSave")
    # The loaded wallet is what the save knows: it alone causes no write.
    checks.false(s, "back", "Changed")
    # Negative: the wallet start does not put the start values over a loaded wallet.
    checks.false(s, "", "keptStarted")
    _wallet(checks, s, "kept", SAVED, "the wallet start leaves a loaded wallet")


def check_wallet_old(checks: Checks) -> None:
    """R-PROG-55: the start wallet with an old save or no save; below 0 becomes 0; no wallet for an unplayed seat."""
    s = "wallet_old"
    _raw(checks, s, ("old", "oldBack", "oldStart", "oldIdle", "below", "belowBack", "none", "noneStart"))
    print(
        f"{s} raw: "
        + " ".join(
            f"{key}={checks.value(s, '', key)}"
            for key in (
                "oldLoaded",
                "oldLevel",
                "oldStarted",
                "belowLoaded",
                "noneLoaded",
                "noneStarted",
                "seat3Played",
                "seat3Before",
                "seat3Started",
                "seat3After",
            )
        )
    )
    # A save from before the wallet was kept: there, without the wallet keys.
    checks.true(s, "old", "FileThere")
    checks.false(s, "old", "FileHasKeys")
    checks.true(s, "", "oldLoaded")
    # The rest of the old save loads.
    checks.eq(s, "", "oldLevel", 4)
    # Negative: the load takes no wallet from a save that has none.
    _wallet(checks, s, "oldBack", OTHER, "an old save changes no wallet")
    checks.false(s, "oldBack", "FromSave")
    checks.true(s, "", "oldStarted")
    _wallet(checks, s, "oldStart", START, "an old save: the start wallet")
    checks.false(s, "oldStart", "Changed")
    # Negative: the start values alone are no new progress.
    _step(Scope(checks=checks, s=s), _writes("oldStart", "oldIdle"), 0, "the start wallet causes no write")
    # A file a person edited: below 0 becomes 0.
    got = (checks.num(s, "below", "FileMinerals"), checks.num(s, "below", "FileVespene"))
    _ok(checks, s, "the edited file holds values below 0", got == BELOW, f"file={got} want={BELOW}")
    checks.true(s, "", "belowLoaded")
    _wallet(checks, s, "belowBack", (0, 0), "below 0 becomes 0")
    checks.true(s, "belowBack", "FromSave")
    # No save: nothing loads, the wallet is the start one.
    checks.false(s, "none", "FileThere")
    checks.false(s, "", "noneLoaded")
    _wallet(checks, s, "none", OTHER, "no save changes no wallet")
    checks.false(s, "none", "FromSave")
    checks.true(s, "", "noneStarted")
    _wallet(checks, s, "noneStart", START, "no save: the start wallet")
    # Negative: a seat nobody plays gets no wallet.
    checks.false(s, "", "seat3Played")
    checks.false(s, "", "seat3Started")
    before, after = checks.num(s, "", "seat3Before"), checks.num(s, "", "seat3After")
    _ok(
        checks,
        s,
        "an unplayed seat's minerals stay",
        before is not None and after == before,
        f"before={before} after={after}",
    )


def check_wallet(checks: Checks) -> None:
    check_wallet_write(checks)
    check_wallet_load(checks)
    check_wallet_old(checks)
