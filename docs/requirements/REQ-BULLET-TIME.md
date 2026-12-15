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
- `main.galaxy` includes the module and calls `gf_BulletTimeInit()`.

## 3. State

Profile `bullettime` (`scripts/testkit/profiles/bullettime.py`,
`scripts/testkit/galaxy/bullet/bullettime.galaxy`), real backquote presses from
the host. Host test: `scripts/testkit/tests/keys/test_bullet_time.py`.

| ID | State | Evidence |
|---|---|---|
| R-BT-1 | verified | `bullettime`: one press per toggle, four presses in all |
| R-BT-2 | verified | `bullettime` run `20261215-183844` (failures 0): speed 0 then 2, step logs `2 1 1 0` and `0 1 1 2`, ramp windows 1.2..2.0 s (measured 1593, 1717 ms) |
| R-BT-3 | verified | the vinyl counters rise once per toggle (2 in all); the vinyl gain 2.0 is the host test's; only the vinyl sounds are played; the audio itself is O-BT-1 |
| R-BT-4 | verified | real pacing 562 game ms in 936 real ms at Slower (0.6x), 937 in 937 at Normal (1.0x); speed locked again after each ramp |

## 4. Operator checks

| ID | Check |
|---|---|
| O-BT-1 | The swoosh on the way in and the reversed swoosh on the way out read right; the ramp feels gradual. |
