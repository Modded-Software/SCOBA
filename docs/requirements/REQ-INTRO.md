# REQ-INTRO: Intro Sequence and Deploy


**Status:** Stated by the operator. The game opens on a loop
of in-map camera shots of the map's best views, with no UI and one line
low on screen: "Press SPACE to deploy". SPACE starts the hero drop-pod
sequence of REQ-HERO-DROP (R-INTRO-10, R-INTRO-12). Operator choices:

- the "Pride of Augustgrad" is the `MengskBC` in the river;
- the world is live behind the shots; at 00:00 two creep groups already
  fight at the center X, and only there;
- 16:8 letterbox bars for the entire intro (R-INTRO-23);
- the deploy prompt on top of the bars (R-INTRO-24);
- tall grass in the jungle expansion areas (R-INTRO-25);
- the optional cinematic expansion set (R-INTRO-26);
- cuts on the theme's beat grid, mid-motion (R-INTRO-20, R-INTRO-21);
- the SCOBA intro theme plays during the loop and the drop, and stops at
  touchdown: no music
  after deploy;
- depth of field on one tracking shot only.

The shots are described in [SCRIPT-INTRO](../specifications/SCRIPT-INTRO.md).
The implementation and the state of each requirement are in
[SPEC-INTRO](../specifications/SPEC-INTRO.md).

## 1. Scope

In scope:

- the intro loop for each played seat (REQ-ROSTER), from map start to
  that seat's SPACE;
- the shot list, its order, timing and camera values;
- the prompt line;
- the creep fight at the center X at 00:00;
- the music;
- the deploy: SPACE and the countdown; then the intro starts the hero
  drop sequence of [REQ-HERO-DROP](REQ-HERO-DROP.md) (R-DROP-10). The
  crash zoom, the pod fall, touchdown and the return to play (UI, input,
  camera, hero) belong to that sequence rather than to the intro (R-DROP-11).

Out of scope:

- unplayed seats;
- a skip or replay option;
- camera collision with trees and doodads (terrain and water only);
- the look of each shot: an operator check (section 4).

## 2. Definitions

- **Intro**: the time from map start to touchdown of the deploy pod.
- **Loop**: the part of the intro before SPACE, when the shots repeat.
- **Shot**: one camera set-up with a start, an end, a length and an
  easing. Shot values are in the SPEC-INTRO shot table.
- **Pass**: one run through all shots. Passes count from 0.
- **Cut**: the change from one shot to the next in one game loop.
- **Eye**: the camera position: target, pitch, yaw and distance.
- **Center X**: region 8, the center lane crossing, at (125.3, 118.8).
- **Creep**: lane units: Terran units of player 1 and Zerg units of
  player 4 on the center lane.
- **Deploy**: what SPACE starts: the countdown, then the hero drop
  sequence (REQ-HERO-DROP R-DROP-10).

## 3. Requirements

| ID | Requirement |
| --- | --- |
| R-INTRO-1 | At map start the intro MUST run for player 1 before any input. The view opens from black. |
| R-INTRO-2 | During the intro no game UI MUST show: no engine UI frames, no map dialogs (boss bars, player bars, HUD buttons, order dialog, resources HUD). Letterbox bars MUST show. |
| R-INTRO-3 | The loop MUST play the shots in table order and restart after the last one, until SPACE. Odd passes MUST play the variant of each shot that has one (reversed move). |
| R-INTRO-4 | Each shot MUST follow its table row: target, height, yaw, pitch, distance, field of view, length and easing. |
| R-INTRO-5 | In every shot, at every moment, the eye MUST stay at least 0.5 above the ground or water under it, and the target inside the camera bounds. |
| R-INTRO-6 | The far depth of field MUST be on in shot S2 only, and off in every other shot and after the intro. Every intro shot carries the scene's near DOF at its own strength (SPEC-INTRO DOF). |
| R-INTRO-7 | The dolly-zoom shot S8 MUST keep distance × tan(FOV / 2) constant, so its subject keeps its size on screen. |
| R-INTRO-8 | The line "Press SPACE to deploy" MUST show low on screen during the whole loop, and MUST NOT show outside it. |
| R-INTRO-9 | During the intro the hero MUST NOT be in the world: hidden, paused, unselectable. Player input MUST NOT move, jump, aim, shoot, order, switch the hero or move the camera. |
| R-INTRO-10 | SPACE during the loop MUST start a 3 s countdown on the prompt line, one line: "Deploying in 3...", "Deploying in 2...", "Deploying in 1...". Each number MUST play one beep for the seat. The loop keeps playing; further SPACE presses are ignored. Then the deploy MUST hide the prompt and start the hero drop sequence (REQ-HERO-DROP R-DROP-10): the pod births while the intro shot keeps moving, then the crash zoom (0.35 s), pod fall, touchdown. The pod MUST be birthing before the intro camera is replaced. The intro MUST NOT contain drop code (R-DROP-11). |
| R-INTRO-11 | The SPACE press that deploys MUST NOT make the hero jump. A second SPACE during the deploy MUST NOT drop a second pod. A reinforcement during the loop MUST NOT drop the hero pod. |
| R-INTRO-12 | At touchdown the hero MUST stand alive at the pod, bound as R-DROP-6: in TPS, camera arm 1.0, pitch 0, with the toggles a game without intro starts with. Letterbox MUST go, the game UI MUST come back as before the intro, input and camera control MUST return to the player. The drop sequence's scene restore does this, the same as after a revive (R-DROP-10); the intro only ends its own parts (prompt, sounds, state). |
| R-INTRO-13 | At 00:00 one Terran creep group and one Zerg creep group MUST start back from the center X, toward their own spawns, so they do not fight at once. They MUST walk to the X and fight there. After the fight the survivors MUST go on along the center lane. No other lane MUST get extra units. |
| R-INTRO-14 | The world MUST run during the intro: game clock, spawn timer, waves and fights as without intro. |
| R-INTRO-15 | The SCOBA intro theme (`res/audio/SCOBA_IntroTheme.wav`) MUST start with the intro. It MUST play on after SPACE, through the countdown, the zoom and the pod fall. The pod's touchdown MUST stop it. No music MUST play after touchdown. Per seat: the music stops for the seat that lands only. |
| R-INTRO-16 | Each played seat MUST have its own intro state, prompt, countdown, camera and deploy. One seat's SPACE, deploy and touchdown MUST NOT change another seat's intro. The world parts (creep seed, center fight) MUST run once per game. |
| R-INTRO-17 | At map init one Zerus tree, variation 4, at 63.75 % of the editor doodad scale, MUST stand 0.5 cells behind the eye of the S2 first-pass start, on the view line, so its leaves come into close view. A second Zerus tree MUST stand 8 cells further down the camera's path, still behind the camera, 1.25 cells from the camera path, at 75 % of the first tree's scale (47.81 % of the editor doodad scale), with a different rotation and a different variation, 7. No other tree of the map may overlap either of the two: an overlapping map tree MUST be removed. |
| R-INTRO-18 | While a seat is in the intro, from the loop to touchdown, it MUST NOT see chat messages and MUST NOT hear the AI players' voice lines. This includes the AI players' own messages. After touchdown chat MUST work again, and a message sent during the intro MUST NOT show up then. |
| R-INTRO-19 | While a seat is in the intro, from the loop to touchdown, its mouse cursor MUST be hidden. After touchdown the cursor MUST follow the control rules again (R-TPS-31: hidden in TPS, shown in the free-cursor state and in PNC). |
| R-INTRO-20 | The loop's cuts MUST land on the beat grid of the intro theme, 102 bpm: every clip a whole number of beats, each cut on the game tick nearest its beat boundary, passes included. |
| R-INTRO-21 | Every shot MUST be cut before its camera reaches the row's final state: the clip shows only part of the camera move and the cut lands mid-motion. |
| R-INTRO-22 | Shot S8 MUST roam the Terran Jungle Right (region 13), past its Predator pair on the east, with the start 2 cells north of the first one: (120.0, 152.0) → (120.0, 169.5). |
| R-INTRO-23 | The 16:8 letterbox bars of REQ-CINEMATIC (R-CINE-5) MUST show for the entire intro, loop to touchdown, and for every drop scene, intro deploy and revive alike. F9 and Shift+F9 MUST NOT toggle inside a scene. |
| R-INTRO-24 | The "Press SPACE to deploy" and "Deploying in n..." texts MUST draw on top of the letterbox bars and never below them. |
| R-INTRO-25 | The bare expansion areas of both Terran jungles MUST carry a sparse scatter of ZerusTallGrassCluster doodads, off the lanes, off the S8 camera path and off the resource piles. No expansion area MUST hold more than 20 tall grass clusters, whoever placed them. |
| R-INTRO-26 | The cinematic map expansion steps (the intro tree clearing and the jungle grass) MUST form one optional set, on by default, runnable on its own against a built map. |

## 4. Acceptance

Operator checks. A person judges them; no test claims them.

| ID | Check |
| --- | --- |
| AC-INTRO-1 | Each shot reads as SCRIPT-INTRO describes it: subject, angle, move, feeling. |
| AC-INTRO-2 | No shot clips into a tree, a doodad or a unit. |
| AC-INTRO-3 | The prompt is legible in the bottom bar and pulses slowly. |
| AC-INTRO-4 | Depth of field is visible in S2: the fight sharp, foreground and far bank soft. |
| AC-INTRO-5 | S8 reads as a dolly zoom: the PsiDecimator holds still, the world behind it swells. |
| AC-INTRO-6 | The crash zoom reads as one snap, then the pod ride. |
| AC-INTRO-7 | The Zerus theme is audible from the first frame, and muted from deploy on. |
| AC-INTRO-8 | Cuts land on rhythm; the loop does not feel repetitive on the second pass. The beat grid itself is tested (R-INTRO-20); the feel is the operator's. |

## 5. Open points

| ID | Point |
| --- | --- |
| O-INTRO-3 | Tree and doodad occlusion is not tested (AC-INTRO-2). |
| O-INTRO-4 | A skip of the loop on later games, and the intro on a hero death, are not asked for. |
