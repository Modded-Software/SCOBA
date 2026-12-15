# REQ-LOOT-UI: items, backpack, bags and equipment in the main map

Scope: the item system of the SCOBA map. Item types and their effects, the
hero's backpack, the squad members' bags, the Equipment Panel, the hotbar, and
the bag UI (drag/drop, tooltip, cursor). Source: operator list "Items & Bags"
and "Item Slots" (screenshot), the operator's answers, and the accepted
loot reference UI.

Status: DRAFT. Nothing here is implemented in the main map. The
UI behaviour of section 6 is implemented and verified in the loot reference
map only (`scripts/testkit/lootref`, SPEC-LOOT-UI 15). Work order (operator):
catalogue and effects first, then the UI port. Open points: section 9.

Naming: the hero's inventory is the **Backpack**
(singular). A squad member's inventory is its **bag**.

## 1. Item data

| ID | Requirement | Source |
| --- | --- | --- |
| R-ITEM-1 | The main map MUST hold no sample, hardcoded or carried-over WoW item data (Linen Cloth, Sharp Sword, Crown of Might, bind states, sell prices). | operator |
| R-ITEM-2 | Every item MUST have a set of type flags: Equipable, Usable, Consumable, Stackable, Modifier. One item may carry any combination. | operator |
| R-ITEM-3 | Equipable: the item MUST go into an equipment slot of its slot kind (section 3). | operator |
| R-ITEM-4 | Usable: the item MUST have an action, used by a right click in the Backpack or from the hotbar (R-ITEM-55). | operator |
| R-ITEM-5 | Consumable: a use MUST spend one item from its stack. | operator |
| R-ITEM-6 | Stackable: the same item MUST stack in one slot up to its stack cap. Split and combine work as in the loot reference. | operator |
| R-ITEM-7 | Modifier, hero: the item MUST change the hero's stats or properties while it is equipped, and only then. | operator |
| R-ITEM-8 | Modifier, squad: a squad unit item MUST change its member's stats or properties while it is in that member's bag. | operator |
| R-ITEM-9 | Every item MUST have a quality tier, shown as its name and border colour. | operator |
| R-ITEM-10 | Items MUST come from crates (section 2b) and from a shop for resources. | operator |

## 2. Item catalogue (first set)

Numbers: agent proposal, accepted; tuned later.

| ID | Requirement | Source |
| --- | --- | --- |
| R-ITEM-20 | Med Kit: Usable, Consumable, Stackable (5). A use restores 100 life at once. | operator; numbers agent |
| R-ITEM-21 | Energy Pack: Usable, Consumable, Stackable (5). A use restores 50 energy. | operator; numbers agent |
| R-ITEM-22 | Grenade Refill: Usable, Consumable, Stackable (5). A use adds 1 ammo to each grenade type, up to its capacity. | operator; numbers agent |
| R-ITEM-23 | Field Scanner: Usable, Consumable, Stackable (3). A use asks for a ground point, then casts the Command Center scan (`ScannerSweep`) there. | operator |
| R-ITEM-24 | Costume / Camouflage: Usable. The hero takes the look of an enemy unit or a doodad (reference: Reptile Crate). Enemies MUST NOT acquire the hero. No cloak shader MUST show: only the data effect (a custom behavior). It ends when the hero attacks, takes damage, or after 30 s. | operator |
| R-ITEM-25 | Air Strike Target Painter: in the catalogue, designed later. | operator |
| R-ITEM-29 | Grenades MUST have ammo per type, capacity 3, beside the existing cooldown (REQ-UPGRADES R-UPG-35). A throw spends one. No ammo: no throw. | operator; numbers agent |

## 2c. Armor items

| ID | Requirement | Source |
| --- | --- | --- |
| R-ITEM-26 | Only armor items MUST go into the body slots (section 3). An armor item is Equipable and Modifier. It has one slot kind and fits the left or the right slot of that kind. | operator |
| R-ITEM-27 | Slot kinds and first pieces: Neck (Neck Guard), Shoulder (Shoulder Plate), Chest (Breast Plate Shard), Arm (Arm Plate), Forearm (Forearm Guard), Upper Leg (Thigh Plate), Lower Leg (Leg Plate Shard). Head: no piece yet (R-ITEM-33). | operator (two names); rest agent, accepted |
| R-ITEM-28 | Every armor piece MUST add base armor: +1 to +3, rolled. | agent, accepted |
| R-ITEM-111 | An armor piece MUST roll extra stats when it is made. The count follows its quality tier: common 0, uncommon 1, rare 2, epic 3. No stat rolls twice on one piece. | operator (idea); count agent, accepted |
| R-ITEM-112 | Extra stats, each rolled uniformly: Max Life +2 to +10 %; Life Regen +0.5 to +3 per second; Max Energy +5 to +25; Energy Regen +2 to +20 %; Movement Speed +2 to +10 %; Damage Reduction 1 to 10 %. | operator (movement speed, energy regen); rest and numbers agent, accepted |
| R-ITEM-113 | Extra stats of all equipped pieces add up. Movement Speed MUST stack to at most +30 %, Damage Reduction to at most 40 %. The tooltip lists every stat with its value. | agent, accepted |

## 2a. Weapon items

| ID | Requirement | Source |
| --- | --- | --- |
| R-ITEM-100 | The PoC MUST have one weapon type: the Spectre's automatic rifle, stock weapon `Specter` ("AGR-14 Gauss Rifle", liberty campaign data). Only Tosh may equip it. | operator; Tosh only (answer) |
| R-ITEM-101 | A weapon item MUST roll random modifiers when it is made. The count follows its quality tier: common 1, uncommon 2, rare 3, epic 4. Star modifiers roll only on rare and epic. | operator; count agent, accepted |
| R-ITEM-102 | Range: +1 to +4 units. | operator; numbers agent, accepted |
| R-ITEM-103 | Reload Time: -0.1 to -1.0 s on Weapon Reload (REQ-WEAPONS). | operator; numbers agent, accepted |
| R-ITEM-104 | Rate of Fire: +30 to +300 RPM, applied as attack speed. | operator; numbers agent, accepted |
| R-ITEM-105 | Magazine Capacity: +2 to +20 rounds. | operator; numbers agent, accepted |
| R-ITEM-106 | Ammo Damage: +1 to +50 %. | operator |
| R-ITEM-107 | Reduced Recoil: 1 to 50 % less recoil (systems/weapons/recoil). | operator |
| R-ITEM-108 | Star: Critical Strike 0.1 to 10 %: chance per shot to deal double damage. | operator; x2 (answer) |
| R-ITEM-109 | Star: Crushing Blow 0.01 to 1 %: chance per shot to remove 25 % of the target's current life. | operator; Diablo rule (answer) |
| R-ITEM-110 | Values roll uniformly in their range. The tooltip MUST list each modifier with its value. | agent, accepted |

## 2b. Drops

| ID | Requirement | Source |
| --- | --- | --- |
| R-ITEM-120 | A special Terran drop pod MUST land every 90 s at a random pathable point anywhere on the map. | operator; random point (answer) |
| R-ITEM-121 | While it falls, its landing point MUST carry a pulsing ability targeting marker (the one shown on units in an ability's effect range before a cast), so every player can track it on screen. | operator |
| R-ITEM-122 | On landing it MUST park on the map and send a special ping. | operator |
| R-ITEM-123 | The pod MUST leave an `SMArmorySpiderMinePHCrate` unit with 1000 life, owned by a hostile player. | operator; owner (answer) |
| R-ITEM-124 | An extra pack of 4 Hunter Killers MUST spawn, from the nearest enemy base, with the only order to destroy the crate. | operator; count and origin (answer) |
| R-ITEM-125 | Players race to the crate. It MUST be a targetable unit. Targeted, the boss bar area MUST show an "Open" button, E underlined, shortcut Ctrl + E, reusing the Hire / Order button (systems/hire). | operator |
| R-ITEM-126 | Open MUST show a loot bag of 3 to 6 random items. The first opener takes all; the crate dies when opened. Every item MUST move to the opener's Backpack; items that do not fit are lost. The bag keeps no leftovers. | operator; numbers and rule (answer); leftovers operator |
| R-ITEM-127 | A crate the Hunter Killers destroy MUST drop nothing: its items are lost. | operator |

## 3. Equipment Panel (hero)

| ID | Requirement | Source |
| --- | --- | --- |
| R-ITEM-30 | The Equipment Panel MUST follow the WoW paperdoll (`PaperDollFrame`): a slot column on each side, the hero's 3D model in the middle, weapon slots along the bottom. | operator |
| R-ITEM-31 | Left column, top to bottom: Head, Left Shoulder, Left Chest, Left Arm, Left Forearm, Left Upper Leg, Left Lower Leg. | operator |
| R-ITEM-32 | Right column, top to bottom: Neck, Right Shoulder, Right Chest, Right Arm, Right Forearm, Right Upper Leg, Right Lower Leg. | operator |
| R-ITEM-33 | Head MUST be unlocked from the start, as the other body slots. It takes Head armor. No Head piece is made yet: the catalogue and the drops hold none. | operator |
| R-ITEM-34 | An equipment slot MUST take only an item of its slot kind. | agent, from the loot reference |
| R-ITEM-35 | The model MUST be the hero's model, framed whole. A turn-left and a turn-right button under it MUST turn it while held (WoW classic paperdoll). It plays its idle animation. | operator |
| R-ITEM-36 | Weapon slots: the hero MUST start with 1 and grow to 5. Prices for slots 2 to 5: 1K, 2.5K, 5K, 10K minerals, the same in gas. | operator; ladder of R-SQUAD-3 |
| R-ITEM-38 | Kerrigan's Equipment Panel MUST hide the weapon row: she has armor slots only. | operator |
| R-ITEM-37 | Each weapon slot holds one weapon item (section 2a). Shift + 1 to 5 MUST make that slot's weapon Tosh's active weapon: its modifiers apply, the others' do not. An empty or locked slot: nothing changes. | operator |

## 4. Backpack and bags

| ID | Requirement | Source |
| --- | --- | --- |
| R-ITEM-40 | A Backpack slot MUST hold any item. | operator |
| R-ITEM-41 | The Backpack MUST start at 8 slots and grow to 24 in 4 steps of 4 slots. Prices: 1K, 2.5K, 5K, 10K minerals, the same in gas. | operator |
| R-ITEM-42 | Every squad seat MUST have a bag of 4 slots, growing to 8 in 4 steps of 1 slot, at the same prices. The bag belongs to the seat: when its member is benched, dies or is kicked, the items stay and act for the next member in that seat. It is saved per seat. | operator |
| R-ITEM-43 | A squad bag MUST take only squad unit items. Other items are refused with an error. The squad unit items are specified later. | operator |
| R-ITEM-44 | A consumable in a squad bag MUST be used by the seat's member on its own when it applies: a Med Kit below 35 % life. | operator |
| R-ITEM-45 | Every item in any Backpack, bag or equipment slot, every expansion step and the hotbar MUST persist: saved with the hero (hero_save bank) and restored on load. | operator |
| R-ITEM-46 | All item state MUST be per player. One player's items never change another's. | agent |

## 5. Keys and buttons

| ID | Requirement | Source |
| --- | --- | --- |
| R-ITEM-50 | I MUST toggle all inventories at once: the Backpack, the Equipment Panel and every squad member's bag. | operator |
| R-ITEM-51 | B MUST toggle the Backpack alone. | operator |
| R-ITEM-52 | Esc and Space MUST close all item panels, as other panels (ui/panels_close). | operator |
| R-ITEM-53 | An Inventory button MUST take the middle map-side button, above the control mode toggle (ui/hud_buttons). It acts as I. | operator |
| R-ITEM-54 | The loot reference bag bar MUST become a 5-slot hotbar. A Usable item dragged onto it links there and shows its stack count. | operator |
| R-ITEM-55 | Keys 1 to 5 MUST use the hotbar slot's item. An empty slot or no item left: nothing. | operator |
| R-ITEM-56 | Keys 1 to 5 MUST NOT recall control groups while they drive the hotbar. | operator |

## 6. Bag UI (carried from the loot reference)

| ID | Requirement | Source |
| --- | --- | --- |
| R-ITEM-60 | Every panel MUST be a draggable frame. Hovering a frame (title, border, gaps) raises it; a click on a frame or an item raises it; a drop raises the target. | operator, accepted |
| R-ITEM-61 | Items MUST move by drag and drop and by click-pick / click-place. Esc or a right click puts a held item back. A world click with a held item asks to destroy it. | operator, accepted |
| R-ITEM-62 | Hovering an item MUST show the open hand cursor (GripOpen). Dragging an item MUST show the closed hand (GripClosed), as the panel title bar does. | operator |
| R-ITEM-63 | Hovering an item MUST show the tooltip: rounded, dark fill, thin faint-green border, 225 px wide, wrapped text that grows downward. | operator, accepted |
| R-ITEM-64 | Panels MUST use the rounded 50 % fill. | operator, accepted |
| R-ITEM-65 | A locked slot (Backpack, bag, weapon) MUST show a lock face. A click on it MUST offer the purchase at its price, as a locked squad seat does (R-SQUAD-3). | agent, from the squad seat |

## 7. Messages

| ID | Requirement | Source |
| --- | --- | --- |
| R-ITEM-70 | Errors (full Backpack, wrong slot kind, locked slot, too few resources, item not for a member's bag) MUST go to the error area (R-UI-13). All text is English. | agent |

## 8. Verification

| ID | Requirement | Source |
| --- | --- | --- |
| R-ITEM-80 | Item effects, slot rules, expansion costs, persistence, keys, per-player isolation and the bag state machine MUST be verified by in-game tests (SPEC-LOOT-UI 16.6). The look of the panels, the model and its turn, the cursors and the tooltip are operator checks. | AGENTS.md |

## 9. Open points

| ID | Question |
| --- | --- |
| O-ITEM-21 | Squad unit items: the first set and their effects (deferred). |
| O-ITEM-23 | The shop: where it is, how it opens, what it sells (deferred). |
| O-ITEM-33 | Head armor: the first pieces (R-ITEM-33). |
| O-ITEM-34 | Air Strike Target Painter (R-ITEM-25). |
| O-ITEM-35 | More item sources (operator: "will be disclosed"). |
