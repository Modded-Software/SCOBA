# SPEC-LANE-GATES: lane gates

Implements REQ-LANE-GATES.

## Dirt mask (`scripts/flora/dirt.py`)

- Texture `Zerus1` ("Zerus Dirt Medium"), its slot read from `t3Terrain.xml`.
- `t3TextureMasks`: 64-byte header, 8 layers of 64 x 64 four-bit tiles.
- A map cell is dirt when its mean weight is at least 8 of 15.

## Gates (`scripts/flora/gates.py`)

- Per lane and side: cheapest route spawn -> X region, off-dirt cost x25.
- Gate centre: the middle dirt cell of that route, moved (up to 6 cells) to
  the point farthest from the dirt edge.
- Gate radius: 0.8 x the distance to the dirt edge there.
- Build writes `scripts/app/data/lane_gates.galaxy` (`gv_gateAt[side][lane]`,
  `gv_gateRadius[side][lane]`; side 0 Zerg, 1 Terran; lane 1 center,
  2 bottom, 3 top). `src/` holds an empty table (radius 0 = no gate).
- Build fails if any point in a gate is off the dirt or the table differs.

## Orders (`scripts/app/systems/lanegates.galaxy`)

- Spawn (`spawns.galaxy`): each unit attack-moves to a random point in its
  side's gate, then (queued) a random point in its X region.
- X region (`camera.galaxy` X triggers): attack-move to a random point in the
  enemy side's gate, then a random point in the enemy spawn region. The
  side is `gf_RosterTerranPlayer(owner)`, by the roster lane (REQ-ROSTER
  R-ROSTER-9): an empty seat has no race.
- Random gate point: uniform over the circle area.
- `gf_GateSendGroup` and `gf_GateFromX` skip wave Medics.
- `gf_GateFromX` also skips `gf_GateControlled`: a hero (`gf_UnitIsHero`)
  or any player's `gv_tPSUNIT` (REQ-LANE-GATES 5). Without that skip the
  X Center edge near the operator's stuck marks (SCOBAMARKS mark 1:
  114.81;106.57, heading 21; the region's edge passes through it) gives
  the walking hero an attack-move back to the spawn on each entry.
- Test group `jitter` (`galaxy/combat/combat_jitter.galaxy`,
  `profiles/combat_parts/combat_jitter.py`): the strafe step and plain
  engine moves along the marked line, every loop banked; 0 back steps and
  no hero attack order on all three walks, ~9.2 along in 3 s; a wave
  Marine on the same line still takes the gate order (21 loops with it).
- Operator check: no stall with the hero alive at the spot; the 5 `stuck`
  entries are 4 deaths and one Mind Blast cast freed after its 1 s finish.

## Wave Medics (`scripts/app/systems/wave_medic.galaxy`, REQ-LANE-GATES 4)

- Unified AI (operator 2026-12-17): every `Medic` of a played seat, map-wide
  within 200 of `gf_BaseAiCentre`, is stepped. Start, drop, wave, Barracks
  and hired Medics alike. A stunned or hidden Medic is skipped; a hired one
  is skipped and leaves the wave test list. `gf_TerranLaneWave` still puts
  its 1 Medic on `gv_waveMedics` (`gf_WaveMedicAdd`) for the lane test.
- A tick every `c_WAVE_MEDIC_TICK` 0.5 game seconds runs setup.
  `c_MEDIC_SLOTS` 64 slots hold the unit, target, anchor and patrol state.
- Friend: same owner, ground, alive, visible; no structure, air,
  missile or Medic. Enemy (`gf_WaveMedicEnemies`): not allied to the owner,
  ground, alive, visible; no structure, air, missile or Medic.
- Target: a biological non-Medic friend with life below
  `c_MEDIC_HURT_FULL` 99.5 within `c_MEDIC_SEEK` 32 of the Medic, and within
  32 of the anchor when one exists. Healthy units are never targets. Score
  is missing life plus bonuses below 50 % and 25 % life, minus 0.25 per unit
  of distance, plus 12 for the current target. The most recent reservations
  claim a target for its Medic; other Medics skip it. The Medic needs energy
  above 0. Different Medics take different hurt units.
- Hurt target: within `c_WAVE_MEDIC_HEAL_RANGE` 4 of the friend and at least
  `c_WAVE_MEDIC_SAFE` 6.5 from the nearest enemy, the Medic issues one
  explicit `MedivacHeal` on it. Otherwise it moves to a spot
  `c_WAVE_MEDIC_TRAIL` 2.5 from the friend, on the far side from the nearest
  enemy within `c_WAVE_MEDIC_THREAT_SEEK` 14
  (`AngleBetweenPoints(enemy, friend)`). With no enemy near, the Medic's own
  side of the friend; within 2.5 already it stays. An enemy closer than 6.5
  to the spot pushes it back in 0.5 steps to `c_MEDIC_BACK_MAX` 3.5, still
  in heal range (Marine weapon range 5, Marauder 6, Roach 4, Queen 5). An
  impassable spot falls back to the friend's position. A move already going
  to the same spot within `c_WAVE_MEDIC_SLACK` 1.5 is kept; arrival stops.
- No hurt target: the anchor is the bound hero for a non-wave Medic when it
  is valid, alive and visible; otherwise the nearest friend within 32, kept
  while within `c_MEDIC_ANCHOR_KEEP` 40. The Medic patrols a passable spot
  `c_MEDIC_PATROL_RADIUS` 8 around the anchor, changing waypoint every
  `c_MEDIC_PATROL_PERIOD` 5 seconds, on arrival, or when the anchor moved
  over `c_MEDIC_ANCHOR_MOVE` 6. Angles turn 90 degrees; a spot within 14 of
  an enemy is passed over for one at least 6.5 away. This shifts the 32 reach
  over time.
- No anchor: a move to the center of its lane's spawn region
  (`gv_sPAWNLOCATIONS[gf_RosterLaneOf(owner)]`). It goes home once and then
  holds. No lane order is given.
- Heal: the stock ability `MedivacHeal`, in the Medic's stock slot 3 and
  button 6 (UnitData `Medic`). Stock
  values (liberty.sc2mod): 9 life a second for 0.33 energy a life,
  autocast on, autocast range 6, biological own and allied units. It
  has range 4, a 15 degree facing
  arc, and air units as valid targets. The map does not override it.
- Why not a Medic heal of its own: Void Story, the map's dependency, adds
  the validator `DisableMedicHealing` to the stock `heal`. A copy of
  `heal` (`SCOBAWaveHeal`), with a copied effect or with the `MedivacHeal`
  effect, took the order and healed nothing (two runs). The stock `MedivacHeal` on a Medivac healed (168 to 432 life). The map's `heal` stays the hero
  skill (R-PROG-85, no autocast); the Medic used it before and never
  healed (run `healAuto=False`).
- Every `Medic` has it: wave, start and Barracks Medics alike.
- Animation: the stock Medic actor plays `Spell` on `Abil.heal` only. The
  map's `Medic` actor (ActorData) plays it on
  `Abil.MedivacHeal.SourceChannelStart` and clears it on `...Stop`. How it looks is an operator
  check.
- Counters for tests: `gv_waveMedicOrders`, `gv_waveMedicHome`,
  `gv_waveMedicHurt`, `gv_waveMedicBacks` (follows placed behind a friend
  relative to an enemy), `gv_waveMedicLastFriend`, `gv_medicHealOrders`,
  `gv_medicPatrolMoves`, `gv_medicTargetSwitches`.
- In game: `herodrop` group `medic` scenarios `medic_back` (farther from the
  enemy than its friend), `medic_avoid` (keeps ≥ 6.5 from the enemy, still
  heals), `medic_spread` (two Medics, two hurt Marines, distinct targets,
  both healed), `medic_far` (hurt past 10 beats a whole one beside it),
  `medic_leash` (hurt at 40 from the anchor is not chased), `medic_start`
  (the start Medic heals instead of only following the hero), plus lane,
  follow, cast, hurt, alone. Harness `herodrop_medic.galaxy` and
  `herodrop_medic_ai.galaxy`. Run `20261217-155040` passed with
  `failures: 0`; host tests passed 54 tests.

## Idle orders (`scripts/app/systems/idle/idle_orders.galaxy`, REQ-LANE-GATES 6)

- A tick every `c_IDLE_ORDERS_TICK` 1.0 game second loops the six seats
  (`gf_RosterSeat(lane)`) and scans each player's living ground combat units
  map-wide (`c_IDLE_ORDERS_SCAN` 200 from `gf_BaseAiCentre`), no structure,
  air, missile, dead or hidden.
- Skipped (own behavior): `gf_GateControlled` (hero / controlled),
  `gf_WaveMedicIs`, `gf_AirCreepIs`, `gf_BaseAiUnitIsAi`, `gf_HireIsHired`,
  `gf_SquadHired`, `gf_SquadInList`.
- Only an idle unit (`UnitOrderCount == 0`) is ordered: `gf_GateFromX(unit,
  gf_RosterLaneOf(owner))`, the lane advance toward the enemy. A unit with an
  order keeps it.
- Counters for tests: `gv_idleOrders` (advances given), `gv_idleScanned`.
- In game: `herodrop` group `idle` (`herodrop_idle.galaxy`): `idle_advance`
  (a direct step and the real periodic tick each order an idle Marine),
  `idle_skip` (a busy Marine keeps its move; an idle wave Medic, a benched
  squad Marine and the hidden hero take no order).
