# REQ-UPGRADES: the Upgrades panel, hero upgrades, army upgrades

**Date:** 2026-12-02
**Status:** Stated by the operator on 2026-12-02 (a task list and two rounds
of answers). Built on 2026-12-02. Most requirements pass in game; the
dash and one army check fail. The specification lists the state of each
requirement and its run (SPEC-UPGRADES 13).

## 1. Scope

In scope:

- the HUD button "Inventory", renamed to "Upgrades", and its panel with two
  tabs;
- the hero upgrades: what each does, its ranks, the hero level it needs and
  what it costs;
- the commander of a save;
- the army upgrades: which there are, what they cost, which units get them;
- what is kept from one game to the next.

Out of scope:

- the XP a level costs: REQ-PROGRESSION R-PROG-9 (changed with this work);
- the skills and the stats (REQ-PROGRESSION), unchanged;
- hiring (`systems/hire.galaxy`), unchanged;
- a playable Zerg hero;
- Protoss upgrades and campaign upgrades that no building offers.

Implementation lives in
[SPEC-UPGRADES](../specifications/SPEC-UPGRADES.md).

## 2. Definitions

- **Commander**: the real hero of a player's save. It is Tosh
  (`ToshSCOBA`). A save has one commander. Kerrigan is a
  proof-of-concept body rather than a commander (operator 2026-12-02). The
  Alt+3 / Alt+4 test units are squad units (operator 2026-12-07).
- **Hero level**: the level of the player (REQ-PROGRESSION). It starts at 1.
- **Rank**: one bought step of an upgrade. Rank 0: not bought.
- **Open level**: the hero level from which rank 1 of a hero upgrade can be
  bought.
- **Army**: every unit a player owns other than its hero: hired units and
  any other.
- **Wallet**: the player's minerals and gas (REQ-PROGRESSION 3.4, 3.6).
- **Reinforcement**, **pod**: as in REQ-HERO-DROP.

## 3. Requirements

### 3.1 The panel

| ID | Requirement |
| --- | --- |
| R-UPG-1 | The HUD button that read "Inventory" MUST read "Upgrades". The word "Inventory" MUST NOT show anywhere in the game. A click MUST open the Upgrades panel of its player, and close it when it is open. |
| R-UPG-2 | The panel MUST have two tabs: "Hero Upgrades" first, "Army Upgrades" second. A click on a tab MUST show its upgrades and hide the other tab's. An opened panel MUST show the tab its player saw last; the first time, Hero Upgrades. |
| R-UPG-3 | The panel MUST follow REQ-UI-PANELS R-UI-1 to R-UI-4: XP and a new level never open or close it, and one player's panel never changes for what another player does. |
| R-UPG-4 | Stated by the operator on 2026-12-02: no custom table of text rows; the upgrades show the regular SC2 way, with their icons. The upgrades MUST show as the game shows them: a command card, a grid of icon buttons 5 wide and 3 high. An upgrade MUST be one icon button with its own icon. The ranks bought of the ranks it has MUST show as a small number on the icon ("2/7"). There MUST be no row of text, no name label, no cost label and no "Buy" button. Hovering the icon MUST show, as a command button's hover does: the name, the ranks, the cost of the next rank in the one resource text form (R-PROG-31), and what the next rank does. Changed 2026-12-05 by the operator: a hero upgrade's hover MUST also show the values of the rank bought now ("None" at rank 0), and the next rank's values only while a rank is left. A click on the icon MUST buy the next rank. |
| R-UPG-5 | An upgrade whose next rank cannot be bought MUST show its icon gray, the look of a command button whose requirement is not met. Its hover MUST say why: the hero level it needs, too few minerals or gas, or all ranks bought. A click on it MUST change nothing. |
| R-UPG-6 | A buy MUST take the cost from the wallet, add one rank and put the effect in place at once. Ranks are bought in order, one per click, never past the last. |
| R-UPG-7 | What an upgrade is (tab, group, name, icon, ranks, cost, level, effect) MUST be stated once, as data. The buy, the card and the tabs MUST be one code path for both tabs. |
| R-UPG-8 | The first step built MUST be the proof of concept: the renamed button and the panel with two tabs that switch, before any upgrade can be bought. |

### 3.2 Hero upgrades: the rules for all

| ID | Requirement |
| --- | --- |
| R-UPG-10 | The hero upgrades MUST be the nine of the table below, with these ranks and open levels. |
| R-UPG-11 | Rank 1 MUST need the open level: a hero below it MUST NOT be able to buy. The later ranks need no higher level. |
| R-UPG-12 | Rank r MUST cost the open level x 100 x 2^(r - 1) in minerals and the same in gas. Open level 3: 300, 600, 1200. Open level 5: 500 up to 32000 at rank 7. Exception: Ammunition rank r MUST cost round(100 x 1.25^(r - 1)) minerals and the same in gas, rounded half up: 100, 125, 156, 195, 244, 305, 381 up to 8674 at rank 21, 42,967 for all 21 (operator 2026-12-09; was 300 for rank 1 and the rule after, operator 2026-12-02). |
| R-UPG-13 | Hero upgrades are the commander's. They MUST act on Tosh only. Kerrigan and the Alt+3 / Alt+4 test units MUST get nothing from them. |
| R-UPG-14 | The ranks MUST be kept in the hero save (REQ-PROGRESSION 3.6) and written at once on a buy. At the start of a game they MUST be read with the rest of the save. Tosh MUST have their effects from the moment he is bound: at the start, after a return, after a switch back to him. |
| R-UPG-15 | A saved rank below 0 MUST become 0. A saved rank above the upgrade's last MUST become the last. A seat with no save starts with no rank. |
| R-UPG-16 | With rank 0 of an upgrade, Tosh MUST be as he is without it: no effect, no key, no change of an old rule. |
| R-UPG-17 | A hero upgrade MUST NOT add an ability to a hero body. The ability list of a hero is full: a unit can have 32, Tosh and Kerrigan hold 32 each, most of them skills that stay disabled. A hero upgrade acts through an engine upgrade, a buff, a key the script reads, an effect the script casts, or an ability of another unit. |

| Upgrade | Ranks | Open level | Rank 1 cost, minerals and gas each |
| --- | --- | --- | --- |
| Double Jump | 3 | 3 | 300 |
| Dash | 3 | 3 | 300 |
| Damage Reduction | 7 | 5 | 500 |
| Ability Energy Cost Reduction | 7 | 5 | 500 |
| Ammunition | 21 | 5 | 100 |
| Stun Grenades | 5 | 11 | 1100 |
| Explosive Grenades | 5 | 13 | 1300 |
| Burning Grenades | 5 | 15 | 1500 |
| Guardian Angel | 1 | 30 | 3000 |

### 3.3 Damage Reduction, energy cost, Ammunition

| ID | Requirement |
| --- | --- |
| R-UPG-20 | Damage Reduction: each rank MUST take 5 % off every damage Tosh takes. The ranks add: 35 % at rank 7. |
| R-UPG-21 | Ability Energy Cost Reduction: each rank MUST take 5 % of the data cost off the energy cost of every ability of Tosh. The ranks add: 35 % at rank 7. An ability with no energy cost stays as it is. The energy is not paid and given back: the cost itself is lower. |
| R-UPG-22 | Ammunition: each rank MUST add 1 to the base damage of Tosh's weapon. A hit at rank r is 1 + r to 4 + r before the victim's armor: 8 to 11 at rank 7, 22 to 25 at rank 21 (21 ranks, operator 2026-12-09). The random part stays 0 to 3. This changes R-PROG-40, which holds for rank 0. |

### 3.4 Grenades

Changed 2026-12-12 (REQ-WEAPONS): the grenades become an ability with a
button below the Attack & Cooldown button. The input and targeting rows
below are taken over by R-WPN-50 to 57; the values, ranks and immunity rows
keep holding.

| ID | Requirement |
| --- | --- |
| R-UPG-30 | There are three grenade types: Stun, Explosive, Burning. Rank 1 of a type MUST give Tosh that grenade. A type with rank 0 MUST NOT be thrown or chosen. |
| R-UPG-31 | A tap of G MUST switch to the next type Tosh has. Holding G MUST aim. With no type, G MUST do nothing. Changed 2026-12-12 (REQ-WEAPONS R-WPN-51, 52): Ctrl+G and the wheel while G is held also cycle; the hold enters the ability's targeting phase. |
| R-UPG-32 | While G is held, Tosh's upper body MUST hold the grenade aim pose. The pose MUST come from his `Spell A` clip, made as the weapon aim pose is made from `Attack`: baked ahead of the game, split from the legs, with the same processing. |
| R-UPG-33 | A left click while G is held MUST throw the chosen type at the aim point. That click MUST NOT fire the weapon. Releasing G with no click MUST throw nothing. Changed 2026-12-12 (REQ-WEAPONS R-WPN-52, 53): a press of the ability button also enters the targeting phase; a left click in it throws. |
| R-UPG-34 | The grenade MUST fly an arc from Tosh to the point and take effect where it lands. Its range is 10. |
| R-UPG-35 | A grenade MUST cost no energy. Each type MUST have its own cooldown of 8 s. A throw inside the cooldown MUST NOT happen. |
| R-UPG-36 | The radius of every type MUST be 2.0 at rank 1 and 0.25 more per rank: 3.0 at rank 5. |
| R-UPG-37 | Stun: enemies in the radius MUST be stunned for 1.0 s at rank 1 and 0.5 s more per rank: 3.0 s at rank 5. It deals no damage. |
| R-UPG-38 | Explosive: enemies in the radius MUST take 20 damage at rank 1 and 10 more per rank: 60 at rank 5. |
| R-UPG-39 | Burning: a fire MUST stay on the ground for 5 s. Enemies in its radius MUST take 4 damage per second at rank 1 and 2 more per rank: 12 at rank 5. |
| R-UPG-40 | A grenade MUST NOT hurt or stun Tosh, his player's units or allied units. |
| R-UPG-41 | Tosh's death and a hero switch MUST end the aim. No grenade is thrown. An input hold and a reload cast end it too (REQ-WEAPONS R-WPN-55). |

### 3.5 Double Jump

| ID | Requirement |
| --- | --- |
| R-UPG-45 | Rank n MUST allow n more jumps in the air per flight: 1, 2, 3. |
| R-UPG-46 | A press of the jump key while airborne, with an air jump left, MUST start one: Tosh rises again from the height he has. This changes R-JUMP-4. With no air jump left, the press MUST do nothing, as R-JUMP-4 says. |
| R-UPG-47 | The count of air jumps MUST start over at each touchdown. |
| R-UPG-48 | The rules of the flight hold over all jumps of it: the camera carries the height (R-JUMP-17), the touchdown thump plays once (R-JUMP-8), and the height is 0 after the flight (R-JUMP-3). |
| R-UPG-49 | Each air jump MUST play the stand jump's leg animation again from its start: the takeoff, then the air clip (operator 2026-12-05). It MUST NOT go on with the clip of the jump before. |

### 3.6 Dash

| ID | Requirement |
| --- | --- |
| R-UPG-50 | Shift with a movement direction MUST start a dash that way: Shift pressed while W, A, S or D is held, or a direction key pressed while Shift is held. Two keys held dash between them. A direction key alone, Shift alone, and the repeats of a held key MUST NOT dash (operator 2026-12-05; a double press of a key before). |
| R-UPG-51 | In a dash Tosh MUST move through the air in that direction, in the pose of the stand jump, on a small arc: up to 0.25 half way, down at the end (operator 2026-12-05). His legs do not walk. They MUST trail behind the body, turned back from the hips against the dash, and hold that while the dash runs. The moment the dash ends the legs MUST go back to what the hero does next (stand, walk): no swing past the body, no settling, no feet dangling while he stands (operator 2026-12-05). |
| R-UPG-52 | Each rank MUST dash farther than the one before. |
| R-UPG-53 | After a dash ends, the next dash MUST wait 0.5 s. A press while a dash runs or in those 0.5 s MUST NOT start a dash and MUST NOT change the one under way (operator 2026-12-05; no cooldown and chained dashes before). |
| R-UPG-54 | A dash MUST NOT take Tosh through a cliff, a building or anything else he cannot walk through. It ends before it. |
| R-UPG-55 | Tosh's death and a hero switch MUST end a dash and its leg swing. |
| R-UPG-56 | A dash MUST NOT start while Tosh is in a jump (operator 2026-12-05). The jump goes on as it is. |
| R-UPG-57 | A jump, each air jump and each dash MUST play one swoosh sound at Tosh (operator 2026-12-05). A refused press MUST NOT play it. |
| R-UPG-58 | While a dash runs, a still copy of Tosh MUST stay behind once every 0.03 s, the first at the dash's start, each where he was at its time (operator 2026-12-05; every 0.25 s, then 0.1 s before). The copy MUST show his model as it is at that moment, its whole pose frozen for its whole life, upper body too (operator 2026-12-05). It MUST start at opacity 0.75, never fully opaque (operator 2026-12-05), fade out to transparent and be gone 0.5 s after it was made (operator 2026-12-05; 1 s for one look). A dash of 0.25 s leaves nine copies (0 to 0.24 s). |

### 3.7 Guardian Angel

| ID | Requirement |
| --- | --- |
| R-UPG-60 | With Guardian Angel, when Tosh is dead and the next reinforcement comes, no hero pod MUST drop. The player MUST get a Medivac at its base instead. Every death, with no limit on the count. This changes R-DROP-3 and R-DROP-10 for this player. |
| R-UPG-61 | The player MUST fly the Medivac around the map, as it controls a flying hero body. |
| R-UPG-62 | While flown, the Medivac MUST heal other units as a Medivac does. |
| R-UPG-63 | The Medivac MUST have a "drop hero" ability. Its use MUST bring Tosh back alive at that spot, as a pod touchdown does (R-DROP-6), and MUST make one Medic of the player there. |
| R-UPG-64 | After the drop the player MUST control Tosh again. The Medivac MUST fly back to the base and stay there. |
| R-UPG-65 | A drop over a spot where Tosh cannot stand MUST NOT happen. |
| R-UPG-66 | Without Guardian Angel the pod drop MUST be as it is (REQ-HERO-DROP). |
| R-UPG-67 | One seat's Medivac, flight and drop MUST NOT change another seat's hero, camera or input (as R-DROP-9). |

### 3.8 Army upgrades

| ID | Requirement |
| --- | --- |
| R-UPG-70 | The Army tab MUST show the upgrades of the game itself: every upgrade a research building or add-on offers in the game data, with the icon the game gives it. They MUST be grouped by their building or add-on. A group MUST be one icon button with the building's own icon; a click on it MUST show that building's upgrades on the card (R-UPG-4). Hovering an upgrade MUST show how many ranks it has. |
| R-UPG-71 | Terran and Zerg MUST both be in the data. The Zerg upgrades and groups MUST NOT show: they are a proof of concept, there is no playable Zerg hero. A race MUST be data only: no code for one race. |
| R-UPG-72 | A rank MUST cost what the game data says it costs. No hero level is needed. |
| R-UPG-73 | A buy MUST apply at once, from anywhere on the map: no building, no research time. Rank n MUST need rank n - 1 and nothing else. |
| R-UPG-74 | An army upgrade MUST apply to every unit of the player that the upgrade names. |
| R-UPG-75 | A hired unit MUST have its new player's army upgrades from the moment it is hired. It MUST NOT keep the upgrades of the player it was hired from. |
| R-UPG-76 | Army upgrades MUST NOT be kept: every game starts with none, and none is in the save. |
| R-UPG-77 | One player's army upgrades MUST NOT change another player's units, a base AI's too. |

## 4. Operator checks

How the panel, the tabs, the card and its icons look, the grenade pose and throw, the
grenade effects, the air jump, the dash, its trail, the swoosh and the Medivac flight are for a
person to judge: O-UPG-1 to O-UPG-13 in
[OPERATOR-CHECKS](OPERATOR-CHECKS.md).

## 5. Open points

Each is the agent's reading or proposal. The operator has not confirmed it.

| ID | Point |
| --- | --- |
| O-UPG-20 | The economy is not balanced. All hero ranks together cost 298,067 minerals and as much gas (318,400 before Ammunition's 21 ranks of 2026-12-09). A bounty is 10 % of the victim's cost (R-PROG-21): 5 minerals for a Marine. The wallet carries over, so the ranks are bought over many games. |
| O-UPG-21 | A player on Kerrigan or an Alt+3 / Alt+4 test unit can still buy hero ranks. They act when Tosh is played again. |
| O-UPG-22 | Dash values, proposed: 3, 4.5 and 6 far at ranks 1, 2 and 3 (operator 2026-12-05: shorter, scaled together; 4, 6 and 8 before); 0.25 s long; the arc 0.25 high; the trail copy starts at opacity 0.75 and fades linearly. The leg trail: 45 degrees at the hips along the body, 35 sideways, reached in 0.08 s. |
| O-UPG-23 | Replaced by R-UPG-56 (operator 2026-12-05): a dash no longer starts in a jump. |
| O-UPG-24 | An air jump launches with the speed of the ground jump: its top is 0.6 above the height at the press. The arc starts at once: no crouch time in the air. The leg clip is decided by R-UPG-49. |
| O-UPG-25 | In Point & Click the grenade flies to the cursor's point. In Actions it flies to the crosshair's point. An aim point past the range: the grenade lands at range 10 on the line to it. |
| O-UPG-26 | A tap of G is a release within 0.2 s. The aim pose starts when G is held past that. The legs stay free in the aim: Tosh can walk. The camera does not change. |
| O-UPG-27 | Explosive and Burning hit enemy ground units, air units and structures. Stun does not stun a structure. |
| O-UPG-28 | The grenade's model, its flight, its blast, its fire and its sounds are not picked. They come from the game data. Which entries of the game data they are is stated in SPEC-UPGRADES 8.6. How they look and sound is an operator check. |
| O-UPG-29 | The skill hover (REQ-UI-PANELS R-UI-6) shows the data cost. It does not show the lower cost of R-UPG-21. |
| O-UPG-30 | Whether Damage Reduction counts before or after the victim's armor is the engine's order. No test measures it. |
| O-UPG-31 | Guardian Angel, points the operator did not state: a Medivac shot down while flown (proposed: the pod drop at the next reinforcement); whether the Medivac at the base can be attacked; a cap on the Medics (one per drop, none proposed); the escort wave of R-DROP-14 (proposed: none, there is no pod); the key of the drop ability; the Medivac's speed (proposed: 8, the stock Medivac has 2.5) and its energy at the start (proposed: full, 200; the stock Medivac starts with 50). |
| O-UPG-32 | While the Medivac is flown it is the player's bound unit. Its heals give heal XP by today's rule (R-PROG-8). |
| O-UPG-33 | The army upgrades are those the research lists of the game data hold when the map runs (SPEC-UPGRADES 9 names the lists). The map depends on the campaign data, which can change what a list offers. The count of rows is known only from a run. |
| O-UPG-34 | "All buildings / add-ons with hover many ranks they have" is read as R-UPG-70: one group per building, its upgrades as icon buttons on the card, the rank count on hover. |
| O-UPG-40 | The card, the agent's reading of R-UPG-4 (the operator chose "command card grid", "small number on icon" and "stock disabled look" on 2026-12-02). Not stated by the operator: the size of a cell (76) and of a group button (52); the strip of group buttons under the card; the caption above the card (the commander's name on the Hero tab, the building's name on the Army tab); that an upgrade with every rank bought is gray like one that cannot be paid; that a gray icon can still be clicked and the buy then refuses, so its hover still shows; the red of the reason in the hover; which icon each hero upgrade has (SPEC-UPGRADES 4). No lines are drawn between upgrades: no upgrade needs another. |
| O-UPG-35 | The game's own needs of a rank (an Armory for level 2) are dropped by R-UPG-73. |
| O-UPG-36 | An army upgrade reaches whatever unit of the player it names: also the Medic and the companion. Whether one names a hero body is not checked. |
| O-UPG-37 | The wallet is kept and the army upgrades are not (R-UPG-76). What a player paid for them is gone in the next game. |
| O-UPG-38 | The panel has no key. It opens by its button only. |
| O-UPG-39 | The grenades are not skills. They are not on the skills panel and take no skill point. |
