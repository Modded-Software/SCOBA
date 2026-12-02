# REQ-CINEMATIC: Cinematic Mode on F9

**Date:** 2026-11-27
**Status:** Stated by the operator on 2026-11-27. Built; no run in game yet.
The specification lists the state of each requirement and the run that
backs it.

## 1. Scope

In scope:

- F9 toggles cinematic mode: all UI hidden, play goes on;
- Shift+F9 toggles a horizontal letterbox to 16:8, only in cinematic mode
  (operator 2026-11-29: was 16:9).

Out of scope:

- reading the screen size: the bars are sized for 16:10 (operator
  2026-11-27). On 4:3 or 16:9 screens the picture is not exactly 16:8.

Implementation lives in [SPEC-CINEMATIC](../specifications/SPEC-CINEMATIC.md).

## 2. Requirements

| ID | Requirement |
| --- | --- |
| R-CINE-1 | F9 MUST toggle cinematic mode for the player who pressed it. |
| R-CINE-2 | In cinematic mode all UI MUST be hidden: the game console, the minimap, every map dialog, the target bar (R-CINE-11), the regular TPS crosshair, the TPS shot texts and the world texts (damage numbers). The pixel crosshair (R-CINE-12) is the one thing shown (operator 2026-11-30; before, no crosshair at all). |
| R-CINE-3 | Cinematic mode MUST NOT hold input: the hero moves, turns and shoots as without it. |
| R-CINE-4 | Leaving cinematic mode MUST bring back exactly the UI that was shown before it. |
| R-CINE-5 | Shift+F9 MUST toggle black bars at the top and the bottom that make the picture 16:8 on a 16:10 screen (operator 2026-11-29: was 16:9). The same bars letterbox the intro and every drop (REQ-INTRO R-INTRO-23). |
| R-CINE-6 | Shift+F9 MUST do nothing while cinematic mode is off. |
| R-CINE-7 | Leaving cinematic mode MUST remove the bars. |
| R-CINE-8 | The intro and the hero drop MUST work as before with cinematic mode on or off; their end MUST NOT show the UI while cinematic mode is on. |
| R-CINE-9 | F9 no longer toggles the animation probe (operator 2026-11-27: the probe has no key). |
| R-CINE-10 | The bars MUST slide in from the screen edges and slide back out instead of popping (operator 2026-11-27). |
| R-CINE-11 | The target bar MUST NOT show in cinematic mode (operator 2026-11-30): not the bar of a target held when the mode goes on, and not the bar of a target taken while it is on. The target itself MUST stay. Leaving the mode MUST show the bar again when a target is still held, and MUST NOT show it when none is. |
| R-CINE-12 | In cinematic mode with TPS on, a pixel crosshair MUST stand at the screen centre in place of the regular one (operator 2026-11-30): one green point, and four points 2 px from it, above, below, left and right. Each point MUST be a round dot of radius 1 px (operator 2026-12-01; single pixels before, of which three were not drawn at 1080). All five MUST show on every screen 600 high or more. The four outer dots MUST take the colour the regular crosshair has for what is under it (REQ-TPS R-TPS-23 to 26: white, green in range, dark green out of range, yellow on a friendly unit). It MUST be hidden where the regular crosshair is (TPS off, middle mouse held), and MUST NOT show with cinematic mode off. It MUST NOT accept the mouse. |
| R-CINE-13 | In cinematic mode the near depth of field MUST be as strong as while aiming, also when the player does not aim (operator 2026-11-30; REQ-CAMERA-DOF R-DOF-7). Leaving the mode MUST bring back the regular near depth of field. |
