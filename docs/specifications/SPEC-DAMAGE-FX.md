# SPEC-DAMAGE-FX: Damage indicators on the player's screen

Requirements: [REQ-DAMAGE-FX](../requirements/REQ-DAMAGE-FX.md),
[REQ-CAMERA-DOF](../requirements/REQ-CAMERA-DOF.md) R-DOF-8.

## 1. Facts

| ID | Fact | Source |
| --- | --- | --- |
| F1 | Galaxy has no call from a world point to a screen point, and no getter for the camera roll, the camera height offset or a DOF value. | `natives.galaxy` |
| F2 | The damage event gives the attacking unit (`EventUnitDamageSourceUnit`) and the amount. It gives no point. | `natives.galaxy` |
| F3 | `DialogControlIsVisible` of a hooked layout frame the script never set is a trigger error. | `systems/scene.galaxy` |
| F4 | `libNtve_gf_SetDialogItemRotation` sets the frame's rotation in whole degrees. Which way a positive value turns on the screen is unconfirmed. | library source; open point 1 |
| F5 | The UI is 1200 units high (SPEC-CINEMATIC F2). | operator 2026-11-27 |
| F6 | A unit attribute is read per unit type (`UnitTypeTestAttribute`). The Alt+4 test Viking (stock `VikingFighter`) is the mechanical body of the test: the overlay follows `gv_tPSUNIT`, so the squad-controlled Viking shows the crack set. | `UnitData.xml`, `systems/hero_switch.galaxy` |

## 2. Design

### 2.1 State (`systems/hurt.galaxy`)

- `gt_HurtDamaged`: every unit damage event. It goes on only for a hero
  seat's own hero (`gv_tPSUNIT`), with damage above 0, outside a scene
  (R-HURT-4). Then `gf_HurtHit(player, damage, source unit)`.
- Hit share = damage / max life. Under `c_HURT_HIT_MIN` (0.01): counted in
  `gv_hurtSkips`, nothing else (R-HURT-3).
- Level = (share - 0.01) / (0.25 - 0.01), held to 0..1
  (`c_HURT_HIT_FULL` 0.25).
- Jolt = 0.02 + level x 0.10 camera height units (`c_HURT_SHAKE_LO`,
  `_HI`). A pod landing reaches 0.6. Time = 0.25 + level x 0.35 s
  (`c_HURT_TIME_LO`, `_HI`).
- A hit during a shake: the jolt is the larger of what is left and the new
  one; the end is the later of the two (R-HURT-2).
- The jolt left falls in a line from the hit to the end
  (`gf_HurtShakeLeft`). The direction of the hit against the camera yaw now
  splits it (`gf_HurtDirV`, `gf_HurtDirH`, unit vectors built with
  `PointWithOffsetPolar`, no trigonometric native): v ahead +1 to behind -1
  goes to the height offset, h left +1 to right -1 goes to the roll at
  `c_HURT_ROLL_PER_HEIGHT` (8) degrees per height unit. Both flip sign every
  tick (`gf_HurtShakeFlip`). A hit with no direction: v 1, h the alternating
  `gv_hurtSide`, the old up-down shake (R-HURT-1, operator 2026-12-06).
- A hit by another unit stores the world angle from the hero to it
  (`gv_hurtBearing`) and turns the arc on (`gv_hurtArcOn`). A hit with no
  unit, or by the hero, starts a shake without an arc and leaves the arc of
  a running shake alone (R-HURT-8).
- Health share h (`gf_HurtShare`): 0 at 60 % life and above, 1 at 15 % and
  below, a line between (`c_HURT_LIFE_START`, `_FULL`). 0 without a living
  hero.
- Counters for tests: `gv_hurtHits`, `gv_hurtSkips`, `gv_hurtLastShare`,
  `gv_hurtDofShare`.

### 2.2 Shake (`systems/quake.galaxy`)

The quake tick adds `gf_HurtShakeHeight` and `gf_HurtShakeRoll` to the
player's offsets after its own caps, then writes the camera as before. One
writer of the camera height and roll stays. The tick skips a player whose
input is held (a scene).

### 2.3 Blur (`systems/camera/dof.galaxy`, R-DOF-8)

In `gf_CameraDofApply`, after the aim and cinematic branches:

- near: outside the aim and cinematic mode, `k` rises by h toward
  `c_CAM_DOF_HURT_NEAR` (1.5, operator 2026-12-09: more than the zoom cap
  1.4), and the near start moves by h from 0.08 to
  `c_CAM_DOF_HURT_NEAR_START_FRAC` (0.03) x arm, so the fade end (0.044 x
  arm at h = 1) stays past it. The aim and cinematic mode keep their own
  near blur;
- far: always, `kf` rises by h toward `c_CAM_DOF_HURT_FAR` (2.5, operator
  2026-12-09: less; was 4.0). At h = 1 the far blur starts 1.0 past the
  focus and is full 4.8 past it. This is the one exception to R-DOF-4;
- at `c_CAM_DOF_STRENGTH` 0 the DOF is off only while h is 0 (R-DOF-5).

### 2.4 Overlay (`ScobaHurt.SC2Layout`, `ui/hurt_overlay.galaxy`)

- Frames, children of `GameUI`, hidden, no mouse, `RenderPriority` 300
  (the minimap border is 400, panels and dialogs 512 and up):
  `ScobaHurtStage0`..`2` and `ScobaHurtArc`.
- Each stage frame fills the screen: anchored to all four sides at offset 0,
  no size of its own. Its texture is square, stretched back to the screen
  aspect here, so the source aspect is what the player sees.
- Stage i comes in over the i-th third of h (`gf_HurtStageIn`). Blood: the
  stage fades out over the next third, so one overlay hands over to the
  next and the last stays; alpha = 230 x in x out (`gf_HurtStageAlphaAt`).
  The darkness lives in the colour; the alpha stays: the blood is darkened
  to the game's own maroon at build (`BLOOD_GAIN` 0.45 in
  `scripts/mapgen/hurt_textures.py`); the alpha of the source is untouched
  (operator 2026-12-06: 140 and 90 made it barely visible).
  Cracks: out stays 1, every stage stays on and adds up. Shown while its
  alpha is above 0.
- Set (`gf_HurtSetOf`): cracked glass for a hero type that is mechanical and
  has no biological attribute, blood for every other (R-HURT-6). The
  textures are sent when the set changes and h is above 0.
- Arc: 700 units a side, centred on the screen centre, red (255, 40, 30).
  The texture has its ring segment at the top. Turn =
  `c_HURT_ARC_TURN` x (bearing - camera yaw), in -180..180
  (`gf_HurtArcTurn`). Alpha = 255 x jolt left / jolt
  (`gf_HurtArcAlphaNow`): it goes with the shake.
- `gt_HurtOverlayTick`, every game loop, per hero seat. In a scene, in
  cinematic mode or without a living hero everything is hidden (R-HURT-7).
  A value is sent only when it changes. The frames are hidden by script at
  the hookup (F3).

### 2.5 Textures (`scripts/mapgen/hurt_textures.py`, R-HURT-9)

- Blood sources in `assets/ui/`: `hurt-blood0..2.png`, three CC0 full-screen
  overlays from OpenGameArt (GreyFrogGames), in rising cover.
  `hurt-sources.txt` holds title, author, address, license and SHA-256.
  `blood_source()` refuses a file with another hash.
- Crack sources outside the repository, in `$SC2_WORK/hurt-sources`:
  `Texturelabs_Glass_165L/148L/166L.jpg`, HD photos of broken glass. Their
  licence allows games but forbids sharing the files, so only the keyed
  overlays ship. `crack_source()` refuses another hash and stops with the
  path when a file is missing.
- Keying (`key_crack`): the background is the median brightness of the
  border (black on the bullet-hole photo, mid grey on the others); a line's
  distance from it x 2.5 is its alpha, so dark and light cracks both show
  and keep their colour. `place` rolls each photo so its impact sits off the
  screen centre (`CRACK_AT`), leaving the middle readable.
- Both sets are stretched to 1024 square (`texels.resize_rgba`, Lanczos on
  premultiplied colour); the full-screen frame stretches them back.
- The arc: a white ring segment, 50 degrees each side of the top, with a
  soft edge; the layout tints it.
- Output: `Ico\ScobaHurtBlood0..2.dds`, `Ico\ScobaHurtCrack0..2.dds`,
  `Ico\ScobaHurtArc.dds`, DXT5, one level. The build step `assets/hurt
  textures` writes them; `mapbuild/validate.py` holds the built map to them.

## 3. Open points

1. The arc's turn direction. `c_HURT_ARC_TURN` is -1 on the reading that a
   positive rotation turns clockwise and that a positive world angle is to
   the camera's left. The profile proves the number sent; the operator sees
   whether the arc stands on the attacker's side (O-HURT-4). If it is
   mirrored, the constant becomes 1.
2. Whether the game loads the 7 textures is unconfirmed until a game shows
   them (a missing texture shows nothing or the engine's own square).
3. `c_triggerControlPropertyAlpha` on a hooked image is used by the zone
   flags too; that it fades these frames is for the operator's look.
4. The numbers of R-HURT-2, the crack impact places and the key gain are the
   agent's first values.

## 4. Test

`scripts/playtest.sh hurt [group]` (`galaxy/hurt.galaxy`,
`profiles/hurt.py`). Groups: `shake`, `blur`, `splats`, `arc`, `scene`.
Real damage comes from a stunned enemy Zergling (`UnitDamage` with the
map's `AutoTurret` effect, 25). The hero's max life is 5000 in the run, so
that effect alone is a 0.5 % hit; a bonus makes 10 % and 30 %.

- `shake` (R-HURT-1 to 3): no hit, no offset (negative). A 0.5 % hit
  lands (life falls), is skipped, no offset (negative). A 10 % hit: one
  hit counted, the largest height offset and the shake time fit the share
  the map banked, the height flips its sign, and the shake is over a second
  later. A 30 % hit: stronger, at the cap. Damage to the Zergling: no hit
  counted (negative). The camera faces east: a 10 % hit from east and west
  shakes the height and leaves the roll near 0, from north and south it
  tilts the roll and leaves the height near 0; the signed offsets of the
  opposite pair point opposite ways. A hit with no source shakes both
  channels (negative for the direction split).
- `blur` (R-DOF-8): at full life the share is 0 (negative). At 40 % the
  near and far values stand at their share of the way; at 15 % and 5 %
  near 1.5 and far 2.5. Aiming at 15 %: near 1, far 2.5. Aiming at full
  life: far 0 (negative, R-DOF-4). Healed and out of the aim: the values
  of the start.
- `splats` (R-HURT-5 to 7): 0 at full life (negative). At 40 %: two blood
  stages, the first handing over to the second, the third hidden; at 15 %
  the last blood stage at full alpha, the one before it gone or still fading
  while regen creeps over 15 % (a window of one or two shown). Cinematic
  mode: 0 shown, the blur stays; off: the last stage again. Healed: 0. The
  Alt+4 Viking at 40 %: the crack set with the first stage still full; at 15 %:
  all three full. Tosh again: the blood set (negative: the crack set stays
  on no biological hero).
- `arc` (R-HURT-8): a hit from the east, north, west and south: no arc
  before, the arc shown, the bearing within 5 degrees, the turn sent fits
  the bearing and the camera yaw, a quarter turn between two; no arc a
  second later. Negatives: `gf_HurtHit` with no unit and with the hero as
  the source shakes and shows no arc; a hit in cinematic mode shakes and
  shows no arc. A hit with no unit during a shake keeps that shake's arc.
- `scene` (R-HURT-4, 7): in a scene of the harness's own owner bit a hit
  lands, counts nothing, and no overlay is shown (negatives); after the
  scene the overlays are back.

Read from the engine: life, the frames' shown state
(`DialogControlIsVisible`), the camera yaw. The camera height offset, the
roll and the DOF values have no getter (F1): the checks read what the map
wrote. A dead hero's clear screen is unrun: a death starts the drop scene,
which `scene` stands in for.

Host tests, `scripts/testkit/tests/hurt/`:

- `test_hurt_textures.py`: the sources and their hashes, the missing crack
  store, the key and the impact place, each stage full screen with a solid
  part and a readable middle, the colours, the arc's shape, the DXT5 output,
  the built-map check and its negatives;
- `test_hurt_profile.py`: the profile's numbers are the map's constants;
  its formulas are the map's; the harness's hits are the shares the checks
  expect; the checks pass on the data a correct map banks and fail on each
  wrong value and on a missing one;
- `test_hurt_wiring.py`: the layout frames and textures the script names,
  hidden, no mouse, under the other layouts; the include order; the hooks
  in the quake tick and the DOF; the hides.

## 5. State

| ID | State | Evidence |
| --- | --- | --- |
| R-HURT-1..3 | [verified] | Run hurt 20261206-012819, full: failures 0. The shake group covers the direction split (east/west height, north/south roll, opposite signs, no-source both). |
| R-HURT-4..8, R-DOF-8 | [verified] | Run hurt 20261206-012819, full: failures 0 (blur, splats, arc, scene groups). |
| R-HURT-9 | [built] | Host tests pass (`test_hurt_textures`). The textures load in run 20261206-012819; their look is O-HURT-3/4. |
| Shake feel, blur look, overlay look, arc look and side | [operator] | O-HURT-1 to 4 |
