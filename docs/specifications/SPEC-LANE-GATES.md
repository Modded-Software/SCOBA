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
  or any player's `gv_tPSUNIT` (REQ-LANE-GATES 5, operator 2026-12-10).
  Before that, the X Center edge near the operator's stuck marks
  (SCOBAMARKS mark 1: 114.81;106.57, heading 21; the region's edge passes
  through it) gave the walking hero an attack-move back to the spawn on
  each entry. The move log shows 0.19 forward, 0.17 back, every loop,
  travel 1.54 in the stuck window, so the recorder saw no stall. Test,
  group `jitter` (`galaxy/combat/combat_jitter.galaxy`,
  `profiles/combat_parts/combat_jitter.py`): the strafe step and plain
  engine moves along the marked line, every loop banked. Run
  `combat/20261210-134831` (before fix, engine moves): 37 back steps,
  −4.8 along; the gate order (attack to the spawn side) at the region
  edge. Run `combat/20261210-135153` (stamp `648c1f7e38ce-cdfdb5333c786d03`,
  failures: 0): 0 back steps and no hero attack order on all three walks,
  ~9.2 along in 3 s; a wave Marine on the same line still takes the gate
  order (21 loops with it). Operator session on the same build
  (SCOBAMOVELOG of 2026-12-10 13:46): no stall with the hero alive at the
  spot; the 5 `stuck` entries are 4 deaths and one Mind Blast cast freed
  after its 1 s finish. Operator could not reproduce the stuck walk.

## Wave Medics (`scripts/app/systems/wave_medic.galaxy`, REQ-LANE-GATES 4)

- `gf_TerranLaneWave` puts its 1 Medic on `gv_waveMedics`
  (`gf_WaveMedicAdd`), before the lane order (operator 2026-12-10, was 2).
  The start Medic is not on it.
- A tick every 0.5 game seconds steps each listed Medic. A dead or hired
  Medic leaves the list.
- A Medic whose current order is neither attack nor move is left alone, so
  a Heal in progress goes on. A heal whose target is farther than 4 (its
  range) is not kept: the Medic held such an order and stood still (run
  20261210-033930).
- Friend: same owner, ground, alive, visible; no structure, air,
  missile or Medic. Enemy (`gf_WaveMedicEnemies`): not allied to the owner,
  ground, alive, visible; no structure, air, missile or Medic.
- Target: the most hurt friend within 10 that no other Medic has claimed
  this tick; else the nearest unclaimed friend within 16. `gf_WaveMedicTickAll`
  builds a claim group, pre-claiming the targets of Medics already healing,
  so different Medics take different hurt units (operator 2026-12-10).
- The Medic goes to a spot `c_WAVE_MEDIC_TRAIL` 2.5 from the friend, on the
  far side from the nearest enemy within `c_WAVE_MEDIC_THREAT_SEEK` 14
  (`AngleBetweenPoints(enemy, friend)`). With no enemy near, the Medic's own
  side of the friend, as before; within 2.5 already it stands still. An enemy
  closer than `c_WAVE_MEDIC_SAFE` 6.5 to the spot pushes it farther back, up
  to `c_WAVE_MEDIC_SAFE_PUSH` 4 more, so it stays out of weapon range (Marine
  5, Marauder 6, Roach 4, Queen 5). It keeps healing at range, never flees
  home while a friend is near (operator 2026-12-10). A plain move while the
  friend is farther than 4, so the autocast cannot stop it short; an
  attack-move within 4, so it heals. A moving wave walks away from it, so the
  Medic trails the wave. An impassable spot falls back to the friend's own
  position. An idle Medic within `c_WAVE_MEDIC_SLACK` 1.5 of the spot gets no
  order.
- Heal: the stock ability `MedivacHeal`, in the Medic's stock slot 3 and
  button 6 (UnitData `Medic`; operator 2026-12-10). Stock
  values (liberty.sc2mod): 9 life a second for 0.33 energy a life,
  autocast on, autocast range 6, biological own and allied units. It
  differs from the old Medic heal: range 4 (not 2), a 15 degree facing
  arc, and air units are valid targets. The map does not override it.
- Why not a Medic heal of its own: Void Story, the map's dependency, adds
  the validator `DisableMedicHealing` to the stock `heal`. A copy of
  `heal` (`SCOBAWaveHeal`), with a copied effect or with the `MedivacHeal`
  effect, took the order and healed nothing (runs 20261210-030750,
  031546, 032913). The stock `MedivacHeal` on a Medivac healed (run
  20261210-032913, 168 to 432 life). The map's `heal` stays the hero
  skill (R-PROG-85, no autocast); the Medic used it before and never
  healed (run 20261209-214737, `healAuto=False`).
- Every `Medic` has it: wave, start and Barracks Medics alike.
- Animation: the stock Medic actor plays `Spell` on `Abil.heal` only. The
  map's `Medic` actor (ActorData) plays it on
  `Abil.MedivacHeal.SourceChannelStart` and clears it on `...Stop`
  (operator 2026-12-10: no heal animation). How it looks is an operator
  check.
- No friend within 16: a move order to the center of its lane's spawn
  region (`gv_sPAWNLOCATIONS[gf_RosterLaneOf(owner)]`).
- Counters for tests: `gv_waveMedicOrders`, `gv_waveMedicHome`,
  `gv_waveMedicHurt`, `gv_waveMedicBacks` (follows placed behind a friend
  relative to an enemy), `gv_waveMedicLastFriend`.
- In game: `herodrop` group `medic` scenarios `medic_back` (farther from the
  enemy than its friend), `medic_avoid` (keeps ≥ 6.5 from the enemy, still
  heals), `medic_spread` (two Medics, two hurt Marines, distinct targets,
  both healed), plus lane, follow, cast, hurt, alone. Harness
  `herodrop_medic.galaxy` and `herodrop_medic_ai.galaxy`.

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
