# SPEC-CINEMATIC: Cinematic Mode on F9

Requirements: [REQ-CINEMATIC](../requirements/REQ-CINEMATIC.md).

## 1. Facts

| ID | Fact | Source |
| --- | --- | --- |
| F1 | The scene module (`systems/scene`) is the only writer of the UI mode, the minimap and the map dialogs (SPEC-HERO-DROP 3b). Cinematic mode lives there. | `systems/scene.galaxy` header |
| F2 | The UI is 1200 units high. A 16:10 screen is 1920 wide; 16:8 of that width is 960 high: 120 per bar. | operator 2026-11-27: size for 16:10; 2026-11-29: 16:8, was 16:9 (60) |
| F3 | Galaxy has no getter for the screen size. | `natives.galaxy` |
| F4 | Shift is the slow walk key (REQ-SLOW-WALK): Shift+F9 while walking also slows the hero for that moment. | `systems/input.galaxy` |
| F5 | A layout frame under one screen pixel can be left undrawn. Of five 1 x 1 frames (centre, and 2 above, below, left, right) the game drew the centre and the one below. The window was 1920 x 1080: 1 unit is 0.9 pixel. That the pixel centre decides it is the agent's reading and unmeasured. | operator 2026-12-01; `Variables.txt` (`windowheight=1080`) |

## 2. Design

- State in `core/scene.galaxy`: `gv_cineOn`, `gv_cineBox`, the two bar
  controls `gv_cineBarCtl`, the pending hide time `gv_cineHideAt`,
  counters for tests.
- Keys (`gt_Scene_Init`): `gt_CineKey` on F9 with Shift excluded,
  `gt_CineBoxKey` on F9 with Shift required. Both call `gf_CineKeyPress`.
  Not gated by the scene's input hold, but refused inside a scene
  (operator 2026-11-28, R-INTRO-23): the scene owns the bars and the UI.
  `gv_cineSceneRefused` counts the refusals.
- `gf_CineSet(p, true)` -> `gf_CineUiHide`: fullscreen UI mode, minimap off,
  the scene dialog list hidden and kept (`gf_SceneDialogsEnforce`), world
  texts off (`c_syncFrameTypeTextTag`), the TPS text panel hidden. The
  crosshair tick (`gt_AimCursorTick`) shows the regular crosshair only with
  `gv_cineOn` false. `gt_SceneTick` hides re-shown dialogs every loop while
  the mode is on.
- Target bar (R-CINE-11): `gf_TargetBarApply` (`ui/boss_bar.galaxy`) is the
  one writer of the bar's place and visibility: shown with a valid
  `gv_unitTarget` and the mode off. `gf_UnitTargetSet` calls it for a new
  and for a dropped target, `gf_CineSet` on both toggles. The bar is the
  library's boss bar dialog (slot 4 of the seat) and outside the scene dialog
  list: only `libNtve_gf_DisplayBossBar` shows it, and the apply follows
  it. The target stays. `gv_targetBarShown`, `gv_targetBarHides` for tests.
- Pixel crosshair (R-CINE-12): the frame `ScobaCineCrosshair`
  (`ScobaTps.SC2Layout`, beside the regular crosshair), 10 x 10 at the
  screen centre, hidden, no mouse. Five round dots, each a 2 x 2 image
  (`CineDotTemplate`) of the white disc texture `Ico\ScobaCineDot.dds`,
  tinted: `Dot` at (4, 4), green in the layout; `Arm0`..`Arm3` at (4, 0),
  (4, 8), (0, 4), (8, 4). The space between the centre dot and an arm is 2.
- Why 2 and not 1 (F5): the first build drew five 1 x 1 frames. At 1080 a
  frame of 1 unit is 0.9 pixel; the engine draws it only where a pixel
  centre falls in it. A frame or a space of 2 is 1.8 pixels there and
  always holds one. Down to a screen 600 high.
- The disc texture: `scripts/mapgen/cine_dot.py` makes it in the build
  (step `assets/cinematic dot`): 4 x 4 texels, one DXT5 block, white, the disc in the
  alpha. The game data lists no plain disc texture.
  `mapgen.checks.tps_overlay.check_cine_texture` holds the built map to it.
- `gf_CineReticleHookup` hooks the frame and the arms (`systems/aim`).
  `gt_AimCursorTick`: with TPS on, middle mouse up and the mode on,
  `gf_CineReticleShow` shows it; `gf_CineReticleTint` sets the arms to
  `gf_ReticleColor(gf_ReticleKind)` when the kind changes. The centre is
  never tinted. An input hold (a scene) hides it. No status bar over the
  unit under it. The build checks the layout and the constants
  (`mapgen.checks.tps_overlay.check_cine_crosshair`, `check_cine_script`).
  1 UI unit is one pixel only on a screen 1200 high (F2), and the script
  cannot read the screen size (F3): a dot is 2 units on every screen, so it
  is 1 or 2 pixels wide at 1080 and 2 or 3 at 1440.
- Near DOF (R-CINE-13, R-DOF-7): `gf_CameraDofApply`, mode on and no aim:
  `k` = 1; the near falloffs are the aim's at their share of the arm
  (`c_CAM_DOF_AIM_NEAR_START` and `_END` over `c_CAM_DOF_AIM_FOCUS`: 0.1
  and 0.9 x arm); the focus stays at the arm, on the hero. The far DOF is
  untouched. Aiming in the mode is the aim DOF as before. A scene returns
  first. `gv_cameraDofCine` for tests.
- `gf_CineSet(p, false)`: bars off, `gf_CineUiShow` restores the kept
  dialogs, console UI mode, minimap, texts.
- In a scene (intro, drop): `gf_SceneEnter` keeps the dialogs cinematic mode
  recorded and shows the bars (`gf_CineBoxShow(p, true)`, R-INTRO-23).
  `gf_SceneLeave` slides them out unless the operator's own box is on
  (`gv_cineOn && gv_cineBox`); with the mode on it leaves the UI hidden.
  The cine keys are refused inside a scene (above).
- Letterbox: two layout frames, `ScobaCineTop` and `ScobaCineBottom`
  (`UI/Layout/Custom/ScobaCine.SC2Layout`, children of `GameUI`), full
  width, 120 high (16:8, operator 2026-11-29), black, no mouse,
  `RenderPriority` 550: above the console and dialogs (512..515), below
  the deploy prompt (600), which draws on top of the bars (R-INTRO-24).
  Script hooks them up (`DialogControlHookupStandard`). On: shown, event "In":
  the anchor slides from 120 off screen to 0 in 0.4 s (R-CINE-10). Off: event "Out",
  the reverse; the bars stay shown until `gt_SceneTick` hides them at
  `gv_cineHideAt` (`c_CINE_HIDE_AFTER` 0.7 game s: 0.4 UI s at "Faster"
  is 0.56 game s). "In" during a slide out clears the pending hide.
  The slide runs in the layout instead of script: smooth at any frame rate.
- The animation probe lost its F9 trigger (`gt_AnimProbeToggle` removed,
  scene trigger list 43). Tests call `gf_ProbeEnable` / `gf_ProbeDisable`.

## 3. Test

`scripts/playtest.sh cinematic` (`galaxy/cinematic.galaxy`,
`profiles/cinematic.py`). TPS on, then: Shift+F9 with the mode off (refused,
no bars: negative), F9 (dialogs 0, minimap, world texts, crosshair, TPS
texts off; no input hold; a move order walks the hero 1+ unit), Shift+F9:
in (bars 2, both 120 high, one "In"), out (bars still 2 while sliding, one
"Out", then 0 after 1 s), in again. Negative: in during a slide out, the
bars stay (no late hide). F9 off: a slide out, then bars 0 and the same
dialog count, minimap, texts and crosshair as before. The UI mode and the
slide position have no getter: the console's absence and the motion are
operator checks.

R-CINE-11 to 13, the same run, steps `hud0`..`hud5` with a stunned enemy
as the target. Read from the engine: the bar's dialog and both crosshair
frames visible to the seat. `hud0` (mode off): bar, regular crosshair, no
pixel crosshair, near DOF below 1. `hud1` (F9): no bar, target kept, pixel
crosshair, no regular one, near DOF 1 with no aim. Negatives: `hud2` a
target taken in the mode shows no bar; `hud3` TPS off in the mode shows no
crosshair; `hud5` the target dropped in the mode, the leave shows no bar.
`hud4` (F9 off, target held): the bar, the regular crosshair and DOF are
back. Raw: arm, near and far DOF, the arm kind and tint count. The arm
colour under a unit is not driven (the camera is not aimed in the run).

Host: `scripts/testkit/tests/cinematic/test_cine_hud.py` (the layout check
and its negatives: a 1 x 1 dot, a dot with no disc texture, a centre dot
off the middle; the crosshair colours; the one writer of the bar; the DOF
branch) and `test_cine_dot.py` (the texture is a disc, what the block
format keeps of it, the built-map check and its negatives).

## 4. State

| ID | State | Evidence |
| --- | --- | --- |
| R-CINE-1..10 | [built] | Not run in game. |
| R-CINE-11, 13 | [built] | No test run in game. |
| R-CINE-12 | [built] | No test run in game. Operator 2026-12-01, in a played game: the first build's crosshair showed 2 of its 5 pixels (F5). So that build's script loaded and the frame showed in the mode. Changed since and unseen in a game: round dots of 2 units, a space of 2, the disc texture. Unconfirmed: that the game loads `Ico\ScobaCineDot.dds` (a missing texture would show no dot or the engine's missing-texture square). |
| Bar look, slide motion, 16:8 picture, nothing left on screen | [operator] | |
| Pixel crosshair look, blur strength, no bar on screen | [operator] | O-CINE-1 to 3 |
