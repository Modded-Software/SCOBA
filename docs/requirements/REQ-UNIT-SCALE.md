# REQ-UNIT-SCALE: Unit and Structure Scale Tool

**Date:** 2026-12-07
**Status:** Stated by the operator on 2026-12-07. Buildings (section 4)
and ladder units (section 4a) implemented, unverified in game. Open
decisions: section 5. Design and plan:
[SPEC-UNIT-SCALE](../specifications/SPEC-UNIT-SCALE.md).
The in-game `unitscale` profile reads no catalog data back (operator
2026-12-09: the build writes the data and checks it); its `stats` group is
removed. Its one run, `unitscale/20261209-131135`, showed the speeds of
R-USC-43 as built (Thor 3.75, Ultralisk 5.9062, air units 2 x factor).

## 1. Scope

A reusable build tool scales a unit or a structure by a set of factors. It
changes the map data in the build only, from the stock values. The first
user is a proof of concept (POC): every stock melee Terran building.

Operator request, 2026-12-07 (paraphrased): a reusable tool that scales a
unit or structure visually; enlarges its radius or footprint; raises its
cost (with supply), life and energy; raises its weapon range and damage;
slows its animations, and its death animation by a separate factor; and
applies all of it to every linked model (birth, death, placement, and the
rest).

## 2. Tool requirements

| ID | Requirement |
|---|---|
| R-USC-1 | The tool MUST take, per unit type, seven factors: visual scale, footprint (radius) scale, cost and supply, life and energy, weapon range and damage, animation slowdown, and a separate death animation slowdown. |
| R-USC-2 | Every factor MUST apply to the stock value of the unit type (the resolved stock data stack). Applied twice, the result MUST be the same (no compounding). |
| R-USC-3 | Visual scale MUST multiply the unit actor's model scale. |
| R-USC-4 | Footprint scale MUST multiply each side of the pathing and placement footprints (2x = 4x the area). Radius, inner radius, separation radius and minimap radius MUST scale by the same factor. |
| R-USC-5 | Cost scale MUST multiply the mineral and gas cost, and the supply the unit costs or provides. A morph or upgrade into the unit (Orbital Command, Planetary Fortress) MUST cost its scaled amount. |
| R-USC-6 | Life scale MUST multiply life (start and max) and energy (start and max). |
| R-USC-7 | Weapon scale MUST multiply the range and the damage of every weapon of the unit, through the weapon's effect chain. Splash and area radii MUST scale with the range. Sight, armor and build time stay stock. |
| R-USC-8 | Animation slowdown MUST slow every animation of the unit's models by its factor. Death slowdown MUST slow the death animation by its own factor, all parts of it (mesh, particles, ribbons, lights) in sync. |
| R-USC-9 | Every factor MUST reach every linked entry: the morph and lifted forms, the lowered depot, add-ons, the construction (birth) model, the placement ghost, the death and wreck models, splats and shadows, selection and status bar size. The tool MUST report every entry it changed and every linked entry it left unchanged, with the reason. |
| R-USC-10 | The tool MUST own the fields it sets. A hand value for an owned field in `src/SCOBA.SC2Map` MUST fail the build. |
| R-USC-11 | The tool MUST be deterministic and run as a map build step. It MUST never edit `src/SCOBA.SC2Map` or `$SC2_OUT` by hand (AGENTS.md Build). |
| R-USC-12 | Every value the tool writes MUST be checkable by a host test from the built map's XML: wanted value = stock value x factor. |
| R-USC-13 | Generated data that depends on unit size (hit volumes, camera heights, footprint slices, base sites) MUST be rebuilt or fail its freshness check after a scale change. |
| R-USC-14 | Weapon scale MUST also raise every range that gates the weapon, for any unit (operator 2026-12-07: generic). The tool MUST find these fields from the unit's weapons and their effects by field kind: weapon range, minimum scan range, and the acquire range the unit uses to pick targets. A per-unit list MUST NOT be needed. |

## 3. Leg footprints

| ID | Requirement |
|---|---|
| R-USC-20 | Operator 2026-12-07 (paraphrased): liftable buildings get no footprint and use the leg blocker logic instead. A liftable building and the halls MUST get no solid footprint. Their pathing MUST be blocked only where the scaled model meets the ground (its legs), measured from the model at its scale (as R-FP-10 does for the Command Center today). |
| R-USC-21 | Units MUST walk under such a building between its legs. A building MUST still be placeable only on clear ground of its scaled size. |

## 4. The POC

| ID | Requirement |
|---|---|
| R-USC-30 | The set: Command Center, Orbital Command, Planetary Fortress (and the flying forms), Supply Depot (and lowered), Refinery (and Automated Refinery), Barracks, Factory, Starport (and flying forms), the Tech Labs and Reactors, Engineering Bay, Armory, Bunker, Missile Turret, Sensor Tower, Ghost Academy, Fusion Core. The infested buildings too: Infested Command Center (hall visual and life), Supply, Refinery, Barracks, Factory, Starport, Engineering Bay, Armory, Bunker, Missile Turret, Merc Haven (O-USC-8). Map and campaign structures (Auto Turret, Perdition Turret, Korhal turret) are out. |
| R-USC-31 | Factors: visual 3x, footprint 2x, cost and supply 3x, life and energy 3x, weapon range and damage 3x, animations 2x slower, death 6x slower. |
| R-USC-32 | Halls (Command Center, Orbital Command, Planetary Fortress): visual as today, 3.6 x 3.6 x 4.2 (operator 2026-12-07: keep 3.6); life and energy 6x (Command Center 9000, operator 2026-12-07); no solid footprint, legs (R-USC-20). The other factors as R-USC-31. |
| R-USC-33 | Liftable buildings (Barracks, Factory, Starport, Command Center, Orbital Command): legs (R-USC-20) in place of the 2x footprint. Factory: see O-USC-11. |
| R-USC-34 | Supply: what a building provides MUST be 3x (operator 2026-12-07). |
| R-USC-35 | Add-ons MUST get the same factors as the other buildings, and their attach offset MUST move with the parent's 2x footprint (operator 2026-12-07). |
| R-USC-36 | The tool replaces the hand tweaks of these buildings (operator 2026-12-07: replace). Their old scales, footprints and time scales leave `src/SCOBA.SC2Map`. |

## 4a. Ladder units (operator 2026-12-07)

Operator request, 2026-12-07 (paraphrased): scale the ladder Terran
mechanical units and all ladder Zerg units. Ground units scale by their
supply cost; air units by twice their supply cost, flying height included.

| ID | Requirement |
|---|---|
| R-USC-40 | The roster MUST come from the data: the unit ids of the ladder mod (`mods/voidmulti.sc2mod`), Terran units with the Mechanical attribute and every Zerg unit, without structures, each costing supply. A per-unit list MUST NOT be needed. A unit with factor 1 (SCV, Drone) MUST stay unchanged. |
| R-USC-41 | The factor of a ground unit MUST be its stock supply cost; of an air unit, twice its stock supply cost. Morph forms take the factor of the unit they come from. |
| R-USC-42 | Fixed factors: Zergling and Baneling (and their burrowed forms and cocoon) 1.25; Viking 3 in both forms, with a visual scale of 3 in both, set by its patch in `scripts/data/unit_patches.toml` (operator 2026-12-09: "make them 3x visually"; 2.5 from 2026-12-08 before); a cocoon or egg the factor of the unit it becomes. Overlord, Overseer, MULE, Larva, Egg and Changeling MUST stay unchanged. The Broodling and the Locust (both forms) MUST stay unchanged too (operator 2026-12-08: their fixed factors, 8 and 3, were an error). The Brood Lord's and the Swarm Host's own weapons and launch missiles keep those units' factors. |
| R-USC-43 | The factor MUST scale: visual, cost, supply, life, energy, weapon damage and range, flying height, collision radius, sight and armor. Speed: an air unit's MUST scale by twice the factor (operator 2026-12-09: air units "need a boost", x2 on top of the factor); a ground unit MUST keep its stock speed (operator 2026-12-08: "bring ALL GROUND units to their base walk speed"; the full factor and then its square root were both too fast), except the largest: a ground unit of factor 6 or more (the large footfall size: Thor, Ultralisk) MUST move at twice its stock speed (operator 2026-12-09: "too slow"). A profile MUST NOT floor a ground unit's speed (the Queen's floor of 2 is gone). Upgrade bonuses to speed follow the same speed factor. |
| R-USC-44 | Attack animation pace, acceleration and build time MUST stay stock. The walk pace is the engine's (operator 2026-12-08: use the engine, do not fight it): it paces the walk clip by the unit's speed and its scale, so the feet stay on the ground. The tool MUST NOT write `WalkAnimMoveSpeed`, and a profile MUST NOT declare a floor for it. The pace follows the ground covered: speed factor / size. An air unit (speed 2 x its factor, R-USC-43) animates at twice stock pace (the Viking Fighter too, look 3); a ground unit steps at stock pace / its size, the largest (factor 6 and up, twice stock speed) at 2 / its size. |
| R-USC-45 | Ability ranges and the damage and area of their effect chains, upgrade bonuses to a scaled field, and the look of the unit's missiles MUST scale by the factor. A map-wide range (500) MUST stay. |
| R-USC-46 | The death MUST slow by the unit's own factor, rounded up, and by nothing else. A profile MUST NOT declare a `Death` floor (operator 2026-12-08: the 8x floors from the former hand time scales made deaths far too slow). The tool MUST be the only owner: the script death tripling MUST leave these units, and no scaled unit actor MAY keep a hand `On UnitDeath` time scale (operator 2026-12-07). |
| R-USC-47 | A former hand value in `src/SCOBA.SC2Map` MUST become a declared floor in the profile. Per field the larger of floor and scaled value wins (operator 2026-12-07: "rule only where bigger"). |
| R-USC-48 | An entry shared with another unit MUST be scaled in place only when every other user is outside the ladder roster and absent from the map, or the profile declares why that user never shows it. Otherwise the entry MUST stay stock and be reported. An entry two scaled units reach with different factors MUST stay stock and be reported. A map unit that inherits from a scaled unit (SCOBAMutalisk) MUST keep the stock values. |
| R-USC-49 | Every player's supply limit MUST be 300 (operator 2026-12-07). |
| R-USC-50 | Every scaled unit, on the ground and in the air, MUST turn slower by its factor: `TurningRate` and `StationaryTurningRate` are the stock values / the factor (operator 2026-12-08: "each scaled unit reduce its turn speed by the amount scaled"). The factor is the unit's own (R-USC-41, 42); a `Scale` floor or a `visual` never sets it. A turn rate of 0 stays. Buildings and turrets are not in this rule. |
| R-USC-51 | A unit the map scales by hand MUST be declared in `scripts/data/unit_patches.toml` and get the whole unit rule from its factor: stats, cost, supply, weapons, death, footfalls (operator 2026-12-09: "the hand scales lead to proper resource / stats scaling and also footfall application"). The map MUST hold no hand `Scale` for it. A hand stat the patch lists in `keep` MUST stay final and unscaled (operator 2026-12-09: boss hand values). Scope: the walkers Goliath (2.15, everything), Predator (look 0.8, hand stats kept: "keep it small"), Marine, Marauder, RoachCorpser, Brakk, Kraith, Mitosaurus A/B/C, InfestedSiegeBreaker, HybridUltraliskShackled. |
| R-USC-52 | The tool MUST own every part of a scaled unit's death: the slow copy, its sound event times (stock time x the slowdown) and its size. The size MUST come from one layer: a wreck MUST be drawn as large as the live unit (operator 2026-12-10: "we are applying scale at different layers"; the Goliath wreck was drawn too large). A patch MAY declare a whole `death` slowdown in place of the rounded-up factor (the Goliath: 2, operator 2026-11-17 and 2026-12-10). The map MUST hold no hand death copy for a scaled unit. |

## 5. Decisions (operator 2026-12-07)

| ID | Question | Answer |
|---|---|---|
| O-USC-1 | Weapon splash and area radii: 3x with the range? | Yes (R-USC-7) |
| O-USC-2 | Sight, armor, build time: unchanged? | Yes, unchanged |
| O-USC-3 | Command Center life: hand 15000 today, stock 1500. | Halls get 6x life: Command Center 9000 (R-USC-32) |
| O-USC-4 | Halls visual. | Keep 3.6 (3.6 x 3.6 x 4.2 as today) |
| O-USC-5 | Does weapon range also scale the acquire range? | Yes, and generic in the tool for any unit (R-USC-14) |
| O-USC-6 | In-game tests: when may they run? | Only on the operator's word |
| O-USC-7 | Is weapon `MinScanRange` the acquire range, or does a unit field gate it too? | Find out by an in-game test (R-USC-14) |
| O-USC-8 | Weapons and models shared with the infested buildings. | Scale the base weapon (`LongboltMissile`); scale all infested buildings too (R-USC-30) |
| O-USC-9 | Halls: energy 3x? Command Center supply from the map's 15 (gives 45)? Death models with the unit scale (A1)? | Yes to each; A1 by operator look |
| O-USC-10 | Host tests too slow. | pytest-xdist first; isolate tests where it breaks state; audit the tests |
| O-USC-12 | Mutalisk weapon damage: the `GlaiveWurm` effect chain is also the air creep weapon (`SCOBAAirGlaive`, REQ-AIR-CREEP). | Open. Kept stock (R-USC-48); range scaled |
| O-USC-11 | The Factory model has no legs: at feet height only two corner cells of its base meet the ground, under a body 0.5 high (`make measure-footprints ARGS=--bones`, 2026-12-07). Leg blocking would let units walk through it. | Open. Built now with a solid 2x footprint; the operator decides |

## 6. Acceptance (operator checks)

| ID | Check |
|---|---|
| AC-USC-1 | The buildings look 3x (halls 3.6x), the add-ons sit on their parent. |
| AC-USC-2 | Construction, placement ghost, lift, land, lower and death look whole: no stock-size part. |
| AC-USC-3 | Animations look 2x slower, deaths 6x slower, in sync. |
| AC-USC-4 | Ladder units look their factor; walking feet do not slide; missiles match the unit; deaths whole and slow. |
