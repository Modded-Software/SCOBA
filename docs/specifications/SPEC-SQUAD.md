# SPEC-SQUAD

Squad mechanics (REQ-SQUAD). Runtime: `systems/squad/squad.galaxy` holds the state
and the rules; `ui/squad_portraits.galaxy` draws the portraits, the replace
and kick dialogs, and the Attack & Cooldown button. The Order dialog gains a
Control button below Order (`systems/orders.galaxy`, `systems/hire.galaxy`,
`systems/input.galaxy`).

Status: implemented, unrun. The host pins in
`scripts/testkit/tests/progress/test_squad.py` hold the source to the decisions;
the in-game proof is a later run. The looks are operator checks.

## 1. State

Per player (16 seats, `core/globals.galaxy`):

- `gv_squadMember[p][6]`: the squad seats.
- `gv_squadBench[p][8]`: the bench.
- `gv_squadOpen[p]`: open seats, 2 at the start (`gt_Squad_Init`).
- `gv_squadPending[p]`: the hire awaiting a seat or a bench slot.
- `gv_squadAsk[p]`: 0 none, 1 replace, 2 kick.
- `gv_squadLimited[p]`: a squad member is under TPS control.
- `gv_squadHero[p]`: the hero handle to restore on Ctrl+C.
- `gv_squadCtrlHeld[p]`: Ctrl is down (portrait Ctrl+click).
- counters `gv_squadJoins/Replaces/Kicks/Unlocks/Controls/Restores`,
  `gv_squadLastMin/LastGas`, `gv_squadAttackText/AttackCdMs`.

## 2. Costs

`gf_SquadSeatMin(i)`: 1000, 2500, 5000, 10000, 25000. Gas equals minerals.
Four seats are locked (6 − 2); `gf_SquadNextMin/Gas` index the ladder by
`gv_squadOpen − 2` and return 0 past the cap. The fifth price (25000) is the
operator's next step, beyond the squad cap; it is kept in the ladder but no
seat reaches it. Revive: `gf_SquadReviveMin(level) = 50 × level`,
`gf_SquadReviveGas(level) = 10 × level` (agent choice, operator 2026-12-06).

## 3. Join, replace, bench, kick, seat buy

- `gf_SquadJoin(p, u)` (called from `gf_HireExecute`): a hired unit
  (`c_HIRE_MARK > 0`) takes a free open seat; else it becomes pending and the
  replace dialog opens (R-SQUAD-4).
- `gf_SquadReplace(p, slot)`: the pending hire takes the seat; the old member
  goes to `gf_SquadBenchAdd`.
- `gf_SquadBenchAdd(p, u)`: a free bench slot, else pending + the kick dialog.
- `gf_SquadKick(p, slot)`: frees the bench slot; the waiting unit is benched.
  The kicked unit stays the player's own; it leaves the list only.
- `gf_SquadUnlock(p)`: pays the next seat price, `gv_squadOpen += 1`, seats
  the pending hire. Refuses with "Not enough minerals or gas" when poor.
- `gf_SquadCancel(p)`: clears pending and the dialog; the hire stays owned.

## 4. Control (limited TPS)

- `gf_SquadControl(p, u)`: saves the hero, `gf_SquadRelease(p)`,
  `gv_squadLimited = true`, `gf_SquadBindMember(p, u)`, hides `stop`, adds
  the TPS behavior, `gf_ControlModeApply`, then `gf_SquadFollowSwap(p, u)`.
  Entry points: portrait Ctrl+click, the Control button, Ctrl+O
  (`gt_SquadControlKey`, ctrl required). The dev O key excludes ctrl so it
  does not grant points on Ctrl+O.
- `gf_SquadRelease(p)`: the body left behind gets the hero switch's
  cleanup: aim, strafe, order mode, UI target, pending shot. It loses
  `UnitDirectControl` (and the TPS behavior, if hired) and stops where it
  stands. Only one body has direct control.
- `gf_SquadFollowSwap(p, u)`: stops every camera follow, pans to `u`,
  follows `u`. A follow adds to the engine's group, so without the stop the
  camera followed the middle of hero and member. It runs before the arm is
  set (bind) and before the hero bind (restore), as the hero return does.
- Engine reading, measured: `CameraGetTarget` reads (12, 8) after any arm
  change, for the hero too (`squad_camread`: hero arm unchanged 0 of 8
  samples off, hero arm 1.5 to 1.88 7 of 8, member control 7 of 8). The
  refollow watchdog reacts to that reading with a pan to the followed
  body. Tests bank it as raw data and do not assert on it.
- `gf_SquadRestore(p)`: `gf_SquadRelease`, `limited = false`, binds the
  saved hero back, shows `stop`, swaps the follow to the hero. Entry:
  Ctrl+C (`gt_OrderCancel_Func` restores first). A driven member's death
  restores too (`gf_SquadMemberDied`).
- While limited: `gf_HeroUnit` returns the driven member, so the
  keep-selected tick does not rebind the hero; an attacker does not
  become the UI target (`gt_Target_Func`, counted in
  `gv_squadTargetKeeps`); the developer Alt hero switch is blocked.
  Exception (operator 2026-12-07): on the Alt+3 / Alt+4 test unit, Alt+1
  and Alt+2 call `gf_SquadRestore` and then switch from the hero.
- Mode kept (R-SQUAD-17): `gf_SquadControl` stores `gf_TpsActive` of the
  hero in `gv_squadHeroTps`; `gf_SquadRestore` binds (Point & Click) and
  then `gf_ControlTpsKeep` puts TPS back. `gf_HeroSwitchTo` does the same
  with the old hero's mode. The hero return after a drop and the angel
  keep their own paths. Test: baseai `flight` (`check_alt_back`).
- `gf_ControlRegular` returns false while limited, so the member is not
  forced to Point&Click. `gf_HeroApplyToggles` enables `SCOBATPSToggle` for
  heroes and hired units. Strafe is off while limited.
- Walk (R-SQUAD-11): the camera gives the frame, the member faces its walk.
  `gf_MoveTick` always takes the free walk while limited (aim's strafe step
  would turn it to the camera yaw), so `gf_MoveStep` heads and turns it to
  `gf_AnimInputHeading`: W yaw, S yaw + 180 (it turns to the camera), A/D
  yaw ± 90, diagonals ± 45. `gf_AnimFacingTick` and `gf_AimEnd` skip the
  turn to the camera while limited, so a stopped member keeps its facing.
  Scenario `squad_walk` (`galaxy/squad/squad_walk.galaxy`).
- Aim shot animation (operator 2026-12-09): the aim click runs only the
  member's weapon effect and skips its weapon, so the engine sends no
  `WeaponStart` and the stock actor (`GenericUnitStandard`) plays no
  attack. `gf_AimMemberAttackStart` (`aim_shooting.galaxy`) sends the stock
  `AnimBracketStart Attack Attack` at the shot; `gf_AimMemberAttackTick`
  sends `AnimBracketStop Attack` after the weapon's cooldown time. The
  member plays its own stock attack clip. Look: operator check.
- The member keeps its own actors and weapons; no hero split-body animation
  or mobility is added (R-SQUAD-8). `gf_SquadBindMember` binds direct
  control and a camera that follows the member (`CameraFollowUnitGroup`),
  without the hero's stats, skills, upgrades or forced Point&Click.

## 5. Attack & Cooldown indicator

`gf_SquadAttack(p)` issues one `attack` order on `gv_unitTarget[p]`.
`gf_SquadAttackCdMs(p)` reads the unit's own first weapon
(`UnitWeaponPeriodRemaining(u, 1) × 1000 / 16`, 0 when no weapon), kept for
tests. That native returns game loops, 16 per second (run
`combat/20261210-080507`); until 2026-12-10 the function skipped the
division and stored 16 times the ms. A driven member's weapon clock never
runs (its shots are script-driven), so the conversion is checked on the
hero in the combat `button` group: `SquadCdMs` against `W1Ms / 16`.

The ring of the member's button is the member's real cooldown, set as the
hero's (`systems/attack_clock.galaxy`, SPEC-POINT-AND-CLICK 5.9; operator
2026-12-10). It was the button's own 1 s press cost, and no member shot set
it.

The engine cannot add abilities at runtime, so the build adds them
(`scripts/mapgen/squad_attack_status.py`, list
`scripts/data/squad_attack_units.json`, `make squad-attack-units`). Every
drivable unit gets:

- `SCOBASquadAttackStatus`, a child of the hero's `SCOBAAutoAttackStatus`,
  in the Move slot (row 0, column 0) with the hero's face;
- `SCOBASquadChaseToggle`, a child of the hero's `SCOBARightClickToggle`,
  in the hero's Chase slot (column 4, the stock attack slot);
- `SCOBAAutoAttackToggle`, with no button.

The two member copies' commands carry the requirement `SCOBASquadDriven`
(Show and Use; `RequirementData.xml`, `RequirementNodeData.xml`): hidden and
refused unless the unit has the behavior `SCOBASquadDriven`. A requirement
on the layout button gates nothing (run 20261206-202852), so it sits on the
ability. Every drivable unit gets the copies: a non-structure, selectable
`CUnit` that moves or has a weapon. Left out: the heroes and their bodies,
units whose parent already has them (children inherit), and script helpers
(`SCOBAAngelMedivac`). A hero that inherits the copies never shows them: it
never has the behavior.

`gf_SquadControl` adds the behavior; `gf_SquadRelease` sets Chase to Move
and removes it (R-SQUAD-10, 12, 13). The stock Hold Position, Stop and
Attack buttons carry the requirement `SCOBASquadCardHide` (Show node
`Not SCOBASquadDriven`, no Use node): hidden on a driven member, shown
again on release.

Engine limits, measured: a command hidden by a requirement refuses every
order, script orders too (squad run `20261206-221107`: hidden Move, 0
moved; the same order without the behavior moved 3.0). A unit may have one
`CAbilMove` only (run `20261206-221614`, `Alerts.txt`: "Too many CAbilMove
abilities"). So Move's command stays shown and WASD moves with it
(R-SQUAD-15). Its button leaves the card by slot order: of two shown
buttons in one slot the engine draws the earlier entry (run
`20261206-222136`: the stock Move, entry 0, drew over the appended
attack). The build replaces the inherited `move,Move` entry in (0, 0) with
the attack button and appends Move after it in the same slot
(`card_buttons`, `move_card`; the entry index per unit is in
`squad_attack_units.json` `move_cards`, 384 units). Driven: the attack is
shown and draws in the Move slot (R-SQUAD-12). Undriven: the attack is
hidden and Move draws. The build check fails a unit whose attack does not
take the Move entry or comes after the appended Move. Which button draws
is an operator check: no native reads the card. A hidden Stop refuses orders too: the
script stops a driven member with a `move` to where it stands
(`gf_MoveStopOrder`, `systems/movement`). Patrol stays on the card.
A driven member has no jump: `gf_JumpPress` rejects the press while
`gv_squadLimited` is set (R-SQUAD-15).

A press of the member button (`gt_WeaponAttackCmd`, any unit) is one shot
of the member's weapon by the aim shot path (`gf_AimShotPressAt`,
`gf_AimShotFire`; R-SQUAD-9, operator 2026-12-10): its effect at the
target, its cooldown, its ring. No shot on cooldown, without a weapon, or
out of range. A press by any unit other than the driven body does nothing.
It was an `attack` order: the driven Marine's weapon stayed idle and no
attack order held (runs `squad/20261210-042112`, `-081910`). The stock
Attack command is hidden on a driven member; a hidden command refuses
script orders (above).

The shot's cooldown is the weapon's cost cooldown; a stock weapon has
none, so its period (`UnitWeaponPeriod / 16`): a Marine fires at most
every 0.86 s, by press or aim. Attack speed buffs did not change
`UnitWeaponPeriod` (Kerrigan with `ATTACKSPEED`: 16 loops, run
`combat/20261210-080921`).

[tested] `squad/20261210-085752`: a press fires one shot (`FireShots` +1)
and hurts the target with Marine B 20 away; the ring reads 610, 360, 110
ms at 0.25, 0.5, 0.75 s, the time left; a press on cooldown fires nothing;
an out of range press fires nothing and starts no ring; B's ring stays 0.

Attack auto / single is the attack button's autocast for the hero and the
member (R-SQUAD-14, `systems/combat/combat_fsm`): a right click on the button
toggles autocast; `gt_AttackAutoCast` sets `SCOBAAttackSingle` to the
opposite. `gf_AttackSingleSet` sets the autocast back, so the script's own
switches stay in step. Control applies the member's autocast state (off at
first: Attack single). `AutoCastFilters` exclude every target: the engine
never casts the button. The Kerrigan and Tosh cards have no auto/single
button; slot 3 is empty. Chase Stand is kept on a driven member
(`gt_StandBehaviorChange` undoes it only on other regular units).

### 5.1 Hotkeys off W, A, S, D (R-SQUAD-18)

`scripts/mapgen/wasd_hotkeys.py`. `make wasd-hotkeys` reads the stock
`gamehotkeys.txt` of every dependency layer (extracted into
`$SC2RES/extract` by `make game-res ARGS="extract gamehotkeys.txt --out
$SC2RES/extract"`), the map's `GameHotkeys.txt`, each button's hotkey name
(`Hotkey` field, else `HotkeyAlias`, else its id) and every unit card
(inheritance as `card_buttons`). It writes `scripts/data/wasd_hotkeys.json`:
each hotkey name on W, A, S or D that sits on a card gets the first of
Q, E, C, F, V that no other button uses on any of its cards. `Attack`,
`AcquireMove`, `AttackBuilding` and `Stop` keep theirs. A name with no free
key takes the line-up key on the fewest of its cards; `clashes` lists those
units (7, all stock units: SuperWarpGate, Starport, NovaHero, SS_Leviathan,
HugeSwarmQueen, SwarmQueenEgg, TwilightCouncil). The build
(`apply_wasd_hotkeys`) writes the plan into every `GameHotkeys.txt` of the
built map; `check` (`mapbuild/validate.py`) fails a file without it. Host tests:
`test_wasd_hotkeys.py`. Whether a key press fires the button is an
operator check.

The map's own keys (`enUS.SC2Data/LocalizedData/GameHotkeys.txt`): hero
rows Q E C F V (R moved to C), ultimates T (were C), Kerrigan's Apocalypse
(`K5Leviathan`) X (was stock D). R has no hero key.

## 6. Portraits and dialogs

`gf_SquadPortraitsCreate`: a vertical line of 6 portrait **buttons** at the
left edge, just above the minimap: `c_anchorBottomLeft`, x `c_SQP_MARGIN =
10`, y `c_SQP_ABOVE_MAP = 324` (map top 312 + frame 6 + gap 6,
`ScobaMinimap.SC2Layout`). Slots are 52 px, step 58. Also the replace
dialog (6 member buttons + Unlock + Cancel), the kick dialog (8 + Cancel)
and the locked-seat confirm dialog (Unlock + Cancel). Each slot has three
layers, in render order: a dark backing (`white.dds`, 514), the button with
its default border and hover (515), then the icon or the "+" (516). The
icon is never the button face. Only the backgrounds are almost transparent
(operator 2026-12-06): the backing at 90 % by `DialogControlFadeTransparency`;
the button, the "+" and the icon stay solid. A colour alpha drew the
backing solid black. No native reads the transparency back: the look is an
operator check.
`gf_SquadPortraitsApply` refreshes each slot each 0.1 s tick: a member shows
its unit icon; a dead member its icon dimmed; an empty unlocked seat shows
only the backing and the button (hover only); a locked seat shows a dim "+"
made of two white bars and the next price in its tooltip. Click on a member
targets it (`gf_UnitTargetSet`); Ctrl+click controls it; a dead member's
click revives it; a locked seat's click opens the confirm dialog
(`gf_SquadBuyAsk`, ask 3). Unlock calls `gf_SquadBuyConfirm`, which pays
through `gf_SquadBuySeat` and opens the next seat in order. Cancel changes
nothing.

## 7. Member progression (R-SQUAD-5/6)

`systems/squad/squad_level.galaxy`. Per seat: `gv_squadLevel/Xp/Type/Pos/Dead`,
counters `gv_squadLevelUps/Deaths/Revives`.

- Build direction: `gf_SquadBuild(type, stat)` returns stat points per level
  for the five hero stats (life, life regen, energy, energy regen, speed).
  Infantry favour life/speed, support energy, workers speed, siege life, air
  energy/speed; any other type is balanced (1 each). Pre-defined; no random.
- `gf_SquadApplyStats` writes each stat as base normal + base × level ×
  build × `c_STAT_PERCENT_STEP` / 100, via `gf_HeroStatProp`. Speed is a
  property here; the hero's buff stacks stay the hero's.
- XP: `gf_SquadDeathXp(p, xp)` (hooked in `gt_DeathAward_Func`) gives each
  living member `xp × c_SQUAD_XP_SHARE` (0.5). `gf_SquadMemberXp` levels on
  the hero's curve `gf_XpLevelCost`.
- Death: `gt_SquadDeath` (UnitDied) marks a hired victim's seat dead and
  records its type and position; the seat record survives.
- Revive: `gf_SquadRevive(p, slot)` pays `gf_SquadReviveMin/Gas(level)`
  (50/10 × level), rebuilds the unit at the recorded position, restores its
  stats, clears dead. A dead portrait's click revives it; the tooltip shows
  the cost. Refuses a living or empty seat, or when poor.

## 8. Harness and remaining work

The in-game profile `squad` (`scripts/testkit/galaxy/squad/squad.galaxy`,
`scripts/testkit/profiles/squad.py`, bank `SCOBASQUAD`) runs unit-style
scenarios for join, replace, seat buy, kick, control/restore, camera follow,
S-forward, attack, level and revive, asserting engine state and counters.
Run `squad/20261206-160842`: failures 0, including `CamFollowsMember0` and
`SForward`/`SBackward`. The portrait looks (translucent slots, margin,
hover) and the indicator's command-card form are operator checks.

Scenarios `squad_button` (requirement gating, press, ring) and
`squad_card` (driven card, Chase Stand, autocast both ways, no engine cast)
are in `scripts/testkit/galaxy/squad/squad_ui.galaxy`. Which button the engine
draws in a shared slot, and the autocast ring look, are operator checks.

- Member XP from heals (only kill XP shares today).
