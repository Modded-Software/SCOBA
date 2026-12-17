"""make reset-data: archive the player data bank so the next launch starts
blank (operator 2026-12-16).

The player data is the hero save bank (core/hero_save.galaxy
c_HERO_SAVE_BANK): XP, skills and the wallet, one file per player. Every
copy below the game's Documents folder moves into
$SC2_WORK/bank-archive/<time>/, its path below Documents kept, so it can be
put back by hand. The test banks are untouched: each run writes its own.

Refuses while StarCraft II runs: the game writes the bank again on its next
save."""

from __future__ import annotations

import shutil
import sys
import time
from collections.abc import Callable
from pathlib import Path

import workpaths
from testkit.runner import sc2_pids

HERO_BANK = "SCOBAHERO"  # core/hero_save.galaxy c_HERO_SAVE_BANK
ARCHIVE = "bank-archive"


class GameRunning(SystemExit):
    def __init__(self, pids: list[int]) -> None:
        super().__init__(f"reset-data: StarCraft II runs (pids {pids}); quit the game first")


def bank_files(docs: Path) -> list[Path]:
    """Every hero save bank below the Documents folder, sorted."""
    return sorted(docs.rglob(f"{HERO_BANK}.SC2Bank"))


def archive(docs: Path, archive_root: Path, stamp: str) -> list[Path]:
    """Moves each hero save bank to archive_root/stamp/<its path below
    docs>. Returns the new paths; empty when there was none."""
    moved: list[Path] = []
    for bank in bank_files(docs):
        target = archive_root / stamp / bank.relative_to(docs)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(bank, target)
        moved.append(target)
    return moved


def main(game_pids: Callable[[], list[int]] = sc2_pids) -> int:
    pids = game_pids()
    if pids:
        raise GameRunning(pids)
    docs = workpaths.path("SC2_DOCUMENTS")
    moved = archive(docs, workpaths.path("SC2_WORK") / ARCHIVE, time.strftime("%Y%m%d-%H%M%S"))
    if not moved:
        print(f"reset-data: no {HERO_BANK}.SC2Bank below {docs}; the next launch starts blank")
        return 0
    for target in moved:
        print(f"reset-data: archived {target}")
    print("reset-data: the next launch starts blank")
    return 0


if __name__ == "__main__":
    sys.exit(main())
