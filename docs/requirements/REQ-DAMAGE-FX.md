# REQ-DAMAGE-FX: Damage indicators on the player's screen

**Date:** 2026-12-05
**Status:** Stated by the operator on 2026-12-05, the overlay look changed by
the operator on 2026-12-06. The shake group ran in game on 2026-12-05 (run
20261205-234837). The overlay rework is unrun. The specification lists the
state of each requirement and the run that backs it.

## 1. Scope

In scope, for a player's own hero and that player's screen only:

- a slight camera shake on each hit;
- blur that grows as the hero's life falls (REQ-CAMERA-DOF R-DOF-8);
- full-screen overlays that grow as life falls: blood, or cracked glass for
  a mechanical hero;
- an arc on the screen that points to the attacker.

Out of scope:

- what a hit shows in the world (REQ-BLOOD-FX) and the damage numbers
  (REQ-PROGRESSION);
- sound;
- an arc drawn around the hero's place on the screen. Galaxy has no call
  from a world point to a screen point, so the arc is centred on the screen
  centre.

Implementation lives in
[SPEC-DAMAGE-FX](../specifications/SPEC-DAMAGE-FX.md).

## 2. Requirements

Source of each rule: "operator" is the operator's order of 2026-12-05,
"agent" is the agent's choice, open to the operator's change. Every number
without a source is the agent's.

| ID | Requirement | Source |
| --- | --- | --- |
| R-HURT-1 | A hit on a player's own hero MUST shake that player's camera slightly. No other player's camera moves. The shake MUST follow the direction of the incoming hit against the camera instead of a fixed vertical axis (operator 2026-12-06): ahead and behind shake the height, left and right tilt the roll, opposite ways. A hit with no attacking unit keeps the up-down shake with the alternating roll. | operator |
| R-HURT-2 | The shake MUST grow with the damage of the hit as a share of the hero's max life: the smallest at 1 %, the strongest at 25 % and above. It lasts 0.25 s to 0.6 s and falls to nothing over that time. A hit during a shake keeps the stronger of the two and the later end. | agent |
| R-HURT-3 | A hit under 1 % of max life MUST give no shake and no arc. Damage to any other unit MUST give none. | agent |
| R-HURT-4 | A hit in a scene (intro, hero drop) MUST give no shake and no arc: the scene owns the camera. | agent |
| R-HURT-5 | Below 60 % life full-screen overlays MUST show, more of them as life falls. At 15 % and below the last stage is at full strength. At 60 % and above none is shown. | operator (60 %, 15 %); agent (three stages) |
| R-HURT-6 | The overlays MUST be blood for a biological hero and cracked glass for a mechanical hero. A hero that is both counts as biological. Blood hands one stage over to the next; the cracks stay on and add up. | operator (blood, cracks, adding up, 2026-12-06); agent (both, cross-fade) |
| R-HURT-7 | The overlays and the arc MUST be hidden in a scene, in cinematic mode (REQ-CINEMATIC) and without a living hero. They MUST NOT take the mouse and MUST draw under the panels, the dialogs and the minimap. | agent |
| R-HURT-8 | A hit MUST show an arc on the screen, an overlay, turned to where the attacker stands as the camera sees it: an attacker ahead of the camera puts the arc at the top. The arc fades out with the shake of its hit. A hit with no attacking unit, or by the hero itself, MUST show no arc. | operator (overlay); agent (the rest) |
| R-HURT-9 | The overlay and arc textures MUST be built from sources whose license allows it. Each source's title, author, address, license and SHA-256 are recorded in `assets/ui/hurt-sources.txt`. A source file with another hash MUST stop the build. A source whose license forbids sharing the file stays outside the repository, in `$SC2_WORK/hurt-sources`; a build without it stops and names the path. | agent |

The low-health blur is R-DOF-8 in
[REQ-CAMERA-DOF](REQ-CAMERA-DOF.md). By the operator's order it applies
everywhere, also while aiming.

## 3. Verification

The `hurt` test profile reads what the map did in the game: the hits
counted, the camera offsets and the blur values the map wrote, whether each
overlay frame is shown, the arc's turn. How the shake feels and how the
blur, the overlays and the arc look are operator checks (OPERATOR-CHECKS
O-HURT-1 to 4).
