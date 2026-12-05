"""Upgrades checks, group `army`.

The Army tab (R-UPG-70 to 76). Harness:
testkit/galaxy/upgrades/upgrades_army.galaxy. The rows come from the game
data when the map runs (O-UPG-33), so the table is printed raw. Engine
state: the engine's count of each rank's upgrade for a player, the life a
Marine's shot takes, the wallet, dialog item visibility.
"""

from __future__ import annotations

from testkit.checks import Checks

from .upgrades_base import HERO_ROWS, MAX, OK, POOR, SLOTS, TAB_ARMY, numbers, raw_keys, words

TERRAN, ZERG = 1, 2  # c_UPG_RACE_TERRAN, c_UPG_RACE_ZERG
# The groups (SPEC-UPGRADES 9), in the order of the table.
GROUPS = (
    ("Engineering Bay", TERRAN),
    ("Armory", TERRAN),
    ("Barracks Tech Lab", TERRAN),
    ("Factory Tech Lab", TERRAN),
    ("Starport Tech Lab", TERRAN),
    ("Ghost Academy", TERRAN),
    ("Fusion Core", TERRAN),
    ("Evolution Chamber", ZERG),
    ("Spawning Pool", ZERG),
    ("Baneling Nest", ZERG),
    ("Roach Warren", ZERG),
    ("Hydralisk Den", ZERG),
    ("Lair", ZERG),
    ("Spire", ZERG),
    ("Infestation Pit", ZERG),
    ("Ultralisk Cavern", ZERG),
)
SHOWN = [i for i, (_, race) in enumerate(GROUPS) if race == TERRAN]
# The row the buy uses: the game data's numbers (liberty AbilData.xml, EngineeringBayResearch).
KNOWN = "TerranInfantryWeapons"
KNOWN_GROUP = "Engineering Bay"
KNOWN_COSTS = (100, 175, 250)  # minerals and gas each
RANK_HIT = 1000  # each rank: +1 on the Marine's shot, x 1000
HIT_SLACK = 50  # x 1000: the target's regeneration between shots
ARMY_RANKS_MAX = 7  # the most ranks one army row has
STEP_KEYS = ("Bought", "Check", "Rank", "PaidMinerals", "PaidVespene", "Techs", "Techs2", "Hit", "HitOther")


def _techs(rank: int, ranks: int = len(KNOWN_COSTS)) -> str:
    """The engine's count of each rank's upgrade, as gf_UgrTechs writes it."""
    return "1" * rank + "0" * (ranks - rank)


def check_table(checks: Checks) -> None:
    """R-UPG-70 to 72: the groups and rows the game data gave, both races."""
    s = "army_table"
    raw_keys(
        checks,
        s,
        "",
        (
            "groups",
            "groupsLost",
            "groupsMissing",
            "rows",
            "rowsLost",
            "badTech",
            "holes",
            "terranRows",
            "zergRows",
            "shownRace",
        ),
    )
    for i in range(len(GROUPS)):
        raw_keys(checks, s, f"g{i}", ("Name", "Race", "Count", "Rows"))
    checks.eq(s, "", "groups", len(GROUPS))
    for key in ("groupsLost", "groupsMissing", "rowsLost", "badTech", "holes"):
        checks.eq(s, "", key, 0)
    checks.eq(s, "", "shownRace", TERRAN)
    # R-UPG-71: both races are in the table.
    checks.gt(s, "", "terranRows", 0)
    checks.gt(s, "", "zergRows", 0)
    # The card and the strip are icons: every army row and every group has
    # one in the game data.
    raw_keys(checks, s, "", ("groupsNoIcon", "rowsNoIcon"))
    checks.eq(s, "", "groupsNoIcon", 0)
    checks.eq(s, "", "rowsNoIcon", 0)
    total = 0
    for i, (name, race) in enumerate(GROUPS):
        checks.eq(s, f"g{i}", "Name", name)
        checks.eq(s, f"g{i}", "Race", race)
        icon = checks.text(s, f"g{i}", "Icon")
        has_icon = icon is not None and icon.lower().endswith(".dds")
        checks.report(s, f"g{i} has its building's icon", has_icon, f"icon={icon!r}")
        checks.gt(s, f"g{i}", "Count", 0)
        count = checks.whole(s, f"g{i}", "Count")
        total += 0 if count is None else count  # a missing count already failed the check above
        rows = words(checks, s, f"g{i}", "Rows")
        ranks = [word.rpartition(":")[2] for word in rows]
        checks.report(
            s,
            f"g{i} every row has 1 to {ARMY_RANKS_MAX} ranks",
            len(rows) == count and all(rank.isdigit() and 1 <= int(rank) <= ARMY_RANKS_MAX for rank in ranks),
            f"rows={len(rows)} count={count} ranks={ranks}",
        )
    army_rows = checks.whole(s, "", "rows")
    checks.report(
        s,
        "every army row is in one group",
        army_rows == len(HERO_ROWS) + total,
        f"rows={army_rows} hero={len(HERO_ROWS)} in groups={total}",
    )
    terran, zerg = checks.whole(s, "", "terranRows"), checks.whole(s, "", "zergRows")
    race_ok = terran is not None and zerg is not None and terran + zerg == total
    checks.report(s, "every army row has a race", race_ok, f"terran={terran} zerg={zerg} in groups={total}")
    # One row the game data is known for: three ranks, its costs, no open level.
    raw_keys(
        checks,
        s,
        "",
        (
            "knownRow",
            "knownRanks",
            "knownLevel",
            "knownTab",
            "knownGroup",
            "knownIcon",
            "knownMinerals",
            "knownVespene",
            "knownTechs",
        ),
    )
    checks.gt(s, "", "knownRow", len(HERO_ROWS) - 1)
    checks.eq(s, "", "knownRanks", len(KNOWN_COSTS))
    checks.eq(s, "", "knownLevel", 0)
    checks.eq(s, "", "knownTab", TAB_ARMY)
    checks.eq(s, "", "knownGroup", KNOWN_GROUP)
    checks.report(
        s,
        "the known row has an icon",
        bool(checks.text(s, "", "knownIcon")),
        f"icon={checks.value(s, '', 'knownIcon')}",
    )
    for key in ("knownMinerals", "knownVespene"):
        got = numbers(checks, s, "", key)
        checks.report(s, f"{key} are the game data's", got == list(KNOWN_COSTS), f"got={got} want={list(KNOWN_COSTS)}")
    want = [f"{KNOWN}Level{rank}" for rank in range(1, len(KNOWN_COSTS) + 1)]
    checks.report(
        s, "one upgrade a rank", words(checks, s, "", "knownTechs") == want, f"got={words(checks, s, '', 'knownTechs')}"
    )


def check_buy(checks: Checks) -> None:
    """R-UPG-72 to 74: the buy, rank by rank, at level 1, and what the engine does with it."""
    s = "army_buy"
    top = len(KNOWN_COSTS)
    tags = ("poor", *(f"b{rank}" for rank in range(1, top + 2)))
    for tag in tags:
        raw_keys(checks, s, tag, STEP_KEYS)
    checks.gt(s, "", "row", len(HERO_ROWS) - 1)
    checks.eq(s, "", "level", 1)
    checks.eq(s, "", "ranks", top)
    checks.eq(s, "", "techMissing", 0)
    base = checks.num(s, "poor", "Hit")
    checks.gt(s, "poor", "Hit", 0)

    def step(tag: str, bought: bool, code: int, rank: int, cost: int) -> None:
        checks.eq(s, tag, "Bought", bought)
        checks.eq(s, tag, "Check", code)
        checks.eq(s, tag, "Rank", rank)
        checks.eq(s, tag, "PaidMinerals", cost)
        checks.eq(s, tag, "PaidVespene", cost)
        checks.eq(s, tag, "Techs", _techs(rank))
        # R-UPG-74: the player's Marine hits harder by the rank.
        want = None if base is None else base + RANK_HIT * rank
        hit = checks.num(s, tag, "Hit")
        checks.report(
            s,
            f"{tag} own Marine's hit",
            hit is not None and want is not None and abs(hit - want) <= HIT_SLACK,
            f"got={hit} want={want}",
        )
        # Negative: player 2 has no rank and its Marine hits as before.
        checks.eq(s, tag, "Techs2", _techs(0))
        checks.eq(s, tag, "HitOther", base)

    # Negative: too poor.
    step("poor", False, POOR, 0, 0)
    for rank in range(1, top + 1):
        step(f"b{rank}", True, OK, rank, KNOWN_COSTS[rank - 1])
    # Negative: past the last rank.
    step(f"b{top + 1}", False, MAX, top, 0)
    # R-UPG-75: a hired Marine hits with its new player's ranks at once.
    raw_keys(checks, s, "", ("hiredHit", "leftHit", "hiredOwner", "leftOwner"))
    checks.eq(s, "", "hiredOwner", 1)
    checks.eq(s, "", "leftOwner", 2)
    checks.eq(s, "", "hiredHit", None if base is None else base + RANK_HIT * top)
    # Negative: a Marine that left the player keeps none of the ranks.
    checks.eq(s, "", "leftHit", base)


def check_panel(checks: Checks) -> None:
    """R-UPG-70, 71: a group is an icon button and shows its upgrades on the card;
    the hidden race has no button, no icon and no page."""
    s = "army_panel"
    raw_keys(checks, s, "", ("firstSel", "noneSelKept", "heroSlots", "heroGroupButton", "heroGroupIcon"))
    for i in range(len(GROUPS)):
        raw_keys(checks, s, f"g{i}", ("Sel", "Slots", "Wrong", "Lost", "Button", "Icon", "Slot0"))
    checks.eq(s, "", "firstSel", SHOWN[0])
    for i, (_, race) in enumerate(GROUPS):
        tag = f"g{i}"
        checks.eq(s, tag, "Wrong", 0)
        # Every upgrade of a group has a cell: a research list fits a command card.
        checks.eq(s, tag, "Lost", 0)
        if race == TERRAN:
            checks.eq(s, tag, "Sel", i)
            checks.eq(s, tag, "Button", 1)
            checks.eq(s, tag, "Icon", 1)
            checks.eq(s, tag, "Slot0", 1)
            slots = numbers(checks, s, tag, "Slots")
            count = checks.whole("army_table", tag, "Count")
            checks.report(
                s,
                f"{tag} shows its rows",
                count is not None and bool(slots) and len(slots) == min(count, SLOTS) and min(slots) >= len(HERO_ROWS),
                f"slots={slots} rows={count}",
            )
        else:
            # Negative: the group of the hidden race is not shown, and has no button.
            checks.eq(s, tag, "Sel", SHOWN[-1])
            checks.eq(s, tag, "Button", 0)
            checks.eq(s, tag, "Icon", 0)
            checks.eq(s, tag, "Slots", checks.value(s, f"g{SHOWN[-1]}", "Slots"))
    checks.eq(s, "", "noneSelKept", 1)
    # The Hero tab: the nine hero rows, no army row, no group button or icon.
    checks.report(
        s,
        "the Hero tab shows the hero rows",
        numbers(checks, s, "", "heroSlots") == list(range(len(HERO_ROWS))),
        f"got={numbers(checks, s, '', 'heroSlots')}",
    )
    checks.eq(s, "", "heroGroupButton", 0)
    checks.eq(s, "", "heroGroupIcon", 0)


def check_army(checks: Checks) -> None:
    check_table(checks)
    check_buy(checks)
    check_panel(checks)
