# REQ-BULLET-TIME: Bullet Time on the Grave Key


**Status:** Requirements stated by the operator; the wording
here is the agent's.

## 1. Requirements

| ID | Requirement |
|---|---|
| R-BT-1 | A press of the backquote key (`c_keyGrave`) MUST toggle bullet time for the played seat that pressed it. |
| R-BT-2 | On: the game speed MUST ramp down to Slower over 1.5 real seconds, in four steps (operator 2026-12-15). Off: the reverse ramp back to Normal (1.0, the top speed) over the same window. |
| R-BT-3 | On MUST play the operator's `SWOOSH_VINYL_!.wav` only (gain 2.0, +100 %), for the pressing seat; off MUST play the same vinyl reversed. |
| R-BT-4 | The ramp MUST run in real time, so its length does not change with the game speed it sets. |
| R-BT-5 | While bullet time is on, Tosh walking MUST leave the dash's copies (REQ-UPGRADES R-UPG-58: the same look and life 0.3 s, facing the way he faces), two per step of his walk (operator 2026-12-16; one per step, and the dash's 0.02 s rate, before). Each copy MUST be born at opacity 0, rise to its peak at half its life and fade back to 0 by its end (operator 2026-12-16; the dash's 0.75 fading to 0 before). The peak MUST follow the toggle's ramp: a cap that goes from 0 at the press to 1 at the ramp's end turning on, and from 1 to 0 turning off; a copy's peak is 0.4 x the cap when it is made: the most opacity is 40% (operator 2026-12-16, was 100%, then 60%) (operator 2026-12-16). The way out leaves copies until the cap is 0. Standing still MUST leave none. Another body (Kerrigan) MUST leave none; the copy is Tosh's model, as with the dash. With bullet time off a walk MUST leave none. |
| R-BT-6 | Tosh's shot and reload sounds MUST play a pitched-down copy at each game speed below Normal: one copy per speed, slowed by that speed's factor, Slow 80 % and Slower 60 % (operator 2026-12-16). Pitch and length both scale, as a slowed tape. At Normal the stock sounds play. |

## 2. Implementation

- `systems/time/bullet_time.galaxy`: `gt_BtKey` on `c_keyGrave` key-down,
  `gf_BtRampBegin` starts a real-time timer at `c_BT_RAMP / 4` and
  `gt_BtRamp` steps `GameSetSpeedValue` from the current setting to
  `c_gameSpeedSlower` (on) or `c_gameSpeedNormal` (off). `gv_btSpeedLog`
  records the steps, `gv_btRampStart/End` the real window (tests).
- The speed is the whole game's: one `gv_btOn`, any played seat presses.
  `gui_environment` locks the speed for the players' menu, so the ramp
  turns the lock off (`GameSetSpeedLocked(false)`) for the change and locks it again
  when the ramp ends; a locked speed ignores the set.
- `res/audio/ScobaBulletTime.wav` and `ScobaBulletTimeVinyl.wav`: the
  operator's SWOOSH.wav and SWOOSH_VINYL_!.wav. The build
  (`scripts/mapbuild/audio.py`, `REVERSED`, `GAIN` 1.75 on the main and 2.0
  on the vinyl) encodes each and a reversed copy (`ffmpeg -af areverse`,
  `volume=` where set) to `Assets\Sounds\ScobaBulletTime*.ogg`; `SoundData.xml`
  names all four, 2D. On plays the vinyl; off plays the vinyl reversed. The
  main swoosh is not played.
- Trail (R-BT-5): `gt_BtGhostTick`, each game loop, calls
  `gf_BtGhostTick` per hero seat. While the trail cap (`gf_BtTrailCap`) is
  above 0, with no dash running
  (`gv_dashOn`: the dash leaves its own), on Tosh's body
  (`gf_UpgCommanderBody`) and walking (`gv_jumpGaitWalking`), it makes one
  copy (`gf_DashGhostMake`, at his place and height, `lp_rise` true, `lp_peak` the cap) each loop his walk
  phase (`gv_jumpGait`, systems/jump/gait) crosses a mark: a stride's
  flight frame (`gf_JumpGaitFlight`, 0.05 and 0.55 of the 0.667 s cycle)
  or the point half way to the next (0.30, 0.80); `c_BT_GHOST_PER_STEP`
  2. Two per step, about 0.17 s of game time apart. `gv_btGhosts` counts
  its copies and `gv_btGhostGaitLog` the phase at each (tests). A rising
  copy gets `SetOpacity 0` at once and `SetOpacity <0.4 x cap>` (`c_DASH_GHOST_PEAK`) over half its life;
  `gf_DashGhostSweep` sends `SetOpacity 0` over the rest of its life the
  first loop past half (`gv_dashGhostRise`).
- Trail cap (R-BT-5, operator 2026-12-16): `gf_BtTrailCap` runs linearly in
  real time (`gv_btClock`) over `c_BT_RAMP` 1.5 s from the press, from where
  it was (`gv_btCapFrom`) to 1 on or 0 off (`gv_btCapTo`), set in
  `gf_BtRampBegin`. A press in a ramp turns it round from where it is. Each
  copy's peak is the cap the loop it is made (`gv_btGhostPeak`,
  `gv_btGhostPeakLog` x 100 for the tests). The way out keeps making
  copies until the cap is 0.
- Weapon sounds (R-BT-6): `scripts/mapbuild/audio.py` `PITCHED` and
  `PITCHES` encode `ScobaReload`, `ScobaToshShot1` and `ScobaToshShot2` also
  slowed (`asetrate` at 0.6 / 0.8 of the wav's rate, then `aresample` back)
  to `<stem>_P60.ogg` / `_P80.ogg`. SoundData `ScobaReloadP60/P80` and
  `ScobaToshShotP60/P80` name them, as children of the stock entries.
  `gf_BtSound` (prototype in `header.galaxy`) appends `P60` at
  `c_gameSpeedSlower`, `P80` at `c_gameSpeedSlow`, nothing above. The
  reload (`gf_MagCast`) and the shot (`gf_ShotSound`, systems/combat_cooldown,
  at each Tosh shot effect) play its pick. The ramp passes Slow, so a shot
  in it plays the 80 % copy.
- `main.galaxy` includes the module and calls `gf_BulletTimeInit()`.

## 3. State

Profile `bullettime` (`scripts/testkit/profiles/bullettime/spec.py`,
`scripts/testkit/galaxy/bullet/bullettime.galaxy`). Group `bt`: real
backquote presses from the host. Group `trail`: no host input; bullet
time on, a 1 s walk (W through `gf_MoveKeySet`) from open ground, a stand,
bullet time off, a 1 s walk, then Kerrigan under bullet time, a 1 s walk. Group `sound`: at Normal, Slow
and Slower, one real shot at a Zergling and one reload. Host test:
`scripts/testkit/tests/keys/test_bullet_time.py`.

| ID | State | Evidence |
|---|---|---|
| R-BT-1 | verified | `bullettime`: one press per toggle, four presses in all |
| R-BT-2 | verified | `bullettime` run `20261215-183844` (failures 0): speed 0 then 2, step logs `2 1 1 0` and `0 1 1 2`, ramp windows 1.2..2.0 s (measured 1593, 1717 ms) |
| R-BT-3 | verified | the vinyl counters rise once per toggle (2 in all); the vinyl gain 2.0 is the host test's; only the vinyl sounds are played; the audio itself is O-BT-1 |
| R-BT-4 | verified | real pacing 562 game ms in 936 real ms at Slower (0.6x), 937 in 937 at Normal (1.0x); speed locked again after each ramp |
| R-BT-5 | verified | `bullettime trail` run `20261216-130507` (failures 0; counts and facing as in run `20261216-120529`): a 1 s walk (3.10 units) made 6 copies, each just past a mark (walk phase x 1000; marks 50, 300, 550, 800); the first 3 drawn at 90.0 degrees (R.F of the copy's actor text) with Tosh facing 90. The first copy's opacity, one sample a game loop from the loop it was made: 0.38, 0.82, 1.0, 0.50, 0.00, then gone. The engine writes no Opacity field at 1.0; a live copy without it reads as 1. A 1 s stand made none and none were left; with bullet time off a 1 s walk (3.10 units) made none; Kerrigan under bullet time walked 2.59 units and made none. The look is O-BT-2 |
| R-BT-6 | verified | `bullettime sound` runs `20261216-123907`, `20261216-131345` and `20261216-161358` (failures 0): one shot and one reload at each speed. Run `20261216-161358`: the shooter heard the speed's 2D copy (`ScobaToshShotSeat`, `…P80Seat`, `…P60Seat`; the reload's alike, Mode 2D), the other 15 seats the 3D entry (Mode 3DWorld). The shot played `ScobaToshShot` at Normal, `ScobaToshShotP80` at Slow and `ScobaToshShotP60` at Slower, one sound per shot effect. The reload played `ScobaReload`, `ScobaReloadP80` and `ScobaReloadP60`. Each is a SoundData entry. Host test: a 1000 Hz tone encoded at each factor decodes at 600 and 800 Hz, 1/0.6 and 1/0.8 s long; unslowed it stays 1000 Hz. The built reload copies are 2.60 and 1.95 s of the wav's 1.56 s. How they sound is O-BT-3 |

`bt` group rerun on the current build: run `20261216-131105` (failures
0). Run `20261216-125133` failed 5 checks: the harness saw 2 of the 4
backquote presses (`Presses` 2); the same group passed before and after
it, so the presses were lost on the way in; the cause is unknown.

R-BT-5 trail cap: `bullettime ramp` runs `20261216-153553` and
`20261216-154121` (failures 0), W held from the press. On: the cap x 100
each loop 4, 8, 12 ... 95, then 100 from the ramp's end; 12 copies with caps
16, 25, 37, 45, 59, 75, 85, then 100; the first copy's highest opacity
(engine, its actor text) 0.17 for a cap of 0.16. Off: the cap 93, 86 ...
6, 1, then 0; 5 copies with caps 72, 58, 37, 27, 11; the first copy's
highest opacity 0.72 for a cap of 0.72; negative: none made in the 24
loops walked with the cap at 0. Fully on, `bullettime trail` run
`20261216-153843`: the first copy 0.39, 0.82, 1.0, 0.50, 0.00, gone.

## 4. Operator checks

| ID | Check |
|---|---|
| O-BT-1 | The swoosh on the way in and the reversed swoosh on the way out read right; the ramp feels gradual. |
| O-BT-2 | Under bullet time two copies per step of Tosh, facing his way, each fading in from nothing and out again; the trail itself fades in over the toggle's ramp on, and out over the ramp off. |
| O-BT-3 | Shot and reload sound slowed and lower at Slow and Slower, matching the slowed game; stock at Normal. |
