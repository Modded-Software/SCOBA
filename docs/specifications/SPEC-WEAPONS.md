# SPEC-WEAPONS: Weapon Mechanics (Heroes)


**Status:** Not built. Every row below is `[planned]` until a run backs it.
Contract: docs/requirements/REQ-WEAPONS.md.

## 0. State of the requirements

| Requirement | State | Backing run |
| --- | --- | --- |
| R-WPN-1, 2, 5 | [verified] | (magazine, current build): the loaded and capacity numbers read 30/30 on Tosh only, the loaded text padded to two digits (00, 07, 30, 100) and the capacity text padded to three digits (000, 006, 030, 100). The numbers sit ABOVE their buttons with a `/` between them, and the reload icon is a magazine clip built from the operator's reference image (section 4); the position, separator and icon look are operator checks |
| R-WPN-3, 4, 6 | [verified] | (reload): R casts 1.5 s then 1 s cooldown, a second inside refuses, a shot during the cast fires nothing, the autocast toggles; a full clip refuses the reload (no cast, no play, one refusal) |
| R-WPN-7 | [verified] | (magazine): running out of ammo triggers the reload automatically even with the autocast off; the emptying shot starts a cast, loaded 0, Reloading on, Auto off |
| R-WPN-10 | [verified] | (reload): the upper bracket `SCOBAUp` plays the reload clip during the first cast (2666 ms, the `Stand Arm` length) and the second (2666 ms), and it is absent before, between and after (engine anim-length, unscaled); the clip turns the shoulder joint `BoneArmR` 20 deg about X and contracts the elbow 60 deg so the gun barrel points up (measured Z 0.61), the left hand grips near the right hand's handle (blend 0.3, CCD IK reach error 0.002), the rest stand (heroanim check_reload_arm / check_reload_grip); the weapon-up look and collar motion are operator accepted (O-WPN-8) |
| R-WPN-11 | [partial] | the engine cooldown clock shows on the button (reload run); the pulse look is O-WPN-3 |
| R-WPN-12 | [verified] | (reload, wp_reloaddrop): dropping the aim mid-cast to a stand then a walk keeps the reload clip playing (during/stand/walk IsStand=True, Reloading=True, 2666 ms) and the cast completes (after IsStand=False); the hero walks 1.62 cells while reloading |
| R-WPN-20 | [verified] | (magazine): consumption on: ten shots 30→20, thirty →0 and the empty clip auto-reloads, an empty clip fires nothing (the press counted blocked, delta 1 / shot 0), a fresh body returns full |
| R-WPN-30 | [verified] | (recoil): the CS 1.6 source model (data/weapon_recoil): a burst of eight grows the index to 8 and the cone to the accuracy cap (344 vs the base 53), a pause steps the index to 0 and the cone to base |
| R-WPN-31 | [verified] | recoil: standing 53 <= slow walk (crouch) 53 < moving 539 < airborne 1198 |
| R-WPN-33 | [partial] | the shot's pick and proxy read the deviated ray and the deviation clears after the shot (recoil run); the miss feel is O-WPN-5 |
| R-WPN-34 | [verified] | recoil: Kerrigan's aim shot fires (9) but raises no recoil index and no deviation |
| R-WPN-40 | [verified] | (crosshair, current build): the panel, dot and four arms hook up and show in TPS; the build check holds the stock texture gone |
| R-WPN-41 | [verified] | crosshair: the gap orders standing 5 < moving 20 < airborne 26 (clamped) and shrinks back to 5 |
| R-WPN-42 | [verified] | crosshair: the dot and an arm read back the kind colour gf_ReticleColor asks for (enemy 14/99/14, friendly 99/89/9, the engine's rounding); the two kinds differ |
| R-WPN-43 | [verified] | crosshair: cinematic hides the drawn crosshair and shows the pixel one; the cinematic layout check is unchanged |
| R-WPN-44 | [verified] | the build check holds no AcceptsMouse on any crosshair part; the show/hide follows the TPS, cinematic and input-hold rules (crosshair) |
| R-WPN-50 | [verified] | (grenade): the button, icon and cooldown label hook up; shown for a controlled Tosh with the chosen type, its icon; hidden with no rank and on Kerrigan |
| R-WPN-51 | [verified] | grenade run: Ctrl+G / wheel cycle Stun and Burning (seq 2020); the wheel while G held changes the type, keeps the aim and sets the zoom-block flag the camera handler reads; the live wheel feel is O-WPN-4 |
| R-WPN-52 | [verified] | grenade run: the button click and a G hold enter the phase; 12 path dots and the landing marker are made; the pose bracket is the unchanged gf_GrenadePoseTick (its look is O-WPN-4) |
| R-WPN-53 | [verified] | grenade run: the click in the phase throws once, fires no shot (delta 0) and picks no UI target |
| R-WPN-54 | [verified] | grenade run: the button shows the 8 s cooldown after a throw; rank 0 hides the button and is never chosen. The no-energy throw is the unchanged gf_GrenadeThrowAt (upgrades grenade group) |
| R-WPN-55 | [verified] | grenade run: a hero switch, death and a reload cast end the button phase with no throw and the dots removed; the input-hold end is the same gf_GrenadePhaseTick condition |
| R-WPN-56 | [verified] | (grenade): an Explosive throw takes 20 from the enemy and 0 from Tosh, an own and an allied unit (the search filters exclude Self, Player, Ally) |
| R-WPN-57 | [verified] | grenade run: 13 actors made at the phase start, the path follows the aim when it moves, all removed at the phase end |
| R-WPN-60 | [partial] | the reload cast plays SoundData `ScobaReload` (the CS 1.6 generic reload foley) at the cast start, at 30% volume: the 2D copy for the reloading seat, the 3D sound on the hero for the others; the cast runs clean (reload). At Normal, Slow and Slower the seat's copy is the speed's `…Seat` entry (Mode 2D) and the others' the 3D entry (Mode 3DWorld, 15 seats): `bullettime sound` run `20261216-161358`; `weapons reload` run `20261216-161638`. Where it is heard and the sound itself are O-WPN-9 |
| R-WPN-61 | [partial] | Tosh's shots play SoundData `ScobaToshShot` (the CS 1.6 unsilenced M4A1, both variations, random) from the script, one per shot (`gf_ShotSound`): the 2D copy for the shooter, the 3D sound on the hero for the others; `ToshAttack` and `SCOBAToshAirAttack` have no launch sound; 30% volume; the shots fire clean (recoil). One sound per shot effect; at Normal, Slow and Slower the shooter's copy is the speed's `…Seat` entry (Mode 2D) and the others' the 3D entry (Mode 3DWorld): `bullettime sound` run `20261216-161358`. Where it is heard is O-WPN-10 |

## 1. Modules

| File | What it holds |
| --- | --- |
| `systems/weapons/magazine.galaxy` | The loaded count, the reload cast, R, auto-reload, the label texts |
| `systems/weapons/recoil.galaxy` | The recoil index, the spread, the ray perturbation; reads the data profile. No camera kick |
| `data/weapon_recoil.galaxy` | The AK-47 dispersion profile from the CS 1.6 source: accuracy curve, per-stance spread, recovery |
| `systems/weapons/crosshair.galaxy` | The drawn crosshair: hookup, gap, tint, show |
| `systems/upgrades/grenade.galaxy` | Reworked: the ability, the cycling, the targeting phase, the flight path |
| `ui/weapons_labels.galaxy` | The two button numbers and the `/` separator: hookup, text, show, pulse |
| `Base.SC2Data/UI/Layout/Custom/ScobaWeapons.SC2Layout` | The label frames above the command buttons, the `/` separator, the reload pulse, the grenade button frame |
| `Base.SC2Data/UI/Layout/Custom/ScobaTps.SC2Layout` | The drawn crosshair frames in place of the stock image |
| `Base.SC2Data/UI/FontStyles.SC2Style` | `SCOBAWeaponAmmo` 48 / `SCOBAWeaponSlash` 32 / `SCOBAWeaponClip` 27 bold (15 % under the slash), colour 9AFEBD, visible when disabled; `SCOBAWeaponCount` 40 bold for the grenade cooldown |
| `Base.SC2Data/GameData/AbilData.xml`, `ButtonData.xml`, `UnitData.xml`, `ActorData.xml` | The reload ability, its face and card slot; the grenade dot actor; the M4A1 foley on the Tosh shot launch assets (section 3.7); the grenade takes no ability (section 7) |
| `Base.SC2Data/GameData/SoundData.xml` | `ScobaReload`, `ScobaToshShot`: the CS 1.6 reload and M4A1 shot foley (section 3.7) |
| `res/audio/ScobaReload.wav`, `ScobaToshShot1/2.wav`, `scripts/mapbuild/audio.py` | The CS 1.6 foley sources; the build encodes each to `Assets\Sounds\*.ogg` |
| `scripts/mapgen/reload_icon.py`, `assets/ui/reload-clip.jpeg` | The reload magazine-clip icon builder and the operator's reference source (section 4) |
| `scripts/heroanim/rig.py`, `assets.py`, `validate.py` | The upper-body idle clip bake and its check |
| `scripts/mapgen/checks/aim_shot.py`, `tps_overlay.py`, `upgrade_data.py` | Build checks: the cooldown ban, the crosshair layout, the 32-ability cap |
| `scripts/testkit/galaxy/weapons.galaxy`, `scripts/testkit/profiles/weapons.py` | The harness and the assertions |

`systems/aim.galaxy` keeps `gf_ReticleKind` and `gf_ReticleColor`; the tick
calls the crosshair module instead of tinting one image. `systems/aim_shooting.galaxy`
asks the recoil module for the perturbed ray. `core/constants.galaxy` holds
the shared names.

Map cleanup: three hand-placed `RaynorCommando` units
(Objects Ids 308/309/310, player 1) were stray Jim Raynors with no script or
trigger reference; they are removed from `src/SCOBA.SC2Map/Objects`.

## 2. Magazine and Weapon Reload (R-WPN-1 to 7, 20)

Data:

- `CAbilEffectInstant id="SCOBAWeaponReload"`: `Effect` a dummy
  (`SCOBAWeaponAttackDummy` pattern), `Flags AutoCast` 1 with `AutoCastFilters`
  excluding every target: the engine never casts it on its own (the
  `SCOBAAutoAttackStatus` pattern, AbilData.xml). The right click autocast is
  the auto-reload toggle (R-PNC-49a pattern; confirmed in run). The ability gives the button, the autocast and the
  order; it executes at once. A `CAbilEffectTarget` self-cast was tried for an
  engine `CastIntroTime` cast bar (stock `Snipe` 0.5) and its order never
  executed, so the script owns the cast instead:
  `gf_MagCast` sets reloading and `gv_magCastUntil` 1.5 s ahead, the 0.0625 s
  tick ends it (`gf_MagEnd`). The 1 s cooldown is set at the cast end through
  `gf_AbilClockSet` (systems/attack_clock): the build bans
  `UnitAbilityAddCooldown` outside that module (mapgen/checks/aim_shot), so
  attack_clock holds the one generic ability-clock setter.
- `CButton id="SCOBAWeaponReload"`: a magazine clip icon (O-WPN-1), hotkey R,
  name "Weapon Reload".
- `Tosh` (the parent body): `AbilArray Link="SCOBAWeaponReload"` in the slot
  the unused `Apocalypse` held; `LayoutButtons
  Face="SCOBAWeaponReload" AbilCmd="SCOBAWeaponReload,Execute" Row="0"
  Column="1"`. The list stays at the engine's 32 (SPEC-UPGRADES 0). Kerrigan
  and the squad copies do not get it.

Script (`magazine.galaxy`):

- `gv_magLoaded[p]`, `gv_magCapacity[p]` (30 on Tosh, 0 elsewhere),
  `gv_magReloading[p]`, `gv_magAuto[p]`, counters `gv_magReloads`,
  `gv_magRefused`, `gv_magShotsBlocked`.
- `c_MAG_INFINITE = false`: consumption on. `gf_MagShot`
  spends one loaded round per shot, down to 0 (R-WPN-20). The constant is the
  one place to flip consumption off (the count then stays at the capacity).
- R key trigger calls `gf_MagReload`: refused while reloading, while dead,
  inside the cooldown, and on a full clip. An accepted order calls `gf_MagCast`.
- The cast: `gf_MagCast` sets `gv_magReloading` and `gv_magCastUntil`, adds the
  `SCOBAReloading` behavior (it disables `CAbilAttack`), plays the reload
  bracket (section 3) and sends the label pulse. The tick ends the cast at
  `gv_magCastUntil`: `gf_MagEnd` clears reloading, fills the magazine, removes
  the behavior, clears the bracket and sets the 1 s cooldown (`gf_AbilClockSet`).
- `gf_MagCanShoot`: false while `gv_magReloading`, and false for Tosh with an
  empty clip when consumption is on. `gf_AimShotPress` and `gf_AimShotHold` ask
  it (R-WPN-6); a blocked press counts `gv_magShotsBlocked`. A squad member
  keeps its own weapon (the empty test binds Tosh only).
- Auto-reload: after a shot that leaves loaded 0 with consumption on,
  `gf_MagReload` runs regardless of `gv_magAuto`. The shot that empties the clip
  starts the cast (R-WPN-7).
- The labels: `ui/weapons_labels.galaxy` hooks the two label frames
  (section 4) and writes the numbers when they change; shown only while the
  controlled unit is Tosh.

## 3. The reload animation (R-WPN-10, 11, 12)

- `HeroRig` gains `reload_source` (Tosh: his stock stand clip; the bake
  fails when the model has no such clip), the shoulder turn `reload_arm_root`/
  `axis`/`sign`/`degrees` (Tosh: `BoneArmR`, X, +1, 20), the elbow contraction
  `reload_elbow_root`/`axis`/`sign`/`degrees` (Tosh: `BoneForeArmR`, X, +1, 60)
  and the off-hand grip `reload_grip_hand`/`reload_weapon_bone`/`reload_grip_joints`/
  `reload_grip_ref`/`reload_grip_blend` (Tosh: `BoneHandL`, `Unit_Terran_Tosh_Gun`,
  `BoneForeArmL`/`BoneArmL`/`BoneShoulderL`, `BoneHandR`, 0.3).
  `scripts/heroanim/assets.py` bakes one upper-body-only clip
  `Stand Arm` from the stand, spine up, legs untouched, looping.
  `raise_reload_arm` turns the shoulder joint 20 deg and contracts the elbow
  60 deg, each held for the clip; the hand and weapon follow through the bone
  hierarchy and every other bone keeps the stand idle. The shoulder joint is
  `BoneArmR`; `BoneShoulderR` is the clavicle and shrugs the neck (operator). The stand idle does not key the elbow, so `_hold_rotation` adds
  its track from the rest pose. Together they point the gun barrel up (measured
  barrel Z 0.61, up-forward); copying the aim source's arm frame pointed it down.
  `attach_reload_grip` then keeps the left hand on the weapon: the grip point
  blends from the right hand's handle grip (`reload_grip_ref`, blend 0) toward the
  stand off-hand position (blend 1), so the off hand grips near the handle rather
  than far along the barrel. Tosh uses blend 0.3. CCD IK on
  the left arm joints reaches the grip after the weapon rises (reach error 0.002).
  The raised weapon sits above the left arm's shoulder-and-elbow reach, so the
  clavicle must rise to keep the hand on it: the closer grip cuts the change
  from the stand to clavicle 38.6 deg / shoulder joint 35.8 deg / elbow 0 deg
  (the far barrel grip needed 53.8 / 63.9 / 43). A lower weapon raise trades
  barrel height for less collar motion (right elbow 40 deg: barrel Z 0.56,
  clavicle 31.9 deg). The operator accepted the look at the current raise
  (O-WPN-8).
- Priority 16: above the weapon aim pose (11), the aim shot (12), the
  grenade pose (13) and throw (15). Entering a reload ends a grenade
  targeting phase first, so the two never stack.
- The script plays it on the upper bracket `SCOBAUp`
  (`c_ANIM_BRACKET_UPPER`) at the cast start (`MakeMsgAnimPlay`, play forever,
  blend 0.15), replacing the aim pose by priority 16. `gf_AnimAimPitchTick`
  and `gf_AnimTargetPitchApply` early-return while `gv_magReloading`, so the
  aim pose does not re-play over the cast. The cast end clears `SCOBAUp`
  (blend 0.15) and resets the aim pitch steps to 0; the legs keep their clips,
  so the transition is upper body only (R-WPN-10).
- Dropping the aim mid-cast must not interrupt the reload (R-WPN-12, operator). `gf_AnimUpperSet` early-returns and `gf_AnimUpperClear` skips the
  `SCOBAUp` clear while `gv_magReloading`, so the aim-end reset and the FSM's
  non-aim upper path leave the reload clip playing. `gf_MagBracket(false)` resets
  `gv_animUpperState` to `c_ANIM_UPPER_NONE` and the clip index to -1 at the cast
  end so the FSM can re-play it next reload. The `wp_reloaddrop` scenario drops
  the aim to a stand then a walk mid-cast: the clip stays (IsStand=True,
  Reloading=True, 2666 ms) through both, the hero walks 1.62 cells, and the cast
  completes (after IsStand=False).
- A side bracket `SCOBAReload` stays behind the aim pose.
  `SetAnimationTime` to frame 0 stops the play and an instant `AnimClear`
  before the play cancels it. Playing on `SCOBAUp` replaces the aim pose, so
  the reload is visible.
  The reload group proves the render with the engine's own anim-length query
  on the upper bracket (`AnimLengthQueryByName`, unscaled, / `AnimLengthSync`):
  the reload clip plays during the first cast (2666 ms, the `Stand Arm` length)
  and the second (2666 ms), and is absent before, between and after. A play
  counter alone cannot prove this. The weapon-up look is operator accepted (O-WPN-8).
- `heroanim.validate` checks the clip, its priority, that it keys no lower
  bone, that the shoulder and elbow tracks hold the source bone turned by the
  rig's raise angles (`check_reload_arm`), and that the off hand reaches the
  weapon grip (`check_reload_grip`). Host test beside `test_hero_throw.py`.
- The button indication: the engine cooldown clock of the cast and the
  cooldown, plus the clip number pulse of section 4 (O-WPN-3).

### 3.7 Weapon sounds (R-WPN-60, 61)

The CS 1.6 foley is copied from the operator's Counter-Strike install
(`cstrike/sound/weapons/`) into `res/audio/` and encoded by
`scripts/mapbuild/audio.py` to `Assets\Sounds\*.ogg` on every build.
`Base.SC2Data/GameData/SoundData.xml` declares the `CSound` entries:

- `ScobaReload` (R-WPN-60): the generic reload (`generic_reload.wav`, 1.56 s,
  about the 1.5 s cast), one `AssetArray`, Category Combat, 3D,
  `Volume` -10.5 dB (the 30% the script played it at before).
  `gf_MagCast` plays it at the cast start through `gf_BtSoundOnHero`
  (`systems/time/bullet_time.galaxy`, below). Under bullet time
  `gf_BtSound` picks the slowed copy (REQ-BULLET-TIME R-BT-6).
- `ScobaToshShot` (R-WPN-61): the unsilenced M4A1 fire, both variations
  (`m4a1_unsil-1.wav`, `m4a1_unsil-2.wav`) as two `AssetArray` entries,
  Category Combat, 3D, a random variation per shot. The script plays it at
  every Tosh shot (operator 2026-12-16, so bullet time can pick a slowed
  copy): `gf_ShotSound` (`systems/combat_cooldown.galaxy`), from the shot
  effect event (`ToshU`, `SCOBAToshAirU`), through `gf_BtSoundOnHero` at
  `c_SHOT_SOUND_HEIGHT` 1.0 and `c_SHOT_SOUND_VOLUME` 60% (operator
  2026-12-16; the reload passes 100%). Until
  2026-12-16 it rode the weapon's launch assets (the muzzle flash).
- Who hears what (`gf_BtSoundOnHero`, operator 2026-12-16): the shooter's
  seat hears the 2D copy `<sound>Seat` (`ScobaToshShotSeat`,
  `ScobaToshShotP80Seat`, `ScobaToshShotP60Seat`, `ScobaReloadSeat`,
  `…P80Seat`, `…P60Seat`: `Mode 2D`, parent the 3D entry) with `SoundPlay`;
  every other seat hears the 3D sound on the hero with `SoundPlayOnUnit`.
  Why: a 3D sound is heard from the camera target. Aiming, the camera
  follows the hero and a proxy at the aim point (`gf_AimCameraSet`,
  `systems/aim.galaxy`), so its target is the aim point. The shooter heard
  his own 3D shot and reload where he pointed, and nothing pointing at the
  sky (operator 2026-12-16); the same held for `SoundPlayOnUnit`,
  `SoundPlayAtPointForPlayer` at the hero and a sound actor in his scope.
  This is inferred from the operator's report and the aim camera; no test
  can read where the engine places a sound. Other 3D sounds are heard the
  same way while aiming.
  `ActorData.xml` overrides `ToshAttack` (the ground shot,
  `effectAttack="ToshU"`) and `SCOBAToshAirAttack` (the air shot) with
  `LaunchAssets Sound=""`, so the engine plays no second shot sound. The stock impact sound
  (`Tosh_AttackImpact`) stays the weapon's own at the target. A wide
  `RolloffSize` (30) keeps it audible. The
  `aim_shot.py` build check locks the empty launch sound on both actors. Other heroes
  and driven members keep their own sound.

Both foleys sit at 30% of their first level: the reload
play volume 100 → 30, and the shot `CSound` `Volume` −10.5..−8.5 dB (−10.5 dB is
about 0.3 amplitude). How loud is right is an operator check.

How each sounds is an operator check (O-WPN-9, O-WPN-10); the tests prove the
cast and the shots run clean with the sound calls in place, rather than the audio.

## 4. The button numbers (R-WPN-1, 2)

The stock command card frames (core mod `ui/layout/ui/commandpanel.sc2layout`,
instance in `gameui.sc2layout:133`):

- `UIContainer/ConsoleUIContainer/CommandPanel/CommandButton00`: row 0,
  column 0, the Attack & Cooldown button.
- `CommandButton01`: row 0, column 1, the Weapon Reload slot.
- `CommandButton05`: row 1, column 0, the grenade slot.

`ScobaWeapons.SC2Layout` puts the three labels (`ScobaAmmoLabel`,
`ScobaSlashLabel`, `ScobaClipLabel`) under `ConsoleUIContainer`, outside the
command buttons: a `CommandButton` clips its children, so a label above the
button never drew. They are anchored
to `CommandPanel/CommandButton00` / `01` and sit ABOVE the buttons (Top
`Min -52`, Bottom `Min -4`), reading as one line "16/30": the loaded number
right-aligned to the slash (Right `Max -8`), the capacity left-aligned after
it (Left `Min +12`, 4 px of left margin after the slash; operator 2026-12-15), the `/` centred at the button boundary (Left/Right
`Max ∓16`, a 32 px zone: 24 px truncated the glyph to "...", operator), all baselines at the bottom. The number zones reach past the
76 px button into the empty space above the card (ammo Left `Min -40`,
capacity Right `Max +16`): the button width minus the slash gap left 60 px
and truncated "30" at height 48 to "...". Three styles
(`FontStyles.SC2Style`): `SCOBAWeaponAmmo` height 48 not bold on the regular
face (`#FontStandard`), `SCOBAWeaponSlash` height 32 not bold (`#FontStandard`),
`SCOBAWeaponClip` height 27 bold on the bold face (`#FontHeader`, 15 % under
the slash's 32); all colour
9AFEBD as hex (the comma form is ARGB and inverted it)
with the same `disabledcolor` and `highlightcolor`, so the numbers stay visible
on a disabled command button (the stock black disabledcolor made them
invisible). `RenderPriority` 517 (above the suggested label's 516),
`AcceptsMouse` false. The script pulses the clip alpha (40..100, 0.5 s) while
the reload casts (`ui/weapons_labels`). The original
`ScobaWeaponCountTemplate` / `SCOBAWeaponCount` (centered bold white 40)
stays for the grenade cooldown label. The look is O-WPN-2; the styles, anchors
and the non-clipping parent are the host test's (`test_weapon_counts`).

The Weapon Reload icon is a magazine clip built from the operator's reference
image `assets/ui/reload-clip.jpeg`.
`scripts/mapgen/reload_icon.py` turns the grayscale to alpha (white RGB,
cutoff 25, pad 6, crop to a 64 px square, LANCZOS), encodes BC3 and writes
`Ico\ScobaReloadIcon.dds`; the build step "reload icon" runs it and
`validate.world` checks it. `ButtonData.xml` `SCOBAWeaponReload` Icon and
AlertIcon point at it. The icon look is an operator check.

`ui/weapons_labels.galaxy` hooks the two numbers and the slash by name
(`DialogControlHookupStandard`, the `ui/zones_minimap.galaxy:125` pattern),
writes the text with `DialogControlSetPropertyAsText` when the value
changes, shows them only for a controlled Tosh, and sends `Reload` / `Done`
on the cast edges. The clip label text is the capacity, static per body,
padded to three digits by `gf_WeaponsClipText` (a leading zero under a
hundred, e.g. 030; operator 2026-12-15). The loaded label text is padded to
two digits by `gf_WeaponsAmmoText` (a leading zero under ten), so the numbers
keep their width.

## 5. Recoil and dispersion (R-WPN-30 to 34)

`data/weapon_recoil.galaxy` holds the profile (the AK-47 baseline, operator); `systems/weapons/recoil.galaxy` reads it, one state per player.
The numbers are copied verbatim from the CS 1.6 source (section 9):

- `gv_recoilShots` (`m_iShotsFired`), `gv_recoilStepAt` (the next recovery
  step), `gv_recoilSpread` (the current cone, radians), counters and raw values
  for the tests.
- Stance (`gf_RecoilStance`): airborne while the jump is in the air; a
  movement key with the slow ramp (`gv_slowRamp`) at or over 0.5 is the crouch
  (the slow walk); a movement key with the ramp under 0.5
  is moving; else standing. Four stances: stand, move, air, duck.
- Accuracy (`gf_RecoilAccuracy`, `CAK47::AK47Fire`): `acc(n) = n^3/200 + 0.35`,
  capped at 1.25; `n <= 0` is the deploy accuracy 0.2. The cap is reached at
  n 6. The cube is taken as an int then `IntToFixed` and divided by 200, so the
  20.12 fixed point keeps it (a 0.0001 constant would read 0).
- Spread (`gf_RecoilSpreadOf`, `PrimaryAttack`): `add(stance) + mul(stance) *
  acc`. Stand and duck `0 + 0.0275*acc`; move `0.04 + 0.07*acc`; air
  `0.04 + 0.4*acc`. Base cones (acc 0.2): stand/duck about 0.0054, move about
  0.0537, air about 0.1196; the stand cap (acc 1.25) about 0.0342.
- Shot count (`gf_RecoilShot`): the count rises, capped at 15; the accuracy and
  the cone follow. The camera takes no kick: the TPS camera orbits behind
  the hero, far from the gun. The weapon model
  keeps its aim-attack kick animation, and damage and environment keep the quake
  shake (`systems/quake`, height + roll). Tosh's fire period is 0.15 s.
- Recovery (`gf_RecoilStep`, `ItemPostFrame`): 0.4 s after the last shot the
  count steps down once per 0.0225 s to zero; the cone follows the count and
  the stance each loop.
- `gf_RecoilAim`: perturbs the true camera ray by the cone (`FireBullets3`).
  Right vector from the yaw + 90; up = right cross dir. Each axis offset is
  the sum of two uniform randoms minus 1, times the spread (the triangular
  bias). The result is normalized; no circular rejection (`FireBullets3` has
  none).
- `gf_AimShotPress` and `gf_TpsProxyPlace` take the perturbed ray for the
  pick and the proxy (R-WPN-33). `gf_ReticleKind` keeps the true ray
  (R-TPS-23 to 26). Only Tosh's aim shots call it (R-WPN-34).
- The crosshair gap reads `gv_recoilSpread`: one writer, one value
  (R-WPN-41).

## 6. The drawn crosshair (R-WPN-40 to 44)

`ScobaTps.SC2Layout`: the `ScobaCrosshair` Image (stock
`cursor-target-none.dds`) becomes a Frame, 64 x 64 at the screen centre,
`AcceptsMouse` false. Children:

- `Dot`: the cinematic disc (`CineDotTemplate`, `Ico\ScobaCineDot.dds`,
  2 x 2, the minimum size), centred.
- `Arm0` to `Arm3`: solid line Images (`TextureType` None), 2 x 6 above and
  below, 6 x 2 left and right. No texture: a tinted rectangle.

`systems/weapons/crosshair.galaxy` hooks the panel and the five children
(`DialogControlHookupStandard` + `DialogControlHookup`, the
`gf_CineReticleHookup` pattern). Each reticle tick (0.01 s, the existing
`gt_AimCursorTick`):

- gap = clamp(`c_GAP_MIN` 4 + `gv_recoilSpread` * `c_GAP_SCALE` 300,
  `c_GAP_MIN`, `c_GAP_MAX` 26) UI units (O-WPN-6). At the standing base the
  gap is 5; at the burst cap 15; moving 20; airborne clamps to 26.
- The arms move with `DialogControlSetPosition` (`c_anchorTopLeft`, integer
  offsets, the `ui/zones_minimap.galaxy:127` pattern): offset gap from the
  centre on their axis. Only when the gap changes by a whole unit.
- All five parts take `gf_ReticleColor(kind)` (R-WPN-42).
- Show and hide stay with the tick's existing rules: the free cursor,
  cinematic mode and the input hold hide it (R-WPN-44).

Cinematic mode keeps `ScobaCineCrosshair` untouched: fixed 10 x 10, tint
only (R-WPN-43, R-CINE-12). The build check holds both layouts: no
`AcceptsMouse` true on any crosshair part, the stock texture gone from the
TPS one, the cinematic frames unchanged. `mapgen/checks/tps_overlay`
`check_crosshair` checks the drawn frame
  (Dot and Arm0 to Arm3, solid arms, no stock texture, no mouse).

## 7. Grenades as an ability (R-WPN-50 to 57)

The ability list is full at 32 (SPEC-UPGRADES 0), so the grenade takes no
engine ability slot. Its button is a map-drawn frame
over the command card slot, and the script runs the targeting, the cooldown
and the throw. R-WPN-50's "ability" reads as this button with its cooldown,
targeting texture and pose.

Data / layout:

- `ScobaWeapons.SC2Layout`: a `ScobaGrenadeButton` Button frame over
  `UIContainer/ConsoleUIContainer/CommandPanel/CommandButton05` (row 1,
  column 0), the slot the engine leaves empty. It carries the chosen type's
  `Icon` Image and a `Cd` Label (the cooldown whole seconds). `AcceptsMouse`
  true on the button only; a click trigger enters the targeting phase. The
  script shows the slot and the button only for a controlled Tosh with a
  chosen type of rank above 0.
- The three type icons of SPEC-UPGRADES 4 (the upgrade card's own:
  mindblast, nuclearstrike, shredderirradiate); the script swaps the `Icon`
  Image on a cycle. No `CButton`, no `CAbilEffectTarget`, no `AbilArray`
  entry.
- `ActorData.xml`: `ScobaGrenadeDot`, a persistent `CActorModel` (the
  `TossGrenadeWeapon` model at 0.15 scale) for the flight path dots and the
  landing marker. Model and tint: O-WPN-4.

Script (the reworked `grenade.galaxy`):

- Cycling: G tap as today; Ctrl+G (a `c_keyModifierStateRequire` ctrl
  trigger, the plain-G down trigger excluding ctrl) and a wheel trigger
  (`TriggerAddEventMouseWheel`, the `camera.galaxy:124` pattern) call
  `gf_GrenadeCycle`. The wheel cycles while G is held; the camera distance
  handler skips a spin while `gf_GrenadeZoomBlocked` (G held) is true
  (R-WPN-51).
- Targeting phase: a hold of G past `c_GRENADE_TAP`, or a click on the
  button (`gf_GrenadeButtonPress`), sets `gv_grenadeAim` and plays the pose
  bracket as today (`gf_GrenadePoseTick`). `gf_GrenadePhaseTick` runs every
  loop: the button (`gf_GrenadeButtonTick`) always, and the pose, the path
  and the end conditions for a phase the button entered with G not held.
  The targeting marker is one `ScobaGrenadeDot` actor at the cut aim point
  (R-WPN-52); its look is O-WPN-4.
- Left click: `gf_GrenadeLeftPress` still asks first, in both modes. It
  throws with `gf_GrenadeThrowAt` (the cut to range, the counters as today)
  and sets the type's ready clock `gv_grenadeReadyAt` so the button shows
  the 8 s cooldown (R-WPN-54). The click fires no shot and sets no UI
  target (R-WPN-53).
- Flight path: while the phase is on, `gf_GrenadePathMove` places
  `c_GRENADE_PATH_DOTS` 12 actors along the mover's arc to the cut aim point.
  The arc of `CMoverMissile SCOBAGrenade` (Ballistic, Gravity 12, FlightTime
  0.5): horizontal linear in t, z = z0 + vz*t - 6*t^2 with
  vz = (z1 - z0)/0.5 + 6*0.5, z0 the hand height (feet + 1). Dots at
  t = i/11 * 0.5. One actor per dot plus the landing marker, created at
  phase start (`gf_GrenadePathCreate`), moved per tick only when the aim
  point changes, removed at phase end (`gf_GrenadePathClear`) (R-WPN-57).
- Ends: death, hero switch, input hold: clear the phase, clear the pose,
  remove the dots and the marker, no throw (R-WPN-55).
- Rank 0: never shown, never chosen, never thrown (R-WPN-54). The searches
  keep their filters: no friendly, own or allied damage (R-WPN-56).

## 8. Tests

Profile `weapons` (`registry.py`: map `SCOBA256_weapons.SC2Map`, bank
`SCOBAWEAPONS`; `profile_modules.py`; harness
`scripts/testkit/galaxy/weapons.galaxy`; assertions
`scripts/testkit/profiles/weapons.py`). Groups:

| Group | Requirements | Checks |
| --- | --- | --- |
| `magazine` | R-WPN-1, 2, 5, 7, 20 | The label texts 30/30, the loaded text padded to two digits (00, 07, 30, 100) and the capacity text padded to three digits (000, 006, 030, 100); ten shots spend ten rounds (30→20), thirty empty the clip (→0) and the emptying shot auto-reloads even with the autocast off; an empty clip fires nothing (the press counted blocked); the labels hidden on Kerrigan and a driven member; a fresh body returns full. Negative: no shot on empty. |
| `reload` | R-WPN-3, 4, 6, 10, 12 | R and a click: cast 1.5 s then 1 s cooldown; a second inside refuses; no shot during the cast; the bracket on during, off after; a second reload after the cooldown plays and clears again; the autocast toggles; a full clip refuses (no cast, no play, one refusal). The pose group: the upper bracket plays the reload clip during the first and second cast (2666 ms each, engine anim-length unscaled) and it is absent before, between and after. The drop-aim group (`wp_reloaddrop`): dropping the aim mid-cast to a stand then a walk keeps the clip playing (IsStand/Reloading=True, 2666 ms) and the cast completes; the hero walks (displacement >= 20). Raw: the stage times, the bracket lengths, the walk positions. Negative: reload while dead refuses, full clip refuses. |
| `recoil` | R-WPN-30 to 34 | Paused first shot is the base cone; a burst of eight grows the index to 8 and the cone to the accuracy cap (about 344 x10000 standing); spread ordering standing <= slow walk (crouch) < moving < airborne; after a longer pause the index steps to 0 and the cone to base. Raw: every spread, camera pitch/yaw and stance value. Negative: the camera pitch and yaw are unchanged from pre to burst (no shake); Kerrigan's and a member's shots unperturbed. |
| `crosshair` | R-WPN-40 to 44 | The panel and five children hooked; the gap orders with the spread and shrinks after a pause; the tint follows the kind; the cinematic arms stay at their fixed offsets; the stock image hidden. Raw: the gap per tick. |
| `grenade` | R-WPN-50 to 57 | The button, icon and cooldown label hooked; shown for a Tosh with the chosen type, its icon, hidden with no rank and on Kerrigan; the click enters the phase and makes 13 actors; a throw shows the 8 s cooldown; Ctrl+G / wheel cycle (seq 2020); the wheel while G held keeps the aim and blocks the zoom; the path follows the aim; the click throws once with no shot and no UI target; switch, death and a reload end the phase with no throw and the dots removed; an Explosive throw takes 20 from the enemy and 0 from Tosh, an own and an allied unit. Negative: no rank, Kerrigan, no shot, no target, no friendly loss. The damage by rank, the range cut, the stun and the fire are the `upgrades` grenade group. |
| `aux` | R-TPS-94 | The six aux buttons' engine `DialogIsVisible` in Point & Click (shown), TPS cursor-hidden (hidden), a stat/ability point award in TPS (still hidden), the middle-click free cursor (shown), a second middle click (hidden), and back to Point & Click (shown). Negative: hidden in TPS without the free cursor, and a point award does not force them back. Lives here for the fast group runner; the requirement is SPEC-TPS R-TPS-94. |
| `minimap` | R-UI-14 | The hero arrow's engine spot, facing, rotation and visibility (`wp_minimap`, tags north, east, moved, dead): the spot tracks the unit (it rises on a move east), facing 90 gives rot 90 and facing 0 gives rot 180, a dead unit hides the arrow; the frustum is hooked and invisible. The spot is the 270 px terrain (90 %) plus the 15 px inset. The border (tag border) is hooked (present in the running UI) and the minimap panel is shown; its texture, outset and z-order are the host test's (test_minimap_border). Negative: no arrow on a dead unit. Lives here for the fast group runner; the requirement is SPEC-UI-PANELS section 10 (R-UI-14). The fade, the arrow look and the border look are O-UI-8. |

Existing profiles change with the code: `tps` fire groups pause between
shots (the first shot stays accurate, AC-TPS-10 to 13 hold); `upgrades`
grenade groups take the new input; `combat` keys group takes R as reload;
`squad` takes R bound on Tosh. Host tests: the reload bake, the weapons
build check, the layout checks.

Fixed (operator): a pre-existing runtime
error aborted runs: `gt_IdleOrdersTick_Func` -> `gf_GateFromX` -> `gf_GatePick`
(lanegates.galaxy) read `gv_gateRadius` past its end. `systems/idle/idle_orders.galaxy`
walked roster lanes 1 to `c_ROSTER_LANES` (6) but passed them straight to the
gate lookup, which expects gate lanes 1 to 3 (`gv_gateRadius[2][4]`,
`gv_gateAt[2][4]`); lanes 4 to 6 overflowed. The fix: `gf_GateLaneOf` maps a
roster lane to its gate lane (the `lp_map - 3` relation `gf_ZergLaneWave` uses),
`gf_GatePick` guards its bounds, and `idle_orders` calls `gf_GateLaneOf`. The
build is clean; the recoil group re-run confirms it in game.

Runs: one group at a time while iterating
(`scripts/playtest.sh weapons <group>`). The full suite only with the
operator's permission, asked by name.

## 9. Sources

- The dispersion is copied from the CS 1.6 source, AK-47
  the baseline:
  - `rehlds/ReGameDLL_CS` `regamedll/dlls/wpn_shared/wpn_ak47.cpp`
    (`CAK47::AK47Fire`, `PrimaryAttack`, `Reload`): the accuracy curve
    `n^3/200 + 0.35` cap 1.25, deploy accuracy 0.2, cycle 0.0955 and the
    per-stance spread factors.
  - `regamedll/dlls/weapons.cpp` (`ItemPostFrame`): the 0.4 s release delay, the
    0.0225 s recovery step, the 15-shot cap.
  - `FireBullets3` (the shared bullet routine): the triangular cone
    `x = rand(-0.5,0.5) + rand(-0.5,0.5)`, no circular rejection.
- The stock command card frames:
  `$SC2RES/extract/mods/core.sc2mod/base.sc2data/ui/layout/ui/commandpanel.sc2layout`
  and `gameui.sc2layout:133`.
- The cast time field: stock `Snipe` `CastIntroTime` 0.5,
  `250mmStrikeCannons` 2 (liberty abildata).
- The targeting texture: stock `PsiStorm` `CursorEffect` (liberty
  abildata:2059).
- The grenade arc: `MoverData.xml` `SCOBAGrenade` (Ballistic, Gravity 12,
  FlightTime 0.5).

## 10. Operator checks

| ID | What |
| --- | --- |
| O-WPN-1 | The reload icon reads as a magazine clip (built from the operator's reference image); the grenade icons read as the three types. |
| O-WPN-2 | The numbers read as the reference "16/30": loaded 48, `/` 32 and capacity 27, colour 9AFEBD, capacity only bold, baselines aligned, visible even on a disabled button, the `/` whole in its 32 px zone, both numbers whole at two digits, the loaded number padded to two digits, the capacity padded to three digits (030). |
| O-WPN-3 | The reload reads on the button: clock, pulse. |
| O-WPN-4 | The path dots read as an arc to the aim point. |
| O-WPN-5 | The recoil feel: burst width, recovery, kick. |
| O-WPN-6 | The crosshair gap range: tight standing, wide spraying. |
| O-WPN-7 | The cinematic crosshair stays minimal beside the drawn one. |
| O-WPN-8 | The reload animation reads as a reload: the right hand and weapon point up in the air while the rest of the upper body holds the stand idle, upper body only, no leg pop. |
| O-WPN-9 | The reload foley sounds like the CS 1.6 reload, once at the cast start. |
| O-WPN-10 | The shot foley sounds like the CS 1.6 M4A1 at the muzzle flash, rather than at the target hit. |
