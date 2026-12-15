"""Loot reference drag, state-machine and probe checks (REQ-LOOT-UI)."""

from __future__ import annotations

from testkit.checks import Checks

# The input state machine (dragdrop, loot_ui_sm): key -> wanted value.
# States as in loot_ui_sm; item 4 is the sword (main hand), item 1 the linen
# cloth; the bank's slot 0 is position 5 * 256. Positive and negative cases
# side by side.
IDLE, PICK, DRAG, PANEL, CONFIRM = 0, 1, 2, 3, 4
RAISE_HOVER = 7  # c_LOOT_RAISE_HOVER
SWORD, CLOTH = 4, 1
BANK0 = 5 * 256
HEAD_REFUSED = "Linen Cloth does not fit the Head slot"
DRAGDROP_EQ: dict[str, int | str] = {
    "hookBad": 0,
    # Click to pick up, click again to place. The pick stays, dimmed; empty
    # slots show their Buttons; the click's flicker is no lift.
    "pickState": PICK,
    "pickPos": 0,
    "pickStays": SWORD,
    "pickEmptyVis": 1,
    "pickTop": 0,
    "placeState": IDLE,
    "placeTo": SWORD,
    "placeFrom": 0,
    "placeEmptyVis": 0,
    "swapA": SWORD,
    "swapB": CLOTH,
    "swapBN": 5,
    "againState": IDLE,
    "againItem": SWORD,
    "refusedItem": CLOTH,
    "refusedMsg": HEAD_REFUSED,
    "refusedState": IDLE,
    "idleEmptyVis": 0,
    "cancelState": IDLE,
    "cancelItem": SWORD,
    "dollItem": SWORD,
    "dollFrom": 0,
    # A world click: nothing when idle; the destroy question with a pick.
    "worldIdleState": IDLE,
    "worldIdleDialog": 0,
    "worldState": CONFIRM,
    "worldDialog": 1,
    "worldItem": SWORD,
    "worldPick": -1,
    "confirmText": "Destroy this item?",
    "confirmName": "Sharp Sword",
    "confirmOther": 0,
    "keepState": IDLE,
    "keepItem": SWORD,
    "keepDialog": 0,
    "destroyState": IDLE,
    "destroyItem": 0,
    "escState": IDLE,
    "escItem": SWORD,
    "escDialog": 0,
    # The bank: a click picks up like any slot (operator 2026-12-14).
    "bankPickState": PICK,
    "bankPickPos": BANK0,
    "bankStays": SWORD,
    "bankToBag": SWORD,
    "bankAfter": 0,
    "bagToBank": SWORD,
    "bagToBankFrom": 0,
    # An engine drag: the lift enters DRAG, hides the tooltip, keeps the
    # source bag on top; the release moves; the Button goes home.
    "liftTipBefore": 1,
    "liftState": DRAG,
    "liftSrc": 0,
    "liftTip": 0,
    "liftTop": 0,
    "liftPick": -1,
    "moveState": IDLE,
    "moveTo": SWORD,
    "moveFrom": 0,
    "homeX": 0,
    "homeY": 0,
    "moveTip": 1,
    "moveFromVis": 0,
    "moveToVis": 1,
    "moveStray": 0,
    # The redraw after a drop sends a lift-like pair: no lift.
    "redrawState": IDLE,
    # A fast drag into bag 1: no pick, bag 1 under until the release.
    "fastTopOver": 0,
    "fastPickOver": -1,
    "fastA": SWORD,
    "fastB": CLOTH,
    "fastBN": 5,
    "fastTop": 1,
    "fastPick": -1,
    "fastState": IDLE,
    # The paperdoll: refused, accepted, a swap back refused.
    "dollBadHead": 0,
    "dollBadFrom": CLOTH,
    "dollBadMsg": HEAD_REFUSED,
    "dollBadResult": 0,
    "dollOkHand": SWORD,
    "dollOkFrom": 0,
    "dollBackHand": SWORD,
    "dollBackBag": CLOTH,
    "bankDragTo": SWORD,
    "bankDragFrom": 0,
    "dragsCur": 0,
    "dragsResets": 0,
    # A release on a bag frame: the slot entered last, else the first empty.
    # A wiggle: nothing moves (4), no pick, no question.
    "frameLast": SWORD,
    "frameFirst": SWORD,
    "wiggleItem": SWORD,
    "wiggleState": IDLE,
    "wigglePick": -1,
    "wiggleDialog": 0,
    "wiggleResult": 4,
    # Over the world: the question at the Click.
    "groundState": CONFIRM,
    "groundDialog": 1,
    "groundItem": SWORD,
    "groundPick": -1,
    "groundKeepState": IDLE,
    "groundKeepItem": SWORD,
    "askClickDialog": 0,
    "askClickState": PICK,
    # A release without a seen lift: a drop at the Click, never a pick.
    "noLiftState": IDLE,
    "noLiftPick": -1,
    "noLiftMissed": 1,
    "noLiftTo": SWORD,
    "noLiftFrom": 0,
    # Draw order: a frame hover raises (IDLE, PICK); a face or item hover
    # never; a click raises; a lift the source bag; a drop the target bag.
    # Bag 0, bag 1, doll open: the doll on top; frame 0 hovered: bag 0.
    "hoverTop": 0,
    "hoverWhy": RAISE_HOVER,
    "hoverFaceTop": 0,
    "hoverItemTop": 0,
    "hoverRaises": 1,
    "clickTop": 0,
    "pickHoverTop": 1,
    "dragTop": 0,
    "dragRaises": 0,
    "dropTop": 1,
    "frameClickTop": 0,
    # A bag frame drag the engine shows puts that bag on top; no tooltip
    # until its release. Plain frame clicks and quick hovers are no drag.
    "panelState": PANEL,
    "panelCid": 0,
    "panelTop": 0,
    "panelOverTop": 0,
    "panelOverTip": 0,
    "panelOverRaises": 0,
    "panelEndState": IDLE,
    "panelEndTop": 0,
    "panelAfterTop": 0,
    "panelAfterTip": 1,
    "panelClickState": IDLE,
    "panelHoverState": IDLE,
    "panelTickState": IDLE,
    "panelSwitchState": PANEL,
    "panelSwitchCid": 1,
    "panelSwitchTop": 1,
    "panelSwitchEnd": IDLE,
    "panelFalseState": IDLE,
    "panelFalseDialog": 0,
    "panelCount": 4,
    # Events no state takes change nothing; a broken invariant resets.
    "idleIgnored": 3,
    "idleState": IDLE,
    # A false lift (no real drag) ends on a frame click, world click or Esc;
    # a click on another item ends it and picks that item. Nothing moves.
    "falseClickState": IDLE,
    "falseWorldState": IDLE,
    "falseWorldDialog": 0,
    "falseEscState": IDLE,
    "falsePickState": PICK,
    "falsePickPos": 1,
    "falseCount": 4,
    "falseItemA": SWORD,
    "falseItemB": CLOTH,
    "safeState": IDLE,
    "safeResets": 1,
    "safeStray": 0,
    "safeDialog": 0,
    "safePickState": IDLE,
    "safePickPos": -1,
    "safePickResets": 2,
    "safeEmptyVis": 0,
}
DRAGDROP_TRUE = (
    "confirmIcon",
    "destroyTotal",
    "moveTotal",
    "moveIconTo",
    "moveIconFrom",
    "homeRel",
    "moveHover",
)
STACK_SUM = 8  # 3 cloth dragged onto 5 (loot_dragdrop2.galaxy gf_DdDrags)
# Picked icon tint, red percent (c_LOOT_UI_PICKDIM = 35; the engine rounds).
PICK_TINT_LO = 30
PICK_TINT_HI = 40
FULL_TINT_MIN = 95


def _dragdrop(checks: Checks) -> None:
    for key, want in DRAGDROP_EQ.items():
        checks.eq("dragdrop", "", key, want)
    for key in DRAGDROP_TRUE:
        checks.true("dragdrop", "", key)
    # Stack 3 onto 5: up to the cap on the target, the rest back on the origin.
    cap = checks.num("dragdrop", "", "stackCap")
    to_n = checks.num("dragdrop", "", "stackToN")
    from_item = checks.num("dragdrop", "", "stackFrom")
    want_to = None if cap is None else min(STACK_SUM, int(cap))
    want_from = None if cap is None else (0 if cap >= STACK_SUM else 1)
    checks.report("dragdrop", "stackToN", to_n == want_to, f"got={to_n} want={want_to} cap={cap}")
    checks.report("dragdrop", "stackFrom", from_item == want_from, f"got={from_item} want={want_from}")
    checks.raw("dragdrop", "", ("stackCap", "confirmYesText", "confirmNoText"))
    # Icon red component in percent. The engine rounds it (35 reads 34), so
    # a window: dimmed while picked, full when placed or put down.
    dim = checks.num("dragdrop", "", "pickTint")
    dim_ok = dim is not None and PICK_TINT_LO <= dim <= PICK_TINT_HI
    checks.report("dragdrop", "pickTint", dim_ok, f"got={dim} want={PICK_TINT_LO}..{PICK_TINT_HI}")
    for key in ("placeTint", "cancelTint"):
        full = checks.num("dragdrop", "", key)
        full_ok = full is not None and full >= FULL_TINT_MIN
        checks.report("dragdrop", key, full_ok, f"got={full} want>={FULL_TINT_MIN}")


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
