"""Hero save checks of the progression profile (REQ-PROGRESSION 3.6).

The `save` group (testkit/galaxy/progress/progress_save.galaxy) turns the save on for
its own bank and banks rows of player 1: script state (level, XP, points,
skill list, write and load counts) and engine state (the hero's life, its
max, its speed, the skills' abilities on it). The `File` keys are what the
save bank held, read back in the game.

Not proven here: that the file is on disk in the next game. That is the
operator's check across two games.
"""

from __future__ import annotations

from .progress_base import report

SAVE_VERSION = 1            # c_HERO_SAVE_VERSION
STAT_STEP = 0.01            # R-PROG-10: one point, of the data value
SPEED_TOL_1000 = 5          # a fixed keeps 1/4096; the reads cut to 1/1000
LEVEL_ONE_XP = 300          # level 1 ends here: 1 x 300 (gf_XpLevelCost)
STATE_KEYS = ("Level", "Xp", "StatPoints", "SkillPoints", "L0", "L1", "L2", "L3", "L4", "L5", "Skills")
RAW_KEYS = ("Level", "Xp", "StatPoints", "SkillPoints", "L0", "L4", "Skills", "Writes", "Loads", "SkillsBack",
            "Dirty", "Ready", "LifeMax1000", "Life1000", "Speed1000", "ALearned", "AAbil", "BLearned", "BAbil")
# The player as in a first game (gf_PgsClear).
FIRST_GAME = {"Level": 1, "Xp": 0, "SkillPoints": 0, "L0": 0, "L4": 0, "Skills": "", "LifeMax1000": 100000,
              "ALearned": False, "AAbil": False, "BLearned": False, "BAbil": False}


def _raw(checks, s: str, rows: tuple[str, ...]) -> None:
    for t in rows:
        print(f"{s} raw {t}: " + " ".join(f"{key}={checks.value(s, t, key)}" for key in RAW_KEYS))


def _row(checks, s: str, t: str, want: dict) -> None:
    for key, value in want.items():
        checks.eq(s, t, key, value)


def _step(checks, s: str, after: str, before: str, key: str, want: int, name: str) -> None:
    """A counter moved by exactly `want` between two rows. A missing value fails."""
    a, b = checks.value(s, after, key), checks.value(s, before, key)
    report(checks, s, name, None not in (a, b) and a - b == want, f"{key} {before}={b} {after}={a} want +{want}")


def check_save_write(checks) -> None:
    """R-PROG-51: when the save is written."""
    s = "save_write"
    _raw(checks, s, ("t0", "spent", "learned", "xp", "period", "level"))
    _step(checks, s, "spent", "t0", "Writes", 5, "each of 5 spent points is written at once")
    checks.true(s, "", "learnA")
    _step(checks, s, "learned", "spent", "Writes", 1, "a learned skill is written at once")
    _row(checks, s, "learned", {"FileThere": True, "FileVersion": SAVE_VERSION, "FileLevel": 1, "FileXp": 0,
                                "FileL0": 3, "FileL4": 2, "FileSkillPoints": 1, "FileSkills": "1"})
    # Negative: XP below a level is not written at once. No game time passes
    # between these rows, so the numbers are exact.
    _step(checks, s, "xp", "learned", "Writes", 0, "XP below a level is not written at once")
    _row(checks, s, "xp", {"Xp": 5, "Level": 1, "Dirty": True, "FileXp": 0})
    # Game time passes here. A kill by a unit of the player far away gives
    # stray XP (O-PROG-10) and with it another write: at least, not exactly.
    wrote = (checks.value(s, "period", "Writes"), checks.value(s, "xp", "Writes"))
    report(checks, s, "new XP is written with the periodic write", None not in wrote and wrote[0] > wrote[1],
           f"writes xp={wrote[1]} period={wrote[0]}")
    xp, held = checks.value(s, "period", "Xp"), checks.value(s, "period", "FileXp")
    report(checks, s, "the 5 XP are in the file, and no XP the player does not have",
           None not in (xp, held) and 5 <= held <= xp, f"file={held} player={xp}")
    checks.eq(s, "period", "Level", 1)
    # No game time between `period` and `level`: exact again.
    _step(checks, s, "level", "period", "Writes", 1, "a new level is written at once")
    _step(checks, s, "level", "period", "Xp", 300 - LEVEL_ONE_XP, "the level took its XP")
    _row(checks, s, "level", {"Level": 2, "StatPoints": 3, "Dirty": False,
                              "FileLevel": 2, "FileStatPoints": 3, "FileSkillPoints": 1})
    xp, held = checks.value(s, "level", "Xp"), checks.value(s, "level", "FileXp")
    report(checks, s, "the file holds the XP left after the level", xp is not None and xp == held,
           f"file={held} player={xp}")


def _speed(checks, s: str, t: str, points: int) -> None:
    got, data = checks.value(s, t, "Speed1000"), checks.value(s, t, "SpeedData1000")
    ok = None not in (got, data) and data > 0 and abs(got - data * (1.0 + STAT_STEP * points)) <= SPEED_TOL_1000
    report(checks, s, f"{t} speed is the data value +{points}%", ok, f"got={got} data={data}")


def check_save_load(checks) -> None:
    """R-PROG-50, R-PROG-52: a written save goes back onto a cleared hero."""
    s = "save_load"
    _raw(checks, s, ("saved", "cleared", "back"))
    checks.true(s, "", "wrote")
    saved = {"Level": 7, "Xp": 123, "StatPoints": 4, "SkillPoints": 1, "L0": 3, "L4": 2, "Skills": "1 5"}
    _row(checks, s, "saved", saved)
    _row(checks, s, "saved", {"FileThere": True, "FileVersion": SAVE_VERSION, "FileLevel": 7, "FileXp": 123,
                              "FileStatPoints": 4, "FileSkillPoints": 1, "FileL0": 3, "FileL4": 2,
                              "FileSkills": "1 5"})
    # The clear took: without it the load would prove nothing.
    _row(checks, s, "cleared", {**FIRST_GAME, "StatPoints": 0, "Life1000": 40000, "Ready": False})
    _speed(checks, s, "cleared", 0)
    checks.true(s, "", "loaded")
    _row(checks, s, "back", saved)
    # The save was looked for: from now on the seat's progress is written.
    checks.true(s, "back", "Ready")
    for key in STATE_KEYS:
        got, want = checks.value(s, "back", key), checks.value(s, "saved", key)
        report(checks, s, f"back {key} is the saved one", got is not None and got == want, f"got={got} want={want}")
    # Engine state: the stats are on the hero and its life is full.
    _row(checks, s, "back", {"LifeMax1000": 103000, "Life1000": 103000})
    _speed(checks, s, "back", 2)
    _row(checks, s, "back", {"ALearned": True, "AAbil": True, "BLearned": True, "BAbil": True,
                             "Tree": 2, "KeyColumn": 3, "SkillsBack": 0})
    # Negative: a skill that was not saved is not learned.
    _row(checks, s, "back", {"OtherLearned": False, "OtherAbil": False, "UltLearned": False, "UltAbil": False})
    _step(checks, s, "back", "cleared", "Loads", 1, "one load found the save")
    # Negative: a load writes nothing.
    _step(checks, s, "back", "cleared", "Writes", 0, "the load wrote nothing")
    _row(checks, s, "back", {"FileLevel": 7, "FileXp": 123, "FileSkillPoints": 1, "FileSkills": "1 5"})


def check_save_refuse(checks) -> None:
    """R-PROG-53, negative: the save off, not looked for yet, another version, no file, a seat no person plays."""
    s = "save_refuse"
    rows = ("off", "early", "version", "none")
    _raw(checks, s, ("t0", *rows))
    held = {"FileThere": True, "FileLevel": 7, "FileL0": 3, "FileSkills": "1"}
    # The file is there and the player is cleared: a read would show.
    _row(checks, s, "t0", {**FIRST_GAME, **held})
    for flag in ("offWrote", "offLoaded", "earlyWrote", "versionLoaded", "noneLoaded", "seat2Wrote", "seat2Loaded"):
        checks.false(s, "", flag)
    for t in rows:
        _row(checks, s, t, FIRST_GAME)
        _step(checks, s, t, "t0", "Loads", 0, f"{t}: no load")
        _step(checks, s, t, "t0", "Writes", 0, f"{t}: no write")
    # Off, and before the save was looked for: the cleared player did not go over the file.
    _row(checks, s, "off", held)
    checks.false(s, "early", "Ready")
    _row(checks, s, "early", held)
    checks.false(s, "none", "FileThere")
    # No file is a first game: the save was looked for, and now it is written.
    checks.true(s, "none", "Ready")
    checks.true(s, "", "firstWrote")
    _row(checks, s, "first", {"FileThere": True, "FileVersion": SAVE_VERSION, "FileLevel": 1, "FileSkills": ""})
    checks.eq(s, "", "seat2Writes", 0)


def check_save_bad(checks) -> None:
    """R-PROG-53, negative: an edited file. Low values are raised, bad skill words are not picked."""
    s = "save_bad"
    _raw(checks, s, ("back",))
    # The edit took.
    _row(checks, s, "edited", {"FileLevel": -3, "FileXp": -5, "FileL0": -2, "FileSkills": "1 x 99 1 20 5"})
    checks.true(s, "", "loaded")
    _row(checks, s, "back", {"Level": 1, "Xp": 0, "L0": 0, "LifeMax1000": 100000})
    # Of 6 words 2 are picked; "x", 99, the second 1 and the ultimate are not.
    _row(checks, s, "back", {"Skills": "1 5", "SkillsBack": 4, "SkillPoints": 4, "Tree": 2,
                             "ALearned": True, "AAbil": True, "BLearned": True, "BAbil": True})
    _row(checks, s, "back", {"UltLearned": False, "UltAbil": False, "OtherLearned": False})


def check_save(checks) -> None:
    check_save_write(checks)
    check_save_load(checks)
    check_save_refuse(checks)
    check_save_bad(checks)
