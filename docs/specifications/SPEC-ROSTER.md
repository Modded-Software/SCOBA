# SPEC-ROSTER: Player Roster and Multiplayer Seats


**Requirements:** docs/requirements/REQ-ROSTER.md

## 1. Requirement state

States: `[planned]` = not built; `[built]` = code exists, no test passed;
`[tested]` = an in-game or build check passed in a named run;
`[operator]` = only a person can judge it.

| ID | State | Backed by |
| --- | --- | --- |
| R-ROSTER-1 | [build] | `player_slots.check_script`: `gf_RosterOwner` matches `player_slots.LANES` (validator, `test_player_slots`). Owner numbers outside the table and a non-zero default return fail the check (`test_script_owner_outside_table`) |
| R-ROSTER-2 | [tested] | `rs_table`: players 9..14 type 2, race, status 1, lane, owner |
| R-ROSTER-3 | [build] [operator] | `player_slots.check` of MapInfo and Attributes in the validator; the lobby itself: AC-ROSTER-1 |
| R-ROSTER-4 | [tested] | `rs_table`: `inBad` 0, `crossBad` 0 (passive and vision, both ways, 7 x 7 pairs) |
| R-ROSTER-5 | [tested] | `rs_seats`: seat 1 hero and wallet; seats 2..6 no hero, no wallet, no pod; every lane's wave made and ordered. Base AI per owner: `baseai` |
| R-ROSTER-6 | [tested] | `drop_seat2`: seat 2 death, pod, fresh return owned by 2; seat 1 hero same, alive, free of the hold, yaw unchanged |
| R-ROSTER-7 | [built] | the touchdown facing is `c_DROP_YAW` instead of the camera yaw. No build check yet |
| R-ROSTER-9 | [tested] | `rs_gate`: seats 1, 2, 3 and 5 head for the enemy spawn past the X, including seats 2 and 3 with race `''` |
| R-ROSTER-8 | [tested] | `drop_leave`: `gf_RosterLeave(2)` mid-fall: pod gone, hold off, no pending drop, no played seat, no landing. The engine leave event: operator (AC-ROSTER-1) |

## 2. Facts

| ID | Fact | Source |
| --- | --- | --- |
| F1 | Source MapInfo: players 1 and 4 user; 2, 3, 5, 6, 7, 8 computer; 9 to 14 neutral; 15 hostile. The build makes 9 and 10 computer. | `slots_probe.py` |
| F2 | Source Attributes (controller 500): slots 0, 1, 7, 8 `Open`; slots 2 to 6 `Comp`, locked. | `Attributes` |
| F3 | Waves are made for the seat player (lane N: player N) instead of the base owner. | `systems/spawns.galaxy` |
| F4 | The map places `Tosh` for player 1 and `Kerrigan` for player 4. | `Objects` |
| F5 | An empty seat has `PlayerRace` `''` (seats 2, 3: type 0, status 0). Side by race sent their units back from the X to their own spawn. | `rs_gate` |

## 3. Design

### 3.1 Table (`core/roster.galaxy`)

| Lane | Seat | Team | Base owner | Human seat | Seat hero |
| --- | --- | --- | --- | --- | --- |
| 1 | 1 | Terran | 9 | yes | `ToshSCOBA` |
| 2 | 2 | Terran | 11 | yes | `ToshSCOBA` |
| 3 | 3 | Terran | 12 | yes | `ToshSCOBA` |
| 4 | 4 | Zerg | 10 | no | none |
| 5 | 5 | Zerg | 13 | no | none |
| 6 | 6 | Zerg | 14 | no | none |

- `gf_RosterOwner(lane)`, `gf_RosterSeat(lane)`, `gf_RosterTerran(lane)`,
  `gf_RosterHumanSeat(lane)`, `gf_RosterHeroType(lane)`,
  `gf_RosterLaneOf(player)` (a seat or a base owner), `gf_RosterIsOwner(player)`,
  `gf_RosterTerranPlayer(player)` (side by lane; corners 7, 8 by race;
  used by the X orders and the intro seed, R-ROSTER-9).
- `gv_rosterPlayed[p]`: set at map init for a human seat with
  `PlayerType` user and `PlayerStatus` active. Tests set it with
  `gf_RosterPlay(p, on)`.
- `gv_rosterHero[p]`: the seat hero. The active hero stays
  `gv_tPSUNIT[p]`.
- The base AI, waves, wallet, hire, medic and alliances call the table.

### 3.2 Build (`scripts/mapgen/player_slots.py`)

- Base owners 9, 11, 12 Terran, 10, 13, 14 Zerg: computer, race set, lobby
  `Comp` locked.
- Seats 1 to 3: user, Terran, lobby `Open`. Seats 4 to 6: computer, Zerg,
  lobby `Comp` locked.
- The check fails the build on any other state.

### 3.3 Seat hero

- Seat 1: the placed `Tosh` is replaced by `ToshSCOBA` (as now). Seats 2
  and 3: `ToshSCOBA` created at the lane spawn when played.
- Player 1 keeps the developer bodies (Alt+2 Kerrigan; Alt+3 SCV and Alt+4
  Viking, stock squad units without a seat, SPEC-BASE-AI 4.8) and the
  switch keys; `gv_heroActive` is player 1's switch state.
- An unplayed seat: no hero, no pod, no wallet, no intro.

### 3.4 Per-seat modules

| Module | Job |
| --- | --- |
| `systems/hero_drop` | Per seat: one death trigger for all played seats (`gf_UnitIsHero`); the wave calls `gf_HeroDropGo(p, podA, podB)`; the drop sequence per seat (SPEC-HERO-DROP 3a): scene, zoom, pod, its clock and its camera shot, touchdown. Fixed yaw `c_DROP_YAW`. |
| `systems/hero_return` | Touchdown: a fresh hero unit of the dead hero's type at the pod; current stat values (`c_unitPropCurrent`) carried, its player's skills put on (`gf_SkillsApply`); the dead unit removed; `gf_HeroBindPlayer(p, unit)`. No `UnitRevive`. |
| `core/input_hold`, `systems/scene` | `gv_inputHeld[p]`, written only by the scene (`gf_SceneEnter`, `gf_SceneLeave`). Every gated trigger checks `gf_InputHeld(player)` first; no trigger is disabled. The walk (move keys, `gt_AimMoveTick`) checks `gf_InputMoveHeld`, the scene hold only, so it goes on under the radial menu (REQ-RADIAL-MENU R-RAD-9). `scripts/input_gate_check.py` enforces both. |
| camera guards | No separate owner module. The writers read the seat's own state: `camera_refollow` (intro, pending, pod), `camera_dof` (intro, pod), `camera` clamp (pod), all `[p]`. |
| `systems/intro`, `intro_flow` | State, prompt, countdown, shot per seat; Space per seat (`EventPlayer`). Scenery (seed units, prompt dialog) once for the game. |

### 3.5 Leave

`gt_RosterLeave` (player leaves): `gf_RosterLeave(p)` ends the drop,
releases the input, ends the intro, removes the pod.

## 4. Tests

| Profile | Scenario | Asserts | Negative case |
| --- | --- | --- | --- |
| `roster` | `table` | Owners 9..14 computer with race; alliances per team | No cross-team ally |
| `roster` | `gate` | Seats 1, 2, 3 Marine and seat 5 Zergling move into their X; the X trigger's last order targets the enemy spawn (raw race, orders, position) | Own spawn, or no order past the X in 90 s |
| `roster` | `seats` | Seat 1 hero valid; waves of seats 2, 3 created and ordered | Seats 2, 3: no hero, no pod, wallet 0 |
| `herodrop` | `drop_seat2` | Seat 2 played by the harness: death, wave, pod, return | Seat 1 input, camera owner, hero unchanged |
| `herodrop` | `drop_twice` | Three deaths by enemy damage, three fresh returns, type and life max kept | Old unit gone; no removal after a later death |
| `intro` | `seats` | Seat 2 intro: deploy, fall, touchdown, hold off | Seat 1 stays in LOOP, prompt, music, held, no pod |
| `herodrop` | `drop_leave` | `gf_RosterLeave(2)` mid-fall: pod gone, hold off | No return later |

Two clients and the lobby are operator checks (AC-ROSTER-1, 2).

## 5. Files

| File | Role |
| --- | --- |
| `scripts/app/core/roster.galaxy` | Table, played seats |
| `scripts/mapgen/player_slots.py` | Player records, lobby |
| `scripts/app/systems/hero_drop.galaxy`, `hero_return.galaxy` | Drop and fresh return |
| `scripts/app/core/input_hold.galaxy` | Per-seat hold |
| `scripts/app/systems/roster.galaxy` | Leave |
| `scripts/app/systems/intro.galaxy`, `intro_flow.galaxy` | Per-seat intro |

## 6. Known limits

- Skills are per seat since (SPEC-PROGRESSION 9, R-PROG-60 to
  63): what a seat learned and can pick. `gv_abilitiesButtons` (what a skill
  is) and the dialog ids stay one table for all players. Not run in a game.
- Two seats run the intro on one client in the `intro` `seats` test only; real network sync is untested (operator).
- `gv_heroActive`, `gv_heroTosh`, `gv_heroKerrigan` are player 1's
  developer switch state.
