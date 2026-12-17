# REQ-SQUAD

Squad mechanics: hired units form a squad beside the hero, with portraits,
bench, control and their own progression. Operator list
(screenshot). Every row is the operator's unless marked agent.

Spec: SPEC-SQUAD.md.

## 1. Open points

None open.

## 2. Requirements

| ID | Requirement | Source |
| --- | --- | --- |
| R-SQUAD-1 | Squad portraits MUST stand on the left of the screen in a vertical line near the edge. | operator |
| R-SQUAD-2 | A click on a squad member portrait MUST target that member with the boss bar. Ctrl + click MUST begin TPS control of that member. Ctrl + C MUST restore control to the hero. | operator |
| R-SQUAD-3 | The squad MUST hold up to 6 members. 2 slots MUST be unlocked by default. The other 4 MUST stay locked behind the costs 1K/1K, 2.5K/2.5K, 5K/5K, 10K/10K and 25K/25K minerals/gas, in that order. | operator |
| R-SQUAD-4 | Any hired unit MUST join the squad. With a full squad the game MUST ask the player which member to replace. The bench MUST hold up to 8 members; with a full bench the game MUST ask the player to kick one. Every hired unit MUST get a Control button, shortcut Ctrl + O, next to the Order button. | operator |
| R-SQUAD-5 | A hired unit MUST level up like the hero does, and MUST be revivable upon death for 50 minerals and 10 gas per its level. | operator (revive); agent (cost) |
| R-SQUAD-6 | Hired units MUST gain stats each level along pre-defined build directions per unit type, instead of random stats. | operator |
| R-SQUAD-7 | TPS control mode MUST work for squad members and arbitrary units. | operator |
| R-SQUAD-8 | Limited TPS control of an arbitrary unit MUST use its default actors and models: no custom split body animations, no hero mobility features. | operator |
| R-SQUAD-9 | Aim MUST work with just the camera zoom; a left click MUST attack the target once. The custom Attack & Cooldown indicator MUST represent the controlled unit's actual weapon and attack. | operator |
| R-SQUAD-10 | The controlled unit MUST have no explicit Stop action. Its Attack action MUST be replaced with our custom Attack & Cooldown indicator. | operator |
| R-SQUAD-11 | No backpedaling: while S is held the unit MUST turn toward the camera and walk that way. The camera gives only the frame: the controlled unit MUST face its walk direction (W along the camera, S toward it, A/D sideways, diagonals between), aiming or not. Unlike the hero, its torso does not follow the camera. | operator |
| R-SQUAD-12 | The controlled unit's command card MUST have no Move, Stop or Hold button. The Attack & Cooldown button MUST take the Move slot. An uncontrolled unit MUST keep its stock card and MUST NOT show the squad buttons. | operator |
| R-SQUAD-13 | The controlled unit MUST have the hero's Chase toggle (Move / Stand) and its behavior, in the hero's slot. | operator |
| R-SQUAD-14 | Attack auto / single MUST be the Attack & Cooldown button's autocast, toggled by a right click on the button, for the hero and the controlled unit. The separate Attack auto/single button MUST be gone and its slot left empty. The engine MUST NOT cast the button on its own. | operator |
| R-SQUAD-15 | The controlled unit MUST move with WASD: hiding its buttons MUST NOT take away its movement. The jump key MUST do nothing on a controlled unit. | operator |
| R-SQUAD-16 | SCVs MUST be hireable, like any other allied base-AI unit with a cost. | operator |
| R-SQUAD-17 | The return to the hero (Ctrl + C, a member's death) and the Alt hero switch MUST keep the control mode the player had on the hero: TPS stays TPS, Point & Click stays Point & Click. On the Alt+3 / Alt+4 test units, Alt+1 and Alt+2 MUST return to the hero and switch. | operator |
| R-SQUAD-18 | No unit's command card button MUST use W, A, S or D, the movement keys: each such hotkey MUST move to a key of the hero line-up Q, E, C, F, V, by a script. The stock Attack and Stop keep theirs: a controlled unit has the Attack & Cooldown button in their place (R-SQUAD-10, 12). The hero row keys MUST be Q E C F V; The ultimates take T, Kerrigan's Apocalypse X. R is the Weapon Reload key on Tosh (REQ-WEAPONS R-WPN-3) and MUST stay unbound on every other unit. | operator |
| R-SQUAD-19 | Tab MUST open the Squad Controls radial menu (REQ-RADIAL-MENU) with six arcs: 1 Unit Selection, 2 Defend Area, 3 Attack Area, 4 Retreat To Base, 5 Assist Allies, 6 Revive Selection. Only Revive has a cost; the others are free. | operator |
| R-SQUAD-20 | Unit Selection MUST lead to a sub-menu with one arc per squad member occupying a seat, showing its portrait. Each arc MUST be a toggle (checkbox); more than one member may be selected. | operator |
| R-SQUAD-21 | While Squad Controls or Unit Selection is open, the selected members' portraits in the squad bar above the minimap MUST glow. Closed: no glow. | operator |
| R-SQUAD-22 | Defend Area and Attack Area MUST wait for a point without holding input: mouse look, movement and the middle click keep working, and the targeting never switches the cursor. In mouse look the point is the crosshair's ground point; with the cursor freed (middle click) it is the cursor's; a minimap click gives the camera's target. A ground marker (`TerranAOECursorSplat`) shows the point. The next left click orders; a right click, Space or Ctrl+X cancels; neither click reaches the hero. Attack Area: an attack move there. Defend Area: an attack move there, and a member left idle more than 4 away returns to it. The engine's targeting cursor (`UISetTargetingOrder`) gave no point in TPS (run 20261216-192533), so the map does the targeting (operator 2026-12-16). | operator (targeting, crosshair, mouse look kept, middle click, cancel keys); agent (marker model, defend return, 4) |
| R-SQUAD-23 | Retreat To Base MUST move the selected members back to the player's drop zone (where the hero's pod landed), or the start location before a drop. With neither, the arc is disabled. | operator (rule); agent (no home) |
| R-SQUAD-24 | Assist Allies MUST send the selected members to the nearest allied building or unit in danger. In danger: damaged in the last 5 s, or an enemy within 8. Low life alone is no danger. The squad's own members, the hero and scene set pieces (the Pride of Augustgrad, run 20261216-191238) do not count. With none, nothing is ordered and the player sees a notice. | operator (rule, set pieces skipped 2026-12-16); agent (danger test, 5 s, 8) |
| R-SQUAD-25 | Revive Selection MUST revive every selected dead member. Its cost MUST be the sum of their revive costs (R-SQUAD-5), shown on the arc. With no selected dead member, or too few resources, the arc is disabled. | operator |
| R-SQUAD-26 | A member joining the squad starts selected. Orders go to the selected living members only. | agent |
| R-SQUAD-27 | A disabled Squad Controls arc MUST say why when picked, as an error message: "Hire some units first" with no hired member; "No squad member selected" with none selected and alive; "No base to retreat to"; "No selected member to revive"; "Not enough minerals or gas". | operator (hire); agent (the others) |

## 3. Verification

Host pins: `scripts/testkit/tests/progress/test_squad*.py`. In game:
profile `squad` checks join, replace, seat buy, kick, control/restore,
camera follow, S-forward, attack, level and revive on engine state.
R-SQUAD-9: a driven member's button press fires one shot and the
indicator's ring is the member's real cooldown, started at attack start
(profiles `squad` and `combat`). The portrait looks (translucent slots,
left margin, hover), the indicator's command-card form and how the ring
draws are operator checks.

R-SQUAD-19 to 26: profile `radial`, harness
`scripts/testkit/galaxy/bullet/radial_menus.galaxy`, checks
`scripts/testkit/profiles/radial/checks_menus.py`.

| Group | Covers | Run |
| --- | --- | --- |
| `squad` | Menu arcs and cost row (only Revive, 100/20 for a level 2 member), Unit Selection toggles, glow open and closed, Retreat to the selected only, Assist: never to a low-life ally not under attack nor to the marked set piece (no order at all when nothing else is in danger), to the ally after one real hit with one order, Revive at the shown cost, Revive refused with no dead member | 20261216-214529 (full radial run) |
| `area` | No hired member: the five actions are refused, each says "Hire some units first" (R-SQUAD-27). TPS mouse look: targeting holds no input, mouse look stays, the marker shows; the pick click is not the point; a click orders both members to the crosshair's point (within 2), mouse look kept; a middle click frees the cursor and targeting stays; a click orders to the cursor's point (within 1) and the cursor stays shown; a middle click gives mouse look back; Defend return; right click, Space and Ctrl+X each cancel with no order, no jump, mouse look kept | 20261216-235922, 20261217-000239, and 20261217-001559 after the split into `squad_aim.galaxy`. A first run (20261216-235511) failed the Space and Ctrl+X cancels without recording either key; both reruns passed |
| `pick` | Disabled Revive refused, Retreat by a real click | 20261216-214529 (full radial run) |

Regression: full `squad` profile run 20261216-215030, failures 0, same
build stamp `25a1ba774bb6-5cc110fb3c3a182c`.

Implemented, unverified: a minimap click as the point (no test clicks
the minimap). Operator check: the glow's look.
