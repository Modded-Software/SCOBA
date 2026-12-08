# REQ-DEFENSES: Map Defenses and Stock Zerg Units

**Date:** 2026-12-08
**Status:** Built. Verified by `scripts/playtest.sh defenses`, run
`20261201-142720` (`failures: 0`, no script errors, build stamp
`9bc0d0b8cd37-997441dfce6324ee`). R-DEF-05 changed 2026-12-08 for unit
scale and awaits a new in-game run. Requirements stated by the operator on
2026-12-01; the wording here is the agent's.

## 1. Scope

The map had overrides on the Queen, the Infestor, the Spine Crawler and the
Spore Crawler. The Queen, the Infestor and both crawlers go back to stock
(the Infestor then takes the unit scale, R-DEF-05).
The crawler tune moves to the campaign defenses that now stand where the
crawlers stood: the Sunken Colony (ground) and the Spore Cannon (air). All
other overrides stay.

Kept on purpose (operator): the Queen's Radius, Push, Speed, scale and
footfall; the Infestor's death time scale.

## 2. Requirements

| ID | Requirement |
|---|---|
| R-DEF-01 | Every placed Spine Crawler MUST be a Sunken Colony and every placed Spore Crawler a Spore Cannon, at the same id, position, rotation and owner (12 and 14 on the map). No crawler is left placed. |
| R-DEF-02 | Sunken Colony: life 2000; ground targets only; range 7 (stock); a hit of 50 every 1.2 s. |
| R-DEF-03 | Spore Cannon: life 2000; air targets only; range 128; one shot every 4 s that hits with the stock Spore Crawler damage (`SporeCrawlerU`). |
| R-DEF-04 | The Spore Cannon fires the Spore Crawler shot (missile `SporeCrawlerAttackMissile`, impact `SporeCrawlerAttackImpact`), both drawn 8x (operator 2026-12-01, after the homing cannon missile looked bad). The cannon is drawn at stock scale with its stock footprint. |
| R-DEF-05 | Queen, Spine Crawler and Spore Crawler MUST have their stock values: Queen weapons AcidSpines, Talons, TalonsMissile; Spine Crawler life 300, ImpalerTentacle range 7, period 1.85; Spore Crawler life 400, AcidSpew range 7, period 0.8608. The Infestor and the burrowed Infestor MUST carry no hand value; unit scale multiplies their stock life (90), energy (200), cost (100 minerals, 150 vespene) and supply (2) by 2 (R-USC-40 to 43; operator 2026-12-08). |
| R-DEF-06 | No birth or death animation speed and no 3x death time move to the Sunken Colony or the Spore Cannon. |

## 3. Implementation

- `UnitData.xml`: `SunkenColony` and `SporeCannon` life 2000. The Queen
  WeaponArray, Infestor and crawler blocks are gone.
- `WeaponData.xml`: `SunkenColony` period 1.2. `SporeCannon`: filters
  `Air,Visible`, range 128, period 4, effect `SporeCrawler` (the stock
  crawler shot) and stay visible. Both weapons are used only by their own unit,
  so they are tuned in place.
- `EffectData.xml`: `SunkenColonyDamage` 50.
- The stock cannon missile is cinematic: mover `SporeCannon` is one `Throw`
  phase straight up, and behavior `SporeCannonMissile` kills it after 5 s.
  It never reached a target (run `20261201-141533`: 4 launches, 0
  `SporeCrawlerU` impacts). A homing mover made it hit (run
  `20261201-142720`) but looked bad (operator 2026-12-01). Now the cannon
  fires the crawler shot.
- `ActorData.xml` `SporeCrawlerAttackMissile` and `ModelData.xml`
  `SporeCrawlerAttackImpact`: 8x. Shared with the stock Spore Crawler; none
  is placed.
- The shot's death (the impact model) plays 2x slower (operator
  2026-12-01): `SporeCrawlerAttack` spawns it in its own actor
  `SCOBASporeShotImpact` (a copy of `GenericAttackModel` with
  `AnimSetTimeScaleGlobal 0.5`). Implemented and unverified: the speed is an
  operator check.
- `Objects`, `Preload.xml`: the unit types swapped, nothing else.
- Spores no longer scale (REQ-SCALED-FOOTPRINTS section 1).
- Hit volumes and camera heights measured again on a staged map
  (`make map-stage`, then `make measure-hit-volumes ARGS="--map ..."`).

## 4. State

Profile `defenses` (`scripts/testkit/profiles/defenses/spec.py`,
`scripts/testkit/galaxy/defenses.galaxy`), groups `stats`, `sunken`,
`spore`; `placed` always runs. Host test:
`scripts/testkit/tests/harness/test_defenses_profile.py`.

| ID | State | Evidence (run `20261201-142720`) |
|---|---|---|
| R-DEF-01 | verified | 12 Sunken Colonies and 14 Spore Cannons of player 8; 0 Spine and 0 Spore Crawlers. Positions are unchanged in `Objects` (diff) and never read in game |
| R-DEF-02 | verified | life max 2000; Marine at 5: 7 hits of 50 in 9 s, median gap 1219 ms; Mutalisk at 5: 0 hits |
| R-DEF-03 | verified | life max 2000; range 128. Crawler shot, `spore` run `20261201-150004` (failures 0, stamp `9bc0d0b8cd37-c09ddcea77d67f92`): Mutalisk at 20: 4 hits of 45 (15 + 30 Biological) in 14 s, median gap 4063 ms; at 5: 3 hits; Marine at 5: 0 hits |
| R-DEF-04 | partly | actor scale 1, footprint `Footprint3x3Contour` verified; the 8x shot look and sound: operator |
| R-DEF-05 | verified | every value read from the engine equals stock; periods read from the catalog |
| R-DEF-06 | implemented and unverified | no such line in the data or in `visual_tuning.galaxy` and never read in game |

Engine notes from the probes:

- `UnitWeaponPeriod` returns game loops: 16 times the data period for all
  four weapons (run `20261201-140348`). The test reads the catalog `Period`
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
