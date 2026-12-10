"""Upgrades checks, group `buy`.

The table, the cost, the cells of the card and the buy (R-UPG-4 to 7,
R-UPG-10 to 12). Harness: testkit/galaxy/upgrades/upgrades_buy.galaxy. The
wallet, the engine's level of an upgrade and the look of a cell (shown, its
image, gray) are engine state. The ranks and the texts sent to a cell are
script state.
"""

from __future__ import annotations

from collections.abc import Callable

from pydantic import BaseModel, ConfigDict

from testkit.checks import Checks

from .upgrades_base import (
    ALL_HERO_COST,
    CARD_COLS,
    CARD_ROWS,
    HERO_ROWS,
    LEVEL,
    MAX,
    NO_PLAYER,
    NO_ROW,
    OK,
    POOR,
    ROW_AMMO,
    ROW_ARMOR,
    ROW_DASH,
    SLOTS,
    WHY_COLOR,
    WHY_LEVEL,
    WHY_MAX,
    WHY_POOR,
    hero_cost,
    numbers,
    ranks_word,
    same_image,
    state_raw,
)

RICH = 1000000  # c_UG_RICH
ROOMY = 10000  # the wallet of the buy scenarios


def check_cost_table(checks: Checks) -> None:
    """R-UPG-10, R-UPG-12: the nine hero rows and the cost of every rank."""
    s = "cost_table"
    checks.gt(s, "", "rows", len(HERO_ROWS) - 1)
    checks.eq(s, "", "rowsLost", 0)
    total = 0
    for row, (name, ranks, level, tech) in enumerate(HERO_ROWS):
        checks.eq(s, "", f"name{row}", name)
        checks.eq(s, "", f"tab{row}", 0)
        checks.eq(s, "", f"ranks{row}", ranks)
        checks.eq(s, "", f"level{row}", level)
        checks.eq(s, "", f"tech{row}", tech)
        want = [hero_cost(row, rank) for rank in range(1, ranks + 1)]
        for resource in ("minerals", "vespene"):
            got = numbers(checks, s, "", f"{resource}{row}")
            checks.report(s, f"{resource}{row}", got == want, f"got={got} want={want}")
        total += sum(numbers(checks, s, "", f"minerals{row}"))
    checks.report(s, "every hero rank together", total == ALL_HERO_COST, f"got={total} want={ALL_HERO_COST}")
    # Negative: a rank or a row that is not there costs nothing.
    checks.eq(s, "", "rank0Cost", 0)
    checks.eq(s, "", "rankPastCost", 0)
    checks.eq(s, "", "noRowCost", 0)


SLOT_PARTS = 3  # "rank|cost|reason"
COST_SHOWN = 2  # a cost names minerals and gas, the same number twice
TIP_NOW = "Current: "  # c_UPG_TIP_NOW: the hero hover's current value line
TIP_NEXT = "Next rank: "  # c_UPG_TIP_NEXT
TIP_NONE = "None"  # c_UPG_TIP_NONE: the current value at rank 0


class Cell(BaseModel):
    """What one hero cell must show: its rank of `count`, the next rank's cost ("" none), the reason ("" none)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    row: int
    have: int
    count: int
    cost: str
    why_text: str


class Refusal(BaseModel):
    """A refused buy: the reason code and the wallet and ranks it left alone."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    check: int
    minerals: int
    vespene: int
    ranks: dict[int, int]


def _slot(checks: Checks, s: str, tag: str, slot: int) -> list[str] | None:
    """The cell's "rank|cost|reason" text; a missing or malformed one is a FAIL and gives None."""
    text = checks.text(s, tag, f"Text{slot}")
    parts = None if text is None else text.split("|")
    ok = parts is not None and len(parts) == SLOT_PARTS
    if not ok:
        checks.report(s, f"{tag} cell {slot} text has rank, cost and reason", ok=False, detail=f"got={text!r}")
    return parts if ok else None


def _cell_look(checks: Checks, s: str, tag: str, row: int, closed: bool) -> None:
    """Engine state of one cell: button, icon and number shown; the icon is the
    upgrade's own image; gray exactly when the next rank cannot be bought."""
    for key in ("Shown", "IconShown", "NumShown"):
        checks.eq(s, tag, f"{key}{row}", 1)
    got, want = checks.text(s, tag, f"Icon{row}"), checks.text(s, tag, f"IconWant{row}")
    checks.report(
        s,
        f"{tag} cell {row} draws its upgrade's icon",
        same_image(got, want) and str(want).lower().endswith(".dds"),
        f"got={got!r} want={want!r}",
    )
    checks.eq(s, tag, f"Gray{row}", 1 if closed else 0)


def _cell_hover(checks: Checks, s: str, tag: str, cell: Cell) -> None:
    """The hover's lines as sent: the ranks, the cost of the next one, the reason in red."""
    row = cell.row
    tip = checks.need_text(s, tag, f"Tip{row}")
    if tip is None:
        return
    checks.report(s, f"{tag} cell {row} hover ranks", f"Rank {cell.have} of {cell.count}" in tip, f"got={tip!r}")
    checks.report(
        s,
        f"{tag} cell {row} hover cost",
        tip.count(cell.cost) == COST_SHOWN if cell.cost else "<img" not in tip,
        f"got={tip!r} cost={cell.cost!r}",
    )
    red = f'<c val="{WHY_COLOR}">{cell.why_text}</c>'
    checks.report(
        s,
        f"{tag} cell {row} hover reason",
        (red in tip) if cell.why_text else ("<c val" not in tip),
        f"got={tip!r} reason={cell.why_text!r}",
    )
    effect = checks.text(s, tag, f"Effect{row}") or ""
    checks.report(s, f"{tag} cell {row} hover says what the rank does", bool(effect), f"got={effect!r}")
    now = f"{TIP_NOW}{TIP_NONE}"
    checks.report(
        s,
        f"{tag} cell {row} hover current value",
        TIP_NOW in effect and ((now in effect) == (cell.have == 0)),
        f"got={effect!r} have={cell.have}",
    )
    checks.report(
        s,
        f"{tag} cell {row} hover next value only below the last rank",
        (TIP_NEXT in effect) == (cell.have < cell.count),
        f"got={effect!r} have={cell.have} of {cell.count}",
    )


def _rows(checks: Checks, s: str, tag: str, ranks: dict[int, int], why: Callable[[int, int], str]) -> None:
    """Each hero upgrade in its cell: its icon, its rank number, its hover."""
    for row, (_name, count, _level, _tech) in enumerate(HERO_ROWS):
        checks.eq(s, tag, f"Row{row}", row)
        parts = _slot(checks, s, tag, row)
        if parts is None:
            continue
        rank_text, cost_text, why_text = parts
        have = ranks.get(row, 0)
        checks.report(s, f"{tag} cell {row} rank number", rank_text == f"{have}/{count}", f"got={rank_text!r}")
        if have >= count:
            checks.report(s, f"{tag} cell {row} no cost at the last rank", cost_text == "", f"got={cost_text!r}")
            checks.report(s, f"{tag} cell {row} reason", why_text == WHY_MAX, f"got={why_text!r}")
            cost = ""
        else:
            cost = str(hero_cost(row, have + 1))
            ok = cost_text.count(cost) == COST_SHOWN
            checks.report(s, f"{tag} cell {row} cost", ok, f"got={cost_text!r} want {COST_SHOWN} x {cost}")
            checks.report(s, f"{tag} cell {row} reason", why_text == why(row, have), f"got={why_text!r}")
        _cell_look(checks, s, tag, row, bool(why_text))
        _cell_hover(checks, s, tag, Cell(row=row, have=have, count=count, cost=cost, why_text=why_text))
    # Negative: a cell past the last upgrade shows nothing.
    for slot in range(len(HERO_ROWS), SLOTS):
        checks.eq(s, tag, f"Row{slot}", -1)
        for key in ("Shown", "IconShown", "NumShown"):
            checks.eq(s, tag, f"{key}{slot}", 0)
        checks.eq(s, tag, f"Text{slot}", "")
        checks.eq(s, tag, f"Tip{slot}", "")
    checks.eq(s, tag, "SlotsLost", 0)


def check_panel_rows(checks: Checks) -> None:
    """R-UPG-4, R-UPG-5: the card. An upgrade is an icon button with its rank
    number; the hover says the cost and why it cannot be bought; a closed one is gray."""
    s = "panel_rows"
    for tag in ("low", "poor", "open", "bought"):
        print(f"{s} raw {tag}: " + " ; ".join(str(checks.value(s, tag, f"Text{slot}")) for slot in range(SLOTS)))
        print(
            f"{s} raw {tag} look: "
            + " ; ".join(
                f"{checks.value(s, tag, f'Icon{slot}')} gray={checks.value(s, tag, f'Gray{slot}')}"
                for slot in range(len(HERO_ROWS))
            )
        )
    # The card is a command card: 5 x 3 cells.
    checks.eq(s, "", "cols", CARD_COLS)
    checks.eq(s, "", "cardRows", CARD_ROWS)
    checks.eq(s, "", "slots", SLOTS)
    _rows(checks, s, "low", {}, lambda row, have: WHY_LEVEL + str(HERO_ROWS[row][2]))
    _rows(checks, s, "poor", {}, lambda row, have: WHY_POOR)
    _rows(checks, s, "open", {}, lambda row, have: "")
    bought = {ROW_ARMOR: 1, ROW_DASH: HERO_ROWS[ROW_DASH][1]}
    _rows(checks, s, "bought", bought, lambda row, have: "")
    # Negative: player 2's panel got none of it.
    checks.eq(s, "", "p2Refreshes", checks.value(s, "", "p2Refreshes0"))
    checks.eq(s, "", "p2Panel", 0)


def check_buy_ok(checks: Checks) -> None:
    """R-UPG-6: one buy takes the cost, gives the rank, and the engine has the level."""
    s = "buy_ok"
    state_raw(checks, s, ("t0", "after", "p2"))
    cost = hero_cost(ROW_ARMOR, 1)
    checks.eq(s, "t0", "Ranks", ranks_word({}))
    checks.eq(s, "t0", "TechArmor", 0)
    checks.true(s, "", "bought")
    checks.eq(s, "after", "Last", OK)
    checks.eq(s, "after", "Minerals", ROOMY - cost)
    checks.eq(s, "after", "Vespene", ROOMY - cost)
    checks.eq(s, "after", "Ranks", ranks_word({ROW_ARMOR: 1}))
    checks.eq(s, "after", "RanksOn", ranks_word({ROW_ARMOR: 1}))
    checks.eq(s, "after", "TechArmor", 1)
    checks.eq(s, "after", "TechMissing", 0)
    # Negative: no other upgrade of player 1, and nothing of player 2.
    for key in ("TechEnergy", "TechAmmo", "TechStun", "TechBlast", "TechBurn"):
        checks.eq(s, "after", key, 0)
    checks.eq(s, "p2", "Ranks", ranks_word({}))
    checks.eq(s, "p2", "TechArmor", 0)
    checks.eq(s, "p2", "Minerals", 100)
    checks.eq(s, "p2", "Vespene", 100)


def _refused(checks: Checks, s: str, tag: str, want: Refusal) -> None:
    checks.false(s, tag, "Bought")
    checks.eq(s, tag, "Check", want.check)
    checks.eq(s, tag, "Minerals", want.minerals)
    checks.eq(s, tag, "Vespene", want.vespene)
    checks.eq(s, tag, "Ranks", ranks_word(want.ranks))
    checks.eq(s, tag, "TechArmor", want.ranks.get(ROW_ARMOR, 0))


def _roomy(check: int) -> Refusal:
    """A refusal that left the roomy wallet and no rank."""
    return Refusal(check=check, minerals=ROOMY, vespene=ROOMY, ranks={})


def check_buy_refuse(checks: Checks) -> None:
    """R-UPG-5, 6, 11: each reason alone refuses the buy and changes nothing."""
    s = "buy_refuse"
    tags = ("level", "minerals", "vespene", "noRow", "noRowLow", "noSeat", "noSeatHigh", "rank2", "max")
    state_raw(checks, s, tags)
    cost = hero_cost(ROW_ARMOR, 1)
    checks.eq(s, "", "cost", cost)
    _refused(checks, s, "level", _roomy(LEVEL))
    _refused(checks, s, "minerals", Refusal(check=POOR, minerals=cost - 1, vespene=ROOMY, ranks={}))
    _refused(checks, s, "vespene", Refusal(check=POOR, minerals=ROOMY, vespene=cost - 1, ranks={}))
    _refused(checks, s, "noRow", _roomy(NO_ROW))
    _refused(checks, s, "noRowLow", _roomy(NO_ROW))
    _refused(checks, s, "noSeat", _roomy(NO_PLAYER))
    _refused(checks, s, "noSeatHigh", _roomy(NO_PLAYER))
    # Only rank 1 needs the level: rank 2 is bought at level 1.
    checks.true(s, "", "rank2Bought")
    checks.eq(s, "rank2", "Level", 1)
    checks.eq(s, "rank2", "Ranks", ranks_word({ROW_ARMOR: 2}))
    checks.eq(s, "rank2", "TechArmor", 2)
    checks.eq(s, "rank2", "Minerals", ROOMY - hero_cost(ROW_ARMOR, 2))
    top = HERO_ROWS[ROW_ARMOR][1]
    _refused(checks, s, "max", Refusal(check=MAX, minerals=RICH, vespene=RICH, ranks={ROW_ARMOR: top}))


def check_buy_order(checks: Checks) -> None:
    """R-UPG-6: Ammunition bought to the last rank (21), each cost taken once; one more does nothing."""
    s = "buy_order"
    top = HERO_ROWS[ROW_AMMO][1]
    state_raw(checks, s, tuple(f"b{n}" for n in range(top + 2)))
    spent = 0
    first = checks.need_num(s, "b0", "Buys")
    for rank in range(1, top + 1):
        spent += hero_cost(ROW_AMMO, rank)
        checks.true(s, f"b{rank}", "Bought")
        checks.eq(s, f"b{rank}", "Ranks", ranks_word({ROW_AMMO: rank}))
        checks.eq(s, f"b{rank}", "TechAmmo", rank)
        checks.eq(s, f"b{rank}", "Minerals", RICH - spent)
        checks.eq(s, f"b{rank}", "Vespene", RICH - spent)
        if first is not None:
            checks.eq(s, f"b{rank}", "Buys", int(first) + rank)
    # Negative: past the last rank.
    last = f"b{top + 1}"
    checks.false(s, last, "Bought")
    checks.eq(s, last, "Last", MAX)
    checks.eq(s, last, "Ranks", ranks_word({ROW_AMMO: top}))
    checks.eq(s, last, "TechAmmo", top)
    checks.eq(s, last, "Minerals", RICH - spent)
    checks.eq(s, last, "TechMissing", 0)


def check_buy(checks: Checks) -> None:
    check_cost_table(checks)
    check_panel_rows(checks)
    check_buy_ok(checks)
    check_buy_refuse(checks)
    check_buy_order(checks)
