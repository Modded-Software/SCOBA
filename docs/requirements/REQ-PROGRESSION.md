# REQ-PROGRESSION: hero start values, XP, stats, wallet

**Date:** 2026-11-30
**Status:** Stated by the operator on 2026-11-30. The specification lists
the state of each requirement.

## 1. Scope

In scope:

- the life and energy a hero starts with;
- the XP a kill gives, and how the distance cuts it;
- the XP a heal gives;
- the XP a level costs;
- the stats a stat point buys, the stats panel that shows them, and the
  life and energy bars that show the pools;
- the minerals and gas a kill pays (the bounty);
- the cost shown on the hire button;
- the damage of Tosh's weapon, and how a damage number moves;
- the progress a player keeps from one game to the next (the hero save),
  the wallet with it;
- the skills of each player;
- the line a hero says on a kill.

Out of scope:

- a way to start over in the game (O-PROG-19);
- who gets heal XP and for which heals (unchanged: a hero player's heal of
  an ally other than its own unit);
- the 9 stat points per level (operator 2026-12-02; was 3) and the levels that give a skill point
  (unchanged);
- the hero upgrades and what is kept of them in the save
  ([REQ-UPGRADES](REQ-UPGRADES.md));
- which skills there are, their trees and what a pick costs (unchanged);
- what hiring costs and who can be hired (`systems/hire.galaxy`,
  unchanged: the unit's own cost).

## 2. Definitions

- **Hero**: a unit a played seat controls (`ToshSCOBA`, `KerriganSCOBA`;
  the Viking hero pair is removed, operator 2026-12-07).
- **Data value**: the value of a unit property in the game data, before
  any stat point (`c_unitPropNormal`).
- **Killing shot**: the damage that takes the victim's life to 0.
- **Cost**: the mineral and gas cost of a unit type in the game data.

## 3. Requirements

### 3.1 Start values

| ID | Requirement |
| --- | --- |
| R-PROG-1 | Every hero MUST have 100 max life and start with 100 life. A hero with energy MUST have 100 max energy and start with 100. |

### 3.2 XP

| ID | Requirement |
| --- | --- |
| R-PROG-5 | A death MUST give each hero player that damaged the victim: its damage x 1 x the distance factor, divided by 8 (operator 2026-11-30; was x 2 with no divisor, x 6 before that). |
| R-PROG-6 | The distance factor MUST be 1 up to 20 from the player's hero to the victim, fall in a straight line to 0.10 at 80, and stay 0.10 beyond. |
| R-PROG-7 | The kill XP MUST never be 0 for a player that damaged the victim: at least 1. |
| R-PROG-8 | A heal MUST give its player the whole HP healed divided by 8 (operator 2026-11-30; 1 XP per HP before). The part below 1 XP MUST wait for the player's next heal. It MUST NOT be dropped and MUST NOT be rounded up. A heal of less than 1 HP gives nothing, as before. |
| R-PROG-9 | Stated by the operator on 2026-12-02. The step from a level to the next MUST cost that level x 300 XP: 300 from level 1, 8700 from level 29. Level 15 is 31,500 XP in all, level 30 is 130,500. Was: level x 298 + 2^level, which put level 30 at about 1.07 billion XP. A hero upgrade needs level 30 (REQ-UPGRADES R-UPG-10). |

### 3.3 Stats

| ID | Requirement |
| --- | --- |
| R-PROG-10 | Max HP, max energy, energy regen and movement speed: each point MUST add 1 % of the data value. Levels start at 0. There is no cap. |
| R-PROG-11 | HP regen: the base MUST be 1 HP per second (operator 2026-11-30), from the moment the hero is played and with no point spent. Each point MUST add 0.1 % of the hero's max HP per second. The regen MUST follow the max HP when that changes. Nothing else MUST add life regen to a hero. |
| R-PROG-18 | Operator 2026-12-02: each level up MUST give 9 stat points (was 3). |
| R-PROG-12 | Random: a point MUST go to one of the five stats, each with the same chance. |
| R-PROG-13 | The stats panel MUST show, per stat: its icon, its name, its value now with the percent its points give, and a "+" button. |
| R-PROG-14 | A click with 0 points, or on a row that does not exist, MUST spend nothing. |
| R-PROG-15 | A max HP point MUST raise the hero's life pool, and a max energy point its energy pool: the hero can hold the new max. The hero's life and energy bars and the target bar MUST show the unit's max now instead of its data value. A bar MUST NOT read more than its max (operator 2026-11-30: `101/100` after one max HP point). A point MUST NOT fill the pool and MUST NOT take from it. The fill tint follows R-PROG-91. |
| R-PROG-16 | The stat points are the player's. Every stat MUST hold on the body the player plays, from the moment it is bound: at the start, after a hero switch, after a hero return. With no points the body MUST have its data values. |
| R-PROG-17 | Movement speed points MUST join every other change of the hero's speed instead of replacing it (operator 2026-11-30: the slow walk no longer slowed the hero). A hero with points MUST slow walk at the slow walk's share of its speed with those points (REQ-SLOW-WALK R-SLOW-23). No script MUST write the movement speed property of a hero. |

### 3.4 Wallet

| ID | Requirement |
| --- | --- |
| R-PROG-20 | Only a hero's own killing shot MUST pay a bounty. A kill by a wave unit, a hired unit or any other unit of the player MUST pay nothing. |
| R-PROG-21 | The bounty MUST be 10 % of the victim's mineral cost and 10 % of its gas cost, each rounded to the nearest whole, half up. A victim that costs nothing pays nothing. An allied victim pays nothing. |
| R-PROG-22 | Damage without the killing shot (an assist) MUST pay nothing. Its XP stays (R-PROG-5). |
| R-PROG-24 | Every creep MUST pay a bounty (operator 2026-12-03): hunter killers, lurkers, Brakk, the infested. Each creep type MUST cost 3 x its regular unit: hunter killer 3 x Hydralisk, lurker 3 x Lurker, infested terran and civilian 3 x Marine, infested medic 3 x Medic, siege breaker 3 x Siege Tank, colonist ship 3 x Medivac, Brakk and abomination 3 x Ultralisk. |
| R-PROG-23 | A paid bounty MUST show at the victim as a floater: the mineral and gas icons with the amounts, to the paid player only. A victim that yields no gas MUST show the minerals alone, with no "+0" gas (operator 2026-12-02). |
| R-PROG-30 | The hire button MUST read "Hire". The cost MUST show right of it, with the mineral and gas icons. A unit the player owns reads "Order" and shows no cost. |
| R-PROG-31 | Every resource text MUST have one form: icon, value, icon, value. The wallet line, the hire cost and the bounty floater use it. |

### 3.5 Weapon damage and damage numbers

Stated by the operator on 2026-11-30.

| ID | Requirement |
| --- | --- |
| R-PROG-40 | Tosh's weapon MUST deal a base damage of 1 plus a random part, so that a hit is 1 to 4 before the victim's armor (was 8 to 12). A hit MUST NOT be below 1 or above 4. The Ammunition upgrade adds 1 per rank to both ends (REQ-UPGRADES R-UPG-22); this row holds for rank 0. |
| R-PROG-41 | A damage number MUST fly an arc instead of rising in a straight line: it starts at the victim, flies a bit upward and to one side, then falls to the ground. The fall MUST be a constant downward acceleration (gravity). The side MUST be random, left or right. The number MUST end when it reaches the ground. |
| R-PROG-43 | A damage number MUST start at the height of the middle of the victim's hit volume: halfway between the volume's lowest and highest point (operator 2026-11-30; a fixed 1.6 above the ground before). For a flying victim that is at its body instead of on the ground under it. A victim whose type has no hit volume: the number starts at the unit's origin. |
| R-PROG-42 | A hit that deals no damage, and a hit by a unit that is no hero, MUST start no damage number (unchanged). The bounty floater keeps its straight rise. |

### 3.6 Hero save

Stated by the operator on 2026-11-30: "Make hero XP, points, stats and
abilities persist between games in the data bank."

| ID | Requirement |
| --- | --- |
| R-PROG-50 | The progress of each played seat MUST be kept in a bank of its player: the level, the XP, the free stat points, the free skill points, the points in each stat (Random's count too), and the skills learned, in the order they were picked. |
| R-PROG-51 | A spent stat point, a learned skill and a new level MUST be written at once. New XP below a level MUST be written within 5 seconds of game time instead of at each award. |
| R-PROG-52 | At the start of a game the save of each played seat MUST go onto its hero: the level and XP, the free points, every stat on the unit (R-PROG-16), and every saved skill learned and usable as after its pick. The hero MUST start with full life and energy at its new max. |
| R-PROG-53 | A seat with no save MUST start as in a first game. A save of another version MUST NOT be read. A value below its least MUST be raised to it. A saved skill that cannot be picked again MUST NOT be learned, and its point MUST stay free. A seat no person plays MUST have no save. Nothing MUST be written for a seat before its save was looked for: a write then would put a first game over the save. A test map MUST NOT read or write the save of a played game. |
| R-PROG-54 | Added 2026-11-30 by the operator: minerals and gas carry over. The minerals and the gas of each played seat MUST be kept in its save and MUST be its wallet at the start of the next game. A change of the wallet MUST be written within 5 seconds of game time, and with every write R-PROG-51 makes at once. |
| R-PROG-55 | A seat with no save, and a save from before the wallet was kept, MUST start with 100 minerals and 100 gas. A saved amount below 0 MUST become 0. The wallet MUST be loaded with the rest of the save (R-PROG-52) and MUST NOT be written before (R-PROG-53). |

### 3.7 Skills per player

Stated by the operator on 2026-11-30: each of the up to 6 players has
their own skills.

| ID | Requirement |
| --- | --- |
| R-PROG-60 | Each played seat MUST have its own skills: which are learned, which can be picked, and the points in each tree. |
| R-PROG-61 | A pick by one player MUST change only that player: its panel, its hero's abilities, its points and its save. Another player MUST still be able to pick the same skill, and MUST NOT get it without a pick. |
| R-PROG-62 | What a skill is (its ability, icons, text, tree and row) MUST be stated once, for all players. The rules of a pick MUST be one code path for the click, the loaded save (R-PROG-52) and the hero's return. |
| R-PROG-63 | A hero that returns, and a body the player switches to, MUST have the skills its own player learned, and no other player's. |
| R-PROG-64 | Operator 2026-12-02: the offensive tree (tree 2) MUST have, by row, `HydraliskFrenzy` (skill 2), `Irradiate` (6), WoL `MindBlast` (10), `KarassPsiStorm` (14) and WoL `Implosion` (18). With a pick every third level, they open at levels 3, 6, 9, 12 and 15. A skill MUST NOT be picked before its row opens. Both WoL skills MUST be on Tosh and on Kerrigan. `MindBlast`: 50 energy, 35 damage and a stun to enemies within radius 2 of the point, no ally hit. `Implosion`: 75 energy, kills any enemy unit but structures, workers and invulnerable units; it MUST NOT be cast on an ally. Neither hero MUST hold `PoisonNova` or `Siphon`. |
| R-PROG-65 | Operator 2026-12-02: the stats panel and the abilities panel MUST each have a Reset button. A click MUST give back every point the player put into that panel and start it as in a first game: every stat at 0, or no skill learned with the first row open. The free points, the level and the XP MUST NOT change otherwise. It MUST cost 100 minerals per point given back (stat points: 10, R-PROG-68). A player with too few minerals MUST keep everything and pay nothing. With no point put in, nothing MUST be paid. The reset MUST be written to the save at once. |
| R-PROG-66 | Operator 2026-12-02: the support skill of row 5 (skill 16, the stock `Frenzy`) MUST be named Berserk and MUST add 50 % to the damage its target deals. Guardian Shield, Stunning Blast and Berserk MUST have new icons, the same on the panel and on the command card. A closed skill MUST look gray on the panel. |
| R-PROG-67 | Operator 2026-12-02: the skills of one row are exclusive and share one command card slot and key (row 1 Q, row 2 E, row 3 R, row 4 F, row 5 V; the bottom row, columns 1 to 5). The offensive tree MUST follow it on Tosh and Kerrigan: `HydraliskFrenzy` slot 1 Q, `Irradiate` slot 2 E, `MindBlast` slot 3 R, `KarassPsiStorm` slot 4 F, `Implosion` slot 5 V. No two offensive skills MUST share a slot or a key. `Irradiate` MUST show its stock command card icon (`btn-ability-terran-irradiate`) on the panel too. |
| R-PROG-68 | Operator 2026-12-02, changes R-PROG-65: the Reset button MUST sit at the bottom centre of its panel, in a much smaller font. Its hover MUST show the price of a reset now (10 minerals per stat point, 100 per skill point put in; operator 2026-12-02: the stat price 10 times lower). After a stats reset the free stat points MUST be at least 9 for every level past the first (R-PROG-18), and no point MUST be lost. A click MUST NOT reset; it MUST show "Click and hold reset to refund.". Holding the button 3 s MUST do the reset; let go or leave earlier MUST NOT. While held, the button shows the seconds left. Changed 2026-12-05 by the operator (the hold never worked: the engine reports no mouse down on a dialog button): Ctrl + click on the button MUST do the reset; a click without Ctrl MUST NOT reset and MUST show "Ctrl + click Reset to refund.". The hold is gone. Both Reset buttons MUST be orange. |

### 3.9 Skill balance

Operator 2026-12-02: the skills are near stock SC2 and weak as hero
skills. The whole tree is reworked. Rows: row 1 opens at level 3, row 5 at
15; row 6 is the four ultimates. Numbers marked "agent" are the agent's
starting values, accepted with the plan; playtests tune them.

| ID | Requirement |
| --- | --- |
| R-PROG-80 | Every skill MUST cost energy, by its row: 15, 25, 35, 45, 55; an ultimate 75. A skill that is a toggle (a cloak) MUST cost it to switch on. |
| R-PROG-81 | The base energy regen of every hero MUST be 1 per second. The energy regen stat (R-PROG-10) adds 1 % of that per point. |
| R-PROG-82 | Every skill MUST have a cooldown: by row 8, 12, 16, 20, 26 s (operator 2026-12-05: 2 s more than the agent's 6, 10, 14, 18, 24); an ultimate 60 to 90 s. A skill MUST NOT be cast again before its cooldown ends. A buff on an ally MUST end before its cooldown does. Haste is a self buff and the exception (operator 2026-12-05): it MUST add 50 % walk speed for 15 s, past its 8 s cooldown, so it can be kept up. |
| R-PROG-83 | The scale MUST fit the hero. Operator 2026-12-05: cast range 2.5 times the earlier 14, so 35 (Blink 40, Nuclear Strike 50); every area radius 1.5 times the 2026-12-02 value; every buff, debuff and area time 1.5 times its 2026-12-02 value; each area model scaled to its new radius; the heroes' sight 35 asked, 32 set (the engine read 35 back as 32). A stun, a stasis or a hold on an enemy MUST last at most 3 s. |
| R-PROG-84 | Operator: `BuildingStasis` (support, row 4) MUST be replaced by Nano Repair; `DisablingCloud` (defense, row 3) by `SpectreShield`. The ultimates stay. Nano Repair MUST heal any ally, biological and mechanical alike (agent: both heroes are biological). |
| R-PROG-85 | No skill MUST be useless against the map's own units (agent). Each MUST reach the targets its tree is for: `Irradiate` MUST also hurt mechanical units; Heal MUST be one manual cast on an ally, with no autocast channel. |
| R-PROG-86 | A skill that harms MUST NOT hit an ally or its own hero. A skill that helps MUST NOT be cast on an enemy (agent; closes O-PROG-33). |
| R-PROG-87 | Every skill MUST have its own tooltip: its name, what it does, with the numbers taken from the data so they follow a change. No stock unit name (Medic, Sentry, Zeratul, Mothership and the like). No two skills MUST share a name or an icon. Summon Companion MUST show its own button in place of Salvage. |
| R-PROG-88 | The row rule of R-PROG-67 (one slot and key per row: Q E C F V, bottom row; operator 2026-12-07: R moved to C and stays unbound, the ultimates' key C moved to T) MUST hold for all four trees on Tosh and Kerrigan. The ultimates MUST share one more slot and key, used by no row skill and no other hero command (agent; the slot is chosen from the data sheet). |
| R-PROG-89 | Tosh and Kerrigan MUST both be able to cast all 24 skills. |
| R-PROG-90 | Operator: a skill's power MUST NOT grow with the hero's level. Unit and point targets MUST keep the stock SC2 cursor targeting. |
| R-PROG-91 | The remaining life in the HUD bar MUST turn progressively from green to red as life falls, and the remaining energy MUST fade progressively to black as it is spent (operator 2026-12-06). The empty part of a bar keeps its background. |
| R-PROG-92 | The Psi Barrier bubble around the hero MUST be 0.325 x its stock size (operator 2026-12-06: half; 2026-12-09: 60-70 % of that). |

### 3.8 Kill line

Stated by the operator on 2026-11-30.

| ID | Requirement |
| --- | --- |
| R-PROG-70 | On each killing shot of a hero on an enemy, the hero MUST say one of its click lines: the lines it says when it is selected. The engine picks which. Its player MUST hear it. |
| R-PROG-71 | A kill by any other unit of the player, damage without the killing shot, and the death of an own or allied unit MUST start no line. A dead hero MUST say nothing. |
| R-PROG-72 | The line set of each hero type MUST be stated once, as data. A hero type with no line set says nothing. Tosh has no click lines in the game data: he uses the Spectre's (O-PROG-24). |
| R-PROG-73 | A new line MUST NOT start within 1.5 seconds of game time of the hero's last one: several kills at once give one line instead of a chorus (O-PROG-25). |

## 4. Operator checks

How the panel, the floater, the icons, the hire cost and the arc of a
damage number look is for a person to judge: O-PROG-1 to O-PROG-6 in
[OPERATOR-CHECKS](OPERATOR-CHECKS.md). How the panels look after a save is
loaded: O-PROG-7.

## 5. Open points

| ID | Point |
| --- | --- |
| O-PROG-10 | The air creep Wraiths of a seat are owned by the seat's player. Their kills give that player kill XP (R-PROG-5), at the 0.10 factor when the hero is far (run 20261130-195336: a Wraith kill of a Mutalisk 110 away gave 24 XP). Whether a creep's kill should give the hero XP is not decided. |
| O-PROG-11 | The engine drops the hero's script damage on an ally, so the allied-victim rule (R-PROG-21) is tested on the pay function instead of a real allied death. |
| O-PROG-12 | A hit of 1 to 4 is small next to armor. What an armored victim loses per hit is not measured (the test victim has no armor). Whether Tosh's hit should ignore armor is not decided. |
| O-PROG-13 | Other suites (`combat`, `pnc`, `tps`) were written with Tosh at 8 to 12 a hit. Whether any of their scenarios needs the old damage (a kill inside a time window) is not checked. |
| O-PROG-14 | What the engine does to the life in the pool when the max goes up is not measured: it may keep the life, keep its share, or add the gain. `stat_pool` banks it. Which of the three the operator wants is not decided (R-PROG-15 allows all three). |
| O-PROG-15 | Keeping the part of the heal XP below 1 (R-PROG-8) is the agent's reading of "divided by 8". Without it a heal below 8 HP would give nothing, ever. The operator has not confirmed it. |
| O-PROG-16 | The behaviors `HEALTHREGEN`, `HEALTHREGENMeele` and one more in `BehaviorData.xml` add life regen. Whether a hero can get one is not checked (R-PROG-11: nothing else adds life regen to a hero). |
| O-PROG-17 | Closed by 3.7 (operator 2026-11-30): the skills are per player. |
| O-PROG-18 | The save is the player's rather than the hero's: the same progress on Tosh and Kerrigan (the Viking hero is removed, operator 2026-12-07). That follows R-PROG-16 and is the agent's reading. A save per hero is not built. |
| O-PROG-19 | Since 2026-12-02 the Reset buttons start the stats and the skills over (R-PROG-65). The level, XP and wallet have no reset. The save ends when its bank file is deleted. |
| O-PROG-20 | The points of the development key (`O`: 1 skill point and 9 stat points) go into the save like any other. |
| O-PROG-21 | That the save is there in the next game is not tested by a program: the `save` test group reads the bank inside one game. Two games in a row are the operator's test. |
| O-PROG-22 | The part of the heal XP below 1 (R-PROG-8) is not saved. |
| O-PROG-23 | A save of another version is not read, and the game then writes its own over it (R-PROG-53). There is one version so far. What a later version does with an older save is not decided. |
| O-PROG-24 | Tosh's kill line. The game data gives the Tosh unit no click lines (`Tosh` actor in the Liberty campaign: no `What` sound). The agent chose the Spectre's (`Spectre_What`): Tosh is one. Kerrigan uses `Kerrigan_What`: the lines of its stock unit (the Viking row is removed with the custom Viking, operator 2026-12-07). Which lines Tosh says is the operator's choice: one row of the table. That `Spectre_What` and `Kerrigan_What` are in the map's dependencies is not checked by the build: the campaign sound data is not extracted. |
| O-PROG-25 | The 1.5 second gap between kill lines (R-PROG-73) is the agent's addition. The operator said "on each kill". |
| O-PROG-26 | The wallet is the player's, as the rest of the save (O-PROG-18). What a hired unit cost is gone in the next game; the unit is too. |
| O-PROG-27 | The movement speed stat is a buff with one stack per point (R-PROG-17). The data caps the stacks at 10000: +10000 %. R-PROG-10 says no cap. That the engine adds the stacks to +1 % each, and joins them with the slow walk, is not confirmed in a game: `slow_stat` banks the raw speeds. |
| O-PROG-28 | An ultimate opens when its tree has 3 skills (R-PROG-62). The count is taken as the fifth row opens, before the fifth-row pick itself is counted. So a tree that reaches 3 only with that pick does not open its ultimate. That is the order the click had before the skills were per player; the agent kept it. Whether the fifth-row pick should count is not decided. `skills_ult` banks the case raw. |
| O-PROG-29 | The new level cost (R-PROG-9) and a save of before it. The saved level stays. Saved XP at or above the new cost of its level becomes levels at the next XP award instead of at the load. The agent's reading. No code of its own: the load keeps both and the award loop does the rest. Not tested. |
| O-PROG-30 | Operator 2026-12-02: Tosh is the commander of a save, one per save; Kerrigan is a proof-of-concept body (REQ-UPGRADES R-UPG-13; the Viking hero is removed, operator 2026-12-07). The stats and the skills still go to any body the player plays (R-PROG-16, R-PROG-63, O-PROG-18). Whether they should become the commander's alone is not decided. |
| O-PROG-31 | `MindBlast` and `Implosion` (R-PROG-64, skills 10 and 18 since the new order): the cast animation, effects and sound, the lift of the Implosion target, the panel and command card icons and the hotkeys R and V (R-PROG-67). Operator check. The saved hero bank was reset for this change (backup in the work folder, `scratch/banks-20261202/`). |
| O-PROG-32 | Operator check (R-PROG-64 to 66): the new icons, the gray closed skills, the Berserk name and buff icon on the unit, and the Reset buttons on both panels. Agent choices the operator did not ask for: the icons (`btn-ability-spearofadun-guardianshell`, `btn-ability-protoss-disruptionblast`, `btn-ability-kerrigan-fury`); Berserk lasts 15 s (the stock buff had no end and no effect); the Reset has no confirm step. A save keeps skill numbers, so a save from before the new order gets the skill now in its slot: the same tree and row. |
| O-PROG-33 | The stock Frenzy targets any biological unit other than a neutral one, enemies too. So Berserk could be cast on an enemy. Closed by R-PROG-86 (agent), unless the operator wants otherwise. |
| O-PROG-36 | The numbers of R-PROG-82 and 83 are the operator's of 2026-12-05. Whether the skills feel right in a fight is the operator's playtest. Whether each area model matches its new radius (Storm, Cloud, Guardian Shield, Time Warp, Vortex, Stunning Blast, Mind Blast, Psionic Shockwave, Nuke) is an operator look. Open: the hero sight is 32, the most the engine kept of 35; a unit target from 32 to 35 away must be seen by another unit. Whether that is fine is the operator's call. The Vortex stasis runs past the 3 s cap of R-PROG-83 since before this change and is kept as it was. |

Implementation lives in
[SPEC-PROGRESSION](../specifications/SPEC-PROGRESSION.md).
