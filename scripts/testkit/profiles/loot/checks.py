"""Loot reference profile checks (REQ-LOOT-UI).

One check function per scenario group, with the raw bank keys and wanted-value
tables each group reads. The framework (group list, map spec, dispatcher) lives
in spec.py; GROUP_CHECKS maps each group to its check here.
"""

from __future__ import annotations

from collections.abc import Callable

from testkit.checks import Checks

from .checks_drag import _dragdrop, _dragprobe


def _bags(checks: Checks) -> None:
    checks.eq("bags", "", "placed", 3)
    checks.eq("bags", "", "slot0Item", 1)
    checks.eq("bags", "", "slot0Count", 3)
    checks.eq("bags", "", "bag1Vis0", 0)
    checks.eq("bags", "", "bag0Vis", 1)
    checks.eq("bags", "", "bag0Vis2", 0)
    checks.eq("bags", "", "slot1Item", 2)
    checks.eq("bags", "", "slot1Count", 2)


def _cursor(checks: Checks) -> None:
    checks.true("cursor", "", "pickup")
    checks.eq("cursor", "", "curItem", 1)
    checks.eq("cursor", "", "curCount", 5)
    checks.eq("cursor", "", "slot0After", 0)
    checks.false("cursor", "", "pickupFull")
    checks.eq("cursor", "", "place", 1)
    checks.eq("cursor", "", "slot1Item", 1)
    checks.eq("cursor", "", "curAfterPlace", 0)
    checks.eq("cursor", "", "stack", 2)
    checks.eq("cursor", "", "slot2Count", 8)
    checks.eq("cursor", "", "curAfterStack", 0)
    checks.eq("cursor", "", "swap", 3)
    checks.eq("cursor", "", "slot3Item", 1)
    checks.eq("cursor", "", "curSwapItem", 2)
    checks.eq("cursor", "", "curSwapCount", 1)
    checks.true("cursor", "", "split")
    checks.eq("cursor", "", "splitCur", 4)
    checks.eq("cursor", "", "splitSlot", 6)
    checks.true("cursor", "", "combine")
    checks.eq("cursor", "", "combineSlot", 10)
    checks.eq("cursor", "", "combineCur", 0)
    checks.false("cursor", "", "placeEmpty")


def _loot(checks: Checks) -> None:
    checks.eq("loot", "", "n", 5)
    checks.eq("loot", "", "money0", 12345)
    checks.eq("loot", "", "winVis", 1)
    checks.true("loot", "", "take0")
    checks.eq("loot", "", "bagItem1", 3)
    checks.false("loot", "", "take0Again")
    checks.eq("loot", "", "autoTaken", 4)
    checks.eq("loot", "", "moneyAfter", 12345)
    checks.eq("loot", "", "winMoneyAfter", 0)
    checks.eq("loot", "", "page", 1)
    checks.eq("loot", "", "winVis2", 0)


def _rolls(checks: Checks) -> None:
    checks.eq("rolls", "", "winnerHigh", 2)
    checks.eq("rolls", "", "p2Has", 1)
    checks.eq("rolls", "", "winnerNeed", 1)
    checks.eq("rolls", "", "p1Has", 5)
    checks.eq("rolls", "", "winnerPass", 0)
    checks.eq("rolls", "", "passValue", 0)


def _master(checks: Checks) -> None:
    checks.false("master", "", "notMaster")
    checks.true("master", "", "assign")
    checks.eq("master", "", "p2Item", 6)
    checks.false("master", "", "assignAgain")


def _history(checks: Checks) -> None:
    checks.gt("history", "", "n", 2)
    last = checks.text("history", "", "last")
    first = checks.text("history", "", "first")
    checks.report("history", "last is a use", "Used" in (last or ""), f"last={last!r}")
    checks.report("history", "first is a loot", "Looted" in (first or ""), f"first={first!r}")


def _paperdoll(checks: Checks) -> None:
    checks.true("paperdoll", "", "equip")
    checks.eq("paperdoll", "", "dollItem", 4)
    checks.eq("paperdoll", "", "bagAfter", 0)
    checks.eq("paperdoll", "", "bagSwap", 4)
    checks.eq("paperdoll", "", "dollStill", 4)
    checks.false("paperdoll", "", "equipMaterial")


def _bank(checks: Checks) -> None:
    checks.true("bank", "", "store")
    checks.eq("bank", "", "bankItem", 1)
    checks.eq("bank", "", "bankCount", 3)
    checks.eq("bank", "", "bagAfter", 0)
    checks.false("bank", "", "storeFromBank")


def _ui(checks: Checks) -> None:
    checks.eq("ui", "", "barVis", 1)
    checks.eq("ui", "", "bag0Vis", 1)
    checks.eq("ui", "", "slot0Vis", 1)
    checks.eq("ui", "", "slot1Vis", 0)
    checks.eq("ui", "", "winVis", 1)
    checks.eq("ui", "", "winVis2", 0)


def _drag(checks: Checks) -> None:
    checks.eq("drag", "", "hook0", 1)
    checks.eq("drag", "", "hookSlot", 1)
    checks.true("drag", "", "align0")
    checks.true("drag", "", "align1")
    checks.true("drag", "", "rightOf")
    checks.true("drag", "", "aboveBar")
    checks.eq("drag", "", "visOpen", 1)
    checks.eq("drag", "", "visShut", 0)


def _items(checks: Checks) -> None:
    checks.eq("items", "", "catalogN", 29)
    checks.eq("items", "", "given", 29)
    checks.eq("items", "", "covered", 19)
    checks.eq("items", "", "equipped", 19)
    checks.false("items", "", "equipMaterial")
    checks.true("items", "", "usePotion")
    checks.eq("items", "", "potionAfter", 0)


def _dummy(checks: Checks) -> None:
    checks.eq("dummy", "", "given", 29)
    checks.eq("dummy", "", "bag0Vis", 1)
    checks.eq("dummy", "", "slot0Vis", 1)
    # The live state machine log (loot.galaxy gt_LootDropLogSave): raw.
    checks.raw("smlog", "", SMLOG_RAW)


def _tooltip(checks: Checks) -> None:
    checks.eq("tooltip", "", "lookup", 6)
    checks.eq("tooltip", "", "lookupEmpty", 0)
    checks.eq("tooltip", "", "vis", 1)
    checks.eq("tooltip", "", "vis2", 0)
    name = checks.text("tooltip", "", "name")
    checks.report("tooltip", "name", name == "Crown of Might", f"name={name!r}")
    bind = checks.text("tooltip", "", "bind")
    checks.report("tooltip", "bind", bind == "Binds when picked up", f"bind={bind!r}")
    slot = checks.text("tooltip", "", "slot")
    checks.report("tooltip", "slot", slot == "Head Cloth", f"slot={slot!r}")
    price = checks.text("tooltip", "", "price")
    checks.report("tooltip", "price", "Sell Price" in (price or ""), f"price={price!r}")
    cons_type = checks.text("tooltip", "", "consType")
    checks.report("tooltip", "consType", cons_type == "Consumable", f"consType={cons_type!r}")
    cons_stack = checks.text("tooltip", "", "consStack")
    checks.report("tooltip", "consStack", cons_stack == "Max Stack: 5", f"consStack={cons_stack!r}")
    # One wrapping Label holds every line (operator 2026-12-14); a
    # consumable's Label has no bind line.
    checks.raw("tooltip", "", ("text",))
    for key in ("textName", "textPrice", "textNoBind"):
        checks.true("tooltip", "", key)
    # Rows by greedy word wrap at 23 characters (loot_ui_tip c_LOOT_TIP_CHARS).
    checks.eq("tooltip", "", "rowsCrown", 4)
    checks.eq("tooltip", "", "rowsOne", 1)
    checks.eq("tooltip", "", "rowsLong", 4)
    checks.eq("tooltip", "", "rowsWord", 3)


def _hover(checks: Checks) -> None:
    checks.eq("hover", "", "ran", 1)
    checks.gt("hover", "", "screenW", 0)
    checks.gt("hover", "", "screenH", 0)
    checks.raw("hover", "", ("screenW", "screenH", "hoverCount", "tipVis", "tipName"))


# Slot UI (design D): key -> wanted value. Bag 0 slot 0 holds 5 linen cloth
# (item 1).
SLOTUI_EQ: dict[str, int | str] = {
    # Slot Buttons: pinned to their faces, shown only with their bag, per player.
    "pinBad": 0,
    "btnShut": 0,
    "btnOpen": 1,
    "btnEmpty": 0,
    # Draw order ranks (0 bottom, 5 top): the opened bag goes on top, the
    # next one opened above it; other players keep their own order.
    "zBag0": 5,
    "zBag1": 5,
    "zBag0After": 4,
    "zBag0Other": 0,
    "btnOther": 0,
    "btnOtherPlayer": 0,
    "btnClosed": 0,
    # Tooltip on the hovered slot Button; none on an empty slot.
    "tipVis": 1,
    "tipEmpty": 0,
    "closeTip": 0,
    # Lookup: another player's bank, the bag bar and a face are no slot.
    "posBankOther": -1,
    "posBar": -1,
    # Backend cancel: origin taken, auto-placed, nothing lost.
    "cancelCur": 0,
    "cancelSlot1": 4,
    # Pager: 5 entries, 4 per page: 0 -> 1 -> 0.
    "page0": 0,
    "page1": 1,
    "pageWrap": 0,
    # Labels: frame names, paperdoll slot names, empty paperdoll tooltip.
    "title0": "Backpack (16 slots)",
    "title1": "Bag 1 (8 slots)",
    "titleDoll": "Equipment",
    "dollLabel0": "Head",
    "dollLabel14": "Main Hand",
    "dollLabel18": "Tabard",
    "dollLabelGap": 132,
    "dollW": 276,
    "dollTipVis": 1,
    "dollTipName": "Head",
    "dollTipEmpty": "Empty",
}
SLOTUI_TRUE = (
    "tipRel",
    "iconOk",
    "staleExitKept",
    "exitCleared",
    "closeCleared",
    "posDoll",
    "posBank",
    "posFace",
    "cancelIdle",
    "cancelPick",
    "cancel",
    "cancelTotal",
)


def _slotui(checks: Checks) -> None:
    for key, want in SLOTUI_EQ.items():
        checks.eq("slotui", "", key, want)
    for key in SLOTUI_TRUE:
        checks.true("slotui", "", key)
    name = checks.text("slotui", "", "tipName")
    checks.report("slotui", "tipName", name == "Linen Cloth", f"tipName={name!r}")
    count = checks.text("slotui", "", "count")
    checks.report("slotui", "count", count == "5", f"count={count!r}")


# The dummy's live state machine log: counters, transitions t0 (newest) ..
# t31, raises z0 .. z19, ranks.
SMLOG_RAW = (
    "n",
    "state",
    "ignored",
    "resets",
    "missed",
    "drops",
    "falses",
    "panels",
    *(f"t{k}{f}" for k in range(32) for f in ("From", "To", "Ev", "Pos", "Ms")),
    "raiseN",
    *(f"z{k}{f}" for k in range(20) for f in ("Cid", "Why", "Ms", "Rank")),
    *(f"rank{c}" for c in range(7)),
)


GROUP_CHECKS: dict[str, Callable[[Checks], None]] = {
    "bags": _bags,
    "cursor": _cursor,
    "loot": _loot,
    "rolls": _rolls,
    "master": _master,
    "history": _history,
    "paperdoll": _paperdoll,
    "bank": _bank,
    "ui": _ui,
    "drag": _drag,
    "items": _items,
    "dummy": _dummy,
    "tooltip": _tooltip,
    "hover": _hover,
    "slotui": _slotui,
    "dragdrop": _dragdrop,
    "dragprobe": _dragprobe,
}
