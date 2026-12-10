# SPEC-UNIT-SCALE: Unit and Structure Scale Tool

**Date:** 2026-12-07
**Requirements:** [REQ-UNIT-SCALE](../requirements/REQ-UNIT-SCALE.md)
**Status:** In progress. Decisions recorded in REQ section 5
(operator 2026-12-07).

## 1. State

| ID | State | Evidence |
|---|---|---|
| R-USC-1 to 13 | Implemented, unverified in game | Host tests `testkit/tests/test_unitscale_{apply,plan,profile}.py` (22 OK, 2026-12-07); `scripts/playtest.sh build` OK |
| R-USC-14 | Partly implemented: weapon `Range` and `MinScanRange` only | Unit-level acquire fields not yet read |
| R-USC-20, 21 | Implemented, unverified in game: halls, Barracks, Starport (`footprints/hall.py`, `config.MEASURED_UNITS`). Factory: O-USC-11 | Host tests; build OK |
| R-USC-30 to 36 | Implemented, unverified in game; hand tweaks removed from src | Host tests; build OK |
| R-USC-40 to 49 | Implemented, unverified in game; hand values moved to profile floors; the 13 `Death` floors removed 2026-12-08 (F16) | `make unit-scale` plan 2026-12-07; host tests and build: section 5 |

## 2. Findings

| ID | Finding | Source |
|---|---|---|
| F1 | The map depends on Void Story (Campaign) (`DocumentInfo`). Stock = that stack: core, liberty, swarm, void mods, then the six campaign folders. The multiplayer balance mods are outside it. | `src/SCOBA.SC2Map/DocumentInfo`; `hitvolumes/resolve.py` `STACK` |
| F2 | `hitvolumes.resolve` already resolves the stock stack (`STACK`, `GameData`, `Catalog`, `expand`). | `scripts/hitvolumes/resolve.py` |
| F3 | Add-on attach offsets are CUnit fields `AddOnOffsetX` 2.5 and `AddOnOffsetY` -0.5 on six stock entries. Which entries (parent or add-on) is to be read. | liberty `unitdata.xml` lines 489, 1339, 1678, 6583, 6646 |
| F4 | A unit actor time scale (`AnimSetTimeScaleGlobal`) never reaches the death model. Deaths are slowed by a retimed m3 copy (`scripts/mapgen/slow_death_assets.py`: sequence stretch, particles and ribbons retimed). | `ActorData.xml` Goliath comment; `mapgen/slow_death_assets.py` |
| F5 | Hand tweaks the tool replaces (R-USC-36): actor `Scale` on Armory 1.5/1.5/2, Engineering Bay 1.5/1.5/2, Command Center family 3.6/3.6/4.2, Sensor Tower 4/4/8, Supply Depot and lowered 2.5/2.5/3.5, Refinery and Automated Refinery 3; `On UnitBirth AnimSetTimeScaleGlobal 0.5` and `On UnitDeath ... 0.125` on most Terran building actors; footprints on Armory (6x6), Sensor Tower (4x4), Supply Depot (4x4 depot), Refinery (6x6 geyser), the halls (`FootprintSCOBAHall1x1`); `LifeMax` 15000 and `Food` 15 on the Command Center. | `Base.SC2Data/GameData/ActorData.xml`, `UnitData.xml` |
| F6 | Leg footprints exist for the halls only: `scripts/mapgen/footprints/hall.py` measures the model at feet height and writes the footprint; `systems/base/hall_legs.galaxy` blocks the legs. `config.HALL_UNITS`, `HALL_FACING`. | SPEC-SCALED-FOOTPRINTS 5 |
| F7 | Size-dependent generated data: `scripts/data/hit_volumes.json` (+ galaxy), camera heights, `footprint_slices.json`, base sites (R-BASE-31). Each has a freshness check that fails the build when its input changes. | `hitvolumes/fresh.py`, `footprints/measure.py` |
| F9 | `FootprintScobaGeyser6x6Built` and `FootprintScoba6x6CappedGeyser` are shared with Extractor and Automated Extractor. The tool MUST write new footprint ids and never edit a shared one. | `UnitData.xml` 937-963 |
| F8 | The Refinery already matches the POC: 6x6 footprint (2x stock), visual 3 (operator 2026-12-07). | this session |
| F10 | `Mob Multiplayer` cannot pick the roster: campaign units declare it too. The ladder mod's unit ids can. | `mods/voidmulti.sc2mod` `unitdata.xml` |
| F11 | Unit footprints (sieged tank, burrowed units) stay stock and are reported: a scaled one failed the build (`AreaMismatch: footprint FootprintSieged layer Check`). | this session |
| F12 | `SCOBAMutalisk` (`parent="Mutalisk"`) sets Height, Speed, Acceleration, Sight and a weapon; it inherits life, cost, supply and radii, so the tool pins those to stock on it. `SCOBAAirGlaive` uses the `GlaiveWurm` effect chain: that chain stays stock (O-USC-12). | `UnitData.xml` 797; `WeaponData.xml` 97 |
| F13 | Upgrade `EffectArray` items are positional: a child overrides item N of the resolved parent list with `index="N"`. | void `ZergMeleeWeaponsLevel1` |
| F14 | No roster unit has a stock `DeathTime`, so the script tripling (`gf_TripleDeathTime`) never changed them. They are out of its list now (R-USC-46). | stack read, `visual_tuning.galaxy` |
| F15 | Many core weapons and effects are shared with campaign units the map shows, or reached with two factors (`MorphToBroodLord`, `KillRemove`, `MakePrecursor`): they stay stock and are in the report. | `make unit-scale ARGS="--report ..."` |
| F16 | Hand `On UnitDeath AnimSetTimeScaleGlobal` lines on 13 roster actors (0.125: Banshee, Battlecruiser, Hellion, Infestor, Queen, Roach, Thor, Ultralisk, Zergling; 0.5: LurkerMP, SiegeTank, both Vikings) were removed. They never reached the death model (F4), so they are no death floor: on 2026-12-07 a `Death` floor of 8 or 2 per unit made a real 8x slow copy (Roach, Zergling, Queen and others), far too slow. Since 2026-12-08 the death slows by the factor only (Roach, Zergling, Queen, Infestor, Hellion 2; LurkerMP, SiegeTank, Vikings 3; Thor, Ultralisk, Banshee 6; Battlecruiser 12). A `Death` floor is rejected (`BadShape`). The plan fails on a scaled actor that keeps a hand line (`HandDeath`). | `ActorData.xml`, `config.py`, `plan.py`, `test_unitscale_units.py` |
| F17 | Walk pace law, [tested] for the footfall units: the engine plays the walk clip at unit speed / (`WalkAnimMoveSpeed` x actor `Scale` x model `ScaleMax`) clip seconds per game second (`mapgen/unitscale/pace.py`). A model scaled with its speed keeps its stock pace by itself. Until 2026-12-08 the tool also wrote `WalkAnimMoveSpeed` x speed (A10) on 38 actors, and the Battlecruiser had a hand floor 1: every scaled unit walked at stock pace / its factor. Run `crushtest/20261208-174406` (failed): the time between landings of one foot fit the law within 2 % for Goliath, Queen, Ravager, SwarmHostMP, LurkerMP; Thor and Ultralisk landed at most once per foot. Fix: the tool writes no `WalkAnimMoveSpeed`; a floor for it is rejected (`BadShape`). Run `crushtest/20261208-183706` (`foot` group, stamp `363e1b52b209-bb995a26d6e80cd0`, failures: 0): 8 unit types land at the law's pace (+-12 % and one tick), Thor 1.0 s for 0.996 s wanted. Not measured: the other 32 actors that lost the field (no footfall events). The walk clip's own clock cannot be read: `AnimLengthQueryByProps` gave an invalid handle (`crushtest/20261208-183111`). | `unitfields.py`, `config.py`, `pace.py`, `crushtest_pace.py`, `test_crushtest_pace.py` |
| F18 | Two size layers on one wreck (operator 2026-12-10, R-USC-52). The stock death actor `GoliathDeath` has `Inherits BaseModelScale 0` (the live model's scale does not reach it) and, from `UnitDeathModel`, `Inherits Scale 1` (the unit actor's does). The map's hand copy `GoliathDeathSlow` had its own `ScaleMax 0.65`, and the tool set the actor `Scale` 2.15 on 2026-12-09. Live model and death model have the same mesh (2.18 x 2.0 x 2.6 at rest, `make m3-bounds`, stock and HD). Fix: the tool owns the death (`deathcopy.py`). For a death actor with `BaseModelScale 0` that only scaled units use, it writes `Inherits Scale 0` on the actor and the live look's size on the copy (stock live `ScaleMax` x visual: Goliath 1.3975, as `GoliathScaled`); Mitosaurus A/B/C get the same. Every death copy retimes its sound events (stock time x slowdown; 160 lines). The patch key `death` declares the Goliath's 2. The hand `GoliathDeathSlow` (model, `slow_death_assets.py` entry, `DeathArray`, `keep`) is gone; its HD skin was moved to `assets\unitscale\goliathdeathslow2.m3`. Drawn size: operator check. | `deathcopy.py`, `plan.py`, `config.py`, `unit_patches.toml`, `validate_slow_deaths.py`, `test_unitscale_deathcopy.py`, `test_unitpatch.py` |

## 3. Engine assumptions to probe

Each is unconfirmed. A probe records the raw values (AGENTS.md). In-game
runs only on the operator's word (O-USC-6).

| ID | Assumption | Probe |
|---|---|---|
| A1 | The death, wreck and construction models take the unit actor's `Scale`. | Bank the actor scale read in each; operator look |
| A2 | The placement ghost uses the unit actor's model and scale. | Operator look |
| A3 | A building without a footprint can still be placed only on clear ground with a placement-only footprint. | Order a build on blocked ground; bank the result |
| A4 | Add-ons attach at the scaled `AddOnOffsetX/Y`. | Build an add-on; bank its position against the parent |
| A5 | 3x weapon range on a turret also needs the turret and acquire range raised. | Bank the first shot distance |
| A6 | Ground pathing works for unit radius up to about 6 (Thor, Ultralisk). | Order a move through a gap; bank the path end |
| A7 | Sight has no engine cap below the scaled values (BC 12x). | Bank `UnitGetPropertyFixed` sight |
| A8 | The engine takes a supply limit of 300 set by script. | Bank `PlayerGetPropertyInt` supplies limit |
| A9 | A fractional supply cost (Zergling 0.625) is kept. | Bank the used supply after one Zergling |
| A10 | Wrong, replaced by F17 (2026-12-08). It read: scaled speed with scaled `WalkAnimMoveSpeed` keeps the stride matched. It was never measured. | `crushtest foot`, check "feet land at the engine's walk pace" |
| A11 | A 12x death slowdown plays whole within the unit's death time. | Operator look |

## 4. Design

### 4.1 Tool

- Package `scripts/mapgen/unitscale/`. Make target `make unit-scale`
  writes `scripts/data/unit_scale_plan.json` (`ARGS="--report <file>"`
  also writes the report; `--check` fails on a stale plan). The build
  reads the plan and fails when it is older than the profiles.
- Input: `scripts/data/unit_scale.json`. Named profiles; each lists unit
  types and the factors of R-USC-1. Per-type overrides (halls 3.6x,
  `legs: true`).
- Build step `data/unit scale` (`mapbuild/layers.py`), before `apply_scaled_footprints` (the leg
  step reads its footprints) and before the hit-volume freshness check.
- Output: merged entries in the built map's `Base.SC2Data/GameData/*.xml`,
  generated m3 copies under `Assets/`, and `unit_scale_report.txt` beside
  the built map, in `SCOBA256.SC2Map.reports/` (R-USC-9, SPEC-BUILD 7).
- Applied once (R-USC-2): `apply.applied` finds the tool's note
  (`apply.NOTE`) in a catalog the plan writes; then the apply does nothing.
  No marker file. Every catalog is merged before any is written, so a hand
  value (R-USC-10) leaves the catalogs untouched.

### 4.2 Modules

| Module | Job |
|---|---|
| `config.py` | Reads and checks `unit_scale.json` |
| `entries.py` | Plan records: Field, Entry, Death, Skip, Plan |
| `links.py` | Stock stack reader (`skillsheet/stack.py`) and linked entries per type: actor, created actors, models (placement, death array, death customs, low quality), footprints, morphs and lifted forms, build products, weapons and their effect chain, splats |
| `footprint.py` | Footprints x f: each stock layer cell becomes f x f cells; Shape x f; new ids `FootprintScobaX<f><stock id>` |
| `plan.py` | All values: data fields (R-USC-4 to 7), actor scale, birth time scale, placement and death copies (R-USC-3, 8); writes `scripts/data/unit_scale_plan.json` |
| `apply.py` | Build step: merges the plan, fails on a hand value in an owned field (R-USC-10), appends footprints, makes the slow m3 copies, writes the report |
| `report.py` | R-USC-9 report |

Legs (R-USC-20) stay in `mapgen/footprints/hall.py`, which runs after
the apply step and measures the models at their new scale.

A leg footprint sits on the same grid as the unit's PlacementFootprint.
The Barracks and Starport keep the even 6x6 placement and add-on grid, so
their legs are on an even square (origin on a cell corner). The halls keep
the odd FootprintSCOBAHall1x1, so their legs are on an odd square (origin on
a cell centre). An odd Barracks leg footprint under the even placement gave
"Can't place, location invalid" on green ground (operator 2026-12-07).
`check_halls` fails the build on a parity mismatch.

Each module stays under the 512-line limit. The package stays under the
56-file directory limit.

### 4.3 Factor rules

| Field | Rule |
|---|---|
| Actor `Scale` | stock x visual (halls: 3.6 x 3.6 x 4.2, O-USC-4); a per-axis value is allowed |
| Footprint rows | each cell becomes footprint x footprint cells |
| `Radius`, `InnerRadius`, `SeparationRadius`, `MinimapRadius` | stock x footprint |
| `AddOnOffsetX/Y` | stock x footprint |
| `CostResource` Minerals, Vespene | stock x cost, rounded to whole |
| `Food` (provided or cost) | stock x cost |
| Morph cost (OC, PF) | ability cost x cost |
| `LifeStart`, `LifeMax`, `EnergyStart`, `EnergyMax` | stock x life (halls: 6, so Command Center 1500 x 6 = 9000) |
| Weapon `Range`, `MinScanRange`; effect damage `Amount`; effect area `Radius` | stock x weapon (O-USC-1) |
| Acquire range (R-USC-14) | every range field reached from the unit's weapons, by field kind; stock x weapon |
| Sight, armor, build time | unchanged (O-USC-2) |
| Animations | actor `On ActorCreation` `AnimSetTimeScaleGlobal 1/anim` |
| Walk pace | not written; the engine's (F17) |
| Death | retimed m3 copy, stretch = death factor (F4) |

### 4.3a Ladder unit profile (`melee_units`)

- `select`: ladder mod, races `Terr` (Mechanical) and `Zerg`, air 2
  (`select.py`). The factor is the supply cost, x2 for air (R-USC-41).
  `units` gives fixed factors (R-USC-42), `floor` values (R-USC-47,
  `values.py` `at_least`) and `visual`: the size of the look alone (actor
  `Scale`, created actors, splats, placement ghost) in place of the factor
  (`config.unit_rule`). No profile entry declares one now.
- Unit patches (operator 2026-12-09): `scripts/data/unit_patches.toml`,
  read by `mapgen/unitpatch.py` (stdlib `tomllib`, pydantic). One table per
  unit: `reason` (required), `scale` (keys merged over the unit's profile
  rule in `config.rules`, then checked by `config.unit_rule`) and
  `footfall.size` (Small, Medium, Large; over the roster rule, `fx.patched`,
  `roster.wanted`). A patch without a factor for a unit no profile selects
  fails (`PatchUnused`); a footfall patch for a unit with no row is a
  roster problem. The Viking: visual 3 in both forms, the Viking Assault a
  medium footfall. Its hit volume follows the drawn model (re-measured
  2026-12-09); unit data is unchanged.
- Patched walkers (R-USC-51, operator 2026-12-09): a `scale.factor` adds a
  unit no profile takes (`config.patch_rules`, profile `unit_patches`),
  with the whole unit rule (`unit_rule`) and its morph forms. `keep`: the
  map's hand values that stay final, a unit field (`LifeMax`) or `kind id
  tag` (`weapon BrakkClaws Range`); `Planner.add` drops them and reports
  each as kept, so `HandValue` (R-USC-10) still fails on any hand value not
  declared. `base`: a declared base in place of stock. A factor of 1 (a
  look alone) leaves the death to the map (`owns_death`). The map holds no
  hand `Scale` for them; each look is relative to stock actor and model.
  Units and factors: Goliath 2.15 (base life 150; death 2 declared,
  operator 2026-11-17 and 2026-12-10, F18), Predator 1 with visual 0.8 (hand life kept),
  Marine and Marauder 1.25, RoachCorpser 2, Brakk 2.2, Kraith 2,
  Mitosaurus A/B/C 2.5, InfestedSiegeBreaker 2.2 (both forms; was 2.2 and
  2), HybridUltraliskShackled 2.1. Boss hand values (life, cost, sight,
  radius, BrakkClaws range, Mitosaurus damage) are kept. Host tests:
  `test_unitpatch.py` (`AddTest`, `CommittedPlanTest`).
- `shared` maps `"kind id"` to why a map user never shows it (R-USC-48):
  `weapon GlaiveWurm`.
- One factor f per unit: visual, cost, supply, life, energy, weapon,
  height, sight, armor, abilities, upgrades, missiles; speed f in the
  air, 1 on the ground; turn 1 / f; anim 1;
  death `max(ceil(f), hand)`; footprint fields kept (F11).
- `unitfields.py`: Speed, TurningRate, StationaryTurningRate, Height,
  Sight, LifeArmor; `DeathTime` x death
  where the stack has one. No `WalkAnimMoveSpeed`: the engine paces the
  walk (R-USC-44, F17). `pace.py` holds the law for the tests.
- `pacecheck.py` (`make unit-pace`): by the law, the walk pace of every
  plan unit after the tool against before it (the map's source against the
  built map). 2026-12-08, with the ground speed rule below and the
  Broodling and the Locust back at stock (R-USC-42): 32 units with a walk
  pace. Since 2026-12-09 (air x2, the largest ground x2): the 11 air
  units run 2x stock; the Battlecruiser 1.5x (speed 24 on its `Scale`
  floor 16), the flying Viking 2x (speed 6 on a visual of 3).
  The 21 ground units step at speed / size: Zergling and Baneling
  0.8, x2 units 0.5, Queen 0.4 (size 2.5), x3 units and Viking Assault
  0.33, Thor and Ultralisk 0.33 (2 / 6). Host test `test_unitscale_pace.py` holds
  each unit to that and fails on any other faster pace. This is the law
  applied to the data; no reading comes from the game: [host].
- Speed (R-USC-43): `config.speed_factor`. Air unit (`select.is_air`):
  the factor x `AIR_SPEED_BOOST` 2 (operator 2026-12-09). Ground unit of
  factor `LARGE_FROM` 6 or more (Thor, ThorAP, ThorWreckage, Ultralisk):
  `LARGE_GROUND_SPEED` 2, Thor 3.75 (operator 2026-12-09: "too slow").
  Other ground units: 1 (`GROUND_SPEED`, operator 2026-12-08); no `Speed`
  field is written for them, so the stock value stands. `LARGE_FROM` is
  also the large footfall size (`footfall/roster.py`). Pace consequence:
  every air unit animates at 2x stock, the Viking Fighter too
  (`test_unitscale_pace.py`). Earlier ground rule: Before: the full factor, then
  its square root (Thor 11.25, then 4.59; now 1.875). The Queen's `Speed`
  floor of 2 left the profile. Speed upgrades follow (`reach.py`).
- Turn rate (R-USC-50, operator 2026-12-08): `config.turn_factor`, 1 / the
  factor, for `TurningRate` and `StationaryTurningRate` of every ladder
  unit, ground and air. A unit without its own value takes the class
  default (720) / the factor. 48 units, 96 fields: Thor and Ultralisk 360
  to 60, Siege Tank 360 to 120, Viking 999.84 to 333.28 (factor 3; the
  visual 2.5 plays no part), Battlecruiser 720 to 60, Zergling 999.84 to 799.87. The map
  child SCOBAMutalisk is pinned at stock (R-USC-48). Not in the rule:
  buildings, turret turn rates (`CTurret`), acceleration. Hit volumes
  unchanged. In game: implemented and unverified. No in-game catalog
  readback (operator 2026-12-09); the build checks the written values.
- `reach.py` and `Planner`: shared-entry policy, ability ranges below 500
  and their effect chains, missile actors (`AmmoUnit` of a launch effect
  fired by one effect chain only), upgrade items by position (Add or
  Subtract on a scaled unit, weapon, effect or ability field), pins on map
  children. Conflicting entries are dropped and reported.
- Catalogs written: unit, actor, model, weapon, effect, footprint, abil,
  upgrade.

### 4.4 POC profile

`terran_buildings_x3` (R-USC-30 to 35): visual 3, footprint 2, cost 3,
life 3, weapon 3, anim 2, death 6. Halls: visual 3.6 x 3.6 x 4.2, life 6,
legs. Liftables: legs. Add-ons: the profile factors and scaled offsets.
The infested buildings take the same factors (O-USC-8); Infested Command
Center takes the hall visual and life, a solid 2x footprint, no legs.
With them in the set, `LongboltMissile` and `CommandCenterDeath` are no
longer shared and are scaled. 45 units in the plan.

## 5. Plan

| Step | Work | Proof |
|---|---|---|
| P0 | This document; operator decisions O-USC-1 to 6 | Done 2026-12-07 |
| P1 | `links.py`, `plan.py`, `make unit-scale ARGS="--report <file>"`: the full link list and stock values per POC type | Done 2026-12-07: 34 units, 29 death copies |
| P2 | `apply.py` (data, footprints, owned-field check); hand tweaks removed (R-USC-36) | Done 2026-12-07: host tests OK, build OK |
| P3 | Scales, birth time scale, death copies (in `plan.py` and `apply.py`) | Done 2026-12-07 on host; AC-USC-1 to 3 operator |
| P4 | Measured legs for liftables (halls exist): Barracks (4 pads), Starport (6 feet). Factory: solid 2x, O-USC-11 | Done 2026-12-07: host tests `MeasuredLegTests`; build OK. Pathing in game: operator |
| P5 | Rebuild size data: hit volumes, camera heights and footprint slices remeasured 2026-12-07; REQ-BASE-AI R-BASE-30, R-BASE-35 and SPEC-SCALED-FOOTPRINTS updated | Done 2026-12-07: build OK |
| P7 | Ladder units (R-USC-40 to 49): `select.py`, `values.py`, `unitfields.py`, `reach.py`; hand values to floors; supply 300 (SPEC-BASE-AI); roster out of `gf_TripleDeathTime` | 2026-12-07: plan fresh (`make unit-scale ARGS=--check`), lint and type-check clean, host tests 3129 passed, `scripts/playtest.sh build` OK (stamp `b2551195b093-15fd46e93eec5643`). Hit volumes and camera heights remeasured from a staged map. In-game `unitscale` groups `acquire`, `supply`: written, never run |
| P6 | In-game tests. Written: profile `unitscale` (`scripts/testkit/profiles/unitscale/spec.py`, `galaxy/unitscale/unitscale.galaxy`): `acquire` (O-USC-7: turret and Fortress at stock range, past it, past the scaled range) and `supply`. The `stats` catalog readback was removed (operator 2026-12-09: do not test the data in game). Open: A1 to A5, place, add-on, lift, AI builds | Written 2026-12-07; `acquire` and `supply` never run; only on the operator's word |

## 6. Tests

- Host: per field, wanted = stock x factor; idempotence (R-USC-2); a hand
  value in an owned field fails (R-USC-10, negative); every linked entry
  is in the report (R-USC-9); footprint area 4x; leg footprints have no
  solid centre.
- In game (P6, run only on the operator's word): placement on blocked
  ground refused; add-on position; lift and land; a unit walks between
  legs; turret first-shot distance and damage; AI bases still build.
- Operator: AC-USC-1 to 3.

## 7. Risks

- AI bases: 2x footprints need more room. The AI may stall (R-BASE-37
  `mode` runs show the build count).
- Visual 3x over a 2x footprint: meshes overhang their footprint by 1.5x.
- Leg measuring for Barracks, Factory and Starport models is new work.
- Death copies for every Terran building death model add assets and build
  time.
