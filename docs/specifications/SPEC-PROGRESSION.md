# SPEC-PROGRESSION: hero start values, XP, stats, wallet

Implements [REQ-PROGRESSION](../requirements/REQ-PROGRESSION.md).

The map code of this spec that is a system of its own is one folder,
`scripts/app/systems/progress/`: `xp`, `skills`, `hero_save`, `kill_line`,
`wallet` (the include order of `main.galaxy`). Their constants and state:
`core/constants.galaxy`, `core/hero_save.galaxy`, `core/skills.galaxy`. The
panels are in `ui/`.

## 1. Start values (R-PROG-1)

`Base.SC2Data/GameData/UnitData.xml`:

- `Tosh`, `Kerrigan` (the parents of `ToshSCOBA`, `KerriganSCOBA`):
  `LifeStart`, `LifeMax`, `EnergyStart`, `EnergyMax` = 100.
- The custom Viking hero pair is removed (operator 2026-12-07). The Alt+3
  SCV and Alt+4 Viking are stock units with stock start values.

## 2. XP (`systems/progress/xp.galaxy`)

- `c_XP_DAMAGE_MULT` 1.0, `c_XP_BASE_DIVISOR` 8.0, `c_XP_FULL_R` 20,
  `c_XP_FAR_R` 80, `c_XP_FAR_FLOOR` 0.1 (`core/constants.galaxy`).
- `gf_XpDistanceFactor(player, victim)`: the distance from
  `gv_tPSUNIT[player]` to the victim. 1 up to `c_XP_FULL_R`, a straight line
  to the floor at `c_XP_FAR_R`, the floor beyond (R-PROG-6). No hero or no
  victim: the floor.
- `gf_XpDeathAward(player, victim, damage)`:
  `damage x mult x factor / divisor`, cut to a whole, at least 1 (R-PROG-5,
  R-PROG-7). 400 damage: 50 XP near, 4 or 5 far (a fixed keeps 1/4096, so
  the floor is 0.0998). 35 damage: 4 near, 1 far. It keeps the last award,
  damage, distance and factor per player for the tests.
- `gt_DeathAward` calls it for every hero player with damage on the victim.
- `gf_XpHealAward(player, amount)` (R-PROG-8): adds the whole HP of the heal
  divided by the divisor to `gv_xpHealCarry[player]`, returns the whole XP
  in it and keeps the rest. 4 HP then 4 HP: 0 then 1. No hero player, or an
  amount of 0 or less: 0, and nothing is kept. Steps of 1/8 are exact in a
  fixed, so no XP is lost or made over many heals.
- `gt_HealAward` passes its result to `gf_AwardExperience`, which does
  nothing at 0. Its conditions are unchanged.
- The damage is counted per source player instead of per hero unit. So a kill by
  any unit of a hero player gives that player XP (O-PROG-10).
- The cost of a level (R-PROG-9): one function, `gf_XpLevelCost(level)`
  in `core/constants.galaxy`, returns `level x c_XP_LEVEL_STEP` (300). A
  level below 1 costs as level 1. Callers: `gf_AwardExperience` and
  `gf_XpBarRefresh` (`systems/progress/xp.galaxy`), the HUD bar
  (`ui/player_bars.galaxy`) and the first bar (`app/init.galaxy`). Was
  `level x 298 + 2^level`, worked out in each place; at level 31 the
  `2^level` part would also pass what a whole number holds. A save of
  before: O-PROG-29. No code handles it: the load keeps the level and the
  XP, and the award loop turns XP at or above the cost into levels.
- Test, group `xp`, scenario `xp_curve` (`gf_PgXpCurve`): unit test of
  `gf_XpLevelCost` at levels 1 to 30, each `level x 300`; the sum over
  levels 1 to 29 is 130,500. Then `gf_AwardExperience` itself: 299 XP at
  level 1 gives no level and 1 more gives level 2; 8699 XP at level 29
  gives no level and 1 more gives level 30; 130,500 XP at level 1 ends at
  level 30 with 0 XP. Negative: no cost from level 3 on is the old one;
  130,499 XP ends at level 29, one short. Not tested: a save of before
  (O-PROG-29).

## 3. Stats

Stat rows (`core/constants.galaxy`): `c_STAT_LIFE` 0, `c_STAT_LIFE_REGEN` 1,
`c_STAT_ENERGY` 2, `c_STAT_ENERGY_REGEN` 3, `c_STAT_SPEED` 4,
`c_STAT_RANDOM` 5. `gv_sTATLEVEL[player][stat]` starts at 0.

`ui/stats_dialog.galaxy`:

- `gf_StatValue(player, stat)`: the data value (`c_unitPropNormal`) plus
  `c_STAT_PERCENT_STEP` percent of it per point (R-PROG-10). HP regen:
  `c_STAT_REGEN_BASE` (1 HP/s) plus the hero's max HP now x 0.1 % x points
  (R-PROG-11). The divisions come last: a fixed keeps 1/4096.
- The script owns HP regen. The `UnitDirectControl` behavior no longer adds
  life regen (it added 2 HP/s; the panel read `2.00 /s` at 0 points,
  operator 2026-11-30).
- `gf_StatApply(player, stat)`: writes the value to the hero. Max HP also
  writes HP regen again, so the regen follows the max HP.
- Movement speed is the exception (R-PROG-17): `gf_StatApply` writes no
  property for it. `gf_StatSpeedApply(hero, points)` sets the stacks of the
  buff `SCOBAStatSpeed` (`c_STAT_SPEED_BUFF`; `BehaviorData.xml`: hidden,
  `UnifiedMoveSpeedFactor` 0.01, `MaxStackCount` 10000) to the points: adds
  the missing ones, removes the surplus. One stack is +1 % (R-PROG-10). The
  engine joins it with the slow walk and the jump burst. Why: a speed
  written by script is the suspected cause of the slow walk at full speed
  (SPEC-SLOW-WALK R-SLOW-23). `gf_StatValue` for speed is the value the
  points give with no other speed change; the tests compare with it.
  Unconfirmed in a game: O-PROG-27.
- `gf_StatApplyAll(player)`: every stat, max HP before HP regen.
  `gf_HeroBindPlayer` (`systems/hero_switch`) and the first bind in
  `app/init` call it (R-PROG-16). So HP regen holds before any point is
  spent, and a body switched to has the player's points. Before, a body
  switched to kept its data values while the panel showed the player's
  percents.
- `gf_StatValueString(player, stat)`: the value column. It reads the engine
  value of the hero now. Forms: `101  (+1%)`, `1.10 /s  (0.1% of max HP)`,
  `0.57 /s  (+1%)`, `3.13  (+1%)`, `40 spent` (Random).

`ui/unit_selection_dialog.galaxy`:

- Six rows: icon, name, value label, "+" button (R-PROG-13).
  `gv_userSelectionButtons[i]` is the "+" button of row `i`.
- `gf_UnitSelectionSpend(player, row)`: one click. False and nothing spent
  at 0 points or on a row outside 0..5 (R-PROG-14). Random picks one of the
  five stats with `RandomInt(0, 4)` and counts the point on its own row too
  (R-PROG-12). `gv_statLastPick[player]` holds the stat that got the point.
- `gf_UnitSelectionDialogUpdateValues(player)`: sets the value labels and
  keeps the texts in `gv_statValueText[player][stat]`. The engine gives no
  dialog text back, so the tests read these.
- The stats carry over a hero's return (`systems/hero_return.galaxy`,
  `gf_HeroStatProp`): the four property stats (`c_HERO_STATS` 4). The bind
  after the return writes the same values again (`gf_StatApplyAll`) and
  gives the new body its speed stacks.

The pools and their bars (R-PROG-15):

- The cause of `101/100`: the bars read the max with `c_unitPropNormal`.
  That is the data value. A stat point writes the current value
  (`c_unitPropCurrent`); the data value never moves. The pool did grow.
  The bar did not show it.
- `ui/player_bars.galaxy` `gf_PlayerBarsUpdate`: life and energy max from
  `c_unitPropLifeMax` / `c_unitPropEnergyMax` at `c_unitPropCurrent`. The
  fill is never wider than the bar. `gv_pbHpCur/Max`, `gv_pbNrgCur/Max`
  hold what it showed, for the tests.
- The fill tint follows the remaining share (operator 2026-12-06): life
  from green (30, 100, 30) to red (100, 0, 0), energy from blue
  (20, 60, 100) to black, each channel linear in the share
  (`c_PB_HP_*`, `c_PB_NRG_*`). `gv_pbHpTintR/G/B`, `gv_pbNrgTintR/G/B`
  hold the last sent tint; `stat_pool` checks them within 1 (FixedToInt
  truncates). The empty part of the bar keeps its dark background.
- `ui/boss_bar.galaxy` `gf_BossBarUpdate` (the target bar): the same read.
  `gv_bossBarCur/Max` hold what it showed.
- `app/init.galaxy`: the old boss bars (hidden) get the same read.
- `systems/quake.galaxy` `gf_QuakeMove`: the speed share divides by the
  unit's speed now instead of its data value. With speed points the share was 1
  below the hero's own speed.
- Checked and left: `core/config.galaxy` `lv_statGet` / `lv_statSet` are
  set and never read. `systems/targeting/ui_target.galaxy` reads the radius, which is
  no stat. Every other read of a stat property is `c_unitPropCurrent`.
- `gf_StatValue` reads `c_unitPropNormal` on purpose: one point is 1 % of
  the data value (R-PROG-10).

## 4. Wallet (`systems/progress/wallet.galaxy`)

- `gf_WalletStart(player)` (R-PROG-55): 100 minerals and 100 gas
  (`c_WALLET_START_MINERALS`, `c_WALLET_START_VESPENE`) for a played seat
  whose wallet did not come from its save. `gf_WalletInit` calls it for
  seats 1 to 6, after the save load of `app/init.galaxy`. The saved wallet:
  section 8.
- `gf_BountyShare(cost)`: `(cost x c_BOUNTY_PERCENT + 50) / 100`, 0 for no
  cost (R-PROG-21).
- `gt_Bounty` runs on every death. The killer is
  `EventUnitDamageSourceUnit()`.
- `gf_HeroKillPlayer(killer, victim)`: the one rule of "a hero's own
  killing shot on an enemy". It returns the played seat whose bound hero the
  killer is (`gf_HeroPlayerFromUnit`) when the victim's owner is its enemy,
  else 0. The bounty and the kill line (section 10) both ask it.
- `gf_BountyPay(killer, victim)`: pays the player `gf_HeroKillPlayer` names
  when the two shares add to more than 0 (R-PROG-20, R-PROG-21, R-PROG-22).
  It adds the shares to the player's minerals and gas.
- `gf_BountyFloater`: the text of `gf_BountyText`, white, size
  `c_FLOATER_SIZE_BASE`, through `gf_FloaterCreate`, for the paid player
  (R-PROG-23). `gf_BountyText`: the resource text with "+" before each
  amount; a victim that yields no gas shows the mineral icon and amount
  alone, no "+0" gas (operator 2026-12-02). Test: group `bounty`, section
  `bounty_share`, `textNoGas` and `textGas`.
- `gf_WalletResourceText(player, prefix, minerals, gas, iconSize)`: the one
  form of a resource text (R-PROG-31). The gas icon follows the player's
  race.
- The random bounty is removed.
- Creep costs (R-PROG-24): `UnitData.xml` sets `CostResource` of each
  creep type to 3 x its regular unit; the table `CREEP_COST` in
  `profiles/progress/progress_bounty.py` is the same (host test
  `test_creep_cost`). Hunter killers 300/150, lurkers 450/450, Brakk and
  abomination 825/600, infested terran and civilian 150/0, infested medic
  300/75, siege breaker 450/375, colonist ship 300/300. Test: group
  `bounty`, sections `bounty_c_<type>` (the hero kills each type, owned as
  on the map: 8 or 15) and `bounty_types` (raw: every type of players 7,
  8, 15 on the map, its engine cost, enemy of seat 1).

Hire (`systems/hire.galaxy`, `systems/orders.galaxy`):

- `gf_OrderCreate`: a 306 wide dialog with no image. The button stands at
  the left, the cost label right of it (style `SCOBAHudLineLeft`).
- `gf_HireButtonApply(player)`: "Hire" and the cost text for a unit to hire,
  "Order" and no cost for an own unit (R-PROG-30). The texts are kept in
  `gv_hireButtonText`, `gv_hireCostText` for the tests.
- `gf_HireCheck`: an allied base-AI unit with a cost; structures, heroes
  and script units are refused. Workers (SCVs) are hireable (REQ-SQUAD R-SQUAD-16); a
  worker on gas or repair work is script controlled and refused.

## 5. Weapon damage and damage numbers

Tosh's damage (R-PROG-40), `Base.SC2Data/GameData/EffectData.xml`:

- `ToshU`: `Amount` 1, `Random` 3. The engine adds 0 to `Random` to the
  amount. Whether the random part comes in whole steps is not measured;
  `tosh_damage` banks every hit.
- The weapon `Tosh` fires the set `SCOBAToshShot`, whose first effect is
  `ToshU`. `ToshAuto` inherits it. `SCOBAToshAirU` (the aim shot into the
  air) stays at 0.
- The build validator (`scripts/mapgen/checks/hero_data.py`, `TOSH_DAMAGE`
  in `scripts/mapgen/checks/aim_shot.py`) fails on any other amount or random
  part.

The arc of a damage number (R-PROG-41), `systems/damage_floaters.galaxy`:

- Constants `c_FLOATER_ARC_*` (`core/constants.galaxy`): gravity 9.81 per
  second squared, up speed 3.5 to 4.5, side speed 1.0 to 2.0, 48 slots,
  tick 0.03 s, fade from 60 % of the flight. No start height constant.
- Start height (R-PROG-43), `gf_FloaterArcStart(unit)`:
  `UnitGetHeight(unit)` plus the z middle of the type's hit volume, never
  below 0. A type without a volume: `UnitGetHeight(unit)` alone, the unit's
  origin. The lookup reads the `HV_<type>` data table entry itself. It does
  not go through `gf_HvTypeIndex`, so it adds nothing to the TPS pick's
  count of missing types (`gv_hvMissing`).
- `gf_HvMidZ(type)` (`systems/hit_volumes.galaxy`): the lowest and the
  highest z over the type's shapes (`gf_HvShapeZ`: a sphere by its radius,
  a capsule by its two ends and radius, a box by its half sizes along the z
  part of each axis), then halfway, divided by `c_HV_INFLATE` (1.15). The
  map holds the pick volumes, 15 % larger about the unit origin
  (SPEC-TPS 5.8); the division gives the measured middle. Worked out at the
  first ask per type and kept (`gv_hvMidZ`). No new data table: the map's
  script is near its size limit.
- Middles from `scripts/data/hit_volumes.json` (worked out by hand and never
  read in the game yet): Marine 0.49, Zergling 0.41, Thor 3.16. The old 1.6
  was above a Marine's top (1.17).
- `scripts/hitvolumes/galaxy.py` `mid_z` is the same arithmetic on the
  measured shapes; the checks compare the map's value with it.
- `gf_FloaterArcHeight(start, up, age)`:
  `start + up x age - gravity x age^2 / 2`, never below 0.
  `gf_FloaterArcFlight(start, up)`: the time until that is 0. A Marine
  (start 0.49) with an up speed of 4: top 1.30 after 0.41 s, on the ground
  after 0.92 s. A higher start flies longer.
- `gf_FloaterArcCreate(player, victim, ...)`: takes a slot, starts the text
  tag at the victim's map point (the random x and y start offset of
  R-TPS-78 stays) at the start height, and draws the up speed, the
  side speed and the side. The side is a coin flip: left or right of the
  player's screen, 90 degrees off `CameraGetYaw(player)`. The push is
  level, so the path is a parabola in a plane across the view.
- `gt_FloaterArcTick` moves every number in flight with
  `TextTagSetPosition(tag, point, height)` and destroys the tag at the end
  of its flight. The height is above the ground at the point under the
  number, so over a cliff edge it follows the ground.
- The engine only fades the tag. Its own end is set one second after the
  landing, so the script never moves a tag id the engine has freed.
- All slots in flight: the oldest number ends early.
- `gt_DamageFloater` calls `gf_FloaterArcCreate`. Its conditions are
  unchanged: damage above 0, the source is a bound hero (R-PROG-42).
  `gf_FloaterCreate` (bounty floater, the Point & Click text) is unchanged.
- The camera yaw is the player's own view. The map reads it for movement
  and aim already. A number is shown to its player only.

The engine gives no text tag position back. The tests read the script's
slot state. How the arc looks is O-PROG-6.

Unmeasured assumptions:

- A text tag's height offset counts from the ground under its point.
  `UnitGetHeight` is above that ground (SPEC-TPS, ground run
  20261119-141014). If the engine counts the offset another way, every
  number is off by the same amount; O-PROG-6 would show it.
- The hit volume is the rest pose. A unit in another pose (a Viking that
  lands, a unit that burrows) keeps its rest-pose middle or has no volume.

## 6. Tests (profile `progress`)

`scripts/playtest.sh progress [hero|stats|xp|bounty|hire|weapon|floater|save|wallet|killline|skills|wol]`.

One file per subject, with the same stem on each side:

| Groups | Harness, `scripts/testkit/galaxy/progress/` | Checks, `scripts/testkit/profiles/progress/` | Host tests, `scripts/testkit/tests/progress/` |
| --- | --- | --- | --- |
| what all share | `progress_base.galaxy` | `progress_base.py` | `test_progress.py` |
| `hero`, `stats` | `progress_stats.galaxy` | `progress_stats.py` | `test_progress_stats.py`, `test_stat_speed.py` |
| `xp` | `progress_xp.galaxy` | `progress_xp.py` | `test_progress_xp.py` |
| `bounty`, `hire` | `progress_bounty.galaxy` | `progress_bounty.py` | `test_progress.py` |
| `weapon`, `floater` | `progress_floater.galaxy` | `progress_floater.py` | `test_progress_floater.py` |
| `save` | `progress_save.galaxy` | `progress_save.py` | `test_progress_save.py`, `test_hero_save_map.py` |
| `wallet` | `progress_wallet.galaxy` | `progress_wallet.py` | `test_progress_wallet.py` |
| `killline` | `progress_kill_line.galaxy` | `progress_kill_line.py` | `test_progress_kill_line.py` |
| `skills` | `progress_skills.galaxy` | `progress_skills.py` | `test_progress_skills.py`, `test_progress_skills_source.py` |
| `wol` | `progress_wol.galaxy` | `progress_wol.py` | `test_progress_wol.py` |
| `tree` | `progress_tree.galaxy` | `progress_tree.py` | `test_progress_tree.py` |
| `reset` | `progress_reset.galaxy` | `progress_reset.py` | `test_progress_reset.py` |
| the runner, the profile | `progress.galaxy` | `__init__.py` | `test_progress.py` |

- The profile module (`profiles/progress/spec.py`) holds the groups,
  the harness files in their include order (`HARNESS_FILES`), the test map
  and the run. The runner is the last include and calls every group.
- A new group: its harness file, its checks module, its entries in
  `HARNESS_FILES`, `GROUPS`, `CHECKS` and `__all__`, its line in the runner.
- Galaxy needs a function defined above its call, and the build does not
  compile Galaxy. `testkit/galaxy_order.py` finds a harness call above its
  definition over the include order; `test_progress.py` runs it.
- The host tests pin the checks' values to the source: a constant's value
  and a function's body, read by `testkit/galaxy_source.py` (its own test:
  `tests/harness/test_galaxy_source.py`).

| Scenario | Requirement | What is read |
| --- | --- | --- |
| `hero_start` | R-PROG-1, R-PROG-11 | Max and current life and energy of Tosh and Kerrigan and of a fresh unit of each type. The played hero, before any reset: HP regen 1 HP/s. Negative: a Marine is not 100. |
| `stat_pct` | R-PROG-10, 11, 13, 17 | One point per stat alone: the engine property, the value text. The speed point: one stack of `SCOBAStatSpeed` on the hero (`UnitBehaviorCount`); its speed property is raw (O-PROG-27). Negative: the other stats stay; no stack without a speed point; a stat without a point reads +0%. |
| `stat_regen` | R-PROG-11 | 50 points: 6 HP/s at 100 max HP, 8.5 at 150. The engine heals in a 2 s window. No point: the base alone, 1 HP/s. Negative: not 2 HP/s. |
| `stat_nocap` | R-PROG-10, 14 | 120 points in max HP: 220. Negative: a row outside 0..5 and a click at 0 points spend nothing. |
| `stat_random` | R-PROG-12 | 40 Random points: all land in the five stats, in more than one. |
| `stat_pool` | R-PROG-15 | The hero's life and energy, their max, and what the HUD bars showed. One max HP point at full life: max 101, bar max 101. Ten points at half life, then ten in energy: max 110; the value did not drop and is not filled. Filled: 110 of each. The fill tint at every row: life green to red and energy to black by the remaining share, within 1. The target bar on a Marine whose max was raised to 90: `90/90`, then `30/90`. Negative: no bar above its max; HP points leave the energy and energy points the life; the Marine's data max stays 45; a tint that ignores the share fails. Raw: the life after each step (O-PROG-14). |
| `stat_switch` | R-PROG-16, 17 | Ten points each in max HP, HP regen and speed, then a switch to Kerrigan: her engine values hold them, she has ten speed stacks, her bar max is 110. Negative: with the points cleared she has her data values and no stack, and so has Tosh after the switch back (he had 110 when left). |
| `xp_near`, `xp_mid`, `xp_far` | R-PROG-5, 6, 7 | The hero kills a Zergling with 400 life 10, 50 and 100 away: 50, about 27 and 4 or 5 XP (the award is checked against the banked factor, to 1 XP). Negative: near is not the old 800; far is not 0. |
| `xp_floor` | R-PROG-7 | A Zergling with 35 life, 100 away: the formula gives 0.44, the award is 1. |
| `xp_heal` | R-PROG-8 | Unit test of `gf_XpHealAward`: heals of 8, 4, 4, 100, 4, 7.9, 1 give 1, 0, 1, 12, 1, 0, 1. 100 heals of 8: 100 XP. 100 heals of 3: 37. Negative: 100 heals of 0.9, a heal of 0, a heal below 0 and a player that is no hero player give 0 and keep nothing. The heal event is not staged. |
| `bounty_share` | R-PROG-21 | The rounding alone. |
| `bounty_kill` | R-PROG-20, 21, 23 | The hero kills a Thor: +30 minerals, +20 gas, one floater with that text. |
| `bounty_free` | R-PROG-21 | Negative: a Broodling (cost 0) pays nothing. |
| `bounty_ally` | R-PROG-21 | Unit test of `gf_BountyPay`. Negative: an allied Marine pays nothing. Control: an enemy Marine pays 5 minerals. |
| `bounty_assist` | R-PROG-22 | Hero 2 damages the Thor, hero 1 kills it: player 1 is paid. Negative: player 2 gets no money. It gets XP. |
| `bounty_wave` | R-PROG-20 | Negative: the hero damages the Thor, a Marine of the same player kills it: nobody is paid. |
| `hire_cost` | R-PROG-30, 31 | "Hire" and the cost text on a Marauder of player 9; too poor: not hired; hired: paid, "Order", no cost. Negative: no target, no dialog. |
| `tosh_damage` | R-PROG-40 | The hero casts `ToshU` 60 times on an enemy Marine (no armor, no regen): the life each hit takes. All in 1..4, the lowest at most 1.5, the highest at least 3.5. The weapon's effect chain is read from the catalog. Negative: none outside 1..4; `SCOBAToshAirU` takes nothing. Raw: every hit. |
| `floater_math` | R-PROG-41 | Unit test of `gf_FloaterArcHeight` and `gf_FloaterArcFlight` at up speed 4, from a start of 0.5 and of 3.0: start, top, back at the start height, landing; the higher start flies longer. Negative: never below 0. |
| `floater_start` | R-PROG-43 | Unit test of `gf_FloaterArcStart` and `gf_HvMidZ` on a Marine, a Thor, a Mutalisk and a Hive: the map's middle against `mid_z` of the JSON; start = unit height + middle; the Mutalisk's unit height above 0. Negative: a Marine's start is not 1.6; a Thor's is more than 1 above a Marine's; the Hive (no volume) starts at its origin; no type is counted as missing. |
| `floater_arc` | R-PROG-41, 42, 43 | One hit of the hero on a Marine: one number, started at the middle of the Marine's hit volume; its height every game loop until it has landed (rises, one top at `start + up^2 / 2g`, falls below 60 % of the top, lands at its flight time, stays gone); the side push is level, across the camera view, 1.0 to 2.0. 24 hits: both sides, all landed. 60 hits at once: never more in flight than slots, none left. Negative: a hit by a Marine of the player and a hit of 0 start none. |
| `save_write` | R-PROG-51 | The write count and what the save bank holds after each step: 5 spent points, 5 writes; a learned skill, 1 write; a level, 1 write. Negative: 5 XP below a level is not written at once (the file still holds 0 XP); it is there after 6.5 s. Stray XP in that wait (O-PROG-10) is allowed for: at least one write, at least 5 XP in the file, at most what the player has. |
| `save_load` | R-PROG-50, 52 | A save is written (level 7, 123 XP, 4 and 1 free points, 3 points in max HP, 2 in speed, skills 1 and 5), the player is cleared to a first game and its save marked not looked for, the save is loaded. Script state: every saved value is back, the save is looked for. Engine state: max life 103, life full, speed +2 %, both skills' abilities enabled on the hero. Negative: the clear took (level 1, abilities off, life 40); an unsaved skill and an ultimate are not learned; the load wrote nothing. |
| `save_refuse` | R-PROG-53 | Negative, each over a file that holds level 7: the save off; the save not looked for yet; the file at version 2; the file removed; seat 2, which no person plays. No read, no write, the player stays as in a first game. Off and not looked for: the file is not written over. With no file the save counts as looked for, and the next write makes the file (a first game). |
| `save_bad` | R-PROG-53 | Negative: a file edited to level -3, XP -5, -2 points in max HP and the skills `1 x 99 1 20 5`. Level 1, 0 XP, max life 100. Skills 1 and 5 are learned; the four other words are not, and 4 skill points are free. |
| `wallet_write` | R-PROG-54 | The player's minerals and gas (engine), and what the save bank holds. A wallet of 250/75: not written at once; the next write holds it. No change: the periodic write writes nothing. 300/75: the periodic write writes it. |
| `wallet_load` | R-PROG-54, 55 | A save with 250/75, then a new game's wallet of 5/5. Negative: nothing is written before the load, the save is as it was. The load brings 250/75. Negative: the wallet start does not put 100/100 over it; the loaded wallet alone causes no write. |
| `wallet_old` | R-PROG-55 | A save without the wallet keys: the rest loads (level 4), the wallet is not touched, the wallet start gives 100/100 and causes no write. A file edited to -50/-1: 0/0. No save: 100/100. Negative: seat 3, which nobody plays, gets no wallet. |
| `kill_line_hero` | R-PROG-70, 72 | The hero kills a Broodling (no bounty): one line started, of its type's sound. Engine: the victim died; `CatalogEntryIsValid` for the sound (O-PROG-24). Negative: none before the kill, no bounty. |
| `kill_line_gap` | R-PROG-73 | Three kills: the second, inside the 1.5 s gap of the first line (the row times prove it), starts no line and does not move the line time; the third, past the gap, starts one. |
| `kill_line_wave` | R-PROG-71 | Negative: the hero damages a victim, a Marine of the player kills it: no line. |
| `kill_line_seats` | R-PROG-70, 71 | Seats 1 and 2. Negative: seat 2's damage without the killing shot starts no line for seat 2. Seat 2's own kill, inside seat 1's gap, starts seat 2's line: the gap is per seat. |
| `kill_line_unit` | R-PROG-71, 72 | Unit test of `gf_HeroKillPlayer` and `gf_KillLine`: an enemy victim counts; an allied one, an own one, a Marine's kill and no killer do not. Negative: no seat, no hero, a type with no line set, a sound the game lacks: no line. |
| `skills_seats` | R-PROG-60, 61 | Seats 1 and 2, each with a Tosh. Seat 1 picks skill 1: learned, its ability on seat 1's hero (`UnitAbilityCheck`), its first row closed and its second open on seat 1's panel (`DialogControlIsEnabled` of the pick buttons; each is shown, `DialogControlIsVisible`). Negative: nothing of seat 2 changed: neither its state, hero, panel, points nor trees. Seat 2 then picks skill 2, of the row that is closed for seat 1. At the end each seat has its two skills and none of the other's. |
| `skills_unit` | R-PROG-63 | Seat 1 has skills 1 and 5, seat 2 has 2 and 4. A fresh Tosh given to seat 1, to seat 2, to nobody and to a player that is no seat (`gf_SkillsApply`): exactly that seat's skills are on, or none. The switch to Kerrigan and back: the body has player 1's skills only (a skill her data lacks cannot be on; raw). The return of seat 2's hero (`gf_HeroReturn`): one fresh unit, with seat 2's skills only, also after the bind. |
| `skills_refuse` | R-PROG-61, 62 | Negative, each with two points left: a skill of a closed row, a learned skill, an ultimate still closed, the indexes -1, 24 and 99, the players -1 and 8. No pick, nothing changed but the refused count (6: a pick of no seat counts for nobody). No point: an open skill is not picked. Nothing of seat 2 changed. |
| `skills_ult` | R-PROG-62 | Five skills of tree 1: its ultimate is open and can be picked; the ultimate of tree 0 cannot. Negative: five skills with no tree of three open no ultimate, and none of the four can be picked, with a point left. Raw (O-PROG-28): a tree that reaches three with the fifth-row pick itself; asserted only that the pick is made exactly when the panel offers it. |
| `tree_order` | R-PROG-64, 66, 67 | The table's offensive slots 2, 6, 10, 14, 18: `HydraliskFrenzy`, `Irradiate`, `MindBlast`, `KarassPsiStorm`, `Implosion`. Negative: `Implosion` and `MindBlast` cannot be the first pick; before a pick skill 18 is closed and gray (`c_triggerControlPropertyDesaturated`), skill 2 open and not gray. The five picks in order: all learned, on the hero, in colour; tree 2 has 5 points. The icons of skills 4, 6, 15 and 16 on the panel and the `Icon` of their buttons in the catalog; the Frenzy button's name key. The command card of `KerriganSCOBA` and `ToshSCOBA` from the unit catalog: each offensive ability once, row 2, columns 0 to 4; the key of each face (`StringExternalHotkey` of its `Hotkey` field) Q E C F V. Negative: no column or key twice. |
| `tree_berserk` | R-PROG-66 | Tosh learns skill 16 in its row and casts `Frenzy` on a Marine of player 1. Energy spent (10 to 25), the buff on it, 12 to 15 s left. That Marine and a twin without the buff each shoot their own stunned 400-life Zergling for 6 s (in thousandths a fixed holds up to 524287: 3000 wrapped in run 20261202-155633): the buffed one takes off 1.5 times as much (+- 0.15). Negative: the twin has no buff. |
| `reset_stats` | R-PROG-65, 68 | The Reset buttons are on the stats and abilities panels, shown and enabled, anchored bottom centre with style `SCOBAPanelReset`, tint 100, 55, 0 %; the upgrades panel has none. The hover holds the price. Negative: a plain click shows the hint once and resets nothing. 5 points spent (3 max HP, 1 speed, 1 Random), 1000 minerals, a Ctrl + click (`gv_resetCtrl` set as the key event sets it, the click called as its event calls it): result done, no hint, 500 minerals, every level 0, 5 points free, max life back to its base, no speed buff stack. Negative: 3 points and 299 minerals: refused, nothing changed; nothing spent: nothing paid; a click on the X button resets nothing. Not covered: the real Ctrl key and mouse events (O-PROG-35). |
| `reset_skills` | R-PROG-65, 68 | Skills 0, 4, 8 picked, 1000 minerals, a Ctrl + click: 700 minerals, no skill learned or on the hero, 3 points free, empty pick order, no tree point, key column at its start, skill 0 open and 4 closed on the panel. Then skills 2 and 6 can be picked. Negative: 2 skills and 199 minerals: refused, nothing changed; nothing learned: nothing paid. |
| `wol_tosh`, `wol_kerrigan` | R-PROG-64 | A fresh `ToshSCOBA`, then `KerriganSCOBA`, of player 1, Attack single (no shot of its own), max energy 200. Before the picks: `MindBlast` and `Implosion` in its data and off; after the offensive picks 2, 6, 10, 14, 18: on. `MindBlast` at a point between two enemy Zerglings (200 life, stunned): energy -50, each loses 35 less armor and has `MindBlastStun`. `Implosion` on an enemy Zergling: energy -75, dead 4.5 s later. Negative: no `PoisonNova` or `Siphon` in the data; the allied Zergling beside the blast keeps 200 life and no stun; `Implosion` ordered on it costs no energy and it lives; so does an enemy SCV (a worker). Raw: an enemy Hellion (the stock Mechanical target) as control; the order results, the hero's order count, Implosion order and cooldown, the target's `ImplosionTempBuff` and visibility. |

How the harness reads a kill:

- The map's test globals hold the last death on the whole map, and the air
  creeps fight far away during a run. So `gt_PgDeath` writes the `kill` rows
  at the watched victim's own death. It is made after the map's death
  triggers, so it runs after them.
- Every other death in the window is banked as a `strayN` row: who died,
  who killed it, how far from the hero, player 1's XP then.
- The `t1` rows are half a second later. The XP total there can hold stray
  XP, so it is only checked not to be below the award.
- The engine drops the hero's script damage on an ally (run 20261130-194722:
  the allied Marine lived at 45 life). `bounty_ally` banks that as raw
  (`allyAliveAfterHit`) and tests the pay function instead (O-PROG-11).

Texts sent to a dialog item or a text tag are script state. The engine gives
none back. How they look is an operator check (O-PROG-1 to O-PROG-6).

`tosh_damage` casts the weapon's damage effect from the script. It does not
fire the weapon. That the weapon fires this effect is read from the catalog
and checked by the build validator; the shot itself is the `combat` and
`tps` suites' matter (O-PROG-13).

## 7. State

| Requirement | State | Run |
| --- | --- | --- |
| R-PROG-1 | verified | progress 20261130-195336 |
| R-PROG-5 | implemented and unverified: multiplier 1 and the divisor 8 came after the last run. That run verified x 2 with no divisor. | none yet |
| R-PROG-6 | verified | progress 20261130-195336 |
| R-PROG-7 | implemented and unverified: the least award was not reached before the divisor (`xp_floor` is new). | none yet |
| R-PROG-8 | implemented and unverified. The test is on the award function. No heal is staged in the game. | none yet |
| R-PROG-9 | implemented and unverified: `xp_curve` is new and not run yet. | none yet |
| R-PROG-10, 12, 14 | verified | progress 20261130-195336 |
| R-PROG-15 | implemented and unverified; what the engine does to the life is O-PROG-14 | none yet |
| R-PROG-16 | implemented and unverified. The hero return is not in `stat_switch`. | none yet |
| R-PROG-11 | implemented and unverified: the base 1 HP/s and the removed behavior regen came after the last run. That run read 2 HP/s on the played hero and did not check it. | none yet |
| R-PROG-13 | value and text verified; the look is O-PROG-1 | progress 20261130-195336 |
| R-PROG-20, 21, 22 | verified; the allied victim on the pay function only | progress 20261130-195336 |
| R-PROG-23 | the floater count and text verified; whether a text tag draws the icons is O-PROG-2 | progress 20261130-195336 |
| R-PROG-30, 31 | texts verified; the place of the cost is O-PROG-4 | progress 20261130-195336 |
| R-PROG-40 | implemented and unverified | none yet |
| R-PROG-41, 42 | implemented and unverified; the look is O-PROG-6 | none yet |
| R-PROG-43 | implemented and unverified; the look is O-PROG-6 | none yet |
| R-PROG-18 | verified: 9 points per level up (`c_STAT_POINTS_PER_LEVEL`, `systems/progress/xp.galaxy`). The other failure of the save run, `save_load back speed`, is known and not this change. | `ui` 20261202-195338 (`lvl_stats`), progress `save` 20261202-195627 (`save_write level`) |
| R-PROG-17 | implemented and unverified. Groups `stats` (stacks) and `slowwalk stat` (travel). That the engine joins the stacks with the slow walk is O-PROG-27. | none yet |
| R-PROG-50, 51, 52, 53 | implemented and unverified. The map script was not compiled or run after the change. The next game is the operator's test (O-PROG-21). The look after a load is O-PROG-7. | none yet |
| R-PROG-54, 55 | implemented and unverified. Group `wallet`. The next game is the operator's test (O-PROG-21). | none yet |
| R-PROG-60, 61, 62, 63 | implemented and unverified. Group `skills`. How two players' panels look is O-PROG-9. | none yet |
| R-PROG-64 | verified (order, picks, casts). Cast look and sound, icons and hotkeys are O-PROG-31. | progress `tree` 20261202-160234, `wol` 20261202-160737, `skills` 20261202-161032 |
| R-PROG-65 | implemented; unverified since the change of 2026-12-05 (Ctrl + click). The look of the buttons is O-PROG-35. | progress `reset` 20261202-160513, 20261202-170913 (hold, superseded) |
| R-PROG-66 | verified (catalog icons and name key, gray state, +50 % per hit: 9 against 6). The look of the icons and the buff is O-PROG-32. | progress `tree` 20261202-160234 |
| R-PROG-68 | implemented; unverified. The 2026-12-02 runs proved the hold only through a direct call; the real mouse never started it (operator 2026-12-05). Now Ctrl + click, orange; the `reset` group is changed and not run. The real keys, the click and the look are O-PROG-35. | progress `reset` 20261202-170913 (hold, superseded) |
| R-PROG-67 | verified (unit catalog slots of both heroes, keys through `StringExternalHotkey`, Irradiate panel and card icon). The key press and the look are O-PROG-34. | progress `tree` 20261202-164659, `ui` 20261202-164938 |
| R-PROG-70, 71, 72, 73 | implemented and unverified. Group `killline`. That the line is heard, and Tosh's voice, are O-PROG-8 and O-PROG-24. | none yet |

Host tests passed for all of the above (`scripts/testkit/tests/progress/`).
They prove the checks and pin the map source the checks stand on. They do
not compile or run the map script.

## 8. Hero save (R-PROG-50 to 55)

Constants and state: `core/hero_save.galaxy`. Code:
`systems/progress/hero_save.galaxy`.

The bank:

- `SCOBAHERO`, one file per player (`BankLoad(name, player)`). `BankList.xml`
  lists it for players 1 to 6.
- One section, `Hero`. Keys: `version` (1), `level`, `xp`, `statPoints`,
  `skillPoints`, `stat0` to `stat5` (the order of the `c_STAT_` constants;
  5 is Random's count), `skills`, `minerals`, `vespene` (R-PROG-54),
  `build` (the build stamp, for a person who reads the file).
- The wallet keys came after version 1 was in use. The version stays 1: a
  save without them is read, and its seat starts with the start wallet
  (R-PROG-55). The read asks `BankKeyExists` for both keys.
- `skills` is the list of skill numbers in pick order, with spaces:
  `1 5 9`. `gf_AbilityLearn` appends to it (`gv_heroSkillOrder`).

A seat has a save when it is a hero player (1 to 6) that a person plays
and that is in the game (`gf_HeroSavePlayer`).

Writing (R-PROG-51):

- `gf_HeroSaveWrite(player)` writes every key and saves the bank.
- At once: `gf_UnitSelectionSpend` (a stat point), `gf_AbilityLearn` (a
  skill), `gf_AwardExperience` when the level changed.
- XP below a level, and the development key's points, only mark the player
  (`gf_HeroSaveMark`). `gt_HeroSave` runs every `c_HERO_SAVE_PERIOD` (5 s,
  game time) and writes the marked players (`gf_HeroSaveFlush`).
- The wallet (R-PROG-54) needs no mark. `gv_heroSaveMinerals/Vespene` hold
  the wallet the save knows: set after each write, each load and the start
  values (`gf_HeroSaveWalletKnown`). The periodic write also writes a seat
  whose wallet differs from that (`gf_HeroSaveWalletChanged`). So a bounty,
  a hire and any other change of the player's minerals or gas is in the
  file within 5 s, with no hook at each place that changes them.
- A game that ends inside those 5 s loses that XP and that wallet change,
  at most.

Loading (R-PROG-52), `gf_HeroSaveLoad(player)`, once per seat at map init,
after the first bind, the default abilities and `gf_HeroSwitchInit`:

0. A seat with no bound hero is left for later. With a bound hero the
   seat's save counts as looked for (`gv_heroSaveReady`), whether a save
   is found or not. `gf_HeroSaveWrite` writes nothing before that: a write
   would put a first game over the save. `gf_HeroSaveFlush` loads a seat
   nobody has looked for yet, every 5 s, until its hero is bound. XP won
   before that load is lost to the saved XP.
1. `gf_HeroSaveReadState` checks the section and the version, then reads
   the level, the XP, the free points and the stat points. Each value is
   raised to its least (level 1, the rest 0). With both wallet keys in the
   file it sets the player's minerals and gas, each at least 0, and marks
   the wallet as the save's (`gv_heroSaveWallet`); `gf_WalletStart` then
   leaves it (R-PROG-55).
2. The seat's skills are reset to a first game (`gf_SkillStateReset`): the
   save's skills are all it has. Each word of `skills` is then picked
   again through `gf_AbilityLearn`, the code a click runs. So the rows, the
   tree counts, the ultimates' lock, the key column and the unit's
   abilities end as after the clicks. One skill point is added before each
   pick; the pick takes it. A pick that fails leaves it free
   (`gv_heroSaveSkillsBack` counts them). At most `c_HERO_SAVE_SKILLS` (24)
   words are read. Then `gf_SkillsApply` and the panel update, also with no
   pick made.
3. `gf_StatApplyAll`, then life and energy to 100 %, the XP bar
   (`gf_XpBarRefresh`) and the two panel buttons (not while a scene hides
   the dialogs, as `gf_AwardExperience`).

The order at map init (`app/init.galaxy`): the save load of seats 1 to 6,
then `gf_WalletInit`. A seat whose hero is bound later is loaded by the
periodic write; its start wallet is replaced by the saved one then, and
nothing was written before (step 0).

No write runs while the picks run (`gv_heroSaveBusy`): the state is half
the save then.

`gf_AbilityLearn(player, skill)` is the click's code of before, moved out
of the dialog trigger, with the same conditions. Two changes of behavior:

- A skill number of 24 or above returns false. The click did nothing for
  it either.
- `gf_AbilitiesSelectionDialogUpdateKeyColumn` sets no image past the 6th
  slot. A 7th pick was an index past the arrays. It can only be reached
  with the development key's points.

Test maps:

- `map_builder.patch_hero_save` sets `c_HERO_SAVE_ENABLED` to false in
  every profile map. `gv_heroSaveOn` starts from it. No test run reads or
  writes `SCOBAHERO`.
- The `save` and `wallet` groups set `gv_heroSaveOn` and name their own
  bank, `SCOBAPROGSAVE` (`gv_heroSaveBank`). The runner deletes that bank
  before a run. Each group turns the save off at its end.
- `scripts/mapgen/hero_save.py` (the build, called by
  `scripts/mapbuild/validate.py`): the switch is true in the played map, the
  bank name is `SCOBAHERO`, `BankList.xml` lists it for players 1 to 6, and
  every hook is in its file.

Limits:

- The save is per player instead of per hero (O-PROG-18).
- The `save` and `wallet` groups read the bank the engine holds in one
  game. They do not prove the file on disk (O-PROG-21).
- The `wallet` group calls the periodic write's function. It does not wait
  for the timer; the `save` group's `period` row does.
- `UnitAbilityCheck(unit, ability, true)` is read as "the ability is
  enabled on the unit". No run confirms that. The rows bank it
  raw.
- The map script grew by about 250 lines. SPEC-TPS 5.7 notes a script
  size limit on a test map. Whether this map is near it stays unknown
  before a game loads it.

## 9. Skills per player (R-PROG-60 to 66)

Constants and state: `core/skills.galaxy`. Code:
`systems/progress/skills.galaxy`. Panel: `ui/abilities_dialog.galaxy`,
`ui/abilities_dialog_update.galaxy`.

Three parts, each stated once:

- The table, for all players (R-PROG-62): `gv_abilitiesButtons[]` holds a
  skill's ability, its two icons and its tooltip. `gf_InitializeAbilitiesButtons`
  fills it once. A skill's index is its place on the panel: the row is
  `index / c_SKILL_TREES` (`gf_SkillRow`), the tree is the rest
  (`gf_SkillTree`). 24 skills; row `c_SKILL_ULT_ROW` (5) holds the four
  ultimates, 20 to 23.
- The state, per player (R-PROG-60): `gv_skillOpen[player][skill]`,
  `gv_skillLearned[player][skill]`, the points per tree
  (`gv_allocatedAbilityPoints[tree][player]`), the key column, the pick
  order (`gv_heroSkillOrder`), the free points. `gf_SkillStateReset(player)`
  makes a first game: the first row open, nothing learned.
- The code, one path each (R-PROG-62): the pick and the unit, below.

The pick, `gf_AbilityLearn(player, skill)`:

- The click (`ui/abilities_dialog`) and the save load (section 8) call it.
- `gf_SkillCanPick` is the rule: the player is a seat of the arrays, the
  skill is in the table, open to the player, unlearned by it, the player
  has a point, and an ultimate's tree has `c_SKILL_ULT_NEED` (3) skills.
- A pick takes one point, closes its row, opens the next, marks the skill
  learned, puts its ability on the player's bound hero, counts the tree
  point, adds the key column icon and the pick order, and writes the save.
- It changes only `player` (R-PROG-61).
- A refused pick changes nothing. `gv_skillRefused[player]` counts it; a
  pick by a player outside the arrays counts for nobody.
- The steps and their order are the click's of before. So the ultimates
  open on the tree counts before the fifth-row pick is counted (O-PROG-28).

The unit, `gf_SkillsApply(player, hero)` (R-PROG-63):

- Each skill the player learned is on, every other skill of the table is
  off (`UnitAbilityEnable`, `UnitAbilityShow`). So a unit never keeps
  another player's skill.
- `c_SKILL_NO_PLAYER`, or any player outside the arrays: every skill off.
- Its callers: `gf_HeroAbilitiesDefault` (map start and each fresh unit,
  nobody's skills), `gf_HeroReturn` (the fresh unit, then its player's),
  `gf_HeroBindPlayer` (the body switch and the bind at a drop's touchdown),
  `gf_HeroSaveLoad`.

The panel holds no state. `gf_AbilitiesSelectionDialogUpdateButtonsandIcons(player)`
reads the player's state: every pick button shows, for its hover text; it
is enabled when the skill is open and not learned (R-UI-7). A skill that is
neither open nor learned shows its gray icon, desaturated: Guardian Shield,
Stunning Blast and Berserk have no gray texture, so their gray icon is
their colour one (R-PROG-66).

The table since 2026-12-02 (R-PROG-64, 66): the offensive tree (tree 2)
is `HydraliskFrenzy` 2, `Irradiate` 6, `MindBlast` 10, `KarassPsiStorm` 14,
`Implosion` 18. Skill 16 is the stock `Frenzy`, named Berserk
(`GameStrings.txt`): its buff (`BehaviorData.xml`) adds 0.5 to the damage
dealt fraction, the way the swarm data's Enrage (1: +100 %) and Rotting
Bile (0.25) do, for 15 s. The icons of skills 4, 15, 16 are
`c_SKILL_ICON_*` in `core/skills.galaxy` and the same in `ButtonData.xml`.
Irradiate (skill 6) keeps its stock button; the panel uses that icon,
`c_SKILL_ICON_IRRADIATE` (R-PROG-67).

The command card (R-PROG-67): the skills of one row are exclusive and
share one slot of the bottom row (`Row="2"`) and one key: row 1 column 0
Q, row 2 column 1 E, row 3 column 2 C (R before 2026-12-07), row 4 column 3 F, row 5 column 4
V. The offensive tree follows it in the `Kerrigan` and `Tosh`
`LayoutButtons` (`UnitData.xml`) and in `GameHotkeys.txt`
(`HydraliskFrenzy=Q`, `Irradiate=E`, `MindBlast=C`, `PsiStorm=F`,
`Implosion=V`).
A save holds skill numbers: an older save gets the skill now in its slot.

The reset (R-PROG-65), `ui/panels_reset.galaxy`:

- A Reset button at the bottom centre of the stats panel and of the
  abilities panel (`gv_panelResetButton[panel]`, `c_anchorBottom`, 92 x 26,
  8 from the edge, style `SCOBAPanelReset`, R-PROG-68; operator 2026-12-05:
  font 17, was 12 on a 70 x 20 button). Orange (operator
  2026-12-05): the tint `c_RESET_RED`, `_GREEN`, `_BLUE` (100, 55, 0 %)
  and the style's text colour 255,140,0. The engine's tint readback rounds
  by one percent, so the run checks each colour within +-1 of the set value.
- Ctrl + click (operator 2026-12-05): `gf_PanelResetClick` runs
  `gf_PanelResetRun(player, panel)` when `gv_resetCtrl[player]` is set
  and the player's input is not held. The Ctrl key events
  (`gt_PanelsResetCtrlDown`, `gt_PanelsResetCtrlUp`, any modifier) set
  and clear it. A click without Ctrl only shows `c_RESET_HINT`,
  "Ctrl + click Reset to refund.". The 3 s hold of 2026-12-02 is gone: it
  started on the world mouse-down event, which the engine does not send
  for a click on a dialog button; the old test started the hold by a
  direct call and missed it.
- The hover (`gf_PanelResetTipRefresh`, `gv_resetTip`) shows the price now:
  `gf_ResetPrice(panel)` times the points put in.
- `gf_StatsReset(player)`: the points put in are the five stats' levels
  (Random's count is a part of them). `gf_SkillsReset(player)`: one per
  learned skill. `gf_ResetPay` takes `gf_ResetPrice(panel)` per point:
  `c_RESET_MINERALS_STAT` (10, operator 2026-12-02; was 100) per stat
  point, `c_RESET_MINERALS_SKILL` (100) per skill point. Too few minerals,
  or none to give back: nothing changes.
- Stats: every level 0; the free points become `gf_StatsRefundPool`: the
  free and the put-in points, and at least `c_STAT_POINTS_PER_LEVEL` (9)
  for each level past the first. So a save from the time of 3 a level
  gets 9 a level back; a pool above that keeps all its points.
  `gf_StatApplyAll`, the HP and energy bars. Skills: `gf_SkillStateReset`, the points free,
  `gf_SkillsApply`, the key column emptied. Both write the save and
  refresh the panel and the HUD count.
- `gv_resetResult` and `gv_resetCost` per player and panel, for the tests.

Limits:

- A body whose unit data lacks a skill's ability cannot have it on.
  `Kerrigan` has two of the four skills the scenarios use; `skills_unit`
  banks which, raw.
- `skills_unit` takes the body switch as done 0.3 s after
  `gf_HeroSwitchTo`. Not confirmed by a run; the rows bank whether it was.
- How two players' panels look is O-PROG-9.

## 10. Kill line (R-PROG-70 to 73)

Code: `systems/progress/kill_line.galaxy`.

- The table (R-PROG-72): `gf_KillLineInit` sets one row per hero type,
  `gf_KillLineSet(unit type, sound)`. `ToshSCOBA`: `Spectre_What`
  (O-PROG-24). `KerriganSCOBA`: `Kerrigan_What`. The custom Viking rows
  are removed (operator 2026-12-07). Up to `c_KILL_LINE_SETS` (8)
  rows.
- `gt_Bounty` (section 4) calls `gf_KillLine(gf_HeroKillPlayer(killer,
  victim), killer)` at every death. So the line and the bounty have one
  rule of whose kill it is (R-PROG-71). The line needs no bounty: a victim
  that costs nothing gives one too.
- `gf_KillLine(player, hero)` starts no line for: a player outside 1 to 6,
  no hero or a dead one, a type with no row, a sound the game's catalog
  lacks (`CatalogEntryIsValid`), a line of this seat less than
  `c_KILL_LINE_GAP` (1.5 s, game time) ago (R-PROG-73, O-PROG-25).
- Else `SoundPlay(SoundLink(sound, c_soundIndexAny), PlayerGroupSingle(player), ...)`
  at `c_KILL_LINE_VOLUME` (100): the engine picks the line, the hero's
  player hears it (R-PROG-70).
- The gap is per seat (`gv_killLineAt[player]`).
- Counters for the tests: `gv_killLines`, `gv_killLineSkips` (inside the
  gap), `gv_killLineMute` (no row, or no such sound), `gv_killLineLast`.

Limits:

- The engine gives no "a sound plays" back. The tests read the counters,
  the victim's death and the catalog. That the line is heard is O-PROG-8.
- A sound the game lacks gives silence and a count, no error. If
  `Spectre_What` or `Kerrigan_What` is not in the map's dependencies, that
  hero says nothing; `kill_line_hero` fails on it (`SoundValid`).
- A dead hero (R-PROG-71) is not staged in a scenario. `kill_line_unit`
  passes no hero.

## 11. Skill balance (R-PROG-80 to 90)

Status: in work. Order of the work:

1. Data sheet. Group `balance` of profile `progress`, scenario
   `balance_sheet` (unit test): for each of the 24 skills the engine's own
   values through `CatalogFieldValueGet` (player 1): ability class, energy
   cost, cooldown, range, target filters; the effect tree's radius,
   damage or heal and the behavior's duration where the skill has them.
   Also the life of the map's creeps, heroes and defenses, and each hero's
   energy regen. Raw only: it is the baseline below.
2. Data. The numbers go into the map's own catalog
   (`Base.SC2Data/GameData/*.xml`), as overrides of the stock entries.
   Hero energy regen: `EnergyRegenRate` 1 on `ToshSCOBA` and
   `KerriganSCOBA` (R-PROG-81). The stat code reads the data value, so
   R-PROG-10 follows.
3. Swap (R-PROG-84): slot 12 `BuildingStasis` becomes `NanoRepair`, slot 9
   `DisablingCloud` becomes `SpectreShield`, in `gf_AddAbilitiesButton`
   and on both heroes. A save keeps skill numbers, so a save with the old
   skill gets the new one in its slot.
4. Texts and icons (R-PROG-87): each skill's button face (the ability's
   `DefaultButtonFace`, the same face as on the command card) has its own
   `Button/Name` and `Button/Tooltip` in the map's enUS `GameStrings.txt`,
   with `<d ref>` for every number. Stock faces keep their id; the map
   gives them its own name and text. Summon Companion has its own button
   `SCOBASummonCompanion` (it was `Salvage2`). `ZeratulBlink`,
   `BansheeCloak` and `HeroNuclearStrike` get the command card's face as
   their default (`Blink`, `CloakingField`, `SpectreNukeCalldown`), so the
   skills panel shows the same text. Names: Heal, Psi Barrier, Haste,
   Graviton Prison, Guardian Field, Blinding Cloud, Irradiate, Force Wall,
   Invulnerability, Damping Shield (the `SpectreShield` skill: "Spectre" is
   a stock unit name), Mind Blast, Time Warp, Nano Repair, Blink, Psionic
   Storm, Stunning Blast, Berserk, Cloak, Implosion, Vortex, Summon
   Companion, Shadow Veil, Nuclear Strike, Psionic Shockwave.
   The Psi Barrier bubble (the shield visual of a hero with shields) is
   0.325 x stock (R-PROG-92: operator 2026-12-06 half, 2026-12-09 65 % of
   that): `ActorData.xml` overrides `ProtossShieldFull` and
   `ProtossShieldFacer` with radius 0.2275..0.65 and damage scale
   1.625..14.625 (stock 0.7..2.0 and 5..45). The look is O-PSI-1.
5. Command card (R-PROG-88): row N of every tree at row 2, column N-1,
   keys Q E C F V (operator 2026-12-07: R moved to C, R has no hero key);
   the ultimates at row 1, column 4, key T (was C). Kerrigan's
   `Apocalypse` moved from row 1, column 4 to column 3, so the ultimates'
   slot holds them alone. `Vortex` got its key V.

Target values (R-PROG-80, 82): energy and cooldown by row.

| Row | Level | Energy | Cooldown |
| --- | --- | --- | --- |
| 1 | 3 | 15 | 6 s |
| 2 | 6 | 25 | 10 s |
| 3 | 9 | 35 | 14 s |
| 4 | 12 | 45 | 18 s |
| 5 | 15 | 55 | 24 s |
| ultimate | 18 | 75 | 60 to 90 s |

Data sheet tool: `make ability-sheet` (`scripts/skillsheet/sheet.py`, ARGS
`--abil <id>` for a candidate) walks each skill from its ability through its
effects and behaviors, over the stock stack and the built map, and writes
`$SC2_WORK/skills/sheet.md` and `sheet.json`. The catalog stack reader is
`scripts/skillsheet/stack.py`. A class default's `##id##` stands for the
entry's own id. Host tests: `test_skillsheet`.

Tooltip check: `make tooltip-check` (`scripts/skillsheet/tips.py`) reads
each skill's face, its name and tooltip in `GameStrings.txt`, and resolves
every `<d ref>` over the stock stack and the built map (a field, or a
product of fields and numbers). It fails on a skill with no own name or
tooltip, two skills with one name, or a ref that names no field. Run of
2026-12-02 on the built map: 24 skills, 0 problems. Host tests:
`test_skilltips` (also: 24 different panel icons, no stock unit name in a
button name).

Baseline, sheet of 2026-12-02 (stock values, before the rework). Hero:
100 life, 100 energy, regen 0.5625/s. Targets: Zergling 35, Marine 45,
Hydralisk 80, Roach 145, Queen 150, Mutalisk 120, Wraith 125, Thor 400,
Battlecruiser 450, Ultralisk 500, Spine Crawler 300, Brutalisk 1500,
Leviathan 2000 life.

Findings of the sheet:

- `heal` and `NanoRepair` are Medic channels (`CEffectCreateHealer`,
  autocast). Biological only, or mechanical only.
- `SpectreShield` has no effect in the stock data: the ability does
  nothing. Its behavior is 30 s of invulnerability.
- `Irradiate` hits biological units only.
- `BuildingStasis` holds enemy structures for 45 s.
- `ZeratulBlink` has range 500.
- `SummonCompanion` has no data effect: the script runs it.

Targets. Energy and cooldown by row as above. "2026-12-02" is the agent's
start set. "Now" is the operator's rebalance of 2026-12-05 (R-PROG-82, 83):
range 35 unless said, areas and times 1.5 times the 2026-12-02 value, a
buff cut to 0.5 s below its cooldown, a hold or stun on an enemy cut to
3 s. Times in game seconds.

| Slot | Skill | Stock | 2026-12-02 | Now |
| --- | --- | --- | --- | --- |
| 0 | Heal | channel, range 2, biological | one cast on an ally or self: +40 life; no autocast | same |
| 1 | Voodoo Shield | self, 300 shields, 15 s | self, 60 shields, 5 s | 7.5 s |
| 2 | Hydralisk Frenzy (Haste) | self, attack speed +50 %, 15 s | self, 5 s | operator 2026-12-05: walk speed +50 %, 15 s; attack speed unchanged (the stock attack speed did not change the hero's weapon period, run progress 20261205-173123). 15 s is past its 8 s cooldown, so it can be kept up. |
| 3 | Graviton Prison | enemy held 4 s, 6 per 0.4 s, range 8 | held 2.5 s, 10 per 0.4 s | held 3 s (cap) |
| 4 | Guardian Shield | radius 4, 15 s | radius 8, 8 s | radius 12, 11.5 s (cooldown 12) |
| 5 | Blinding Cloud | radius 2, 13.5 s, range 10 | radius 4, 6 s | radius 6, 9 s |
| 6 | Irradiate | radius 1.5, 10 + 8/s for 30 s, biological | radius 3, 20 + 12/s for 8 s, any non-structure | radius 4.5, 11.5 s |
| 7 | Force Field | 15 s, range 9 | 8 s | 11.5 s; size kept |
| 8 | Invulnerability Shield | ally, 5 s, range 9 | ally or self, 4 s | 6 s |
| 9 | Spectre Shield (new) | no effect | ally or self, 50 % less damage taken, 6 s | 9 s |
| 10 | Mind Blast | 35, radius 2, stun 3 s, range 9 | 80, radius 3, stun 2 s | radius 4.5, stun 3 s |
| 11 | Temporal Field | radius 3.5, 10 s | radius 5, 6 s | radius 7.5, 9 s |
| 12 | Nano Repair (new) | channel, mechanical, range 4 | allies within radius 5 of the target: +10 life/s for 6 s | radius 7.5, 9 s |
| 13 | Blink | range 500 | range 16 | range 40: the teleport (`ZeratulBlink`) range 40 too, placed within 4 of the point (stock 8 cut the jump) |
| 14 | Psionic Storm | radius 2, 14 per 0.57 s, 3.4 s | radius 4, 25 per 0.57 s (about 150) | radius 6, 9 pulses, about 5.1 s; an enemy inside took 11 hits of 25 (start search, 9 pulses, the buff's own period) |
| 15 | Stunning Blast | radius 2.5, stun 3 s, range 7 | radius 5, stun 2.5 s | radius 7.5, stun 3 s (cap) |
| 16 | Berserk | +50 % damage, 15 s, biological, any side | allies and self only, 10 s | 15 s |
| 17 | Ghost Cloak | toggle, -1.48 energy/s | 55 to switch on, drain unchanged | same |
| 18 | Implosion | kill, range 10 | kill, range 14 | range 35 |
| 19 | Vortex | radius 2.5, 20 s | radius 4, 5 s | radius 6, 7.5 s (past the 3 s cap, O-PROG-36) |
| 20 | Summon Companion | script | 75 energy, 90 s cooldown | same; the companion has no lifetime |
| 21 | Banshee Cloak | toggle | 75 to switch on, 60 s cooldown | same |
| 22 | Nuke | 750, radius 4/6/8, range 20, 180 s | 75 energy, 90 s cooldown | radius 6/9/12, range 50 |
| 23 | Psionic Shockwave | radius 1, 20, stun 0.9 s, 12 s | radius 4, 100, 75 energy, 60 s | radius 6 (a knockback: no stun time) |

A buff ends before its cooldown does, but Haste (15 s, cooldown 8 s,
operator 2026-12-05). A held or stunned target is held at
most 3 s (R-PROG-83). The heroes' sight is 32 (`UnitData.xml`): 35 was
asked, and the engine read 35 back as 32 (run 20261205-165248).

Area models (`ActorData.xml`): each scaled by new radius / stock radius,
times its stock scale: Guardian Shield 3, Blinding Cloud 3, Time Warp
2.14, Vortex 2.4, Psionic Storm 3.9 (stock 1.3), Stunning Blast 3, Mind
Blast 2.25, Psionic Shockwave 4.33 (radius plus its 0.5 bonus). The Nuke
squib goes from 2 to 3; its tree and foliage radii 8 to 12 and 5 to 7.5.
Irradiate and Nano Repair have no area model.

Tests:

- Host: `scripts/testkit/profiles/progress/balance_table.py` holds each
  skill's cost, cooldown and range, and the area radii, pulse counts and
  buff times (`EFFECTS`, `BEHAVIORS`). `test_progress_balance` checks the
  map XML and the skill list against it, and the checks of group `balance`
  with good and broken banks.
- In game, group `balance` of profile `progress`
  (`testkit/galaxy/progress/progress_balance.galaxy`):
  - `balance_card`: both heroes' command cards from the unit data: every
    row skill at row 2, column N-1, the ultimates at row 1, column 4 and
    nothing else there (negative); each face's key; Tosh has all 24.
  - `balance_sheet`: cost, cooldown and range of all 24 from the game's
    catalog; both heroes' energy regen and sight; every area radius, pulse
    count and buff time of the table; no hold or stun on an enemy over 3 s
    (negative).
  - `balance_cooldown`: Mind Blast spends 35 and deals 80; a second cast
    in the cooldown spends nothing and hits nothing (negative); one after
    it works.
  - `balance_spectre`: the shield halves an 80 hit and still holds about
    6.5 s after the cast; the twin, and the same unit after 9 s, take it in
    full; an enemy gets no shield (negatives).
  - `balance_nano`: allies at 0 and 6 (inside 7.5, outside the old 5)
    healed 80 to 100 over 9 s; an ally at 10 and an enemy inside get
    nothing (negatives).
  The skill cooldowns are on the unit (`Location="Unit"`): the harnesses
  read them with `UnitGetCooldown` and end them with `UnitClearCooldowns`.
- In game, group `tips` of profile `progress`
  (`testkit/galaxy/progress/progress_tips.galaxy`): each tooltip claim
  against the engine.
  - `tips_blink`: jumps of 12, 25 (three ways), 30, 38 land at that
    distance.
  - `tips_haste`: walk speed 1.5 times, 14 to 15 s left; after it the
    speed is back and the buff gone (negative).
  - `tips_veil`: the hero and an own Marine at 3 cloaked. Negatives: an
    own Marine at 10 stays visible; with no energy the cloak and the
    field end.
  - `tips_area`: an own and an enemy Marine inside each area. Time Warp
    slows the enemy all through. Negatives: the own one, an enemy
    outside and the hero keep their speed. Storm hurts the enemy in steps of 25; Storm
    and Nuke spare the own one (negatives). Blinding Cloud and Vortex reach
    both. Psionic Shockwave stuns both; only the enemy loses 100.
  - `tips_irradiate`: the enemy burns; an own Marine 2 away does not
    (negative).
  - `tips_guard`: an own unit in the field takes 2 less per hit, splash
    too; one 20 away has no field (negative).
  The hero's `SCOBAFriendlyFireBlock` sets its damage to own and allied
  units to 0. A skill's non-damage part still reaches them. A Vortex left
  at a point holds units in stasis, and later skills there miss them: the
  group runs Irradiate and Time Warp before it.
- Look, sound and feel: O-PROG-36 and the operator checks.

State (2026-12-05, run progress `balance` 20261205-165715, failures 0):

| Part | State |
| --- | --- |
| Costs, cooldowns, ranges (R-PROG-80, 82, 83) | verified: `balance_sheet` read all 24 from the catalog (cooldowns 8/12/16/20/26, range 35, Blink 40, Nuke 50). |
| Energy regen 1/s (R-PROG-81) | verified, same run. |
| Cooldown refuses a second cast (R-PROG-82) | verified: Mind Blast spent 34 (35 less regen), hit 80, 15.06 s of cooldown left; the second cast spent and hit nothing; the third worked. |
| Area radii, pulse counts, buff times, 3 s hold cap, sight (R-PROG-83) | verified as catalog values, same run. Sight 32 (35 read back as 32 in run 20261205-165248). |
| Damping Shield, Nano Repair (R-PROG-84) | verified: shield halves the hit, holds at about 6.5 s, gone after 9 s; Nano heals allies at 0 and 6 by 90 over 9 s; an ally at 10 and an enemy get nothing. |
| Tooltips (R-PROG-87) | `make tooltip-check` 0 problems. Claims verified by group `tips`, run progress 20261205-190217, failures 0: Blink range, Haste speed and time, Shadow Veil reach and end, Time Warp slow on enemies only, Storm and Nuke spare own units, Blinding Cloud, Vortex and Psionic Shockwave reach own units, Irradiate, Guardian Shield 2 off. Balance after the change: run 20261205-190616, failures 0. Wording and look are an operator check (O-PROG-36). |
| Shadow Veil ends with the energy | verified, run 20261205-190217: the field left on the hero is removed with the cloak (`companion.galaxy`). |
| Time Warp | verified, same run. The stock data works; the earlier misses were the test's own Vortex at the same point. |
| Command card (R-PROG-88, 89) | verified (`balance_card`), same run. |
| Area models (R-PROG-83) | implemented; unverified. How they look is O-PROG-36. |
| Amounts and the rest (R-PROG-85, 86) | implemented, unverified in this run. |
