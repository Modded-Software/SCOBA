# REQ-LOOT-UI: end-to-end loot UI (bags, loot window, item manipulation)

Scope: the player-facing loot UI only. Bags and the bag bar, the loot window,
item manipulation (pickup, place, swap, stack, split, combine, use, destroy,
sell, equip), group loot rolls, the master looter, and loot history. The
character equipment paperdoll is in scope as a drop target. Item stats, class
restriction math, attribute effects and itemisation are OUT of scope here; an
item is treated as display data (identity, icon, name, quality, count, stack
size, bind state, lock state) only.

Source: operator, 2026-12-13 ("find the actual client code ... develop proper
REQ and SPEC documentation for an end-to-end loot system, the bags, loot
window, item manipulation mechanics ... we care about the UI ... Just the UI
implementation"). Behaviour is modelled on the World of Warcraft client UI and
the AzerothCore server contract. Reference inventory: SPEC-LOOT-UI section 1.

This is a design requirement set. Nothing here is implemented or in-game
verified yet. Verification is pending (section 14). "Operator check" marks the
things only a person can judge (look, feel, sound).

## 1. Bag bar and backpack

- R-LOOT-1 A bag bar sits at the bottom right of the view. It has one backpack
  button and four bag-slot buttons (bag 1..4), right to left. Each bag button
  shows the icon of the bag item in that slot, or an empty slot face. The
  backpack button shows the backpack icon. (WoW `MainMenuBarBagButtons`.)
- R-LOOT-2 Clicking a bag button toggles that bag's frame. Clicking the
  backpack button toggles the backpack. A checked button means its frame is
  open. Opening or closing affects only the player who clicked (R-LOOT-40).
- R-LOOT-3 A "open all bags" action opens the backpack and every equipped bag;
  a "close all bags" action closes them. A single toggle-all key cycles: if any
  bag is closed it opens all, else it closes all. (WoW `ToggleAllBags`,
  `OpenAllBags`, `CloseAllBags`.)
- R-LOOT-4 A bag slot with no bag item shows an empty face and its button opens
  nothing. The backpack is always present.

## 2. Bag frames (containers)

- R-LOOT-5 Each bag is a frame with a title (the bag name), a portrait icon, and
  a grid of item slots. The grid is 4 columns wide. Rows = ceil(slots / 4).
  The backpack starts at 16 slots (4 rows). A bag frame shows exactly as many
  slots as its bag item defines. (WoW `ContainerFrame`, `NUM_CONTAINER_COLUMNS`
  4, `BACKPACK_BASE_SIZE` 16.)
- R-LOOT-6 Bag frames stack upward from the bottom right. The first open frame
  anchors bottom right; each next frame anchors above the previous one. When
  the stack would exceed the view height it starts a new column to the left.
  Frames scale down (to a floor of 0.75) so they fit. (WoW
  `UpdateContainerFrameAnchors`, `CONTAINER_SCALE` 0.75.)
- R-LOOT-7 A fixed pool of container frames is reused. Opening a bag assigns a
  free frame to that bag id; closing frees it. The pool is large enough for the
  backpack plus all bag slots plus bank bags. (WoW `NUM_CONTAINER_FRAMES` 13,
  `ContainerFrame_GetOpenFrame`.)
- R-LOOT-8 A bag frame has a close button. Closing it frees the frame and
  unchecks its bag button. The backpack frame shows a money display (gold,
  silver, copper); other bag frames do not. (WoW `ContainerFrame_OnHide`,
  `MoneyFrame`.)
- R-LOOT-9 Slot order fills bottom row first, right to left, then upward. Slot
  index 1 is the bottom right slot. (WoW `ContainerFrame_GenerateFrame` index
  = size - i + 1.)

## 3. Slot rendering

- R-LOOT-10 An occupied slot shows the item icon, a stack count when count > 1,
  and a border coloured by item quality. An empty slot shows the empty slot
  face. Quality colours: poor grey, common white, uncommon green, rare blue,
  epic purple, legendary orange, heirloom/artifact gold. (WoW
  `SetItemButtonTexture`, `SetItemButtonCount`, `SetItemButtonQuality`,
  `ITEM_QUALITY_COLORS`.)
- R-LOOT-11 A locked item (being moved, rolled, or in a pending trade) renders
  desaturated and cannot be picked up until unlocked. (WoW
  `SetItemButtonDesaturated`, `ITEM_LOCK_CHANGED`.)
- R-LOOT-12 An item with an active cooldown shows a cooldown spiral over its
  icon and a dimmed icon while unusable. (WoW `ContainerFrame_UpdateCooldown`,
  `CooldownFrame_Set`.)
- R-LOOT-13 A newly looted item shows a "new item" glow until the player hovers
  it or closes the bag. (WoW `C_NewItems`, `NewItemTexture`, `flashAnim`.)
- R-LOOT-14 A quest item shows a quest marker (! for a quest start, ? border for
  a quest item). (WoW `IconQuestTexture`, `GetContainerItemQuestInfo`.)
- R-LOOT-15 When a search filter is active, slots that do not match are dimmed
  with a search overlay; matching slots stay bright. (WoW
  `ContainerFrame_UpdateSearchResults`, `searchOverlay`,
  `INVENTORY_SEARCH_UPDATE`.)

## 4. Cursor and drag/drop

- R-LOOT-16 Left-clicking an occupied slot with an empty cursor picks the item
  up onto the cursor. The slot empties. The cursor now carries the item and
  shows its icon following the mouse. (WoW `PickupContainerItem`,
  `CursorHasItem`.)
- R-LOOT-17 Left-clicking a slot while the cursor carries an item places it:
  into an empty slot (move), onto a different item (swap), or onto a stackable
  same item (combine up to the stack cap, remainder stays on cursor). (WoW
  cursor place/swap/stack; server `CMSG_SWAP_ITEM`, `CMSG_AUTOSTORE_BAG_ITEM`.)
- R-LOOT-18 Left-dragging a slot is equivalent to pickup; dropping on a target
  slot is equivalent to place. Drag works across bags, the backpack, equipment
  slots, the loot window, a vendor, a trade window, and the bank. (WoW
  `RegisterForDrag("LeftButton")`, `ContainerFrameItemButton_OnDrag`.)
- R-LOOT-19 Left-clicking the cursor item on the world (no slot) drops it to the
  ground if the item is droppable; otherwise it stays on the cursor. Right-click
  or Escape clears the cursor, returning the item to its origin slot. (WoW
  `DropCursorMoney`/`ClearCursor`, drop-on-ground.)
- R-LOOT-20 The cursor can carry money (from a loot money slot or a trade). A
  money cursor deposits into a money target or drops to the ground. (WoW
  `GetCursorInfo` type "money", `DropCursorMoney`.)
- R-LOOT-21 A pickup/place that the backend rejects (full bag, wrong slot type,
  locked item, bind confirmation needed) leaves the cursor and slots unchanged
  and shows an error message in the error area (R-UI-13). (Server
  `InventoryResult` / `EQUIP_ERR_*`.)

## 5. Item manipulation

- R-LOOT-22 Right-clicking a bag item uses it: consumable applies its effect,
  equippable item auto-equips to its slot, a readable item opens its text, a
  container item opens its bag. With a vendor open, right-click sells instead.
  (WoW `UseContainerItem`, `ContainerFrameItemButton_OnClick` right branch.)
- R-LOOT-23 Modified-click (shift) on a stackable item with count > 1 opens the
  split-stack frame. (WoW `IsModifiedClick("SPLITSTACK")`,
  `OpenStackSplitFrame`.)
- R-LOOT-24 The split-stack frame shows the current split count, a minus and a
  plus button, a numeric entry, and OK/Cancel. Minus/plus step by the minimum
  split (1). Typing digits builds the count. Enter accepts, Escape cancels,
  left/right arrow step. The count is clamped to [1, stack-1] for a split (a
  full-stack move is a move, rather than a split). OK splits the stack: the chosen
  count goes to the cursor (or a target slot), the rest stays. (WoW
  `StackSplitFrame`.)
- R-LOOT-25 Combining: dropping a stack onto a same-item stack merges up to the
  item's stack cap; any overflow remains on the cursor. Two partial stacks of
  the same item combine when one is dropped on the other. (Server
  `CanStoreItem` stack merge.)
- R-LOOT-26 An item can be destroyed from the cursor or a slot via a destroy
  action with a confirmation popup for valuable items. Soulbound/no-destroy
  items cannot be destroyed. (WoW `StaticPopup` destroy; server
  `CMSG_DESTROYITEM`, `ITEM_FLAG_NO_USER_DESTROY`.)
- R-LOOT-27 Selling: with a vendor open, right-click or drag-to-vendor sells the
  item for its sell price times count; the item leaves the bag and money is
  added. A buyback tab lists recently sold items for repurchase. (WoW
  `MerchantFrame`; server `CMSG_SELL_ITEM`, `CMSG_BUYBACK_ITEM`.)
- R-LOOT-28 Auto-equip: right-clicking an equippable item finds its equipment
  slot; if occupied, the equipped item swaps back to the bag (or the first free
  slot). An item that cannot be equipped shows an error. (Server
  `CMSG_AUTOEQUIP_ITEM`, `FindEquipSlot`.)
- R-LOOT-29 Auto-store: dropping an item on a bag (not a specific slot) stores it
  in the first free slot of that bag, or the first free slot anywhere if the
  target bag is full. (Server `CMSG_AUTOSTORE_BAG_ITEM`, `CMSG_AUTOSTORE_LOOT_ITEM`.)
- R-LOOT-30 A bind-on-pickup item shows a confirmation popup before it is looted
  or equipped ("This item binds when picked up. Are you sure?"). Confirming
  binds it; cancelling leaves it. (WoW `StaticPopup` LOOT_BIND / EQUIP_BIND.)

## 6. Loot window

- R-LOOT-31 Interacting with a lootable source (corpse, chest, node) opens a
  loot window listing its loot slots. The window shows a portrait (the dead
  target / a chest / a fishing icon) and a title. (WoW `LootFrame`,
  `LootFrame_Show`, `LootFramePortraitOverlay`.)
- R-LOOT-32 The loot window shows up to 4 slot buttons per page. Each slot shows
  icon, name (quality coloured), and count. A money slot shows the gold amount.
  A locked slot (no permission) renders red and cannot be looted. (WoW
  `LOOTFRAME_NUMBUTTONS` 4, `LootFrame_UpdateButton`, `LOOT_SLOT_TYPE_LOCKED`.)
- R-LOOT-33 When there are more than 4 loot items the window pages: 3 item slots
  plus a page control per page, with up/down (next/prev) buttons. Page 1 hides
  the up button; the last page hides the down button. (WoW
  `LootFrame_PageUp`/`PageDown`, `numLootToShow`.)
- R-LOOT-34 Clicking a loot slot loots it into the player's bags (auto-store).
  The slot then clears. When the last item is looted the window closes and the
  source becomes unlootable. (WoW `LootButton_OnClick` → `LootSlot`; server
  `CMSG_AUTOSTORE_LOOT_ITEM`, `DoLootRelease`.)
- R-LOOT-35 A loot money slot is looted by clicking it; the money is added (and
  split among nearby group members under group loot). The money slot clears.
  (WoW money slot; server `CMSG_LOOT_MONEY`, `HandleLootMoneyOpcode`.)
- R-LOOT-36 Auto-loot: with auto-loot on, opening a loot window loots every
  allowed slot automatically at a fixed rate (delay 0.3 s, then one slot per
  0.35 s), hiding each looted slot and paging as needed, then closes. Items
  under roll or locked are skipped and remain. (WoW `LootFrame_InitAutoLootTable`,
  `LOOTFRAME_AUTOLOOT_DELAY` 0.3, `LOOTFRAME_AUTOLOOT_RATE` 0.35.)
- R-LOOT-37 The loot window opens under the mouse cursor when the "loot under
  mouse" option is on, else in a fixed UI panel slot. It clamps to stay on
  screen. (WoW `GetCVar("lootUnderMouse")`, `LootFrame_Show` positioning.)
- R-LOOT-38 Closing the loot window (close button, Escape, moving out of range,
  or looting everything) releases the loot: the source is freed for other
  looters, and a round-robin owner releases ownership. (WoW `LootFrame_OnHide`
  → `CloseLoot`; server `CMSG_LOOT_RELEASE`, `DoLootRelease`.)
- R-LOOT-39 Hovering a loot slot shows the item tooltip. A slot the player may
  loot shows the loot cursor; a locked slot does not. (WoW `LootItem_OnEnter`,
  `GameTooltip:SetLootItem`, `CursorUpdate`.)
- R-LOOT-40 Opening, closing, or looting a loot window affects only the player
  who did it. Another player looting the same source does not change this
  player's window. (WoW per-player loot view; server `LootView` per viewer.)

## 7. Loot rules and distribution

- R-LOOT-41 The group loot method is one of: free-for-all, round-robin, group
  loot (need before greed), master loot. The method is set by the group leader
  and shown to the group. (Server `LootMethod`: FREE_FOR_ALL 0, ROUND_ROBIN 1,
  MASTER_LOOT 2, GROUP_LOOT 3, NEED_BEFORE_GREED 4.)
- R-LOOT-42 Each loot slot has a permission for the viewing player: allowed,
  roll ongoing, master-only, locked (no permission), or owner (single-player).
  The slot renders accordingly (R-LOOT-32). (Server `LootSlotType`:
  ALLOW_LOOT 0, ROLL_ONGOING 1, MASTER 2, LOCKED 3, OWNER 4.)
- R-LOOT-43 Free-for-all: any group member may loot any item. Round-robin:
  items rotate to one designated looter per kill; others see those slots
  locked. Master loot: items at or above the master-loot quality threshold
  (epic) are distributed only by the master looter; below threshold follow
  group loot. (Server `PermissionTypes`, `MASTER_LOOT_THREHOLD` 4.)
- R-LOOT-44 A loot error (didn't kill, too far, bad facing, already locked,
  inventory full, unique limit, master target ineligible) shows a message in
  the error area and leaves the loot unchanged. (Server `LootError` enum.)

## 8. Group loot rolls (need/greed/pass)

- R-LOOT-45 When a group-loot item drops, a roll card appears for every eligible
  player. The card shows the item icon (quality border), name, count, a countdown
  timer bar, and Need / Greed / Disenchant / Pass buttons. (WoW
  `GroupLootFrame`, `START_LOOT_ROLL`, `GetLootRollItemInfo`.)
- R-LOOT-46 Up to 4 roll cards show at once, stacked vertically; extra rolls
  queue and appear as cards free up. (WoW `NUM_GROUP_LOOT_FRAMES` 4,
  `GroupLootContainer`, `waitingRolls`.)
- R-LOOT-47 A button the player is ineligible for is disabled (desaturated,
  dimmed) and shows the reason on hover. Need is ineligible for items the
  player cannot use; greed is always available unless locked; disenchant
  requires the skill. (WoW `GroupLootFrame_EnableLootButton`/`Disable`,
  `canNeed`/`canGreed`/`canDisenchant`, `LOOT_ROLL_INELIGIBLE_REASON`.)
- R-LOOT-48 Clicking Need/Greed/Disenchant/Pass submits the roll (need=1,
  greed=2, disenchant=3, pass=0). The card then shows the player's choice and
  waits for the result. A pass removes the player from contention. (WoW
  `RollOnLoot`; server `CMSG_LOOT_ROLL`, `RollType`.)
- R-LOOT-49 When the roll timer expires the backend resolves: need rolls beat
  greed rolls beat disenchant rolls; highest random roll (1..100) within the
  winning category wins; ties re-roll. The winner is announced. (Server
  `Group::ResolveRoll`, need-before-greed.)
- R-LOOT-50 The winning card plays a result animation: the roll number in green
  (win) or red (loss), a sound, then the card closes after ~5 s. A passed or
  cancelled roll closes its card. (WoW `GroupLootFrame_StartNeedAnimation`,
  `MAIN_SPEC_NEED_ROLL`, `CANCEL_LOOT_ROLL`.)
- R-LOOT-51 The winner receives the item into their bags. If their bags are full
  the item stays in the loot window for them only (roll winner) until they make
  room or it is mailed. (Server `rollWinnerGUID`, `StoreLootItem`,
  `SendItemRetrievalMail`.)
- R-LOOT-52 A player may cancel their own pending roll; cancelling all rolls
  clears every card. (WoW `CANCEL_LOOT_ROLL`, `CANCEL_ALL_LOOT_ROLLS`.)

## 9. Master looter

- R-LOOT-53 With master loot, clicking a master-only loot slot opens the master
  looter assign menu instead of looting. The menu lists eligible recipients.
  In a party it is a flat name list; in a raid it is grouped by class then name.
  (WoW `MasterLooterFrame`, `GetMasterLootCandidate`, `MasterLooterPlayerSort`.)
- R-LOOT-54 The assign menu shows the item being assigned (icon, quality name)
  and a button per recipient (class coloured). Selecting a recipient assigns
  the item to them. (WoW `MasterLooterFrame_Show`, `MasterLooterFrame_UpdatePlayers`.)
- R-LOOT-55 Assigning an item at or above the epic threshold shows a
  confirmation popup ("Give [item] to [player]?"). Below threshold it assigns
  directly. (WoW `CONFIRM_LOOT_DISTRIBUTION`, `MASTER_LOOT_THREHOLD`.)
- R-LOOT-56 The master looter may instead request a roll on the item (opens a
  group roll for it). (WoW `REQUEST_ROLL`, `DoMasterLootRoll`.)
- R-LOOT-57 Assigning to a player with full bags or who cannot use the item
  fails with an error and leaves the item in the loot window. (Server
  `HandleLootMasterGiveOpcode`, `LOOT_ERROR_MASTER_INV_FULL`,
  `LOOT_ERROR_MASTER_UNIQUE_ITEM`, `LOOT_ERROR_MASTER_OTHER`.)
- R-LOOT-58 Only the master looter sees the assign menu; other players see the
  master-only slot as locked. (Server master permission check.)

## 10. Loot history

- R-LOOT-59 A loot history frame lists every item rolled in the current
  session, newest first, in a scrollable list. Each row shows the item icon
  (quality border), name, and the winner (name, class colour, roll type icon,
  roll number) once resolved. (WoW `LootHistoryFrame`,
  `C_LootHistory.GetItem`.)
- R-LOOT-60 A row expands (plus/minus toggle) to show every player's roll: name
  (class colour), roll type icon (need dice / greed coin / disenchant / pass),
  roll number, and a winner mark. Rows alternate background shading. (WoW
  `LootHistoryFrame_UpdatePlayerFrames`, `LootHistoryPlayerTemplate`.)
- R-LOOT-61 An unresolved roll shows "..." for players who have not rolled. An
  all-passed item shows "All passed". A master-loot item shows a ready check
  until assigned. (WoW `LootHistoryFrame_UpdateItemFrame`.)
- R-LOOT-62 The frame auto-opens (and scrolls to / highlights the new roll) when
  a roll starts, if the auto-open option is on or the player is the master
  looter. A toggle key/button opens and closes it. (WoW
  `LOOT_HISTORY_AUTO_SHOW`, `autoOpenLootHistory`, `ToggleLootHistoryFrame`.)
- R-LOOT-63 From loot history the master looter can assign an item to a player
  (same confirmation as R-LOOT-55). (WoW `LootHistoryFrameUtil_ShouldDisplayPlayer`,
  `C_LootHistory.CanMasterLoot`, `LootHistoryDropDown`.)
- R-LOOT-64 Loot history persists for the session and is per-group; a player who
  joins late sees the rolls they are eligible to see. (WoW `C_LootHistory`.)

## 11. Tooltips

- R-LOOT-65 Hovering any item slot (bag, loot, roll, equipment, vendor) shows an
  item tooltip: name (quality coloured), bind state, item type, the item's
  display text, and count. The tooltip anchors to the side of the slot with
  room. (WoW `GameTooltip:SetBagItem`/`SetLootItem`/`SetInventoryItem`.)
- R-LOOT-66 Holding the compare modifier (or the always-compare option) shows a
  second tooltip comparing the hovered item with the equipped item in the same
  slot. (WoW `GameTooltip_ShowCompareItem`, `IsModifiedClick("COMPAREITEMS")`.)
- R-LOOT-67 Tooltip look follows the stock tooltip style (R-UI-10). How it draws
  is an operator check.

## 12. Equipment paperdoll (drop target)

- R-LOOT-68 The character frame shows the equipment slots as a paperdoll: head,
  neck, shoulder, back, chest, shirt, tabard, wrist, hands, waist, legs, feet,
  finger 1, finger 2, trinket 1, trinket 2, main hand, off hand, ranged. Each
  empty slot shows its slot face; an equipped slot shows the item icon. (WoW
  `PaperDollFrame`, `INVSLOT_HEAD` 1 .. `INVSLOT_TABARD` 19.)
- R-LOOT-69 An equipment slot accepts a drop only of an item that fits that slot
  type; a wrong-type drop is rejected with an error. Dropping an item on an
  occupied equipment slot swaps the equipped item back to the bags. (Server
  `CanEquipItem`, `HandleAutoEquipItemOpcode`.)
- R-LOOT-70 Right-clicking an equipped item unequips it to the first free bag
  slot. Weapons may be swapped in combat; other slots may be restricted.
  (WoW `INVSLOTS_EQUIPABLE_IN_COMBAT`.)
- R-LOOT-71 Hovering an empty equipment slot shows the slot name tooltip;
  hovering an equipped slot shows the item tooltip (with compare). (WoW
  `ItemUtil.DisplayEquipSlotTooltip`.)

## 13. Bank (optional, later)

- R-LOOT-72 A bank frame, opened at a banker, shows the bank's generic slots
  (24) plus bank bag slots (6). Items move between bags and bank by the same
  cursor/drag mechanics. Bank access is required for any bank move. (WoW
  `BankFrame`, `NUM_BANKGENERIC_SLOTS` 24, `NUM_BANKBAGSLOTS` 6; server
  `CanUseBank`.)

## 14. Isolation, messages, verification

- R-LOOT-73 Every loot UI action is per-player. One player's bag, cursor, loot
  window, roll card, or master looter menu never changes another player's UI.
  Shared state (the loot source, the roll result, the group loot method) is
  broadcast; the rendering is per-player. (WoW per-player frames; server
  `LootView`.)
- R-LOOT-74 Every loot error and notice goes to the error area; loot roll
  announcements and loot chat lines go to chat; nothing else touches chat
  (R-UI-13). All messages are English.
- R-LOOT-75 How the bags, loot window, roll cards, master looter menu, loot
  history, tooltips, icons, glows, and sounds look and feel is an operator
  check. The programmatic behaviour (slot counts, cursor state, loot session
  state, roll resolution, per-player isolation, error absence) is verified by
  the `loot` profile (SPEC-LOOT-UI section 12). No requirement here is verified
  until a named in-game run passes.

The item display data this UI reads (identity, icon, quality, count, stack cap,
bind/lock flags) is defined in SPEC-LOOT-UI section 3. Stat effects, class
restrictions and itemisation are a separate requirement set, rather than this one.