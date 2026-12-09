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
`gf_StompConfig(type, crush, crushReach, shake, fx)` adds or
replaces a row (16 rows).

| Param | Effect |
| --- | --- |
| `crush`, `crushReach` | Doodad destruction within the reach of each footfall (footstep.galaxy, crush.galaxy). Also the tilt and shake rings (sway.galaxy). |
| `shake` | Camera shake gain; 0 = none. 1 = the Goliath's. Reach and size still follow the unit radius. One kick per footfall. |
| `fx` | Footfall sounds and effects: the script sets actor status `ScobaFootFx` 1 or 0 (quake.galaxy, re-sent every 0.5 s; a morph makes a new actor). The footfalls come from the effect actors, so a row with `fx` off has no footfalls: no crush, no shake. |

`stepHz` is removed (operator 2026-12-08): shake, crush and doodad shake
fire on the real footfall (Footfall clock, below).

- `gf_StompDefaults()` (map init) calls `gf_StompRows()`, generated into
  `app/data/stomp_rows.galaxy` from the footfall table (`footfall/stomp.py`,
  below): one row per footfall unit type, 9 rows. Small and medium: crush
  2.5, shake 1, fx on. Large: crush 3.5 (not tuned in game). The
  landed hero Viking row is removed (operator 2026-12-07); the ladder
  `VikingAssault` has a row by the rule (REQ 17).
- Units are found by type, one stomp row per tick (`gv_quakeScanRow`,
  `gf_QuakeRegisterType`), into `c_QUAKE_UNITS` 64 slots. Whether 64 is
  enough for a large army is open.
- A unit whose type leaves its row (a morph) loses its slot at once.
- Layered footstep sounds are part of a size (`FootSize.sounds`, below).
  The per-unit `thumps` field is gone (operator 2026-12-08).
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
  `ScobaFootGround` (0 off, 1 dry, 2 wet); sounds and ripples test
  `ScobaFootFx 1`. Both are set by `systems/quake.galaxy`.
- Guards: `validate_assets.check_actor_events` fails the build on an event
  with two `IsStatus` terms; `testkit/logs.py` fails a run on the alert.
- In-game proof: `ActorGetText(ActorFromScope(unit scope, name))` is
  empty without the actor and shows it while it lives (baseai flight
  group: dust and sound on dry ground, no splash, Goliath).
  `ActorFromScope` alone returns non-null for any name.

## Footfall effects (`scripts/footfall/`, REQ 13-18)

Modules: `fx.py` holds the sizes, the unit table, the model work and the
report; `build.py` writes the data into the map (the build step
`generate`); `roster.py` and `stomp.py` are below. In-game probe:
`testkit/profiles/crushtest.py` with `crushtest_foot.py` (walkers and
checks), `crushtest_strip.py` (the walk strip) and `crushtest_pace.py`
(walk pace; a dust already there at the first sampled tick is no landing).

Shared, written once per map (`build.write_shared`):

| Size | Dust, splash scale | Ripple | Sounds |
| --- | --- | --- | --- |
| `SMALL` | 0.75-0.9 | 0.7 | `StoneZealot_Footstep`, -8 to -5 dB |
| `MEDIUM` | 1.25-1.5 | 1.0 | `MonsterHuge_BaseFootstepFS`, 0 to 2 dB |
| `LARGE` | 2.0-2.5 | 1.5 | the medium files at 3 to 5 dB, pitch -4 to -2; and `Titan_LandingThud` (stock `Thor_Land`) at 2 to 4 dB |

- Ids per size: models `ScobaFoot<Size>Dust/Splash/Ripple`; sounds
  `ScobaFootstep<Size>` (`...2` for the second layer); actors
  `ScobaFoot<Size>Dust<n>`, `...Splash<n>`, `...Ripple<n>`, `...Sound<n>`
  (`...Sound<n>Layer2`) for foot n.
- Per foot index n, for every size: site op `SOpAttachScobaFoot<n>` and
  filter `ScobaAMFilterFoot<nn>` (keyword `Hardpoint`, index 20 - n).
- Actors exist for as many foot indices as the unit with the most legs has
  (`foot_count`).

Per unit, one `FOOTFALL_UNITS` row (`unit`, stock m3, `feet` = one bone per
leg, `size`; optional `model`, `actors`, `clip`):

- m3 copy with attach point `Ref_Hardpoint <20 - n>` per foot: 19, 18, ...
  The engine knows the names `Ref_Hardpoint 01` to `19` and no others
  (`e_attachRef_Hardpoint_01..19`), so a unit has 19 feet at most
  (`TooManyFeet`). Stock models count up from 01 (the Colossus has 01 to
  04); a model that already has a foot's name is refused (`HasPoint`).
  Before: `Left`/`Right` or 01..06, which a model with stock hardpoints
  rejected.
- Finding, run `crushtest/20261208-160153`: with `Ref_Hardpoint 21` and up
  every dust actor of the Goliath lay on its walked path (within 0.005).
  The engine did not find the points and played the effects at the unit
  origin. Whether the committed names (`Left`/`Right`, 01..06) placed the
  effects at the feet was never measured.
- `ScobaFoot<n>` events on the unit's `CModel`, one per measured landing
  of the `Walk` clip (`footfall/soles.py`, operator 2026-12-08: the stomps
  sync to the real footfall). The sole is the mesh skinned to the foot bone
  and the bones under it, posed through the clip; a bone with no skin uses
  its origin (the Swarm Host's `Bone009`). The sole is planted while its
  lowest vertex slides back at the clip's pace (`movementSpeed` / 100;
  without one, the feet's median) within `SLIP` (35 %) across, up and
  along, for `HELD` (3) samples. A landing is the first planted sample
  after the vertex moved forward (the swing). Heights do not decide: the
  Ultralisk's rear foot turns a spur 0.25 under its stance level in the
  swing. Was: the first sample in the lowest 20 % of the bone origin's
  swing. Bone origins are joints, 0.5 to 0.7 above the ground on the
  Queen and the Ravager; those events came up to 0.38 s of the clip off
  (Queen `Bone03`: 60 and 410, now 440).
- The build fails (`fx.check_feet`, `FeetDisagree`, with the measured
  rows) when a foot never lands, the feet land a different number of times,
  or a foot slides back more than `PACE_SLACK` (50 %) off the pace.
  Landings per clip on 2026-12-09 (ms): Goliath 410, 30; Queen 440, 10,
  240, 480, 240, 780; Thor 1200, 240; Ultralisk 510, 10, 80, 570; Ravager
  two per foot; LurkerMP four per foot; SwarmHostMP 80, 1010, 1140, 1960;
  VikingAssault 480, 10.
- `On` events on the unit's actors that create the actors of its size.
- Foot bones are picked by hand from a survey: `make measure-foot-bones`
  (`footfall/bones.py`; `--unit`, `--find`, `--model`; `--all`; `--clips`
  lists a model's clips; with `--unit`: `--soles` each foot's landings by
  its sole, `--soles --trace` the sole per sample, `--trace` the bone
  origin per sample, `--contacts` the old origin measures). It lists the
  bones that land and swing, lowest
  first; the foot is the lowest of its leg chain. Left before right.
- Report: the build writes `footfall_report.json` beside the built map
  (`units`: per foot its bone, attach point, landing times, side and
  along;
  `clips`: the walk clip length). The probe reads it (`read_report`,
  `read_clips`).
- Rows (feet): Goliath (medium, 2), Queen (small, 6), Thor with ThorAP
  (large, 2), Ultralisk (large, 4), Ravager (medium, 6), LurkerMP (medium,
  4), SwarmHostMP (medium, 4), VikingAssault (medium by its patch in
  `unit_patches.toml`, 2; small by the rule), Mitosaurus, MitosaurusB,
  MitosaurusC (small, 4 each: Bone006, Bone002 and mirrors, one shared
  Kraith.m3 copy; `STOCK` extracts it once), Brakk (small, 4, clip `Cover
  Walk` 1333 ms from `primalzerg_requiredanims.m3a`; model events name it
  `Walk,Cover`, action first). The Predator has no row (`EXCLUDED`: small
  and light, drawn 0.8x, operator 2026-12-09).

Which units have a row (`scripts/footfall/roster.py`, REQ 17-18):

- `footfall_roster.json` (`make footfall-roster`, `ARGS=--check`): every
  ground unit of the ladder data (Terran and Zerg, `SELECT`) with supply
  above `SUPPLY_OVER` (2) or scale above `SCALE_OVER` (2), each with both
  values. 19 units on 2026-12-08. Since 2026-12-09 also every unit a scale
  patch adds (`patched_units`, with its morph forms; supply from the
  stack): 28 units.
- Supply: the stock ladder value. Scale: the unit actor's `Scale` in the
  map over the stock one (`scale_of`). The map's value is the unit scale
  plan's (`unit_scale_plan.json`, floors included); for an actor the plan
  leaves alone, the map source's. So `make unit-scale` runs first.
- Size (`size_of`): the supply clause gives medium (3 to 5) or large (6
  and up). In by scale alone: small.
- `problems()`: every roster unit has a row of its size or an entry in
  `EXCLUDED` with the reason (`NO_FEET`, `NO_WALK`, `NOT_MADE`); no row
  outside the rule but `KEPT`
  (empty since the Goliath's patch). The build fails on any
  (`check_footfall_roster`).
- Stomp rows: `footfall/stomp.py` writes `app/data/stomp_rows.galaxy`, one
  `gf_StompConfig` per unit type of the table (13 rows).
- Clips in a separate file: `FootfallUnit.anims` names the `.m3a` that
  holds the model's clips (Brakk: `PrimalZerg_RequiredAnims.m3a`). The
  survey (`bones.py --unit`), `soles()` and `generate_unit` read clip
  tracks and span from it; the model gives bones and skin.

A new walker: the table row (feet from `make measure-foot-bones`), `make
footfall-roster`, then `make map-stage` and `make measure-hit-volumes`
(the model copy changes the unit's hit volume key).
`water_splashes.NON_SPLASH_ACTORS` and the `crushtest foot` walkers follow
the table.

Build check `check_footfall_fx`: the shared set of every size and foot
index; per unit the attach points, a footstep event per foot, and effects
of its own size only, each with its status gate.

Not changed: the model copy and the hand-named foot bones stay (REQ 15).
Only the `Walk` clip is measured.

## Runtime (`scripts/app/systems/crush.galaxy`)

- At each footfall of a unit of a stomp row with `crush` (Footfall clock,
  below), `gf_CrushAround` checks the 3 x 3 buckets around the foot place
  (operator 2026-12-08: around each footfall; the unit centre plays no part). The
  0.25 s timer around the unit centre is removed; `gt_CrushTick` only
  sweeps the debris clips.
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

- `crushtest crush`: Marine walks 3 plants (none removed), Goliath and Queen
  3 each (all removed).
- Sink: `ActorGetText` (empty without the actor) of the doodad at the
  crush and after the fade. Every 0.3125 s it samples the doodad's
  `B[P x y z]` and checks that z falls in place. Marine: no sink, doodad kept.
- `crushtest foot` (REQ 13-18): every unit type of the table walks dry
  ground, one after another, then three that must show nothing: Marine,
  Roach, Siege Tank. 12 walkers.
  - Strip (`crushtest_strip.py`): one for all walkers, 54 long, 8 rows
    each side, 8 behind the spawn. The host names up to 120 candidates
    from the terrain flags; the probe asks the engine about each
    (`gf_CtStripTry`) and uses the dry one with the fewest impassable
    cells, 12 at most. The move order ends 52 east.
  - Sampling: 0.5 s walked first, then a tick every 0.125 s. The most
    ticks are the walker's own (`lp_most`, `crushtest_pace.ticks_wanted`):
    three landings of its slowest foot by the law at its data speed, 48 at
    least, 192 at most. A ground unit keeps its stock speed (REQ-UNIT-SCALE
    R-USC-43; the large size twice it since 2026-12-09, so the ticks below
    are from before and halve for those), so a large one steps slowly: Thor and ThorAP 144 ticks (a
    foot every 6 s), Ultralisk 122, Viking Assault 54, Ravager 50, Goliath
    49, the others 48 (built map 2026-12-08). A fast walker gets fewer, so
    none arrives while sampled (12 at least).
    Per tick the walker's position and the actor text of the foot actors
    in the unit scope (empty: no actor).
  - Checks (`crushtest_foot.py`): the dust of every foot of the unit's
    size and the sound of foot 1; the second sound layer for large alone.
    A dust actor stays where its foot came down, so its place is measured
    against the walked path: every foot at least 0.1 beside it, feet on
    both sides, none further than 6 or 1.5 radii; each foot on the side
    its bone lands in the model (the report). The walker is made near the
    strip's spawn point, walks on and stays inside the strip.
  - Pace (`crushtest_pace.py`, REQ-UNIT-SCALE R-USC-44): the time between
    the landings of each foot is the engine's law for the walker's speed
    and scale, +-12 % and one tick. A landing is a dust at a new place; a
    dust already there at the first tick is none. Two landings per foot
    at least.
  - Negative: an effect at the unit origin lies on the path and fails; no
    splash, no actor of another size; a walker without a row shows none.
  - Host: `test_crushtest_foot.py`, `test_crushtest_strip.py`,
    `test_crushtest_pace.py`, `test_footfall_report.py`.
- `crushtest/20261208-160153` (failures 3, `Ref_Hardpoint 21+`): every
  actor showed for its own size and none for another; the dust was at the
  unit origin; the Queen left the old strip (24 long, 5 wide).
- `crushtest/20261208-162938` (failures 0, `Ref_Hardpoint 19` down):
  Goliath sides +0.86 and -0.68; Queen sides +1.23, -0.73, +1.52, +1.35,
  -0.69, -0.89 (feet 1 to 6, left positive). Open: the Queen's feet 1 and
  4 (`Bone03` and its mirror) both land left, feet 2 and 5 both right.
  Not explained; the check only asks for feet on both sides. Operator
  check. The full `crushtest` suite and `baseai` were not run.
- `crushtest/20261208-174406` (failures 11, the first run with the rows
  above 2 supply): an open strip was found; every failure was Thor, ThorAP
  or Ultralisk, whose feet landed at most once. Cause: the unit scale tool
  wrote a scaled `WalkAnimMoveSpeed` (SPEC-UNIT-SCALE F17).
- `crushtest/20261208-183111` (failed): a script error of the probe
  (`AnimLengthQueryByProps` on the walk clip). That probe code is removed.
- `crushtest/20261208-183706` (failures 0, 151 PASS, stamp
  `363e1b52b209-bb995a26d6e80cd0`): 8 unit types, dust at every foot on
  its model side, the second sound layer for Thor, ThorAP and Ultralisk
  alone, Marine and Siege Tank show nothing, landings at the law's pace.
  Run before: the ground speed rule (R-USC-43: stock speed on the ground),
  the turn rule (R-USC-50), the Viking's visual 2.5, the scale clause, the
  `VikingAssault` row, the Roach case, the first-tick landing rule and the
  per-walker ticks. None of those is verified in game.
- Footfall clock (`crushtest foot`, `crushtest_footstep.py`): per walker,
  no footfall while standing 0.5 s (negative); the clock counts at least
  every dust landing the probe saw and at most 2x + feet; each dust
  landing of foot n has a clock footfall of foot n within one tick
  (timing; negative: two ticks off fails), within max(1.5, 0.5 x radius)
  of that dust (place); a unit without a row has no slot (-1). Raw: per
  foot clock and dust ticks, clock phase at each dust, pairs and gaps.
  Footprints and the driven clip (`check_prints`): medium and large, one
  print per footfall, none wet; small, none (negative); one clip started
  and cleared after a stop (negative: a clip left playing fails); no row,
  neither. Passed in run `20261209-124040`.
- Rings (`crushtest crush`, `crushtest_sway.py`): per
  walker from spawn to end, Goliath and Queen have footfalls, one shake
  kick per footfall and sway poses; the Marine has none (negative). No
  slot shortage (`swayFull` 0) and, after the walker is gone and the fade
  is over, no doodad still leaned (`swayLiveFree` 0: spring-back; plants a
  live map hero's ring holds are counted apart, `swayLiveAfter` is raw).
- Hero (`crushtest crush`, section `hero`): a Marine made `gv_tPSUNIT[0]`
  walks to three tall grass clusters, stopping 0.1 outside the first two
  and 0.9 outside the third. The first two lean 3.5..4.5 deg after one
  entry shake (peak 0.5..1.0); the third stays upright (negative); nothing
  is crushed, no footfall, no kick.
- Solids (`crushtest`, section `solid`): 6 trees and
  rocks, actor forward (R.F in the actor text) = Objects rotation - 90
  deg, within 2 deg. A text without R.F fails, with the raw text.
- The crush walks wait 0.5 s after arrival (`gf_CtWalk`). The crush now
  runs per footfall at the feet; whether every target is still within
  reach of a footfall is checked by the existing `t<k>Gone` checks.
- Not written: a Thor to ThorAP morph case; the new units in `crushtest
  crush`. Not run: the full `crushtest` suite, the `baseai` flight group
  (`baseai_feel` reads the new actor names, untested).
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
  the hero. The speed share is the
  unit's speed this moment over its full speed now (`c_unitPropCurrent`, so
  a hero's speed points count), at most 1.
- Stepped wave (`gf_QuakeStep`): a jolt on the tick of the unit's last
  footfall (`gv_quakeStepAt`, set by footstep.galaxy), then x(-0.6) per
  tick, over after 8 ticks. Roll side: the landing foot's side (left +).
  No phase clock (operator 2026-12-08).

## Footfall clock (`scripts/app/systems/footfall/footstep.galaxy`)

- Actor handles cannot drive it: `ActorFromScope` gives a new handle on
  every call and is never null (runs `20261209-111012`, `20261209-113427`).
  Actors are client side; there is no actor to trigger path.
- Walk clock: per walker slot (`gv_quakeUnit`), every 1/16 s, phase +=
  0.0625 x current speed / `gv_footPaceK` (clip seconds, wraps at
  `gv_footClip`). The pace divisor is the engine's walk rate law
  (`pace.read`). A foot lands when its clip time in `gv_footTime` is
  crossed. Phase is 0 when the unit starts moving.
- The engine's baseline Walk starts at a random offset (anim flag
  RandomStartOffset), per client, unsynced. Run `20261209-121511`: period
  and foot order matched, but each spawn had one constant offset (Viking
  +1 to Thor -14 ticks of 0.125 s; Thor and ThorAP differed on the same
  tick).
- So the clock drives the clip. When a walker starts moving: phase 0,
  `AnimBaselineStop`, `AnimPlay ScobaWalk Walk PlayForever`, `AnimSetTime
  ScobaWalk 0`, `AnimSetTimeScale ScobaWalk` = speed / pace divisor. The
  rate is resent when the speed moves 2 %. At a stop, or when the slot
  lets go of a live unit: `AnimClear ScobaWalk 0.25`, `AnimBaselineStart`.
  The baseline must stop: its Walk fires the same foot events at its own
  offset (run `20261209-123119`: dust at twice the pace). Walkers keep
  stock animation speed (no global time scale), so the rate is exact.
- Verified in run `20261209-124040` (`crushtest foot`, failures 0): every
  dust landing of all 9 walkers has the clock's footfall of that foot
  within one tick, 0.03 to 0.74 from the dust; the engine pace checks
  still pass; one clip started and cleared per walk; none for Marine,
  Roach, Siege Tank.
- Foot place: unit position + left x (-sin f, cos f) + ahead x (cos f,
  sin f), f = unit facing. Left and ahead per foot come from
  `scripts/app/data/foot_points.galaxy` (`footfall/points.py`): the mean
  place of the foot bone's origin at its landings (`Sole.anchors`), x the
  actor's drawn scale (`pace.drawn_scale`). The foot's attach point is a
  zero-offset child of that bone, so the engine plays the dust there. The
  sole's lowest point was 1.2 off on the Thor (run `20261209-120044`).
- At a footfall: a footprint (`gf_PrintAt`), the camera kick
  (`gf_QuakeFootfall`), `gf_CrushAround` at the place with the row's reach,
  and a shake kick (`gf_SwayKick`).
- Counters for tests: `gv_stepFalls`, `gv_stepFallsOf[slot]`,
  `gv_stepLastX/Y`, per foot `gv_stepFootFalls`, `gv_stepFootX/Y`, per
  slot `gv_stepClipStartsOf`, `gv_stepClipStopsOf`.

## Footprints (`scripts/app/systems/footfall/footprint.galaxy`)

- Operator 2026-12-09, a test of the clock: every footfall of a medium or
  large walker leaves a dirt splat at the foot place. Small walkers leave
  none. The engine cannot repaint terrain textures at run time; a splat is
  its ground decal (operator: splats are fine, long lives).
- Actor `ScobaFootprint` (ActorData.xml): `CActorSplat`, stock model
  `BurrowedSplat` (3 random shapes), fade in 0.1 s, held 600 s, fade out
  10 s.
- Per print: length max(0.3, 0.3 x walker radius), across 0.6 x length,
  each +-20 % random; facing = walker facing +-20 deg random. None in
  water (`gf_WaterDepthAt`). At most 512 alive; the oldest goes first.
- Counters per slot: `gv_printsOf`, `gv_printsWetOf`, `gv_printsSmallOf`.
- Verified in run `20261209-124040`: medium and large walkers, one print
  per footfall on dry ground; Queen and Viking (small) none; units
  without a row none. Look and lifetime: operator check.

## Sway (`scripts/app/systems/footfall/sway.galaxy`)

- Tilt ring: standing flora within 2 x reach of a crushing walker leans
  away from it, pivot at the base. 15 deg at the crush reach and inside,
  linear to 0 at the ring edge. Stateless: recomputed every loop, so it
  springs back.
- Shake ring: each footfall kick shakes flora and solids (trees and rocks,
  `gv_solid*`) within 4 x reach. Lean away from the foot: 4 deg x (1 - d /
  ring) x the kick wave (`gf_QuakeStep`). Kicks add up. Crushed plants get
  the shake on top of their fall (`gf_CrushSinkPose`). A tree's shake is
  multiplied by `gv_solidDamp` = 1 / its Objects scale when larger than 1
  (`flora/crush.py` `shake_damp`; rocks 1; operator 2026-12-09: larger
  trees shake less).
- Hero ring (operator 2026-12-09): each player's ground hero
  (`gv_tPSUNIT`, alive, shown, on the ground) leans the crush-table plants,
  tall grass included, by the gap to each plant's edge (plant radius 1.5 x
  effect size): `c_SWAY_HERO_MAX` 4 deg within `c_SWAY_HERO_REACH` 0.5 x
  the hero radius, 0 at twice that. A plant entering the ring gets one
  kick wave of `c_SWAY_HERO_SHAKE` 0.75 deg, then holds its lean. Nothing
  is crushed.
- Lean vectors add; `gf_DoodadLean` turns the sum into one tilt
  (`gf_DoodadTilt`, Rodrigues), at most 90 deg.
- 256 pose slots. A doodad that leaves both rings is set upright once,
  then freed. A crushed plant's slot is freed without a pose (the sink
  poses it).
- Runs every game loop from `gt_CrushLate`, before the sink poses.
- Sizes are not tuned in game. Look: operator check.
- Sum capped: height +-0.06, roll +-0.5 deg. Written with `CameraSetValue`,
  no blend (height = 0.9 base + sum, roll = sum).
- `CameraGetTarget` is not the TPS camera position; the hero is used.
