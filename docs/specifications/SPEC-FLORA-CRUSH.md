# SPEC-FLORA-CRUSH: crushable flora

Implements REQ-FLORA-CRUSH.

## Data

- A script cannot list placed doodads, so the build writes a table:
  `scripts/app/data/flora_crush.galaxy` (generator `scripts/flora/crush.py`).
- Rows: x, y, z, kind, effect size. Sorted into 8 x 8 cell buckets on a 32 x 32 grid.
- Effect size = doodad scale x family spacing / 3.0.
- `src/` holds an empty table; `apply_flora` writes the real table and
  `check_flora` fails the build when it differs from the plan. The
  cinematic expansion's jungle grass (SPEC-INTRO 3.13) joins the rows
  (`flora/build.crush_rows` reads its report), so it crushes too; the
  flora plan comparison excludes it.

## Stomp config (`scripts/app/systems/stomp.galaxy`)

One row per unit type, set by call:
`gf_StompConfig(type, crush, crushReach, shake, stepHz, fx)` adds or
replaces a row (16 rows).

| Param | Effect |
| --- | --- |
| `crush`, `crushReach` | Doodad destruction within the reach (crush.galaxy). |
| `shake` | Camera shake gain; 0 = none. 1 = the Goliath's. Reach and size still follow the unit radius. |
| `stepHz` | Shake footfalls per second at full speed. |
| `fx` | Footfall sounds and effects: the script sets actor status `ScobaFootFx` 1 or 0 (quake.galaxy, re-sent every 0.5 s; a morph makes a new actor). |

- `gf_StompDefaults()` (map init): Goliath, Queen: crush 2.5, shake 1,
  1 Hz, fx on. The landed hero Viking row is removed (operator 2026-12-07).
- A unit whose type leaves its row (a morph) loses its slot at once.
- `FOOTFALL_UNITS.thumps`: extra stock sounds layered on each footstep. No
  row uses it since the hero Viking row was removed (operator 2026-12-07).
- Landing impact (`scripts/app/systems/stomp_land.galaxy`):
  `gf_StompLandConfig(abil, size, hits, spread, shakeRadius, shakeGain,
  shakeLife, sound)`. On the ability's execute the script probes the height
  above the ground each tick; at touchdown (<= 0.05) it plays
  `gf_CrushImpactAt` at the unit and `hits` more within `spread`, a
  `gf_QuakeImpulse` and the sound. No default row: the
  `SCOBAHeroAssaultMode` row left with the custom Viking (operator
  2026-12-07).
- Gates: each actor event tests one `IsStatus`. The engine drops an event
  with two at map load (Alerts.txt: "Has event without a triggering
  message"); from 2026-11-18 15:36 that removed every dust and splash
  event of the Goliath, Queen and hero Viking (then present). Dust and splash test
  `ScobaFootGround` (0 off, 1 dry, 2 wet); sound, thumps and ripples test
  `ScobaFootFx 1`. Both are set by `systems/quake.galaxy`.
- Guards: `validate_assets.check_actor_events` fails the build on an event
  with two `IsStatus` terms; `testkit/logs.py` fails a run on the alert.
- In-game proof: `ActorGetText(ActorFromScope(unit scope, name))` is
  empty without the actor and shows it while it lives (baseai flight
  group: dust and sound on dry ground, no splash, Goliath).
  `ActorFromScope` alone returns non-null for any name.
- Footfall data per model: `scripts/footfall/fx.py` `FOOTFALL_UNITS`
  (`unit` name key, `model` CModel id, `actors` CActorUnit ids, feet, scales,
  sound). Every effect `On` needs `IsStatus ScobaFootFx 1`;
  `check_footfall_fx` fails the build otherwise. Rows: Goliath and Queen.

## Runtime (`scripts/app/systems/crush.galaxy`)

- Every 0.25 s, each live unit of a stomp row with `crush` checks the 3 x 3
  buckets around it.
- A plant within the row's reach gets its doodad actor with
  `ActorFromDoodad(DoodadFromId(id))`. Without one it is removed with
  `libNtve_gf_RemoveDoodadsinRegion` (circle 0.3, that kind only).
- Sink (`scripts/app/systems/crush.galaxy`, section Sink, REQ 8-11):
  - Every game loop (`gt_CrushLate`, 0.0625 s) the script sends the doodad
    actor `SetPosition` and `SetRotation`. u = time / 5 s.
  - Height: placed z - `gv_crushDepth` x u. Linear to the end of the fade.
    `gv_crushDepth` = family model height x doodad scale + 0.2
    (`flora.crush.sink_depth`). Heights: `scripts/data/flora_heights.json`,
    the vertical extent of the tallest variation, from
    `make measure-flora-heights` (`flora/heights.py`). An unmeasured family
    uses 5.0.
  - Fall (operator 2026-12-07; rocking dropped): the doodad topples about
    its base away from the crusher (direction crusher -> plant; random when
    the crusher stands on it). Rigid rod: theta'' = 3g / (2L) sin theta,
    g = 9.8, L = model height x scale (min 0.3). Start: 3 deg, 20 deg/s.
    8 Euler substeps per loop. Stops flat at 90 deg. A 3 high plant lies
    flat after about 1.5 s; taller ones fall slower.
  - Rotation: the facing and up vector turned by theta about the horizontal
    axis across the fall direction (Rodrigues). The fall direction does not
    depend on the facing.
  - Facing: actor forward = Objects `Rotation` - 90 deg. Measured: crushtest
    run on 2026-12-07, `SetBearingsFrom` copies (`R.F`) of 6 plants, offset
    -90.0 +- 0.2 deg, up (0, 0, 1). Without it the plant snapped 90 deg
    at the first pose (operator 2026-12-07).
  - Facing: `gv_crushYaw`, the placed doodad's `Rotation` in degrees, from
    the crush table (`flora.build.placed_yaws`).
  - Opacity to 0 over 5 s (`c_CRUSH_FADE`): the whole sequence.
  - One game loop later the doodad actor gets `Destroy`.
  - A ring of 128 slots; a reused slot ends its old sink first.
  - Failed before (operator 2026-12-07): a mover site and rocker sites with
    the doodad hosted on them. The doodad did not sink or rock.
    `MoverSetDestinationZ` did not lower the mover;
    `MoverSetSpeedFromDuration` is an invalid message; a rocker made by
    script did not turn (crushtest pose samples).
  - `SetPosition` and `SetRotation` on the doodad actor work (operator
    2026-12-07, seen in game).
- Effects: the rock clip at once; the two dust clips are queued (64 slots) and
  played by a 0.0625 s timer after 0.1-0.3 s.
- Per clip: scale = size x random 1.5-2.0; origin offset random up to 0.6 in x and y;
  `AnimPlay Birth`; global animation time scale 0.25; destroyed after 16 s
  (ring of 384 actors).
- The effect is created at script height (no height override).

## Lava hazards near water

- `config.HAZARD_WATER_CLEAR`: 8 cells beyond the hazard's half size.
- `lanes.blocker` rejects spots near water; `HAZARD_SHIFTS` adds shifts of 9, 12, 15.
- Known: the first lava pair (18 from the crossing) finds no spot on any lane and
  is dropped (15 hazards instead of 18).
- 2026-11-19: `HAZARD_WIGGLE_RINGS` reaches 12 cells (was 6). After the
  operator's terrain edit, 2 pairs found no flat spot within 6 cells and the
  build placed 14 of `HAZARD_TOTAL` 16. With 12 cells all 16 are placed.

## Tests

- `crushtest` profile: Marine walks 3 plants (none removed), Goliath and Queen
  3 each (all removed).
- Sink: `ActorGetText` (empty without the actor) of the doodad at the
  crush and after the fade. Every 0.3125 s it samples the doodad's
  `B[P x y z]` and checks that z falls in place. Marine: no sink, doodad kept.
- `fxgallery`: operator gallery of candidate clips without pass/fail.
- The baseai stomp test of the hero Viking (`baseai_land.galaxy`) is
  removed with it (operator 2026-12-07). The Goliath and Queen rows stay
  covered by `crushtest`.

## Sounds

- Rock clip: random `PhysicsImpactRockHeavy` / `PhysicsImpactRockMassive`.
- First dust clip: random `PhysicsImpactDirtMedium` / `Heavy` / `Massive`.
- `SoundPlayAtPointForPlayer`, all players, at the plant.

## Ground shake (`scripts/app/systems/quake.galaxy`)

- Every 1/16 s per hero player: each live unit of a stomp row adds
  amp = shake x 0.04 x radius x speed share x (1 - d / (12 x radius)); d from
  the hero. The step rate is the row's `stepHz`. The speed share is the
  unit's speed this moment over its full speed now (`c_unitPropCurrent`, so
  a hero's speed points count), at most 1.
- Stepped wave: a jolt per footfall (2 Hz at full speed), then x(-0.35) per
  tick, random 0.7-1.0 per step; roll random sign.
- Sum capped: height +-0.06, roll +-0.5 deg. Written with `CameraSetValue`,
  no blend (height = 0.9 base + sum, roll = sum).
- `CameraGetTarget` is not the TPS camera position; the hero is used.
