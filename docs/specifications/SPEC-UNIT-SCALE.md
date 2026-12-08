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
| R-USC-40 to 49 | Implemented, unverified in game; 25 hand values moved to profile floors | `make unit-scale` plan 2026-12-07; host tests and build: section 5 |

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
| F16 | Hand `On UnitDeath AnimSetTimeScaleGlobal` lines on 13 roster actors (0.125: Banshee, Battlecruiser, Hellion, Infestor, Queen, Roach, Thor, Ultralisk, Zergling; 0.5: LurkerMP, SiegeTank, both Vikings) stacked on the tool's slow death copy. They are removed; each is a `Death` floor in `unit_scale.json` (8 or 2). The plan fails on a scaled actor that keeps one (`HandDeath`). | `ActorData.xml`, `plan.py`, `test_unitscale_units.py` |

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
| A10 | Scaled speed with scaled `WalkAnimMoveSpeed` keeps the stride matched. | Operator look (AC-USC-4) |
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
| Death | retimed m3 copy, stretch = death factor (F4) |

### 4.3a Ladder unit profile (`melee_units`)

- `select`: ladder mod, races `Terr` (Mechanical) and `Zerg`, air 2
  (`select.py`). The factor is the supply cost, x2 for air (R-USC-41).
  `units` gives fixed factors (R-USC-42) and `floor` values (R-USC-47,
  `values.py` `at_least`). `shared` maps `"kind id"` to why a map user
  never shows it (R-USC-48): `weapon GlaiveWurm`.
- One factor f per unit: visual, cost, supply, life, energy, weapon,
  speed, height, sight, armor, abilities, upgrades, missiles; anim 1;
  death `max(ceil(f), hand)`; footprint fields kept (F11).
- `unitfields.py`: Speed, Height, Sight, LifeArmor; `WalkAnimMoveSpeed` x
  speed; `DeathTime` x death where the stack has one.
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
| P7 | Ladder units (R-USC-40 to 49): `select.py`, `values.py`, `unitfields.py`, `reach.py`; hand values to floors; supply 300 (SPEC-BASE-AI); roster out of `gf_TripleDeathTime` | 2026-12-07: plan fresh (`make unit-scale ARGS=--check`), lint and type-check clean, host tests 3129 passed, `scripts/playtest.sh build` OK (stamp `b2551195b093-15fd46e93eec5643`). Hit volumes and camera heights remeasured from a staged map. In-game `unitscale` groups `stats`, `acquire`, `supply`: written, never run |
| P6 | In-game tests. Written: profile `unitscale` (`scripts/testkit/profiles/unitscale/spec.py`, `galaxy/unitscale/unitscale.galaxy`): `stats` (every planned value read back; sight and armor stock) and `acquire` (O-USC-7: turret and Fortress at stock range, past it, past the scaled range). Open: A1 to A5, place, add-on, lift, AI builds | Written 2026-12-07, never run, never compiled; only on the operator's word |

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
