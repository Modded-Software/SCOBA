# SPEC-UPGRADES: the Upgrades panel, hero upgrades, army upgrades

Implements [REQ-UPGRADES](../requirements/REQ-UPGRADES.md).

**State, 2026-12-02:** built. Section 13 says what passes and which run
backs it. Every engine fact the design stands on and no run has
shown is listed in section 11.

## 0. Limits the design keeps

- **The hero's ability list is full.** 32 is the most a unit can have
  (SPEC-POINT-AND-CLICK F16). `Tosh` holds 32: move, stop, attack, the 24
  skills and `Weapon Reload`, and the 4 toggles. `Weapon Reload` took the
  slot of the unused `Apocalypse` (operator 2026-12-12, REQ-WEAPONS): the
  grenade stays a script-driven command-card button, so it takes no ability
  slot (SPEC-WEAPONS 7). `Kerrigan` holds 32 too: no
  `PoisonNova` (operator 2026-11-22), and `MindBlast` and `Implosion` in
  the skill slots 10 and 18 (operator 2026-12-02, SPEC-PROGRESSION 9). Most of them stay disabled for a
  whole game (a skill not learned), and they still take their place. So
  **no hero upgrade adds an ability to a hero body** (REQ-UPGRADES
  R-UPG-17). The build validator counts what the game holds (the stock
  list, the map's entries set by index, the entries appended) and fails
  above 32, on an ability added to `ToshSCOBA` or `KerriganSCOBA`, and on
  the Medivac's drop ability in a hero's list.
- What a hero upgrade may use instead:
  - an **engine upgrade** (`CUpgrade` in `UpgradeData.xml`): it changes
    data fields for one player and needs no ability;
  - a **buff** in the hero unit's `BehaviorArray`;
  - a **key the script reads** (Space, W/A/S/D, G, the left click);
  - an **effect the script casts** from the hero
    (`UnitCreateEffectPoint`);
  - an ability of **another unit** (the Medivac of Guardian Angel has its
    own list, with room).
- The passive values are not written with `CatalogFieldValueSet` at run
  time. A write of unit `Height` was refused by the engine ("Core: access
  denied", run flight17, `scripts/testkit/galaxy/baseai/baseai_flight.galaxy`).
  Engine upgrades change the same kind of field the way the game's own
  data does (section 11, "shown by the game data").

## 1. What was there before this work

- `ui/hud_buttons.galaxy` `gf_SBDialogCreateInventoryButton`: the HUD
  button, tooltip "Inventory". Its click (`ui/stats_dialog.galaxy`
  `gt_SBDialogStatsCallback_Func`) shows "Inventory coming soon".
- The wallet and the hero save: SPEC-PROGRESSION sections 4 and 8. The
  save is per player.
- `systems/hero_switch.galaxy` `gf_HeroBindPlayer`: the one place a body
  becomes a player's hero. It writes the stats and the skills to the body.
- `systems/jump.galaxy` `gf_JumpPress`: refuses a press while airborne.
- `systems/flight.galaxy`: a flying bound body. WASD moves it, Space
  climbs, Ctrl descends.
- `systems/hero_drop.galaxy`: the pod drop. `gf_HeroDropGo` starts it at a
  reinforcement. `gf_HeroDropLand` brings the hero back.
- `systems/hire.galaxy` `gf_HireExecute`: a hired unit changes owner
  (`UnitSetOwner`).
- `systems/medic.galaxy`: one Medic per played seat at the map start.
- `scripts/heroanim/rig.py`, `scripts/heroanim/assets.py`: the
  split-body bake. The weapon aim pose is one frame of `aim_source`
  (Tosh: `Attack`), upper body only (SPEC-TPS 5.2a).
- No grenade, no dash, no double press, no upgrade of any kind.

## 2. Build order

1. The proof of concept (R-UPG-8): the button, the panel, two tabs that
   switch, no rows. Group `panel`.
2. The table, the buy and the save, with the three plain hero upgrades
   (Damage Reduction, energy cost, Ammunition). The XP cost of a level
   (REQ-PROGRESSION R-PROG-9) goes in here: without it no test reaches the
   open levels by play.
3. Double Jump, then Dash.
4. The army tab.
5. The grenades. They need the animation bake.
6. Guardian Angel.

## 3. Files

Map script, `src/SCOBA.SC2Map/scripts/app/`:

| File | Holds |
| --- | --- |
| `core/upgrades.galaxy` | constants, the table arrays, the state per player, the prototypes |
| `systems/upgrades/table.galaxy` | the rows of both tabs |
| `systems/upgrades/buy.galaxy` | the cost, the check and the buy |
| `systems/upgrades/hero_apply.galaxy` | the hero upgrades on the body |
| `systems/upgrades/save.galaxy` | the rank keys of the hero save |
| `systems/upgrades/army.galaxy` | the army rows from the catalog |
| `systems/upgrades/grenade.galaxy` | G, the aim, the throw, the cooldowns |
| `systems/upgrades/dash.galaxy` | Shift with a direction, the dash, the leg swing |
| `systems/upgrades/dash_ghost.galaxy` | the dash trail: still copies of the hero |
| `systems/upgrades/angel.galaxy` | the Medivac |
| `ui/upgrades_dialog.galaxy` | the panel, the tabs, the icon buttons of the card and of the group strip, the clicks |
| `ui/upgrades_card.galaxy` | what a cell of the card shows: icon, rank number, gray look, hover |

Changed: `ui/hud_buttons.galaxy`, `ui/stats_dialog.galaxy` (the click),
`systems/jump.galaxy` (now with `systems/jump/arc`, `gait`, `anim`),
`systems/movement.galaxy` (the dash hook), `systems/hero_switch.galaxy`,
`systems/hero_drop.galaxy`, `core/hero_drop.galaxy`,
`systems/hero_return.galaxy` (the one way back), `systems/spawns.galaxy`,
`systems/roster.galaxy`, `systems/medic.galaxy`,
`systems/camera/refollow.galaxy`, `systems/progress/hero_save.galaxy`,
`systems/progress/xp.galaxy`, `systems/targeting.galaxy` (the left
click), `systems/scene.galaxy` (the trigger list), `core/globals.galaxy`
and `core/config.galaxy` (the button's names), `header.galaxy`,
`main.galaxy`.

Data, `Base.SC2Data/GameData/`: `UpgradeData.xml` (new: the engine
upgrades of the hero rows), `BehaviorData.xml`, `EffectData.xml`,
`MoverData.xml`, `AbilData.xml` (the Medivac's drop only), `UnitData.xml`,
`ButtonData.xml`, `ActorData.xml` (the grenades, the Medivac).

Tooling:

- `scripts/heroanim/rig.py`, `scripts/heroanim/throw.py`,
  `scripts/heroanim/assets.py`: the grenade pose and throw bake.
  `scripts/heroanim/validate.py` checks the baked clips at build.
- `scripts/mapgen/checks/upgrades.py`: the button's name and the panel's
  hooks.
- `scripts/mapgen/checks/upgrade_data.py`: the data against the script.
  The engine upgrades against the rows of `gf_UpgTableHero` (levels =
  ranks, the commander only), the passives' steps, `ENERGY_COSTS`, the
  grenade values at level 0 and per level against the script's constants,
  no friendly fire in the searches, the Medivac's own list, the hero
  ability lists (section 0).
- `scripts/mapgen/hero_save.py`: the rank keys' write, read and sync
  hooks, and the save write of a buy.
- `scripts/hitvolumes/camera_heights.py`: the Medivac is a bound body, so
  it has a measured camera height.

The map script is near its size limit (SPEC-PROGRESSION 5 and 8). This
work adds several hundred lines. Whether the map still loads is known only
when a game loads it.

## 4. The table (R-UPG-7, R-UPG-10)

One row per upgrade, in arrays of `core/upgrades.galaxy`. A row holds:

- the tab: `c_UPG_TAB_HERO` 0, `c_UPG_TAB_ARMY` 1;
- the group: none for a hero row; the building or add-on for an army row;
- the name and the icon;
- the ranks;
- the open level: 0 for an army row;
- the cost kind: `c_UPG_COST_LEVEL` (R-UPG-12) or `c_UPG_COST_DATA`
  (the mineral and gas cost of each rank, kept in the row);
- the engine upgrade of each rank (`gv_upgTech[row][rank]`). An army row:
  the game's own upgrade of that rank. A hero row with data values: one
  engine upgrade of the map with as many levels as the row has ranks, so
  every rank names the same one. A hero row the script alone carries
  (Double Jump, Dash, Guardian Angel): none;
- the race: Terran or Zerg; none for a hero row.

Hero rows, `gf_UpgTableHero`, in this order (the order of the tab):

| Number | Constant | Ranks | Open level | Engine upgrade | Carried by |
| --- | --- | --- | --- | --- | --- |
| 0 | `c_UPG_DOUBLE_JUMP` | 3 | 3 | none | the script, on Space |
| 1 | `c_UPG_DASH` | 3 | 3 | none | the script, on W/A/S/D |
| 2 | `c_UPG_DAMAGE_REDUCTION` | 7 | 5 | `SCOBAUpgArmor` | a buff of `ToshSCOBA` |
| 3 | `c_UPG_ENERGY` | 7 | 5 | `SCOBAUpgEnergy` | the skills' cost fields |
| 4 | `c_UPG_AMMUNITION` | 21 | 5 | `SCOBAUpgAmmo` | effect `ToshU` |
| 5 | `c_UPG_GRENADE_STUN` | 5 | 11 | `SCOBAUpgGrenadeStun` | the script on G, the grenade's effects |
| 6 | `c_UPG_GRENADE_EXPLOSIVE` | 5 | 13 | `SCOBAUpgGrenadeBlast` | the same |
| 7 | `c_UPG_GRENADE_BURNING` | 5 | 15 | `SCOBAUpgGrenadeBurn` | the same |
| 8 | `c_UPG_GUARDIAN_ANGEL` | 1 | 30 | none | the script, the Medivac's own ability |

No row adds an ability to a hero body (section 0).

The icon of each hero row, a texture of the game under `Assets\Textures\`
(the agent's pick, O-UPG-40; how it reads is O-UPG-1):

| Row | Icon |
| --- | --- |
| Double Jump | `btn-ability-terran-stimpack-color.dds` |
| Dash | `btn-ability-protoss-blink-color.dds` |
| Damage Reduction | `btn-techupgrade-terran-combatshield-color.dds` |
| Ability Energy Cost Reduction | `btn-tips-terran-energynova.dds` |
| Ammunition | `btn-upgrade-terran-infantryweaponslevel1.dds` |
| Stun Grenades | `btn-ability-terran-tosh-mindblast.dds` |
| Explosive Grenades | `btn-ability-terran-nuclearstrike-color.dds` |
| Burning Grenades | `btn-unit-terran-shredderirradiate.dds` |
| Guardian Angel | `btn-ability-terran-heal-color.dds` |

An army row's icon is the `Icon` of its button in the catalog (section 9).

State per player: `gv_upgRank[player][row]`: what the player bought. It is
what the save keeps. The engine's level of a row's upgrade
(`TechTreeUpgradeCount`) is what acts. `gf_UpgTechSync` (section 8) makes
the engine's level follow the rank.

## 5. The buy (`systems/upgrades/buy.galaxy`)

- `gf_UpgCost(row, rank, resource)`: the cost of buying `rank`.
  `c_UPG_COST_LEVEL`: open level x `c_UPG_COST_STEP` (100) x 2^(rank - 1),
  the same for minerals and gas. `c_UPG_COST_DATA`: the row's own numbers.
  Ammunition is a hero row of `c_UPG_COST_DATA` (operator 2026-12-09):
  `gf_UpgAmmoCosts` (`systems/upgrades/table.galaxy`) sets rank r to
  round(100 x 1.25^(r - 1)), half up, minerals and gas the same: 100, 125,
  156, 195, 244, 305, 381, 477, 596, 745, 931, 1164, 1455, 1819, 2274,
  2842, 3553, 4441, 5551, 6939, 8674. The numbers are written out: fixed
  math is exact only to 1/4096, too coarse past rank 7. The host test
  `test_upgrades_buy` computes them again with exact fractions.
- `c_UPG_RANKS` (22) is the size of the per-rank arrays: ranks 1 to 21.
- `gf_UpgCheck(player, row)` returns one of: `c_UPG_OK`, `c_UPG_NO_ROW`,
  `c_UPG_NO_PLAYER` (no wallet player), `c_UPG_MAX`, `c_UPG_LEVEL` (rank 0
  and the hero level below the open level), `c_UPG_POOR`. The order of the
  list is the order of the tests.
- `gf_UpgBuy(player, row)`: the click's code. On `c_UPG_OK` it takes the
  cost from the player's minerals and gas, adds one rank, calls
  `gf_UpgTechSync(player, row)` (one call for both tabs), writes the save
  for a hero row (`gf_HeroSaveWrite`), and updates the panel of that
  player. Any other
  result changes nothing and is kept in `gv_upgLast[player]` for the tests.
  `c_UPG_POOR` shows "Not enough minerals or gas", as the hire does.
- The wallet line follows the engine's minerals and gas by itself. The
  save's periodic write picks the new wallet up (SPEC-PROGRESSION 8).
- The dialog trigger only maps the clicked control to `gf_UpgBuy`, so a
  test calls the code a click runs (as SPEC-UI-PANELS section 2).

## 6. The panel (`ui/upgrades_dialog.galaxy`)

- The button: `gf_SBDialogCreateInventoryButton` becomes
  `gf_SBDialogCreateUpgradesButton`, tooltip "Upgrades". The four globals
  `gv_singleButton*Inventory` become `gv_singleButton*Upgrades`
  (`core/globals.galaxy`, `core/config.galaxy`, `systems/scene.galaxy`,
  `header.galaxy`, `scripts/migrate_galaxy_modules.py`). The "coming soon"
  message goes. The build validator fails on the word "Inventory" in the
  map script.
- `gf_UpgPanelToggle(player)`: the button. Opens or closes for that
  player only (R-UPG-1, R-UPG-3).
- One dialog. Two tab buttons at its top, "Hero Upgrades" and "Army
  Upgrades", in the font style `SCOBAUpgTab` (15, smaller than the stock
  button text; operator 2026-12-02). An X button at the top right closes
  the panel (SPEC-UI-PANELS section 6). `gf_UpgTabShow(player, tab)`
  shows the page of that tab to that player and hides the other tab's
  (`DialogControlSetVisible` per player). `gv_upgTab[player]` holds the tab
  last seen; it starts at `c_UPG_TAB_HERO` (R-UPG-2).
- The page, top to bottom: a caption, the card, and on the Army tab the
  strip of group buttons. The caption says whose upgrades the card shows:
  the commander's name on the Hero tab, the chosen building's name on the
  Army tab.
- The card is a command card (R-UPG-4, operator 2026-12-02): a grid of
  `c_UPG_COLS` (5) by `c_UPG_CARD_ROWS` (3) cells, `c_UPG_SLOTS` (15). There
  is no text row, no name label, no cost label and no buy button. The build
  check fails on another shape and on the names of the old text table
  (`scripts/mapgen/checks/upgrades.py`).
- A cell is an icon button (`gf_UpgIconButtonCreate`): a square button
  (`c_UPG_CELL` 76), the upgrade's icon inside it, and the rank number
  (`2/7`, style `SCOBAUpgRank`) in the icon's bottom right corner. The
  button takes the click and has the hover. The cells are made once for all
  players. Render order: `c_UPG_Z_BUTTON`, `c_UPG_Z_ICON`, `c_UPG_Z_RANK`.
- `gf_UpgPageFill(player)`: which upgrade each cell shows, in table order,
  left to right, top to bottom. A cell with no upgrade is hidden. An
  upgrade past the last cell is counted (`gv_upgSlotsLost`), and the test
  fails on it.
- `gf_UpgSlotRefresh(player, cell)`: the icon, the rank number and the
  hover, per player. An upgrade whose next rank cannot be bought has its
  icon gray and dim (`gf_UpgSlotIconSet`: desaturated, colour
  `c_UPG_DIM` 45 %), as a command button whose requirement is not met
  (R-UPG-5). Its button stays pressable, so the hover still shows; the buy
  refuses. An upgrade with no icon in the data shows `c_UPG_ICON_NONE`.
- The hover (`gf_UpgRowTip`), in the order of a command button's: the
  name; `Rank 2 of 7`; the cost of the next rank through
  `gf_WalletResourceText` (R-PROG-31); in red (`c_UPG_WHY_COLOR`) the reason
  when it cannot be bought: `Requires hero level 11`,
  `Not enough minerals or gas`, `All ranks bought`; then what it does.
  A hero upgrade (`gf_UpgHeroTipOf`, operator 2026-12-05): how it is used
  (`gf_UpgHeroHowOf`, if it is used), `Current: ` and the values of the
  rank bought (`None` at rank 0), and below the last rank `Next rank: `
  and the next rank's values (`gf_UpgHeroValueOf`). An army upgrade: the
  stock text of the upgrade's button (R-UPG-70).
- The texts sent are kept per player and cell (`gv_upgSlotText`,
  `gv_upgSlotTip`): the engine gives no dialog text back.
- `gf_UpgPanelRefresh(player)`: every cell, and the group. Called on open,
  after a buy, on a wallet change and from `gf_AwardExperience` when the
  panel is open (a new level can open an upgrade). It never changes the
  visibility (R-UPG-3).
- The Army tab is one card per group. The strip under the card has one
  icon button per group (`c_UPG_GROUP_CELL` 52, `c_UPG_GROUP_COLS` 7 a
  line): the building's own icon, read from the catalog by the group's
  button id (section 9). Its hover: the building's name and its count of
  upgrades. `gf_UpgGroupShow(player, group)` is the group button's code;
  `gv_upgGroupSel[player]` keeps the group. The chosen group's button has
  the pressed look (`gf_UpgGroupRefresh`).
- Upgrades and groups of a race other than the shown one are made and
  never shown. The shown race is `c_UPG_ARMY_RACE` (Terran). One constant
  hides Zerg (R-UPG-71).
- The click trigger maps a cell's button to `gf_UpgBuy` of the upgrade the
  cell shows to that player (`gf_UpgSlotRowOf`).

## 7. The save and the commander (R-UPG-13 to 15)

- `c_UPG_COMMANDER` = `ToshSCOBA`. `gf_UpgCommanderBody(unit)`: the unit's
  type is the commander's.
- New keys in section `Hero` of `SCOBAHERO`: `commander` (the unit type),
  and one per hero row: `upg0` to `upg8`, the row's rank.
- The version stays 1, as for the wallet keys: a save without the keys is
  read, and its ranks are 0. The read asks `BankKeyExists` per key.
- `gf_HeroSaveWrite` writes the keys (`gf_UpgSaveWrite`,
  `systems/upgrades/save.galaxy`). `gf_UpgBuy` calls it at once.
- `gf_HeroSaveReadState` reads them (`gf_UpgSaveRead`): below 0 becomes
  0, above the row's ranks becomes the ranks (R-UPG-15). A `commander`
  other than `c_UPG_COMMANDER`: every rank is 0 and
  `gv_upgSaveOther[player]` counts it. It cannot happen while there is
  one commander.
- A saved rank is kept even when the saved level is below the row's open
  level. A rank that was bought is not taken back.
- `gf_HeroSaveLoad` calls `gf_UpgHeroSync` after `gf_StatApplyAll`.
- The army ranks are not in the save and not in any bank (R-UPG-76).

## 8. Hero upgrades on the body (`systems/upgrades/hero_apply.galaxy`)

`gf_UpgRankOn(player, row)`: the rank when the player's bound body is the
commander, else 0 (R-UPG-13). The jump, the dash, the grenades and the
Medivac ask it. It is the one place that knows the commander rule.

`gf_UpgTechSync(player, row)`: makes the engine's level of the row's
upgrade equal the wanted level, with `TechTreeUpgradeAddLevel(player,
upgrade, wanted - TechTreeUpgradeCount(...))`. The wanted level of a hero
row is `gf_UpgRankOn`; of an army row it is the rank. A row with no engine
upgrade: nothing. Called after a buy.

`gf_UpgHeroSync(player)`: `gf_UpgTechSync` for every hero row. Called by
`gf_HeroBindPlayer` after `gf_SkillsApply`, and by the save load. So a
bind of Tosh puts every rank in place, and a bind of any other body takes
every level away. An engine upgrade is the player's rather than the unit's: the
energy cost would follow the player to Kerrigan without this.

The engine upgrades are `CUpgrade` entries of the map
(`UpgradeData.xml`), each with `MaxLevel` = the row's ranks. A level
changes data fields for that one player. They have no research ability,
no button on a unit and no requirement: only the script gives a level.

### 8.1 Damage Reduction (R-UPG-20)

- One buff `SCOBAUpgArmor` in the `BehaviorArray` of `ToshSCOBA`: hidden,
  permanent, `DamageResponse` at the defender, `Chance` 1,
  `ModifyFraction` 1. At level 0 it changes nothing (R-UPG-16).
- `SCOBAUpgArmor`, 7 levels: each takes 0.05 off
  `Behavior,SCOBAUpgArmor,DamageResponse.ModifyFraction`. Level 7: 0.65.
- Only `ToshSCOBA` has the buff, so no other body changes.

### 8.2 Energy cost (R-UPG-21)

- `SCOBAUpgEnergy`, 7 levels: each takes 5 % of the data cost off
  `Abil,<skill>,Cost[0].Vital[Energy]`, one entry per skill that costs
  energy. The value of an entry is that skill's data cost / 20.
- The 14 skills with an energy cost, as the game reads them (ui run
  20261202-015121): VoodooShield 30; GuardianShield, InvulnerabilityShield,
  DisablingCloud, TemporalField, KarassPsiStorm, ArtanisVortex 75;
  BlindingCloud 100; ForceField, BuildingStasis 50; Irradiate, Frenzy,
  RogueGhostCloak, BansheeCloak 25. The other 10 cost no energy.
- Since 2026-12-02: 16 skills. `MindBlast` 50 (was `PoisonNova`; slot
  10 since the new offensive order) and `Implosion` 75 (was `Siphon`; slot
  18) join the list. `Frenzy` is named Berserk (SPEC-PROGRESSION 9). Their
  `SCOBAUpgEnergy` entries are 2.5 and 3.75. The ui run above predates
  them.
- The build validator holds that table (`ENERGY_COSTS`,
  `scripts/mapgen/checks/upgrade_data.py`) and fails when an entry of the
  upgrade is not cost / 20, when a skill of the table has no entry, or
  when the upgrade has an entry the table lacks. The in-game test reads
  every cost at level 0 against the
  table, so a change of the game data shows.
- The skill hover is made once for all players from the data cost. It
  does not follow (O-UPG-29).

### 8.3 Ammunition (R-UPG-22)

- `SCOBAUpgAmmo`, 21 levels: each adds 1 to `Effect,ToshU,Amount`.
  `Random` stays 3.
- Only Tosh's weapon fires `ToshU`, so no other body changes.
- The data stays `Amount` 1, `Random` 3. The build validator's check
  (`TOSH_DAMAGE`) stays as it is.

### 8.4 Double Jump (R-UPG-45 to 48), `systems/jump.galaxy`

- The jump is four files by what they do: `systems/jump/arc.galaxy` (the
  curve), `systems/jump/gait.galaxy` (the walk phase and the base clip),
  `systems/jump/anim.galaxy` (the clips), `systems/jump.galaxy` (press,
  step, touchdown, thump, triggers).
- `gv_jumpAirLeft[player]`: set to `gf_UpgRankOn(player, c_UPG_DOUBLE_JUMP)`
  at each ground takeoff. `gf_JumpFlightClear` zeroes it at each
  touchdown and at each end of a jump.
- `gf_JumpPress`: while airborne on the same body, `gf_JumpAirPress`.
  Past the takeoff crouch, with `gv_jumpAirLeft` above 0, it starts an air
  jump and takes one. Else the press is refused as before (R-JUMP-4).
- An air jump: `gv_jumpBaseH[player]` is the height at the press and
  `gv_jumpAirAt[player]` the clock. The arc starts again with no crouch:
  `gf_JumpArcFrom(base, s)` = base + the ground jump's arc from its
  launch. The fall goes on to height 0, so the flight from a base above 0
  is longer (`gf_JumpFlightFrom(base)`). `gf_JumpArcAt` and
  `gf_JumpAirtimeOf` are these with base 0: a ground jump is unchanged.
- The camera and the thump need no change: they follow the height and the
  one touchdown.
- The legs (R-UPG-49): each air jump plays the stand jump from its start.
  `gf_JumpAirPress` sets the phase back to RISE, `gv_jumpRiseAt` to the
  clock and `gv_jumpAirStand`; `gf_JumpPickBase` then gives the stand base
  while airborne, and `systems/jump/anim.galaxy` sets the clip time to 0
  after the play, so the same clip starts over. `gf_JumpStep` turns RISE
  into AIR by the time since `gv_jumpRiseAt`. `gv_jumpAirReplays` counts
  the replays (tests).

### 8.5 Dash (R-UPG-50 to 58), `systems/upgrades/dash.galaxy`

- Keys (R-UPG-50): Shift is `gv_dASH` (`core/constants.galaxy`).
  `gt_DashKeyDown` / `gt_DashKeyUp` call `gf_DashShiftSet(player, down)`.
  The down is dropped under an input hold and is gated by the scene hold
  (`systems/scene.galaxy`, slot 45); the up never is. A down while Shift
  is down is a repeat and changes nothing.
- A Shift down with a direction held dashes along the held directions
  (`gf_DashHeldAngle`: `gf_AnimInputHeading` in the walk's frame, so two
  keys dash between them). `gf_MoveKeySet` (`systems/movement.galaxy`),
  the one place a movement key changes, calls `gf_DashKey` after the key
  state is applied: a direction down with Shift held dashes the same way.
  A key repeat never reaches it.
- `gf_DashStart(player, angle)`: refused with rank 0 (or a body other
  than the commander), a dead hero, a flying body, a jump in the air
  (`gf_JumpAirborne`, R-UPG-56) or an input hold, counted in
  `gv_dashRefused`. A dash under way, or less than `c_DASH_COOLDOWN`
  (0.5 s) since the last one ended (`gv_dashReadyAt`, set by
  `gf_DashEnd`), refuses the press and changes nothing; it is counted in
  `gv_dashCooling` (R-UPG-53). A started dash plays the swoosh
  (`gf_JumpSwoosh`, R-UPG-57).
- The frame, `gf_DashFrame`: the camera's yaw. During a left orbit alone it
  is the hero's frame: the facing a walk under way started with, else his
  facing now.
- The move: every game loop, for `c_DASH_TIME` (0.25 s), the hero is set
  one step farther along the direction (`UnitSetPosition`). The whole
  length is `c_DASH_DIST_1`, `_2`, `_3` (3, 4.5, 6; operator 2026-12-05,
  4, 6, 8 before) by rank: 4 steps.
- Inside each step the ground is probed every `c_DASH_PROBE` (0.25),
  `c_DASH_BODY` (0.4) ahead of the hero's point (`gf_DashReach`): it must
  be ground he can walk on, on the cliff level he is on, with no
  footprint. Where the ground fails that, he goes as far as the free ground, the dash
  ends there and `gv_dashBlocked` counts it (R-UPG-54). Nothing thinner
  than a step is passed through.
- The legs (R-UPG-51): a trail clip `Fling,<Dir>,Leg` on the lower
  bracket, the nearest of eight ways to the dash relative to the facing at
  the press (`gf_AnimNearestDir(gf_AnimYawDelta(facing, angle))`; the
  facing is kept in `gv_dashPickFacing` for the tests), from time 0,
  holding its last frame. `gf_DashEnd` releases it the moment the dash
  ends (a 0.05 s blend), whatever ended it; `gf_DashLegsTick` releases it
  on a death and on a change of body. A jump that takes the bracket keeps
  it.
- The clips are baked by `scripts/jumpanim/fling.py` on the held stand
  jump Air pose: both thighs turn at the hip joint about up x the dash way,
  from 0 to the trail angle in 0.08 s (smoothstep), then held to the
  clip's end; the clip is `c_DASH_TIME` long. Trail 45 degrees along the
  body, 35 sideways, under 50. `scripts/jumpanim/fling_check.py` proves at
  build time, by forward kinematics, that the clip starts on the base
  pose, the feet trail the dash and hold still from 0.08 s, never swing
  past the body, and that no leg bone changes length; and that the
  script's dash time and way names are the bake's. Host tests:
  `testkit/tests/anim/test_fling.py`.
- The arc (R-UPG-51): each step sets the height to
  `4 * c_DASH_ARC * s * (1 - s)`, s the part of `c_DASH_TIME` gone
  (`gv_dashT`); `c_DASH_ARC` is 0.25. `gf_DashEnd` sets the height to 0.
  A jump started during a dash owns the height; the dash then leaves it.
- The swoosh (R-UPG-57): `gf_JumpSwoosh` (`systems/jump.galaxy`) plays
  `ScobaSwoosh` (`SoundData.xml`, the stock `Dehaka_Whoosh00` to `03`) at
  the hero and counts it in `gv_jumpSwooshes`. `gf_JumpPress`,
  `gf_JumpAirPress` and `gf_DashStart` call it after their own refusals.
  `scripts/jumpanim/validate.py` checks the sound id is in the map data.
- The trail (R-UPG-58), `systems/upgrades/dash_ghost.galaxy`: at the
  start and then each `c_DASH_GHOST_EVERY` (0.03 s) of dash time before
  its end, `gf_DashGhostSpawn` makes the model actor `ScobaDashGhost`
  (ActorData: model `ToshSCOBA`, scale 0.675 as `ToshSCOBAUnit`) with
  the hero's facing and the seat's team color. A game loop is 0.0625 s,
  so `gf_DashGhostStep` places each copy on the step's straight line at
  its own time, at the arc's height then (`gf_DashArcHeight`): 0 to
  0.24 s, nine copies a dash, about two a loop; the copies of one loop
  share that loop's pose. It sets the ref
  `::actor.ScobaDashGhostSrc` to the hero actor, sends `AnimCopy` from
  it (the whole animation stack), `AnimSetPausedAll 1` and
  `AnimSetTimeScaleGlobal 0`. The global scale alone, and then pauses
  of the named brackets, left the upper body moving (operator
  2026-12-05). `AnimSetPausedAll` is what the stock campaign maps send
  to freeze a model. `gf_DashGhostSweep` sends it again on the next
  loop, in case the copied anims land after the first one. Then
  `SetOpacity` 0.75 at once (never fully opaque, operator 2026-12-05)
  and 0 over 0.5 s. A ring of 12 slots per seat
  keeps the copies with their end clock; `gf_DashGhostSweep` (each dash
  loop) destroys each 0.5 s after the loop it was made in. `gv_dashGhosts` and `gv_dashGhostsGone` count them. Engine
  assumption, unmeasured: `AnimCopy` copies the clips' current times as
  well as their names. Actors are client side; no test reads
  the pose. How it looks is O-UPG-12.
- The dash ends at once on the hero's death, a change of body and an
  input hold.
- The values are proposals (O-UPG-22).

### 8.6 Grenades (R-UPG-30 to 41), `systems/upgrades/grenade.galaxy`

Input:

- The key is `c_GRENADE_KEY` (G). Its down trigger is in the scene's trigger
  list; the down is gated by the input hold, the up never is.
- The chosen type (`gv_grenadeType[player]`) is always one the body has,
  or none: a G down picks the first owned type when the chosen one has no
  rank (`gf_GrenadeTypeFix`). No type: nothing, and a count.
- G down: `gv_grenadeDownAt[player]` = the clock. G up within
  `c_GRENADE_TAP` (0.2 s): a tap, the next type with rank above 0
  (`gf_GrenadeNext`).
- G still down past the tap time: the aim is on (`gv_grenadeAim[player]`,
  set by the tick `gf_GrenadeStep`). G up, the hero's death, another body
  and an input hold turn it off, and nothing is thrown (R-UPG-41).
- The left click asks `gf_GrenadeLeftPress(player)` first, in both control
  modes (`systems/targeting.galaxy`: `gf_TpsLeftPress`, and the Point &
  Click press, which also cancels its release). With the aim on it throws
  and returns true; no shot and no UI target follow that click
  (R-UPG-33). A click the cooldown refuses is taken too.
- The throw, `gf_GrenadeThrowAt`: refused inside the type's cooldown
  (`gv_grenadeReadyAt[player][type]`, 8 s from a throw), with a dead hero
  and with no rank on this body. No energy is taken. The point is the
  crosshair's point in Actions and the point of the click in Point &
  Click; past `c_GRENADE_RANGE` (10) it is cut to the range on that line
  (O-UPG-25).

Animation (R-UPG-32):

- `HeroRig` has `throw_source` ("" for none). Tosh: `Spell A`. The bake
  fails when the model has no such clip.
- `scripts/heroanim/throw.py` makes the clips from it, upper body only, by
  the jobs that make the aim pose from `aim_source`:
  - the pose: one frame of the source (`POSE_MS` 300), held, one clip per
    aim pitch step: `Ready Throw 01` to `99`, priority 13. Which frame is
    the pose is an operator check;
  - the pose's pitch turns the torso about the model's side axis (model
    -X), carried into the frame of the pitch bone's parent as the standing
    legs (`Attack Stand`) hold it (`throw.model_nod`). Not about the bone's
    own axis, as the weapon pose does: operator 2026-12-02, the torso leaned
    left to right while aiming. Cause: the `Spell A` frame bends the spine,
    so `BoneSpine01`'s own pitch axis points 28 degrees up, (-0.88, +0.01,
    +0.47) in the model. A turn about it over the 145 degrees of the pitch
    range swung the head to the side in the middle of the range, and back
    at the end steps, which the end-step check did not see. Now the head's
    sideways swing over all steps is 0.0000 of 0.525. The frame itself
    still leans the torso 31 degrees to the side at the level step: that is
    the source frame (O-UPG-4);
  - the throw: `Spell Throw`, the source's arms and head, priority 15. It
    does not key the torso, so the pose's pitch stays under it.
- Both lie above the weapon's clips (aim pose 11, aim shot 12, head look
  14). The script plays them on brackets of their own, `SCOBAGren` and
  `SCOBAGrenThrow`. The weapon's upper bracket (`systems/animation_aim`)
  is not touched: its clips go on below and show again when the pose is
  cleared.
- The pose's pitch step: the camera's pitch in Actions, as the weapon aim
  pose takes it (`gf_AnimAimCameraStep`); level in Point & Click (the
  cursor's point is known at the click only). Operator 2026-12-02: the
  torso did not pitch front to back with the camera. Before, the step came
  from the height of the crosshair's point, which on level ground does not
  change with the camera. Test `grenade_pitch` (run
  `upgrades/20261202-140418`): camera 40 down gives step 29, 30 up gives
  77, each the camera's step; in Point & Click both stay on the level
  step 56. That the torso looks right is O-UPG-4.
- A throw plays `Spell Throw` once from the pose's frame
  (`c_GRENADE_THROW_FROM` 0.3 s = `POSE_MS`) at 4 times its speed
  (`c_GRENADE_THROW_SPEED` 4.0, operator 2026-12-02: the throw was too
  slow); the pose shows again when it ends. The 1.0 s of `Spell A` after
  the pose frame takes 0.25 s. The grenade leaves at the click instead of at a
  frame of the clip.
- The build check (`scripts/heroanim/validate.py`): the clips, their
  priorities, a still pose, a throw that leaves the pitch bones alone,
  and the script's clip names and start time. `check_nod` runs on the
  grenade pose steps too, with the legs posed as in the game: from the
  lowest to the highest step the head moves back, and its sideways swing
  over all steps (every 7th and the last) stays under half its move. It
  logs the swing, the bone's own axis, the chest's and head's facing and
  the level step's lean. Host: `ModelNodTest` (`test_hero_throw.py`): a
  turn about a leaned bone's own axis swings the head over 0.3 sideways;
  the model nod keeps it on one line.
- The legs keep their clips (O-UPG-26).

Data:

- Per type one launch effect with the missile `SCOBAGrenadeWeapon` on the
  mover `SCOBAGrenade` (ballistic, 0.5 s flight), and its impact:
  Stun: an area search that gives each enemy the buff `SCOBAGrenadeStun`.
  Explosive: an area search with a damage effect. Burning: a persistent
  effect of 10 periods of 0.5 s (5 s) that runs its area search and
  damage each period.
- The searches leave out the hero, the player's own units, allied and
  neutral units (R-UPG-40). The stun search leaves out structures too
  (O-UPG-27). The damage takes no armor off (`ArmorReduction` 0), so the
  numbers hold on every unit. The hero's `SCOBAFriendlyFireBlock` stays
  as it is.
- The looks are the game's own (O-UPG-28): missile model
  `TossGrenadeWeapon`, blast `TossGrenadeImpact` (model and sound), stun
  `GhostEMPAttackImpactEffect`, fire `SOAMothershipLineAttackGroundFire`.
- The values by rank come from the type's engine upgrade, 5 levels each,
  as Ammunition's. The data holds the values of level 0, one step below
  rank 1, and each level adds one step:

  | Upgrade | Field | Level 0 | Per level | Rank 1 | Rank 5 |
  | --- | --- | --- | --- | --- | --- |
  | all three | the search's `AreaArray[0].Radius` | 1.75 | 0.25 | 2.0 | 3.0 |
  | `SCOBAUpgGrenadeStun` | `Behavior,SCOBAGrenadeStun,Duration` | 0.5 | 0.5 | 1.0 | 3.0 |
  | `SCOBAUpgGrenadeBlast` | `Effect,SCOBAGrenadeBlastDamage,Amount` | 10 | 10 | 20 | 60 |
  | `SCOBAUpgGrenadeBurn` | `Effect,SCOBAGrenadeBurnDamage,Amount`, per 0.5 s | 1 | 1 | 2 | 6 |

  Level 0 is never thrown: a type with rank 0 cannot be chosen (R-UPG-30).
- The throw is `UnitCreateEffectPoint(hero, launch effect, point)`. It is
  no ability of Tosh: the key and the click are read by the script
  (section 0).
- The build validator fails when the data's level 0 or a level's step is
  not the script's constant (section 3).

### 8.7 Guardian Angel (R-UPG-60 to 67), `systems/upgrades/angel.galaxy`

- Unit `SCOBAAngelMedivac`: a unit of its own with the stock Medivac's
  values instead of a child of `Medivac`. A child takes the whole ability list
  of every dependency (transport, speed boost, the campaign heal), and an
  entry can only be taken out by its index. Its list: `stop`, `move`,
  `MedivacHeal`, `SCOBAAngelDrop`. No load, no unload. Speed 8 and energy
  200 of 200 at the start (O-UPG-31; stock 2.5 and 50). Its name is the
  stock Medivac's.
- Ability `SCOBAAngelDrop`: instant, `Transient` (the move order under it
  stands), no effect of its own. The script reads its Execute stage
  (`gt_AngelDrop`). Button `SCOBAAngelDrop`, "Drop Hero". The ability is
  in the Medivac's own list. Tosh's list gets nothing (section 0).
- Actor `SCOBAAngelMedivac`: the stock Medivac's model and fields, with
  no transport lines. How it looks is an operator check.
- `systems/spawns.galaxy`, where the reinforcement calls `gf_HeroDropGo`:
  `gf_AngelStart(player)` first; the pod only when it returns false.
  `gf_AngelFor`: the seat waits (`c_DROP_PHASE_WAIT`), the hero that waits
  is the dead commander, and the bought rank (`gf_UpgRankOf`) is 1. The
  intro hero waits alive, so the intro deploy always takes the pod.
- `gf_AngelStart`: the seat's Medivac (`gf_AngelUnit`) is the one that
  waits at the base, or a new one at a free point of the lane's spawn
  region (`gf_DropPodPoint`). It is bound with `gf_HeroBindPlayer`. The
  bind writes the seat's stat points to it, as to any body (R-PROG-16).
  The drop phase is `c_DROP_PHASE_ANGEL` (5): `gv_dropPending` stays true,
  so the hero switch stays off (R-DROP-7). No scene, no pod, no escort
  (O-UPG-31). `gf_HeroDropOwnsCamera(player)` is false in this phase: the
  camera follows the Medivac (`systems/camera/refollow.galaxy`).
- The flight is `systems/flight.galaxy`, as for any flyer.
- `SCOBAAngelDrop` used: `gf_AngelDrop(player)`. The point is the ground
  under the Medivac. Ground the hero cannot stand on
  (`PointPathingPassable` false): refused, a message, a count (R-UPG-65).
- The hero's return: `gf_HeroDropRevive(player, point, facing)` in
  `systems/hero_return.galaxy` (the fresh unit, full life, the place, the
  phase back to idle, the bind, Actions on, the toggles). The pod
  touchdown (`gf_HeroDropLand`) and `gf_AngelDrop` both call it. One code
  path for a hero that comes back (R-DROP-11).
- One Medic of the player is made 2.0 behind the hero (`gf_MedicSpawnAt`,
  the body of `gf_MedicSpawn` with a point).
- `gf_AngelRelease`: the Medivac is no one's bound unit, goes back to its
  data height and gets a move order to its base point
  (`gv_angelHome[player]`). It stays there for the next death.
- The Medivac dies while flown (`gt_AngelDeath`): the phase is `WAIT`
  again, `gv_angelPod[player]` is set, and the next reinforcement brings
  the pod (O-UPG-31). The death after that makes a new Medivac.
- A seat that is given up loses its Medivac (`gf_RosterLeave` calls
  `gf_AngelEnd`).

## 9. Army upgrades (`systems/upgrades/army.galaxy`)

The rows come from the engine's catalog at map init instead of from a list in
the script. So they are the upgrades of the data the map runs on.

- A group is one research ability of the game data: the research list of
  one building or add-on. A race is one list of groups
  (`gf_UpgArmyGroupAdd(race, ability, name, face)`). That list is the only
  thing stated per race (R-UPG-71).
- `face` is the building's own button id in the game data
  (`ButtonData.xml`: `EngineeringBay`, `TechLabBarracks`, `Lair`). Its
  `Icon` is the icon of the group's button in the strip (section 6). A
  group with no icon is counted (`gv_upgGroupNoIcon`) and the test fails on
  it.
- For each group: each entry of the ability's `InfoArray` (`Research1` to
  `Research30`) with an `Upgrade` gives one engine upgrade, its cost
  (`Resource[Minerals]`, `Resource[Vespene]`) and its button
  (`Button.DefaultButtonFace`). The button gives the icon, the name and
  the hover text. The field names are those of the game data
  (`mods/liberty.sc2mod` `AbilData.xml`, `EngineeringBayResearch`).
- Upgrades whose ids differ only in a `Level<n>` ending are one row with n
  ranks, in the order of n. Every other upgrade is a row of 1 rank.
- An upgrade offered by two groups is one row, in the group of the first.
- The groups, by their ids in the game data (liberty, swarm and void
  mods): Terran `EngineeringBayResearch`, `ArmoryResearch`,
  `BarracksTechLabResearch`, `FactoryTechLabResearch`,
  `StarportTechLabResearch`, `GhostAcademyResearch`, `FusionCoreResearch`.
  Zerg `evolutionchamberresearch`, `SpawningPoolResearch`,
  `BanelingNestResearch`, `RoachWarrenResearch`, `HydraliskDenResearch`,
  `LairResearch`, `SpireResearch`, `InfestationPitResearch`,
  `UltraliskCavernResearch`. A group the catalog lacks is counted
  (`gv_upgArmyMissing`) and the test fails on it.
- The buy is `gf_UpgTechSync` (section 8), as for a hero row: the engine's
  level of each rank's upgrade is 1 up to the rank bought, 0 above.
- The rank the engine holds: `TechTreeUpgradeCount(player, upgrade,
  c_techCountCompleteOnly)`.
- Nothing is done per unit. The engine applies a player's upgrades to the
  player's units (R-UPG-74). A hired unit changes owner, so it is under
  its new player's upgrades (R-UPG-75).
- No building, no research time, no needs of the game data (R-UPG-73,
  O-UPG-35).
- If the catalog reads do not work in a game, the other way is a table
  made by the build from the extracted game data. It has no design yet.

## 10. The XP a level costs

REQ-PROGRESSION R-PROG-9, SPEC-PROGRESSION section 2. Stated here because
Guardian Angel needs level 30, and the old cost put it out of reach.

## 11. Engine facts not confirmed

Each gets a scenario that banks the raw values.

| # | Assumption | Used by |
| --- | --- | --- |
| 1 | A `DamageResponse` at the defender with `ModifyFraction` scales every kind of damage the hero takes. | 8.1 |
| 2 | An engine upgrade of the map with `MaxLevel` above 1 takes one level per `TechTreeUpgradeAddLevel(player, upgrade, 1)`, and each level applies its `EffectArray` once more. | 8 |
| 3 | `TechTreeUpgradeAddLevel` with a count below 0 takes levels away and their field changes with them. | 8 |
| 4 | A unit set to a new point every game loop moves without a visible step, and its orders and facing stay. | 8.5 |
| 5 | A key held down sends more than one key-down event. | 8.5 |
| 6 | A catalog read with the named index (`InfoArray[Research3].Upgrade`) gives the entry in a running game. | 9 |
| 7 | `TechTreeUpgradeAddLevel` applies an upgrade with no building and no needs met. | 8, 9 |
| 8 | A unit that changes owner loses its old player's upgrades and takes the new player's. | 9 |
| 9 | Tosh's model has a clip `Spell A`. | 8.6 |
| 10 | A Medivac bound as a hero body flies with `systems/flight` and keeps its heal. | 8.7 |
| 11 | The map script still loads with the added lines. | 3 |
| 12 | A buff in a unit's `BehaviorArray` whose field an engine upgrade changes follows the level on a unit that already has it. | 8.1 |
| 13 | The liberty campaign models and actors the grenade data names load through the map's Void Story dependency. | 8.6 |
| 14 | Two brackets of the script's own layer over the weapon's clips by clip priority, and `AnimSetTime` moves the throw clip to the pose's frame. | 8.6 |
| 15 | `MedivacHeal` works on a unit other than `Medivac`, and the actor `SCOBAAngelMedivac` draws. | 8.7 |
| 16 | A `Transient` instant ability with no effect fires the Execute event and leaves the unit's order. | 8.7 |
| 17 | `PointPathingPassable` under a flyer tells ground a ground unit can stand on. | 8.7 |
| 18 | The bind of a body that lacks the hero's toggle abilities (`gf_HeroApplyToggles` on the Medivac) does no harm. | 8.7 |
| 19 | The image and the gray property of a dialog image, set per player, read back per player (`DialogControlGetPropertyAsString` with `c_triggerControlPropertyImage`, `...AsBool` with `c_triggerControlPropertyDesaturated`). | 6, 12 |
| 20 | A catalog read of a button's `Icon` (`c_gameCatalogButton`) gives the texture path in a running game. | 6, 9 |
| 21 | Every research list of the shown race holds at most 15 upgrades, so a group fits the card. | 6 |

A test cannot tell that a gray icon looks gray, that the pressed look of a
group button shows, or that an icon's texture draws: O-UPG-1 to O-UPG-3.

Shown by the game data instead of a run of this map. The game's own upgrades
change these fields, so the reference forms are valid:

| Field form | Where the game data has it |
| --- | --- |
| `Abil,<id>,Cost[0].Vital[Energy]` | `mods/liberty.sc2mod` `UpgradeData.xml` (`GhostCloak`, `RogueGhostCloak`) |
| `Behavior,<id>,DamageResponse.ModifyFraction` | `mods/starcoop/starcoop.sc2mod` `UpgradeData.xml` (`Corruption`) |
| `Behavior,<id>,Duration` | multiplayer balance mods, `UpgradeData.xml` (`PointDefenseDroneTimedLife`) |
| `Effect,<id>,AreaArray[0].Radius` | `mods/liberty.sc2mod` `UpgradeData.xml` (`PointDefenseSearch`) |
| A research ability's `InfoArray`: `Upgrade`, `Resource[Minerals]`, `Resource[Vespene]`, `Button.DefaultButtonFace` | `mods/liberty.sc2mod` `AbilData.xml` (`EngineeringBayResearch`) |

Read with `make game-res ARGS="extract gamedata\\upgradedata.xml"` and
`... gamedata\\abildata.xml`, into `$SC2RES/extract`.

## 12. Tests (profile `upgrades`)

`scripts/playtest.sh upgrades [panel|buy|save|passive|jump|dash|grenade|army|angel]`.
The groups run in that order; `angel` is last, it kills the hero. Bank
`SCOBAUPGRADES`; the `save` group's own hero save `SCOBAUPGSAVE`. Harness
`scripts/testkit/galaxy/upgrades/`, checks
`scripts/testkit/profiles/upgrades/`, host tests
`scripts/testkit/tests/upgrades/`, one file per group. Every scenario sets
the ranks, the level, the wallet and the body itself. The harness calls
the functions a click or a key runs.

A run also fails on any of these counts above 0 (section `upgrades_end`):
an engine upgrade the data lacks, an army row with an upgrade the catalog
lacks, a hole in a row's ranks, a group the catalog lacks. Real mouse
clicks are not checked (operator 2026-12-05).

| Scenario | Requirement | What is read |
| --- | --- | --- |
| `panel_toggle` | R-UPG-1, 3 | `DialogIsVisible` of the panel per player after each button press. Negative: player 2's press and player 1's XP and level change nothing of player 1's panel; no seat, nothing. The old name is in no text the script sent. |
| `panel_cine` | R-UPG-3 | The panel through the cinematic mode: hidden while it is on, back after. Negative: a closed panel stays closed. |
| `panel_tabs` | R-UPG-2 | `DialogControlIsVisible` of an item of each tab after each tab click. The tab is kept over a close and an open. Negative: the other tab's items are hidden; player 2's tab did not change; a tab that is none does nothing. |
| `cost_table` | R-UPG-12 | Unit test of `gf_UpgCost`: every rank of every hero row against the formula, and the sum (O-UPG-20). |
| `panel_rows` | R-UPG-4, 5 | The card in four states: below the level, too poor, open, bought. The card is 5 by 3 cells. Per cell: its upgrade, the button, the icon and the rank number shown to the player (`DialogControlIsVisible`), the icon's image as the engine gives it back against the row's icon, the gray property, and the texts kept by the script: the rank number `n/m`, the cost, the reason, the hover lines. An icon is gray exactly when a reason exists. Negative: a cell with no upgrade is hidden; no upgrade is lost; player 2's panel is not refreshed. How it looks: O-UPG-1, 2. |
| `buy_ok` | R-UPG-6 | Level and wallet enough: minerals and gas (engine) fall by the cost, the rank is 1, the engine's level is 1. Negative: player 2 is unchanged. |
| `buy_refuse` | R-UPG-5, 6, 11 | Negative, each alone: level one below the open level; 1 mineral short; 1 gas short; a missing row; a player that is no seat; the last rank bought. No rank, no cost taken. Rank 2 needs no level. |
| `buy_order` | R-UPG-6 | 21 buys of Ammunition: ranks 1 to 21, each cost taken once. Negative: a 22nd buy does nothing. A rank list in the bank is one number a row, "." between (`gf_UgWord`), so a rank of two digits reads as one. |
| `save_ranks` | R-UPG-14, 15, 76 | Ranks written, the player cleared, the save loaded: the ranks and the engine's levels are back. A file edited to below 0 and above the ranks: 0 and the last rank. A save without the keys: rank 0, the rest loads. A save of another commander: rank 0, counted. The file's keys are `commander` and `upg0` to `upg8` only. Negative: an army rank is in no key. |
| `save_buy` | R-UPG-14, 76 | A hero buy writes the save at once. Negative: an army buy writes nothing. |
| `passive_armor` | R-UPG-20 | A fixed damage on Tosh at ranks 0 to 7, then down to 3 and 0: the life it takes, the engine's level and the buff's `ModifyFraction` as the game reads it. Raw: every value. |
| `passive_ammo` | R-UPG-22 | 40 shots of `ToshU` at ranks 0, 1, 7, 21: every one in 1 + r to 4 + r, the mean, the `Amount` as the game reads it. Negative: none outside; player 2 reads the data value. |
| `passive_energy` | R-UPG-21 | `VoodooShield` cast by order at ranks 0, 1, 7 and back at 0: the energy it takes. Every skill's cost at level 0 against the table; 14 skills cost energy. Negative: player 2 reads the data cost. |
| `passive_body` | R-UPG-13, 16 | Ranks 7 on Tosh, a switch to Kerrigan: the damage she takes is whole, she has no buff, the costs are the data costs. Back on Tosh: the ranks act again. |
| `jump_air` | R-UPG-45, 46, 48, 57 | Ranks 0 to 3, five presses in the air of one flight: jumps started is rank + 1, the peak rises with each rank, the height is 0 at the end, one thump, one swoosh per jump started, the camera's jump part follows the height. Negative: rank 0 starts none in the air; a press in the takeoff crouch is refused; a refused press plays no swoosh. |
| `jump_again` | R-UPG-47 | Two flights in a row: the second has its air jumps again. |
| `jump_body` | R-UPG-13 | Rank 3 bought, Kerrigan bound: no air jump. |
| `jump_clip` | R-UPG-49 | Rank 2, a walk jump (its takeoff on a walk clip), then two air jumps: each sets the phase back to RISE with the stand base and the takeoff clip (`Jump,Start,Stand,Leg`), and turns to the stand air clip within the takeoff's time (raw: the ms since the rise). The clip log holds two stand takeoffs. Negative: a third press with no air jump left does not start the clip over; the landing ends the stand rule. The walk jump's air base and the landing base follow the gait of their loop: raw only. |
| `dash_ranks` | R-UPG-50, 51, 52 | Shift, then a tap of W, at ranks 1 to 3, and of S, A, D at rank 1, from open ground (`gf_UgOpen`), the hero facing W's way: one dash, the length by rank, along the key's way, 4 steps; the trail clip held at once and every loop the dash runs (`LegsGap` 0), released the loop it ends (`LegsLate` 0: negative, no dangling legs after the dash). The arc: the most height seen 0.15 to 0.30, 0 at the end. One swoosh. The clip is the way relative to the body at the press (raw: that turn). In free movement the press turns the body to the way: `Fling,Forward,Leg`. S, A, D again in strafe movement (`gf_StrafeHoldSet`), the body still facing W's way: `Fling,Back,Leg`, `Fling,Left,Leg`, `Fling,Right,Leg`. Raw: the way, the distance, the facing. |
| `dash_order` | R-UPG-50, 51 | W held, then Shift: a dash forward. W and A held, then Shift: a dash 45 degrees left; in free movement `Fling,Forward,Leg`, in strafe movement `Fling,Forward,Left,Leg`. |
| `dash_not` | R-UPG-50, 16 | Negative, at rank 3: a tap of W alone; Shift alone; with Shift held, repeats of a held A (one dash only); Shift repeats with A held (one Shift down). At rank 0: Shift and W, refused. No dash, no swing. |
| `dash_chain` | R-UPG-53, 57 | Two dashes in a row, the second 1 s after the first started: both start, none refused. Negative: a press of A one loop into a dash forward starts none (`gv_dashCooling` 1) and the dash goes its whole way forward; a press 0.25 s after the end starts none (`gv_dashCooling` 2). A press 0.6 s after the end: a dash of the whole length. One swoosh per dash started. |
| `dash_wall` | R-UPG-54 | A dash at a Supply Depot: the hero ends before it, on free ground, and the dash counts as blocked. Negative: not inside it and not on the far side. The same dash with no building: the whole length. |
| `dash_air` | R-UPG-56, 57 | Negative: a dash pressed in a jump is refused (`gv_dashRefused` 1): no start, no swing, no move, no swoosh but the jump's; the jump keeps its phase and its height; one thump. After the landing a dash starts, with its swoosh. |
| `dash_body` | R-UPG-13, 55 | A dash under way and a switch to Kerrigan: the dash and the swing end, she does not move. Rank 3 bought, Kerrigan bound: Shift and W start no dash. |
| `grenade_cycle` | R-UPG-30, 31 | Taps with two types owned: the type goes around the two. With one: it stays. Negative: no type owned, G does nothing; a type with rank 0 is never chosen. |
| `grenade_blast` | R-UPG-34 to 36, 38, 40 | A hold and a click at ranks 1 and 5: one throw, no energy taken; enemy A at the point and B inside the radius lose 20 and 60, C outside none. A second click inside the cooldown throws nothing. A point past the range lands at 10. Negative: the hero, an own unit and an allied unit lose none. Raw: the radius and the amount as the game reads them. |
| `grenade_stun` | R-UPG-36, 37, 40 | Ranks 1 and 5: the loops the stun buff is on A (1.0 s and 3.0 s), A does not move under a move order while stunned and moves after. Negative: C, the own and the allied unit never have the buff; no life lost. |
| `grenade_burn` | R-UPG-39 | Ranks 1 and 5: 10 hits of 2 and of 6 on A, the first after the landing, the last within 5 s of it. Raw: every hit. |
| `grenade_pitch` | R-UPG-32 | In Actions, camera down and up: the pose's pitch step is the camera's, and up is a higher step than down. Negative: in Point & Click the step stays level. |
| `grenade_end` | R-UPG-13, 33, 41 | In Actions, the aim on: the left mouse down throws once; no UI target, no shot kind, no attack order, no weapon cooldown. A switch of body with the aim on ends it and throws nothing. Kerrigan with the rank bought: G does nothing. |
| `army_table` | R-UPG-70, 71 | The groups and rows made from the catalog: 16 groups, none lost or missing, every upgrade a catalog entry, no hole in a row's ranks. Terran rows shown, Zerg rows made. The known row `TerranInfantryWeapons` is in "Engineering Bay" with 3 ranks and the stock costs. Every group has its building's icon and every row has an icon in the catalog (the counts of those without are 0). Raw: every group and its icon path. |
| `army_buy` | R-UPG-72 to 75 | Too poor: nothing. Ranks 1 to 3 of the known row: the stock cost taken, the engine's count 1 per rank bought, a Marine of the player hits 1 harder per rank. Negative: a fourth buy does nothing; a Marine of player 2 hits as before. Hired: player 2's Marine given to player 1 hits with player 1's ranks; player 1's Marine given to player 2 hits as stock. |
| `army_panel` | R-UPG-70, 71 | Each shown group's button: the card shows that group's upgrades and no other, none is lost (a group fits 15 cells), and the group's icon is shown. Negative: a group of the hidden race changes nothing and its icon is hidden; on the Hero tab the cells are the hero upgrades and no group icon shows. |
| `angel_none` | R-UPG-41, 55, 66 | Tosh dies in a dash (Shift and W, from open ground) with the grenade aim on: the aim, the dash and the swing end, nothing is thrown. Without the rank: no Medivac at the reinforcement; the pod brings him back. |
| `angel_fly` | R-UPG-60 to 65 | Tosh dies with the rank: at the reinforcement the bound unit is the Medivac, no pod, energy 200, speed 8. It climbs and flies under the flight keys. A hurt Marine next to it gains life. The hero switch is refused. Over a building the drop is refused and counted, and the Medivac has no load ability. The drop: Tosh alive at the point with his level, bound again; one Medic of the player beside him; the Medivac at its base point at its data height. |
| `angel_again` | R-UPG-60, O-UPG-31 | A second death: the same Medivac. It is shot down in flight: the next reinforcement brings the pod. The death after that: a new Medivac. |
| `angel_body` | R-UPG-13, 67 | The rank bought, Kerrigan dies: the pod, no Medivac. Negative: seat 2 and a player that is no seat get none. |

Not staged by a test: two games in a row (as O-PROG-21), the clip a
bracket plays (no getter reads it), and anything a person has to see or
hear (OPERATOR-CHECKS).

## 13. State

The full run is `upgrades/20261202-141911`: 46 failures, every one listed
below. Later changes to the tree: Ammunition rank 1 at 300 (group `buy`
run again), Ammunition at 21 ranks of 100 x 1.25^(r - 1) (2026-12-09, unverified in a
run), the tab font, the X button (REQ-UI-PANELS R-UI-8, `ui` run
`20261202-172318`) and the skill order of SPEC-PROGRESSION 9. No full
`upgrades` run has been made on the tree as it is now.

| Requirement | State | Run |
| --- | --- | --- |
| R-UPG-1 to R-UPG-8 | verified (`panel_toggle`, `panel_cine`, `panel_tabs`, `panel_rows`, `buy_*`). The look is O-UPG-1 to O-UPG-3. | `upgrades/20261202-141911`; first panel `upgrades/20261202-082138` |
| R-UPG-10 to R-UPG-12 | verified (`cost_table`, `buy_ok`, `buy_refuse`, `buy_order`) with the old Ammunition (7 ranks, rank 1 at 300, sum 318,400). Ammunition at 21 ranks on its own curve (sum 298,067, operator 2026-12-09): implemented, unverified; no in-game run yet. | `upgrades/20261202-150703` (group `buy`) |
| R-UPG-13 to R-UPG-16 | verified (`save_ranks`, `save_buy`, `passive_body`, `jump_body`). Two games in a row are O-UPG-10. | `upgrades/20261202-141911` |
| R-UPG-17 | build check: the validator (`scripts/mapgen/checks/upgrade_data.py`) fails on an ability added to a hero. | every build (`playtest.sh build`) |
| R-UPG-20 | fails at rank 7: 14178 life taken, wanted 14909 +- 688. Ranks 0 to 6 and back to 3 and 0 pass. Raw: each rank takes about 1251 off (5.45 % of 22937) instead of 1147 (5 %); the gap grows with the rank and leaves the window at 7. Not explained. | `upgrades/20261202-141911` |
| R-UPG-21 | verified for the casts at ranks 0, 1, 7. One check fails: the scenario wants 14 skills with an energy cost and reads 16. `MindBlast` and `Implosion` cost energy since the skill change of 2026-12-02; the test's count is out of date. | `upgrades/20261202-141911` |
| R-UPG-22 | verified to rank 7 (`passive_ammo`). Ranks 8 to 21 (operator 2026-12-09): implemented, unverified. | `upgrades/20261202-141911` |
| R-UPG-30 to R-UPG-41 | verified (`grenade_cycle`, `grenade_blast`, `grenade_stun`, `grenade_burn`, `grenade_pitch`, `grenade_end`). In `angel_none` the grenade part passes. The pose, throw and effects as seen are O-UPG-4 and O-UPG-5. | `upgrades/20261202-141911` |
| R-UPG-45 to R-UPG-48 | verified (`jump_air`, `jump_again`, `jump_body`). The look is O-UPG-7. | `upgrades/20261202-141911` |
| R-UPG-50 to R-UPG-55 | fails. Every dash ends at once as `Blocked`, after 0.25: `dash_ranks`, `dash_cooldown`, `dash_wall` (also `wallFreeBefore`), `dash_air`, `dash_body` `onBefore`, `angel_none` `dashBefore`. Only the negatives of `dash_not` pass. Not worked on (operator 2026-12-02). | `upgrades/20261202-141911` |
| R-UPG-60 to R-UPG-67 | verified (`angel_fly`, `angel_again`, `angel_body`; `angel_none` pod part). The look is O-UPG-9. | `upgrades/20261202-141911` |
| R-UPG-70, R-UPG-71 | fails one check: one army row names an upgrade the catalog lacks (`army_table` `badTech` 1, `upgrades_end` `ArmyBadTech` 1). The rest of `army_table` and `army_panel` pass. Not worked on (operator 2026-12-02). | `upgrades/20261202-141911`, `upgrades/20261202-150703` |
| R-UPG-72 to R-UPG-77 | verified (`army_buy`; R-UPG-76 by `save_ranks` and `save_buy`). R-UPG-77: player 2's units are measured; a base AI's are not. | `upgrades/20261202-141911` |
