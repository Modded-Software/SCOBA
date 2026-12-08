"""Progression checks, group `tree`.

The skill table of operator 2026-12-02: the offensive tree by row, its command
card slots and keys on both heroes, the icons of Guardian Shield, Stunning
Blast, Berserk and Irradiate, and Berserk (the stock Frenzy) dealing 50% more
damage. Engine state: the skills on the hero, the panel
buttons and their gray state, the buff, the life its Marine takes off.
How it looks is an operator check.
Harness: testkit/galaxy/progress/progress_tree.galaxy.
"""

from __future__ import annotations

from testkit.bank import BankValue
from testkit.checks import Checks

from .progress_base import report as _ok

S_ORDER = "tree_order"
S_BERSERK = "tree_berserk"
OFFENSIVE = ("HydraliskFrenzy", "Irradiate", "MindBlast", "KarassPsiStorm", "Implosion")
ROWS = len(OFFENSIVE)  # one skill per row of the offensive tree
OFFENSIVE_SLOTS = (2, 6, 10, 14, 18)
ICONS = {
    "guardian": "Assets\\Textures\\btn-ability-spearofadun-guardianshell.dds",
    "stun": "Assets\\Textures\\btn-ability-protoss-disruptionblast.dds",
    "berserk": "Assets\\Textures\\btn-ability-kerrigan-fury.dds",
    "irradiate": "Assets\\Textures\\btn-ability-terran-irradiate.dds",
}
ABILS = {"guardian": "GuardianShield", "stun": "StunningBlast", "berserk": "Frenzy"}
# Icons set in ButtonData.xml; Irradiate keeps the stock card icon.
CARD_OVERRIDES = ("guardian", "stun", "berserk")
# The offensive column, row by row: command card column (row 2) and key.
# Each skill row shares one slot and key across the trees (operator 2026-12-02).
OFFENSIVE_COLUMNS = (0, 1, 2, 3, 4)
OFFENSIVE_KEYS = ("Q", "E", "C", "F", "V")  # operator 2026-12-07: R -> C
CARD_ROW = 2
HEROES = ("k", "t")  # KerriganSCOBA, ToshSCOBA
BERSERK_NAME_KEY = "Button/Name/Frenzy"
BERSERK_GAIN = 1.5
GAIN_ROOM = 0.05  # per hit: no shot count in it, armor 0
MIN_HITS = 3  # Marine shots in the 6 s window, at least
BUFF_SECONDS = 15.0  # SPEC-PROGRESSION 11: 10 x 1.5 (operator 2026-12-05)
FRENZY_COST = 55.0  # row 5 (R-PROG-80); upgrades only lower it
FRENZY_LOW = 35.0  # 7 energy upgrade ranks take 35 % off (R-UPG-21)
TARGET_LIFE = 400.0  # c_PGT_LIFE
START_ROOM = 60.0  # the shots in the 0.5 s before the start read


def _v(checks: Checks, s: str, key: str) -> BankValue | None:
    return checks.value(s, "", key)


def _k(checks: Checks, s: str, key: str) -> float | None:
    """A value banked in thousandths, as a float. None for a missing or text value."""
    got = checks.num(s, "", key)
    return None if got is None else got / 1000.0


def check_order(checks: Checks) -> None:
    """Frenzy, Irradiate, Mind Blast, Psionic Storm, Implosion, one per row. Negative: no row skipped."""
    s = S_ORDER
    for row, want in enumerate(OFFENSIVE):
        checks.eq(s, "", f"off{row}", want)
    for key, want in ABILS.items():
        checks.eq(s, "", f"{key}Abil", want)
    # Before any pick: the first row is open and colour, the fifth closed and gray.
    for key, flag in (("Open", True), ("Gray", False), ("Button", True)):
        checks.eq(s, "", f"t0Frenzy{key}", flag)
    for key, flag in (("Open", False), ("Gray", True), ("Button", False), ("Abil", False)):
        checks.eq(s, "", f"t0Impl{key}", flag)
    checks.eq(s, "", "implFirst", 0)
    checks.eq(s, "", "mindFirst", 0)
    checks.eq(s, "", "made", 5)
    checks.eq(s, "", "order", " ".join(str(i) for i in OFFENSIVE_SLOTS))
    checks.eq(s, "", "tree2", 5)
    for t in ("endFrenzy", "endIrr", "endMind", "endStorm", "endImpl"):
        for key, flag in (("Learned", True), ("Abil", True), ("Gray", False)):
            checks.eq(s, "", f"{t}{key}", flag)


def check_icons(checks: Checks) -> None:
    """The panel and the command card show the same new icon."""
    s = S_ORDER
    for key, icon in ICONS.items():
        checks.eq(s, "", f"{key}Icon", icon)
        checks.eq(s, "", f"{key}Card", icon)
    checks.eq(s, "", "berserkName", BERSERK_NAME_KEY)


def check_card(checks: Checks) -> None:
    """The offensive column sits in slots 1 to 5 with keys Q E C F V. Negative: no slot or key twice."""
    s = S_ORDER
    raw = [
        f"{h}{r}{k}={_v(checks, s, f'{h}{r}{k}')}" for h in HEROES for r in range(5) for k in ("Found", "Row", "Col")
    ]
    raw += [f"hk{r}={_v(checks, s, f'hk{r}')}/{_v(checks, s, f'hkKey{r}')}" for r in range(5)]
    print(f"{s} card raw: " + ", ".join(raw))
    for hero in HEROES:
        for row, col in enumerate(OFFENSIVE_COLUMNS):
            checks.eq(s, "", f"{hero}{row}Found", 1)
            checks.eq(s, "", f"{hero}{row}Row", str(CARD_ROW))
            checks.eq(s, "", f"{hero}{row}Col", str(col))
        cols = [_v(checks, s, f"{hero}{row}Col") for row in range(ROWS)]
        _ok(checks, s, f"{hero} slots distinct", len(set(cols)) == ROWS, f"cols={cols}")
    keys = [_v(checks, s, f"hk{row}") for row in range(ROWS)]
    for row, want in enumerate(OFFENSIVE_KEYS):
        checks.eq(s, "", f"hk{row}", want)
    _ok(checks, s, "keys distinct", len(set(keys)) == ROWS, f"keys={keys}")


def _mean(total: float | None, count: float | None) -> float | None:
    """total / count; None when either is missing or there is no hit."""
    return None if total is None or not count else total / count


def _loss(checks: Checks, s: str, t: str) -> float | None:
    start, end = _k(checks, s, f"{t}StartLife1000"), _k(checks, s, f"{t}EndLife1000")
    return None if start is None or end is None else start - end


def check_berserk(checks: Checks) -> None:
    """The cast puts the buff on its Marine for 10 s; it deals 1.5x. Negative: the twin, no buff, 1x."""
    s = S_BERSERK
    keys = (
        "made",
        "heroAbil",
        "castIssued",
        "energy0",
        "energy1",
        "buff1",
        "buff2",
        "left1000",
        "t1StartLife1000",
        "t1EndLife1000",
        "t2StartLife1000",
        "t2EndLife1000",
        "buffEnd1",
        "buffEnd2",
        "hit1Count",
        "hit1First1000",
        "hit1Sum1000",
        "hit2Count",
        "hit2First1000",
        "hit2Sum1000",
    )
    print(f"{s} raw: " + ", ".join(f"{key}={_v(checks, s, key)}" for key in keys))
    checks.eq(s, "", "made", 5)
    checks.true(s, "", "heroAbil")
    checks.true(s, "", "castIssued")
    e0, e1 = _k(checks, s, "energy0"), _k(checks, s, "energy1")
    spent = None if e0 is None or e1 is None else e0 - e1
    _ok(
        checks,
        s,
        "cast cost",
        spent is not None and FRENZY_LOW < spent <= FRENZY_COST + 0.5,
        f"spent={spent} want {FRENZY_LOW} < spent <= {FRENZY_COST}",
    )
    checks.eq(s, "", "buff1", 1)
    checks.eq(s, "", "buff2", 0)
    left = _k(checks, s, "left1000")
    _ok(
        checks,
        s,
        "buff time",
        left is not None and BUFF_SECONDS - 3.0 <= left <= BUFF_SECONDS,
        f"left={left} want {BUFF_SECONDS - 3.0}..{BUFF_SECONDS}",
    )
    checks.eq(s, "", "buffEnd1", 1)
    checks.eq(s, "", "buffEnd2", 0)
    for t in ("t1", "t2"):
        start = _k(checks, s, f"{t}StartLife1000")
        _ok(
            checks,
            s,
            f"{t} start life",
            start is not None and TARGET_LIFE - START_ROOM <= start <= TARGET_LIFE,
            f"start={start} want {TARGET_LIFE - START_ROOM}..{TARGET_LIFE}",
        )
    # The life each target lost: the engine's own result of the hits.
    for t in ("t1", "t2"):
        loss = _loss(checks, s, t)
        _ok(checks, s, f"{t} life lost", loss is not None and loss > 0, f"loss={loss}")
    # The gain per hit: the first hit, and the mean of all hits in the window.
    for i in (1, 2):
        checks.gt(s, "", f"hit{i}Count", MIN_HITS - 1)
    first = [_k(checks, s, f"hit{i}First1000") for i in (1, 2)]
    mean = [_mean(_k(checks, s, f"hit{i}Sum1000"), checks.num(s, "", f"hit{i}Count")) for i in (1, 2)]
    for name, (buffed, plain) in (("first hit", first), ("mean hit", mean)):
        gain = None if not plain or buffed is None else buffed / plain
        ok = gain is not None and abs(gain - BERSERK_GAIN) <= GAIN_ROOM
        _ok(
            checks,
            s,
            f"berserk gain {name}",
            ok,
            f"buffed={buffed} plain={plain} gain={gain} want {BERSERK_GAIN} +- {GAIN_ROOM}",
        )


def check_tree(checks: Checks) -> None:
    check_order(checks)
    check_icons(checks)
    check_card(checks)
    check_berserk(checks)
