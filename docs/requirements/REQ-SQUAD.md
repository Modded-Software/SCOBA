# REQ-SQUAD

Squad mechanics: hired units form a squad beside the hero, with portraits,
bench, control and their own progression. Operator list of 2026-12-06
(screenshot). Every row is the operator's unless marked agent.

Status: implemented (portraits, join/replace/bench/kick/seat buy,
control/restore, Attack indicator, S-forward, member levelling with
pre-defined builds, revive), unrun. Spec: SPEC-SQUAD.md.

## 1. Open points

Closed by the operator on 2026-12-06:

- The aim row's tail: the custom Attack & Cooldown indicator MUST
  represent the controlled unit's actual weapon and attack (R-SQUAD-9).
- Slot costs: 1K/1K, 2.5K/2.5K, 5K/5K, 10K/10K, 25K/25K minerals/gas
  for the four locked slots (R-SQUAD-3).
- A full squad: the player picks the member to replace (R-SQUAD-4).
- Revive cost: the agent's choice, from the member's level alone, mild
  (R-SQUAD-5): 50 minerals and 10 gas per level.
- Stats per level: pre-defined build directions per unit type, instead
  of random stats (R-SQUAD-6).
- A full bench: ask the player to kick a member from the bench
  (R-SQUAD-4).

None open.

## 2. Requirements

| ID | Requirement | Source |
| --- | --- | --- |
| R-SQUAD-1 | Squad portraits MUST stand on the left of the screen in a vertical line near the edge. | operator |
| R-SQUAD-2 | A click on a squad member portrait MUST target that member with the boss bar. Ctrl + click MUST begin TPS control of that member. Ctrl + C MUST restore control to the hero. | operator |
| R-SQUAD-3 | The squad MUST hold up to 6 members. 2 slots MUST be unlocked by default. The other 4 MUST stay locked behind the costs 1K/1K, 2.5K/2.5K, 5K/5K, 10K/10K and 25K/25K minerals/gas, in that order (operator 2026-12-06). | operator |
| R-SQUAD-4 | Any hired unit MUST join the squad. With a full squad the game MUST ask the player which member to replace. The bench MUST hold up to 8 members; with a full bench the game MUST ask the player to kick one. Every hired unit MUST get a Control button, shortcut Ctrl + O, next to the Order button. | operator |
| R-SQUAD-5 | A hired unit MUST level up like the hero does, and MUST be revivable upon death for 50 minerals and 10 gas per its level (agent choice, operator 2026-12-06: mild, from the level alone). | operator (revive); agent (cost) |
| R-SQUAD-6 | Hired units MUST gain stats each level along pre-defined build directions per unit type, instead of random stats (operator 2026-12-06). | operator |
| R-SQUAD-7 | TPS control mode MUST work for squad members and arbitrary units. | operator |
| R-SQUAD-8 | Limited TPS control of an arbitrary unit MUST use its default actors and models: no custom split body animations, no hero mobility features. | operator |
| R-SQUAD-9 | Aim MUST work with just the camera zoom; a left click MUST attack the target once. The custom Attack & Cooldown indicator MUST represent the controlled unit's actual weapon and attack (operator 2026-12-06). | operator |
| R-SQUAD-10 | The controlled unit MUST have no explicit Stop action. Its Attack action MUST be replaced with our custom Attack & Cooldown indicator. | operator |
| R-SQUAD-11 | No backpedaling: while S is held the unit MUST turn toward the camera and walk that way. The camera gives only the frame: the controlled unit MUST face its walk direction (W along the camera, S toward it, A/D sideways, diagonals between), aiming or not. Unlike the hero, its torso does not follow the camera (operator 2026-12-07). | operator |
| R-SQUAD-12 | The controlled unit's command card MUST have no Move, Stop or Hold button. The Attack & Cooldown button MUST take the Move slot. An uncontrolled unit MUST keep its stock card and MUST NOT show the squad buttons (operator 2026-12-06). | operator |
| R-SQUAD-13 | The controlled unit MUST have the hero's Chase toggle (Move / Stand) and its behavior, in the hero's slot (operator 2026-12-06). | operator |
| R-SQUAD-14 | Attack auto / single MUST be the Attack & Cooldown button's autocast, toggled by a right click on the button, for the hero and the controlled unit. The separate Attack auto/single button MUST be gone and its slot left empty. The engine MUST NOT cast the button on its own (operator 2026-12-06). | operator |
| R-SQUAD-15 | The controlled unit MUST move with WASD: hiding its buttons MUST NOT take away its movement. The jump key MUST do nothing on a controlled unit (operator 2026-12-06). | operator |
| R-SQUAD-16 | SCVs MUST be hireable, like any other allied base-AI unit with a cost (operator 2026-12-06). | operator |
| R-SQUAD-17 | The return to the hero (Ctrl + C, a member's death) and the Alt hero switch MUST keep the control mode the player had on the hero: TPS stays TPS, Point & Click stays Point & Click. On the Alt+3 / Alt+4 test units, Alt+1 and Alt+2 MUST return to the hero and switch (operator 2026-12-07). | operator |
| R-SQUAD-18 | No unit's command card button MUST use W, A, S or D, the movement keys: each such hotkey MUST move to a key of the hero line-up Q, E, C, F, V, by a script. The stock Attack and Stop keep theirs: a controlled unit has the Attack & Cooldown button in their place (R-SQUAD-10, 12). The hero row keys MUST be Q E C F V; R MUST stay unbound; the ultimates take T, Kerrigan's Apocalypse X (operator 2026-12-07). Changed 2026-12-12 (REQ-WEAPONS R-WPN-3): R is the Weapon Reload key on Tosh; it stays unbound on every other unit. | operator |

## 3. Verification

The feature is held by host pins (`scripts/testkit/tests/progress/test_squad*.py`, 42 tests)
and the in-game run `squad/20261206-160842` (failures 0): join, replace,
seat buy, kick, control/restore, camera follow, S-forward, attack, level and
revive verified on engine state. The portrait looks (translucent slots,
left margin, hover) and the indicator's command-card form are operator
checks. Each row gets an in-game test before it is reported working
(AGENTS.md).

R-SQUAD-9, 2026-12-10: a driven member's button press fires one shot and
the indicator's ring is the member's real cooldown, started at attack
start (run `squad/20261210-085752`, failures 0; hero: `combat/20261210-085509`,
failures 0). How the ring draws is an operator check.
