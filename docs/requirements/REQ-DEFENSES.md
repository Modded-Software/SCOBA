# REQ-DEFENSES: Map Defenses and Stock Zerg Units


**Status:** Requirements stated by the operator; the wording
here is the agent's.

## 1. Scope

The Queen, the Infestor, the Spine Crawler and the Spore Crawler are stock
(the Infestor takes the unit scale, R-DEF-05). The campaign defenses stand
at the crawler places: the Sunken Colony (ground) and the Spore Cannon
(air).

Map overrides kept (operator): the Queen's Radius, Push, Speed, scale and
footfall; the Infestor's death time scale.

## 2. Requirements

| ID | Requirement |
|---|---|
| R-DEF-01 | Every placed Spine Crawler MUST be a Sunken Colony and every placed Spore Crawler a Spore Cannon, at the same id, position, rotation and owner (12 and 14 on the map). No crawler is left placed. |
| R-DEF-02 | Sunken Colony: life 2000; ground targets only; range 7 (stock); a hit of 50 every 1.2 s. |
| R-DEF-03 | Spore Cannon: life 2000; air targets only; range 128; one shot every 4 s that hits with the stock Spore Crawler damage (`SporeCrawlerU`). |
| R-DEF-04 | The Spore Cannon fires the Spore Crawler shot (missile `SporeCrawlerAttackMissile`, impact `SporeCrawlerAttackImpact`), both drawn 8x. The cannon is drawn at stock scale with its stock footprint. |
| R-DEF-05 | Queen, Spine Crawler and Spore Crawler MUST have their stock values: Queen weapons AcidSpines, Talons, TalonsMissile; Spine Crawler life 300, ImpalerTentacle range 7, period 1.85; Spore Crawler life 400, AcidSpew range 7, period 0.8608. The Infestor and the burrowed Infestor MUST take the unit scale: stock life (90), energy (200), cost (100 minerals, 150 vespene) and supply (2) times 2 (R-USC-40 to 43). |
| R-DEF-07 | The Auto Turret, Perdition Turret, Sunken Colony and Spore Cannon MUST have armor 12, 20, 8, 4 and cost 1000, 1500, 750, 1000 minerals, 0 gas. |
| R-DEF-08 | Every destroyed enemy turret or lane defense MUST award 100 minerals and 100 gas. The set: `AutoTurret`, `PerditionTurret`, `KorhalPalaceTurret`, `MissileTurret`, `SunkenColony`, `SporeCannon`, `SpineCrawler`, `SporeCrawler`. The seat whose unit landed the killing shot is paid, hero or not; an allied or own victim pays nothing. The award replaces the cost share for these types and shows as the bounty floater. |
| R-DEF-09 | The Auto Turret weapon range MUST be 18, 3x the stock 6, as the unit scale profile gives the map's other structures (R-USC-31); its scan range 18 and sight 19 (operator 2026-12-16). |
| R-DEF-10 | The Perdition Turret flamethrower MUST be 2x: range and scan 8 (stock 4); the damage line 2x long and wide (14 searches, x ±1, y −1 to −7, radius 1.2); the flames model 2x (scale 1.2, 7, 1.3); the burrowed turret rises for an enemy within 8; sight 9 (operator 2026-12-16). |

## 3. Implementation

- `UnitData.xml`: `SunkenColony` and `SporeCannon` life 2000.
- `UnitData.xml` (R-DEF-07): `AutoTurret` armor 12 cost 1000/0,
  `PerditionTurret` armor 20 cost 1500/0, `SunkenColony` armor 8 cost 750/0,
  `SporeCannon` armor 4 cost 1000/0.
- `systems/progress/wallet.galaxy` (R-DEF-08): `gf_DefenseBountyType`,
  `gf_DefenseKillPlayer` and the flat `c_DEFENSE_BOUNTY` in `gf_BountyPay`.
- `WeaponData.xml`: `SunkenColony` period 1.2. `SporeCannon`: filters
  `Air,Visible`, range 128, period 4, effect `SporeCrawler` (the stock
  crawler shot) and stay visible. Both weapons are used only by their own unit,
  so they are tuned in place.
- `EffectData.xml`: `SunkenColonyDamage` 50.
- R-DEF-09: `WeaponData.xml` `AutoTurret` range and `MinScanRange` 18;
  `UnitData.xml` sight 19.
- R-DEF-10: `WeaponData.xml` `PerditionTurretFlamethrower` range and
  `MinScanRange` 8; `EffectData.xml`
  `PerditionTurretFlameThrowerCreatePersistent` offsets and
  `PerditionTurretFlameThrowerSearchArea` radius 1.2; `ModelData.xml`
  `PerditionTurretAttackLaunch` (the flames, `FirebatFireSprite`) scale;
  `AbilData.xml` `PerditionTurretUnburrow` autocast range 8;
  `UnitData.xml` sight 9.
- The stock cannon missile is cinematic: mover `SporeCannon` is one `Throw`
  phase straight up, and behavior `SporeCannonMissile` kills it after 5 s.
  It reaches no target. The cannon fires the crawler shot.
- `ActorData.xml` `SporeCrawlerAttackMissile` and `ModelData.xml`
  `SporeCrawlerAttackImpact`: 8x. Shared with the stock Spore Crawler; none
  is placed.
- The shot's death (the impact model) plays 2x slower: `SporeCrawlerAttack` spawns it in its own actor
  `SCOBASporeShotImpact` (a copy of `GenericAttackModel` with
  `AnimSetTimeScaleGlobal 0.5`). Implemented and unverified: the speed is an
  operator check.
- `Objects`, `Preload.xml`: the unit types are the Sunken Colony and the
  Spore Cannon.
- Spores are out of unit scale (REQ-SCALED-FOOTPRINTS section 1).
- Hit volumes and camera heights are measured on a staged map
  (`make map-stage`, then `make measure-hit-volumes ARGS="--map..."`).

## 4. State

Profile `defenses` (`scripts/testkit/profiles/defenses/spec.py`,
`scripts/testkit/galaxy/defenses.galaxy`), groups `stats`, `sunken`,
`spore`, `turrets`; `placed` always runs. Host test:
`scripts/testkit/tests/harness/test_defenses_profile.py`.

| ID | State | Evidence |
|---|---|---|
| R-DEF-01 | verified | 12 Sunken Colonies and 14 Spore Cannons of player 8; 0 Spine and 0 Spore Crawlers. Positions are unchanged in `Objects` (diff) and never read in game |
| R-DEF-02 | verified | life max 2000; Marine at 5: 7 hits of 50 in 9 s, median gap 1219 ms; Mutalisk at 5: 0 hits |
| R-DEF-03 | verified | life max 2000; range 128. Crawler shot, `spore`: Mutalisk at 20: 4 hits of 45 (15 + 30 Biological) in 14 s, median gap 4063 ms; at 5: 3 hits; Marine at 5: 0 hits |
| R-DEF-04 | partly | actor scale 1, footprint `Footprint3x3Contour` verified; the 8x shot look and sound: operator |
| R-DEF-05 | verified | every value read from the engine equals stock; periods read from the catalog |
| R-DEF-07 | verified | `defenses` `stats`: engine armor 12/20/8/4 and catalog cost 1000/1500/750/1000 minerals, 0 gas, for AutoTurret, PerditionTurret, SunkenColony, SporeCannon |
| R-DEF-08 | verified | `progress` `bounty`: a hero kill of each of the eight types pays 100/100 with the floater; a Marine's kill pays too; a Supply Depot keeps the 30/0 share; an allied turret pays nothing |
| R-DEF-09 | verified | `stats` 20261216-233339: range 1800/100. `turrets` 20261216-233019: a stunned Marine at 15 takes 6 hits in 6 s; at 22 none, life unchanged |
| R-DEF-10 | partly | `stats` 20261216-233339: range 800/100. `turrets` 20261216-233019: Marine at 7: 5 hits; at 11: none. Burrowed: rises at 7 (7 hits), stays down at 11 (0 hits). Raw data: flames 1.2,7,1.3, last offset -1,-7, radius 1.2, unburrow 8. The flames' look: operator |

Engine notes from the probes:

- `UnitWeaponPeriod` returns game loops: 16 times the data period for all
  four weapons. The test reads the catalog `Period`
  and proves the timing by hit gaps.
- With range 128 a placed cannon shoots any visible enemy air unit on the
  map: in the `spore` ground case it targeted a `MengskBC` 115 away (raw,
  3 launches, 0 impacts in 9 s). Not asserted.

## 5. Operator checks

- The Spore Cannon shot: the missile rises, turns and lands on the target;
  its launch sound plays.
- The Sunken Colony attack looks and sounds right.
- Spore Cannon and Sunken Colony sit right on the ground at stock scale.
- Whether the cannons should shoot the sky-duel Battlecruisers (range 128).
- The Perdition Turret flames at 2x reach the 2x damage line (R-DEF-10).
