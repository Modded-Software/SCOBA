"""Upgrades checks, group `save`.

The hero ranks in the hero save (R-UPG-14, R-UPG-15) and the army ranks in
no bank (R-UPG-76). Harness: testkit/galaxy/upgrades/upgrades_save.galaxy.
What is proven: the script's write and load against the bank the engine
holds, and the engine's upgrade levels after a load. That the file is there
in the next game is an operator check.
"""

from __future__ import annotations

from testkit.checks import Checks

from .upgrades_base import (
    COMMANDER,
    HERO_ROWS,
    RANK_SEP,
    ROW_AMMO,
    ROW_ARMOR,
    ROW_DOUBLE_JUMP,
    TAB_ARMY,
    ranks_word,
    state_raw,
    words,
)

SAVED = {ROW_DOUBLE_JUMP: 1, ROW_ARMOR: 3, ROW_AMMO: 2}  # gf_UgsRanks
SAVED_LEVEL = 7
RANK_KEYS = [f"upg{row}" for row in range(len(HERO_ROWS))]
FILE_KEYS = ("FileThere", "FileCommander", "FileRanks", "FileKeys", "Writes", "SaveOther", "ArmyRank")
OTHER_RANK = 4  # the Ammunition key of the other commander's save (gf_UgsRanks)
EDITED_FILE = {ROW_DOUBLE_JUMP: 1, ROW_ARMOR: -3, ROW_AMMO: 99}  # the file a person edited (gf_UgsRanks)
NO_KEY = "-"  # gf_UgsFile: a rank key the file lacks


def _file_word(ranks: dict[int, int]) -> str:
    """FileRanks of a file that holds only the keys of `ranks`."""
    return RANK_SEP.join(str(ranks[row]) if row in ranks else NO_KEY for row in range(len(HERO_ROWS)))


def _file_raw(checks: Checks, s: str, tags: tuple[str, ...]) -> None:
    for tag in tags:
        print(f"{s} raw file {tag}: " + " ".join(f"{key}={checks.value(s, tag, key)}" for key in FILE_KEYS))


def _ranks(checks: Checks, s: str, tag: str, ranks: dict[int, int]) -> None:
    """The ranks, and the engine's level of the two upgrades the scenario uses."""
    checks.eq(s, tag, "Ranks", ranks_word(ranks))
    checks.eq(s, tag, "TechArmor", ranks.get(ROW_ARMOR, 0))
    checks.eq(s, tag, "TechAmmo", ranks.get(ROW_AMMO, 0))
    checks.eq(s, tag, "TechMissing", 0)


def _no_army_key(checks: Checks, s: str, tag: str) -> None:
    """Negative (R-UPG-76): the save holds the nine hero rank keys and no other rank key."""
    keys = [key for key in words(checks, s, tag, "FileKeys") if key.startswith("upg")]
    checks.report(s, f"{tag} rank keys", sorted(keys) == sorted(RANK_KEYS), f"got={sorted(keys)}")


def check_save_ranks(checks: Checks) -> None:
    """R-UPG-14, R-UPG-15: the ranks come back, a bad file gives no bad rank."""
    s = "save_ranks"
    tags = ("saved", "cleared", "back", "edited", "noKeys", "other")
    state_raw(checks, s, tags)
    _file_raw(checks, s, ("saved", "back", "edited", "noKeys", "other"))
    checks.eq(s, "", "armyRow", len(HERO_ROWS))
    checks.eq(s, "", "armyRowTab", TAB_ARMY)
    checks.true(s, "", "wrote")
    _ranks(checks, s, "saved", SAVED)
    checks.true(s, "saved", "FileThere")
    checks.eq(s, "saved", "FileCommander", COMMANDER)
    checks.eq(s, "saved", "FileRanks", ranks_word(SAVED))
    checks.eq(s, "saved", "ArmyRank", 1)
    _no_army_key(checks, s, "saved")
    # The player with nothing.
    _ranks(checks, s, "cleared", {})
    checks.eq(s, "cleared", "Level", 1)
    # The load: the ranks and the engine levels are back. The army rank is not.
    checks.true(s, "back", "Loaded")
    _ranks(checks, s, "back", SAVED)
    checks.eq(s, "back", "Level", SAVED_LEVEL)
    checks.eq(s, "back", "ArmyRank", 0)
    # A rank below 0 is 0; a rank above the row's ranks is the row's ranks.
    # The file holds the edit (a two-digit rank is one word).
    checks.eq(s, "edited", "FileRanks", ranks_word(EDITED_FILE))
    checks.true(s, "edited", "Loaded")
    _ranks(checks, s, "edited", {ROW_DOUBLE_JUMP: 1, ROW_ARMOR: 0, ROW_AMMO: HERO_ROWS[ROW_AMMO][1]})
    # A save with no rank keys: every rank 0, the rest loads.
    checks.true(s, "noKeys", "Loaded")
    checks.eq(s, "noKeys", "FileRanks", _file_word({}))
    _ranks(checks, s, "noKeys", {})
    checks.eq(s, "noKeys", "Level", SAVED_LEVEL)
    checks.eq(s, "noKeys", "SaveOther", checks.value(s, "saved", "SaveOther"))
    # A save of another commander: every rank 0, and it is counted.
    checks.true(s, "other", "Loaded")
    checks.eq(s, "other", "FileRanks", _file_word({ROW_AMMO: OTHER_RANK}))
    _ranks(checks, s, "other", {})
    saved = checks.need_num(s, "saved", "SaveOther")
    if saved is not None:
        checks.eq(s, "other", "SaveOther", int(saved) + 1)


def check_save_buy(checks: Checks) -> None:
    """R-UPG-14: a hero buy is written at once. R-UPG-76: an army buy writes nothing."""
    s = "save_buy"
    _file_raw(checks, s, ("t0", "hero", "army"))
    writes = checks.need_num(s, "t0", "Writes")
    checks.eq(s, "t0", "FileRanks", ranks_word({}))
    checks.true(s, "", "heroBought")
    if writes is not None:
        checks.eq(s, "hero", "Writes", int(writes) + 1)
    checks.eq(s, "hero", "FileRanks", ranks_word({ROW_AMMO: 1}))
    checks.eq(s, "hero", "FileCommander", COMMANDER)
    # Negative: the army buy.
    checks.true(s, "", "armyBought")
    checks.eq(s, "army", "ArmyRank", 1)
    if writes is not None:
        checks.eq(s, "army", "Writes", int(writes) + 1)
    checks.eq(s, "army", "FileRanks", ranks_word({ROW_AMMO: 1}))
    _no_army_key(checks, s, "army")


def check_save(checks: Checks) -> None:
    check_save_ranks(checks)
    check_save_buy(checks)
