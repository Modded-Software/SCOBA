"""Loot reference profile checks (REQ-LOOT-UI).

One check function per scenario group, with the raw bank keys and wanted-value
tables each group reads. The framework (group list, map spec, dispatcher) lives
in spec.py; GROUP_CHECKS maps each group to its check here.
"""

from __future__ import annotations

from collections.abc import Callable

from testkit.checks import Checks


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
    # The live release decision log (loot.galaxy gt_LootDropLogSave): raw.
    checks.raw("droplog", "", DROPLOG_RAW)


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


def _hover(checks: Checks) -> None:
    checks.eq("hover", "", "ran", 1)
    checks.gt("hover", "", "screenW", 0)
    checks.gt("hover", "", "screenH", 0)
    checks.raw("hover", "", ("screenW", "screenH", "hoverCount", "tipVis", "tipName"))


# Slot UI (design D, drag only): key -> wanted value. Bag 0 slot 0 holds 5
# linen cloth (item 1); the bank take adds 4 more onto that stack.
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
    # Bank click: the cloth stacks onto bag 0 slot 0 (5 + 4).
    "bankTake": 4,
    "bankAfter": 0,
    "bankStack": 9,
    "bankEmpty": 0,
    "bankBag": 0,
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
    "bankTotal",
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


# The dummy's live drop log: rows r0 (newest) .. r19.
DROPLOG_RAW = (
    "n",
    *(f"r{k}{f}" for k in range(20) for f in ("From", "Run", "RunMs", "Hot", "HotMs", "To", "Result", "Stray")),
    *(f"r{k}e{e}{f}" for k in range(20) for e in range(8) for f in ("Pos", "In", "Ms", "Face")),
    "raiseN",
    *(f"z{k}{f}" for k in range(20) for f in ("Cid", "Why", "Ms", "Rank", "Run", "RunMs")),
    *(f"rank{c}" for c in range(7)),
)


# Design D (dragdrop): key -> wanted value. Item 4 is the sword (main hand),
# item 1 the linen cloth. Positive and negative cases side by side.
DRAGDROP_EQ: dict[str, int | str] = {
    "hookBad": 0,
    "tipBefore": 1,
    "stormTip": 0,
    "moveFrom": 0,
    "moveTo": 4,
    "moveCur": 0,
    "moveDropN": 1,
    "plainDropN": 0,
    # Held 1 s over the target: moved. Off the target before release: ground.
    "holdTo": 4,
    "holdFrom": 0,
    "offTo": 0,
    "offFrom": 4,
    # The hover flaps and ends on the dragged Button: still onto the slot.
    "flapTo": 4,
    "flapFrom": 0,
    # Ground drop: ask; Cancel keeps; Destroy removes; stale Destroy no-op.
    "confirmIdle": 0,
    "confirmVis": 1,
    "confirmItem": 4,
    "confirmText": "Destroy this item?",
    "confirmName": "Sharp Sword",
    "confirmOther": 0,
    "confirmKeepItem": 4,
    "confirmNoItem": 4,
    "confirmNoVis": 0,
    "confirmYesItem": 0,
    "confirmYesVis": 0,
    "confirmMovedVis": 0,
    "confirmMovedItem": 4,
    "confirmEmpty": 0,
    "refusedMsg": "Linen Cloth does not fit the Head slot",
    "stray": 0,
    "strayAfter": 0,
    # A drop on a bag between slots takes the slot hovered last there; with
    # none, the own bag puts it back (-3) and another bag its first empty.
    # Never the destroy dialog.
    "gapTo": 4,
    "gapFrom": 0,
    "gapDialog": 0,
    "gapOtherTo": 4,
    "gapOtherFrom": 0,
    "gapBackFrom": 4,
    "gapBackDialog": 0,
    "gapBackLog": -3,
    # Released over its own slot (its face flaps with it): back, no dialog.
    "ownFrom": 4,
    "ownLog": -3,
    "ownDialog": 0,
    "gapEmptyTo": 4,
    # Draw order ranks (5 top): the pointer entering a bag raises it, an exit
    # does not; while an item is dragged its bag stays on top; a drop lands
    # in a raised bag; a Click on the bag frame raises it.
    "hoverFrame": 5,
    "hoverFrameOther": 4,
    "hoverWhy": 7,
    "hoverItem": 5,
    "hoverFace": 5,
    "hoverExit": 4,
    "dragOwn": 5,
    "dragOver": 5,
    "dragOverOther": 4,
    "dragDropped": 5,
    "afterDrop": 5,
    "raisePanel": 5,
    "groundFrom": 4,
    "groundTo": 0,
    "groundCur": 0,
    "swapFrom": 1,
    "swapFromN": 5,
    "swapTo": 4,
    "swapCur": 0,
    "stackCur": 0,
    "bankTo": 4,
    "bankFrom": 0,
    "dollBadFrom": 1,
    "dollBadFromN": 5,
    "dollBadHead": 0,
    "dollBadCur": 0,
    "dollOkHand": 4,
    "dollOkFrom": 0,
    "dollBackHand": 4,
    "dollBackBag": 1,
    "dollBackBagN": 5,
    "dollBackCur": 0,
    "dropTip": 1,
    "fromBtnVis": 0,
    "toBtnVis": 1,
    "faceTo": 4,
    "faceFrom": 0,
    # The snap back pins the Button to its face at offset 0, 0.
    "homeX": 0,
    "homeY": 0,
    # A plain click on a slot Button moves nothing and picks nothing up.
    "clickCur": 0,
    "clickStill": 4,
    # The decision log, oldest first: drop (1 place), click (-2), ground (-1).
    "logN": 3,
    "log0Result": 1,
    "log1Result": -2,
    "log2Result": -1,
    "log1To": -1,
    "log2To": -1,
}
DRAGDROP_TRUE = (
    "dragging",
    "stormHoverClear",
    "moveDrop",
    "moveTotal",
    "moveIconTo",
    "moveIconFrom",
    "plainHover",
    "groundDrop",
    "holdDrop",
    "offDrop",
    "flapDrop",
    "confirmNoClick",
    "confirmYesClick",
    "confirmYesTotal",
    "confirmIcon",
    "ownDrop",
    "swapDrop",
    "swapTotal",
    "stackDrop",
    "bankDrop",
    "dollBadDrop",
    "dollOkDrop",
    "dollBackDrop",
    "homeRel",
    "dropHover",
    "faceDrop",
    "gapDrop",
    "gapOtherDrop",
    "gapBackDrop",
    "gapEmptyDrop",
    "raiseBagClick",
)
DRAGDROP_FALSE = ("moveDraggingAfter", "plainDrop", "confirmMovedYes", "raiseNotBag")
STACK_SUM = 8  # 3 cloth dropped onto 5 (loot_dragdrop.galaxy gf_DdSwapStack)


def _dragdrop(checks: Checks) -> None:
    for key, want in DRAGDROP_EQ.items():
        checks.eq("dragdrop", "", key, want)
    for key in DRAGDROP_TRUE:
        checks.true("dragdrop", "", key)
    for key in DRAGDROP_FALSE:
        checks.false("dragdrop", "", key)
    # Stack 3 onto 5: up to the cap on the target, the rest back on the origin.
    cap = checks.num("dragdrop", "", "stackCap")
    to_n = checks.num("dragdrop", "", "stackToN")
    from_item = checks.num("dragdrop", "", "stackFrom")
    want_to = None if cap is None else min(STACK_SUM, int(cap))
    want_from = None if cap is None else (0 if cap >= STACK_SUM else 1)
    checks.report("dragdrop", "stackToN", to_n == want_to, f"got={to_n} want={want_to} cap={cap}")
    checks.report("dragdrop", "stackFrom", from_item == want_from, f"got={from_item} want={want_from}")
    # The log names the slots: the drop from 0,0 to 0,3, then two from 0,3.
    pos00 = checks.num("dragdrop", "", "pos00")
    pos03 = checks.num("dragdrop", "", "pos03")
    for log_key, log_want in (("log0From", pos00), ("log0To", pos03), ("log1From", pos03), ("log2From", pos03)):
        got = checks.num("dragdrop", "", log_key)
        checks.report("dragdrop", log_key, got is not None and got == log_want, f"got={got} want={log_want}")
    checks.raw("dragdrop", "", ("log0Run", "log0HotMs", "confirmYesText", "confirmNoText"))


# Probe 3: counts per frame index (0..3 codes 1..4, 4..7 slots) and control
# event type (0..9), the non-hover event log, the global click log.
DRAGPROBE_RAW = (
    "evN",
    "clickN",
    "other",
    *(f"n{i}_{t}" for i in range(8) for t in range(10)),
    *(f"ev{n}{k}" for n in range(1, 61) for k in ("T", "C", "K", "B", "Slot", "In", "SlotT", "BtnT", "Storm")),
    *(f"click{n}{k}" for n in range(1, 31) for k in ("T", "B", "X", "Y")),
)


def _dragprobe(checks: Checks) -> None:
    # Operator-input probe (design C): only the hookups are asserted; the drag
    # data is raw (real input never fails a run).
    checks.eq("dragprobe", "", "ran", 1)
    for key in ("hookTop", "hookBag", "hookItem", "hookBtn", *(f"hookSlot{k}" for k in range(4))):
        checks.eq("dragprobe", "", key, 1)
    checks.raw("dragprobe", "", DRAGPROBE_RAW)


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
