"""Progression checks, group `skills`.

The skills of each player (R-PROG-60 to 63). Script state: what a seat can
pick and has picked, its points, trees and pick order. Engine state: the
skill's ability on a hero unit (`Abil`, `On`), and the pick button on a
seat's panel: enabled (`Button`) and shown for its hover text (`Shown`,
R-UI-7). How the two panels look is an operator check (O-PROG-9).
Harness: testkit/galaxy/progress/progress_skills.galaxy.
"""

from __future__ import annotations

from .progress_base import report as _ok

HERO = "ToshSCOBA"          # c_ROSTER_TERRAN_HERO: the hero of both seats
BODY = "KerriganSCOBA"      # player 1's second body
SKILLS = 24                 # the rows of gf_InitializeAbilitiesButtons
TREES = 4                   # c_SKILL_TREES
ULT_NEED = 3                # c_SKILL_ULT_NEED
# The skills of the scenarios: key -> its place in the table (c_PGK_*).
PLACES = {"A": 1, "B": 5, "Other": 2, "Next": 4, "Ult": 21, "UltOther": 20}
UNIT_SKILLS = ("A", "B", "Other", "Next")
FLAGS = ("Open", "Learned", "Abil", "Button", "Shown")
# One skill of one seat: (Open, Learned, Abil, Button, Shown). Every button
# is shown; only an open skill's is enabled.
OPEN = (True, False, False, True, True)
CLOSED = (False, False, False, False, True)
LEARNED = (False, True, True, False, True)
COUNTS = ("Points", "Picks", "Refused", "KeyColumn", "On") + tuple(f"Tree{tree}" for tree in range(TREES))
REFUSED = ("closed", "twice", "ultEarly", "indexLow", "indexEnd", "indexFar", "seatLow", "seatHigh")
# The refused picks that are a seat's: a pick of no seat counts for nobody.
REFUSED_COUNTED = 6


def seat(checks, s: str, t: str, player: int) -> dict:
    """One gf_PgkRow: the counts, the pick order and each skill's four flags."""
    k = f"{t}P{player}"
    row = {key: checks.value(s, k, key) for key in COUNTS}
    row["Order"] = checks.value(s, k, "Order") or ""
    for name in PLACES:
        row[name] = tuple(checks.value(s, k + name, flag) for flag in FLAGS)
    return row


def _whole(row: dict) -> bool:
    """No value of the row is missing."""
    return all(row[key] is not None for key in COUNTS) and all(None not in row[name] for name in PLACES)


def _raw(checks, s: str, rows: tuple[str, ...], players: tuple[int, ...] = (1, 2)) -> None:
    for t in rows:
        for player in players:
            print(f"{s} raw {t} p{player}: {seat(checks, s, t, player)}")


def _seat_is(checks, s: str, t: str, player: int, name: str, **want) -> None:
    """The named values of one seat row. A missing row fails."""
    row = seat(checks, s, t, player)
    got = {key: row[key] for key in want}
    _ok(checks, s, name, _whole(row) and got == want, f"{t} p{player} got={got} want={want}")


def _seat_same(checks, s: str, after: str, before: str, player: int, name: str, but: tuple[str, ...] = ()) -> None:
    """Nothing of a seat changed between two rows, but the named values."""
    a, b = seat(checks, s, after, player), seat(checks, s, before, player)
    diff = {key: (b[key], a[key]) for key in a if key not in but and a[key] != b[key]}
    _ok(checks, s, name, _whole(a) and _whole(b) and not diff, f"p{player} {before} -> {after} changed={diff}")


def unit(checks, s: str, t: str) -> dict:
    """One gf_PgkUnitRow: the unit's type, each skill's (Has, Abil), the skills that are on."""
    row = {"Type": checks.value(s, t, "Type"), "On": checks.value(s, t, "On")}
    for name in UNIT_SKILLS:
        row[name] = (checks.value(s, t + name, "Has"), checks.value(s, t + name, "Abil"))
    return row


def _unit_is(checks, s: str, t: str, on: tuple[str, ...], name: str, hero_type: str = HERO) -> None:
    """The unit is of the type, has every skill's ability in its data, and exactly `on` are on."""
    row = unit(checks, s, t)
    want = {key: (True, key in on) for key in UNIT_SKILLS}
    got = {key: row[key] for key in UNIT_SKILLS}
    ok = row["Type"] == hero_type and got == want and row["On"] == len(on)
    _ok(checks, s, name, ok, f"{t} type={row['Type']} (has, on)={got} on={row['On']} want on={on}")


def check_skills_seats(checks) -> None:
    """R-PROG-60, 61: each seat picks its own skills; a pick changes nothing of the other seat."""
    s = "skills_seats"
    _raw(checks, s, ("t0", "a", "other", "end"))
    checks.true(s, "", "hero2Valid")
    # Engine state: two hero units, each with every skill off.
    _unit_is(checks, s, "hero1", (), "seat 1's hero starts with no skill")
    _unit_is(checks, s, "hero2", (), "seat 2's hero starts with no skill")
    for player in (1, 2):
        _seat_is(checks, s, "t0", player, f"seat {player} as in a first game", Points=2, Picks=0, Refused=0,
                 KeyColumn=1, On=0, Order="", A=OPEN, Other=OPEN, B=CLOSED, Next=CLOSED, Ult=CLOSED, UltOther=CLOSED)
    checks.true(s, "", "p1A")
    _seat_is(checks, s, "a", 1, "seat 1 picked A: its first row closed, its second opened", Points=1, Picks=1,
             KeyColumn=2, On=1, Order="1", Tree1=1, A=LEARNED, Other=CLOSED, B=OPEN, Next=OPEN)
    # Negative: seat 1's pick is no change of seat 2, not of its state, hero or panel.
    _seat_same(checks, s, "a", "t0", 2, "seat 1's pick changes nothing of seat 2")
    # Seat 2 picks a skill of the row that is closed for seat 1.
    checks.true(s, "", "p2Other")
    _seat_is(checks, s, "other", 2, "seat 2 picked Other", Points=1, Picks=1, KeyColumn=2, On=1, Order="2",
             Tree2=1, Tree1=0, Other=LEARNED, A=CLOSED, B=OPEN, Next=OPEN)
    _seat_same(checks, s, "other", "a", 1, "seat 2's pick changes nothing of seat 1")
    checks.true(s, "", "p1B")
    checks.true(s, "", "p2Next")
    _seat_is(checks, s, "end", 1, "seat 1 has A and B, and no skill of seat 2", Points=0, Picks=2, Refused=0, On=2,
             Order="1 5", Tree0=0, Tree1=2, Tree2=0, A=LEARNED, B=LEARNED, Other=CLOSED, Next=CLOSED)
    _seat_is(checks, s, "end", 2, "seat 2 has Other and Next, and no skill of seat 1", Points=0, Picks=2, Refused=0,
             On=2, Order="2 4", Tree0=1, Tree1=0, Tree2=1, Other=LEARNED, Next=LEARNED, A=CLOSED, B=CLOSED)


def check_skills_unit(checks) -> None:
    """R-PROG-63: a hero unit has the skills of its own player and no other."""
    s = "skills_unit"
    rows = ("fresh", "one", "two", "nobody", "noSeat", "kerrigan", "tosh", "before", "returned", "bound")
    for t in rows:
        print(f"{s} raw {t}: {unit(checks, s, t)}")
    checks.true(s, "", "hero2Valid")
    checks.eq(s, "", "p1Made", 2)
    checks.eq(s, "", "p2Made", 2)
    # A unit as the engine makes it. Raw only: which skills the data turns on.
    _unit_is(checks, s, "one", ("A", "B"), "a unit given to seat 1 has seat 1's skills only")
    _unit_is(checks, s, "two", ("Other", "Next"), "the same unit given to seat 2 has seat 2's only")
    _unit_is(checks, s, "nobody", (), "a unit of nobody has no skill")
    # Negative: a player that is no seat. The unit had seat 1's skills just before.
    _unit_is(checks, s, "noSeat", (), "a player that is no seat leaves no skill on")
    # The switch of player 1's body. Her data may lack a skill (Has): then it cannot be on.
    checks.true(s, "", "switched")
    body = unit(checks, s, "kerrigan")
    has = [key for key in ("A", "B") if body[key][0] is True]
    ok = body["Type"] == BODY and bool(has) and all(body[key][1] is (key in has) for key in UNIT_SKILLS)
    _ok(checks, s, "the body switched to has player 1's skills only", ok and body["On"] == len(has),
        f"kerrigan={body} has={has}")
    checks.true(s, "", "back")
    _unit_is(checks, s, "tosh", ("A", "B"), "the body switched back to has player 1's skills only")
    # The return of seat 2's hero: a fresh unit.
    _unit_is(checks, s, "before", ("Other", "Next"), "seat 2's hero before its return")
    checks.true(s, "", "returned")
    r0, r1 = checks.value(s, "", "returns0"), checks.value(s, "", "returns1")
    _ok(checks, s, "one fresh unit for the return", None not in (r0, r1) and r1 - r0 == 1, f"returns {r0} -> {r1}")
    _unit_is(checks, s, "returned", ("Other", "Next"), "the returned hero has seat 2's skills only")
    _unit_is(checks, s, "bound", ("Other", "Next"), "the bind keeps seat 2's skills only")


def check_skills_refuse(checks) -> None:
    """R-PROG-61, 62: each pick that cannot be made changes nothing."""
    s = "skills_refuse"
    _raw(checks, s, ("t0", "a", "refused", "noPoint"), (1,))
    _raw(checks, s, ("t0", "end"), (2,))
    checks.true(s, "", "hero2Valid")
    checks.eq(s, "", "skills", SKILLS)
    checks.true(s, "", "a")
    _seat_is(checks, s, "a", 1, "the one pick that can be made", Points=2, Picks=1, Refused=0, On=1, Order="1",
             A=LEARNED, Other=CLOSED, B=OPEN, Ult=CLOSED)
    for key in REFUSED:
        checks.false(s, "", key)
    # With two points left: no refusal is for a lack of points.
    _seat_is(checks, s, "refused", 1, "each refused pick of the seat is counted", Refused=REFUSED_COUNTED)
    _seat_same(checks, s, "refused", "a", 1, "a refused pick changes nothing", but=("Refused",))
    # No point: an open skill is not picked.
    checks.false(s, "", "noPoint")
    _seat_is(checks, s, "noPoint", 1, "no skill point, no pick", Points=0, Picks=1, Refused=REFUSED_COUNTED + 1, On=1,
             Order="1", B=OPEN)
    # Negative: nothing of seat 2, its point with it.
    _seat_is(checks, s, "end", 2, "seat 2 keeps its point", Points=1, Picks=0, Refused=0, On=0, Order="")
    _seat_same(checks, s, "end", "t0", 2, "the refused picks change nothing of seat 2")


def check_skills_ult(checks) -> None:
    """R-PROG-62: an ultimate opens for the tree that has the skills it needs, and no other."""
    s = "skills_ult"
    _raw(checks, s, ("tree", "ult", "spread", "spreadEnd", "edge"), (1,))
    print(f"{s} raw: " + " ".join(f"{key}={checks.value(s, '', key)}" for key in (
        "treeMade", "ultOther", "ult", "spreadMade", "spreadUlts", "edgeMade", "edgeUlt")))
    checks.eq(s, "", "treeMade", 5)
    _seat_is(checks, s, "tree", 1, "five skills of one tree: its ultimate is open, no other", Points=1, Picks=5,
             On=5, Order="1 5 9 13 17", Tree0=0, Tree1=5, Ult=OPEN, UltOther=CLOSED)
    # Negative: the ultimate of a tree with no skill is not picked.
    checks.false(s, "", "ultOther")
    checks.true(s, "", "ult")
    _seat_is(checks, s, "ult", 1, "the ultimate is learned", Points=0, Picks=6, Refused=1, On=6,
             Order="1 5 9 13 17 21", Tree1=6, Ult=LEARNED, UltOther=CLOSED)
    # Negative: five skills, no tree with three. No ultimate opens, with a point left.
    checks.eq(s, "", "spreadMade", 5)
    _seat_is(checks, s, "spread", 1, "no tree with three skills: no ultimate is open", Points=1, Picks=5, Refused=0,
             On=5, Tree0=2, Tree1=1, Tree2=1, Tree3=1, Ult=CLOSED, UltOther=CLOSED)
    checks.eq(s, "", "spreadUlts", 0)
    _seat_same(checks, s, "spreadEnd", "spread", 1, "the refused ultimates change nothing", but=("Refused",))
    _seat_is(checks, s, "spreadEnd", 1, "each of the four ultimates was refused", Refused=TREES)
    # O-PROG-28, raw: the tree reaches three skills with the fifth-row pick itself.
    checks.eq(s, "", "edgeMade", 5)
    edge = seat(checks, s, "edge", 1)
    _ok(checks, s, "the edge case was measured", _whole(edge) and edge["Tree1"] == ULT_NEED and edge["Points"] == 1,
        f"tree1={edge['Tree1']} points={edge['Points']}")
    picked = checks.value(s, "", "edgeUlt")
    # Whatever O-PROG-28 decides: the pick is made exactly when the panel offers it.
    _ok(checks, s, "the ultimate is picked exactly when it is open", picked is not None and picked == edge["Ult"][0],
        f"picked={picked} (open, learned, abil, button, shown)={edge['Ult']}")


def check_skills(checks) -> None:
    check_skills_seats(checks)
    check_skills_unit(checks)
    check_skills_refuse(checks)
    check_skills_ult(checks)
