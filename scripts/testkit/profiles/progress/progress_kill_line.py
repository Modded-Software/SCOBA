"""Progression checks, group `killline`.

The line a hero says on its own killing shot (R-PROG-70 to 73). The rows
are the counters of systems/progress/kill_line: lines started, kills inside the gap,
kills with no line. They are script state: the engine gives no "a sound
plays" back. Engine state here: the victim died, who killed it, and that
the game's sound catalog has the hero's sound. That the line is heard, and
which voice it is, is an operator check (O-PROG-8, O-PROG-24).
Harness: testkit/galaxy/progress/progress_kill_line.galaxy.
"""

from __future__ import annotations

from testkit.bank import BankValue
from testkit.checks import Checks

from .progress_base import Scope
from .progress_base import report as _ok
from .progress_base import strays as _strays

GAP_1000 = 1500  # c_KILL_LINE_GAP (R-PROG-73)
GAP_100 = GAP_1000 // 10  # the row times are hundredths of a second
LINE_START_100 = 100  # the line starts within a second of the kill row
NO_SOUND = "SCOBANoSuchSound"  # c_PG_KL_NO_SOUND
# R-PROG-72: hero unit type -> its click line sound (gf_KillLineInit).
LINES = {
    "ToshSCOBA": "Spectre_What",
    "KerriganSCOBA": "Kerrigan_What",
    "SCOBAVikingHero": "Viking_What",
    "SCOBAVikingHeroAssault": "Viking_What",
}
COUNTERS = ("Lines", "Skips", "Mute")


def _counts(checks: Checks, s: str, t: str, player: int) -> tuple[BankValue | None, ...]:
    return tuple(checks.value(s, f"{t}P{player}", key) for key in COUNTERS)


def _raw(checks: Checks, s: str, rows: tuple[str, ...], players: tuple[int, ...] = (1,)) -> None:
    for t in rows:
        for player in players:
            row = f"{t}P{player}"
            print(
                f"{s} raw {t} p{player}: (lines, skips, mute)={_counts(checks, s, t, player)} "
                f"last={checks.value(s, row, 'Last')!r} at100={checks.value(s, row, 'At100')} "
                f"now100={checks.value(s, row, 'Now100')} bounties={checks.value(s, row, 'Bounties')}"
            )


def _is(at: Scope, t: str, player: int, want: tuple[int, int, int], name: str) -> None:
    """The seat's counters at one row. A missing row fails."""
    got = _counts(at.checks, at.s, t, player)
    _ok(at.checks, at.s, name, got == want, f"{t} p{player} (lines, skips, mute)={got} want={want}")


def _hero(checks: Checks, s: str, k: str) -> str | None:
    """The hero has a line set, it is the table's, and the game has the sound. Returns the sound."""
    hero_type, sound = checks.text(s, k, "Type"), checks.text(s, k, "Sound")
    print(
        f"{s} raw {k}: type={checks.value(s, k, 'Type')} sound={checks.value(s, k, 'Sound')!r} "
        f"soundValid={checks.value(s, k, 'SoundValid')}"
    )
    want = None if hero_type is None else LINES.get(hero_type)
    _ok(
        checks,
        s,
        f"{k}: its type has the table's sound",
        want is not None and sound == want,
        f"type={hero_type} sound={sound!r} want={want!r}",
    )
    # Engine state: the sound is in the game's data (O-PROG-24).
    checks.true(s, k, "SoundValid")
    return sound


def check_kill_line_hero(checks: Checks) -> None:
    """R-PROG-70: the hero's killing shot starts one line of its type's sound."""
    s = "kill_line_hero"
    _raw(checks, s, ("t0", "t1"))
    sound = _hero(checks, s, "hero")
    checks.eq(s, "", "gap1000", GAP_1000)
    _is(Scope(checks=checks, s=s), "t0", 1, (0, 0, 0), "no line before the kill")
    checks.true(s, "", "dead")
    _is(Scope(checks=checks, s=s), "t1", 1, (1, 0, 0), "one line for the kill")
    _ok(
        checks,
        s,
        "the line is the hero's sound",
        bool(sound) and checks.value(s, "t1P1", "Last") == sound,
        f"last={checks.value(s, 't1P1', 'Last')!r} want={sound!r}",
    )
    # The line started at the kill: within a second of the row.
    at, now = checks.num(s, "t1P1", "At100"), checks.num(s, "t1P1", "Now100")
    _ok(
        checks,
        s,
        "the line started at the kill",
        at is not None and now is not None and 0 <= now - at <= LINE_START_100,
        f"at100={at} now100={now}",
    )
    # The victim costs nothing: a line needs no bounty.
    before, after = checks.num(s, "t0P1", "Bounties"), checks.num(s, "t1P1", "Bounties")
    _ok(
        checks,
        s,
        "a line for a victim that pays no bounty",
        before is not None and after == before,
        f"bounties {before}->{after}",
    )


def check_kill_line_gap(checks: Checks) -> None:
    """R-PROG-73: a kill inside the gap of the last line starts none; past it, one."""
    s = "kill_line_gap"
    _raw(checks, s, ("first", "inside", "past"))
    for key in ("firstDead", "insideDead", "pastDead"):
        checks.true(s, "", key)
    _is(Scope(checks=checks, s=s), "first", 1, (1, 0, 0), "the first kill: a line")
    # Negative: no second line inside the gap. The kill is counted as skipped.
    _is(Scope(checks=checks, s=s), "inside", 1, (1, 1, 0), "a kill inside the gap: no line")
    _is(Scope(checks=checks, s=s), "past", 1, (2, 1, 0), "a kill past the gap: a line")
    first, inside, past = (checks.num(s, f"{t}P1", "At100") for t in ("first", "inside", "past"))
    inside_now = checks.num(s, "insideP1", "Now100")
    if first is None or inside is None or past is None or inside_now is None:
        _ok(checks, s, "line times recorded", False, "no value")
        return
    # The scenario was what it says: the second kill inside the gap, the third past it.
    _ok(
        checks,
        s,
        "the second kill was inside the gap",
        0 <= inside_now - first < GAP_100,
        f"first line at100={first} second kill row now100={inside_now} gap100={GAP_100}",
    )
    _ok(checks, s, "the skipped kill did not move the line time", inside == first, f"first={first} inside={inside}")
    _ok(
        checks,
        s,
        "the third line is past the gap",
        past - first >= GAP_100,
        f"first={first} past={past} gap100={GAP_100}",
    )


def check_kill_line_wave(checks: Checks) -> None:
    """R-PROG-71 (negative): the killing shot of a unit that is no hero starts no line."""
    s = "kill_line_wave"
    _raw(checks, s, ("t1",))
    _strays(checks, s)
    print(
        f"{s} raw: killSeen={checks.value(s, '', 'killSeen')} killerOwner={checks.value(s, 'kill', 'KillerOwner')} "
        f"killerHero={checks.value(s, 'kill', 'KillerHero')}"
    )
    checks.true(s, "", "chipAlive")
    checks.true(s, "", "dead")
    checks.true(s, "", "killSeen")
    # The killer was the player's Marine, not its hero.
    checks.eq(s, "kill", "KillerOwner", 1)
    checks.eq(s, "kill", "KillerHero", 0)
    _is(Scope(checks=checks, s=s), "t1", 1, (0, 0, 0), "no line for the Marine's kill")


def check_kill_line_seats(checks: Checks) -> None:
    """R-PROG-70, 71: the line is the killing seat's alone, with its own hero's sound and its own gap."""
    s = "kill_line_seats"
    _raw(checks, s, ("assist", "own"), (1, 2))
    checks.true(s, "", "hero2Valid")
    one, two = _hero(checks, s, "p1"), _hero(checks, s, "p2")
    checks.true(s, "", "chipAlive")
    checks.lt(s, "", "chipLife1000", 50000)
    checks.true(s, "", "assistDead")
    _is(Scope(checks=checks, s=s), "assist", 1, (1, 0, 0), "seat 1 killed: its line")
    # Negative: the seat that only damaged says nothing.
    _is(Scope(checks=checks, s=s), "assist", 2, (0, 0, 0), "seat 2 assisted: no line")
    _ok(
        checks,
        s,
        "seat 1's line is its hero's sound",
        bool(one) and checks.value(s, "assistP1", "Last") == one,
        f"last={checks.value(s, 'assistP1', 'Last')!r} want={one!r}",
    )
    checks.true(s, "", "ownDead")
    # Seat 2's kill is inside seat 1's gap: the gap is each seat's own.
    _is(Scope(checks=checks, s=s), "own", 2, (1, 0, 0), "seat 2 killed: its line")
    _ok(
        checks,
        s,
        "seat 2's line is its hero's sound",
        bool(two) and checks.value(s, "ownP2", "Last") == two,
        f"last={checks.value(s, 'ownP2', 'Last')!r} want={two!r}",
    )
    # Negative: seat 2's kill is no line and no skipped kill of seat 1.
    _is(Scope(checks=checks, s=s), "own", 1, (1, 0, 0), "seat 2's kill: nothing for seat 1")


def check_kill_line_unit(checks: Checks) -> None:
    """gf_HeroKillPlayer and gf_KillLine alone: whose kill it is, and each case that says nothing."""
    s = "kill_line_unit"
    _raw(checks, s, ("none", "noSet", "bad", "hero"))
    print(
        f"{s} raw: "
        + " ".join(
            f"{key}={checks.value(s, '', key)!r}"
            for key in (
                "heroEnemy",
                "heroAlly",
                "heroOwn",
                "marineEnemy",
                "noneEnemy",
                "badSound",
                "badValid",
                "sets",
                "marineSound",
            )
        )
    )
    # R-PROG-71: the hero's kill of an enemy is its player's.
    checks.eq(s, "", "heroEnemy", 1)
    # Negative: an allied or own victim, a killer that is no hero, no killer.
    for key in ("heroAlly", "heroOwn", "marineEnemy", "noneEnemy"):
        checks.eq(s, "", key, 0)
    # Negative: no seat, no hero. Nothing is said and nothing counted.
    for key in ("seat0Said", "seat7Said", "noHeroSaid"):
        checks.false(s, "", key)
    _is(Scope(checks=checks, s=s), "none", 1, (0, 0, 0), "no seat or no hero: nothing counted")
    # Negative: a unit type with no line set.
    checks.false(s, "", "noSetSaid")
    _is(Scope(checks=checks, s=s), "noSet", 1, (0, 0, 1), "no line set: no line")
    # Negative: a line set to a sound the game does not have.
    checks.eq(s, "", "badSound", NO_SOUND)
    checks.false(s, "", "badValid")
    checks.false(s, "", "badSaid")
    _is(Scope(checks=checks, s=s), "bad", 1, (0, 0, 2), "a sound the game lacks: no line")
    # The map's table again: its rows, and none for a Marine.
    checks.eq(s, "", "sets", len(LINES))
    checks.eq(s, "", "marineSound", "")
    # Control: the hero says its line through the same call.
    sound = _hero(checks, s, "hero")
    checks.true(s, "", "heroSaid")
    _is(Scope(checks=checks, s=s), "hero", 1, (1, 0, 2), "the hero: a line")
    _ok(
        checks,
        s,
        "the line is the hero's sound",
        bool(sound) and checks.value(s, "heroP1", "Last") == sound,
        f"last={checks.value(s, 'heroP1', 'Last')!r} want={sound!r}",
    )


def check_kill_line(checks: Checks) -> None:
    check_kill_line_hero(checks)
    check_kill_line_gap(checks)
    check_kill_line_wave(checks)
    check_kill_line_seats(checks)
    check_kill_line_unit(checks)
