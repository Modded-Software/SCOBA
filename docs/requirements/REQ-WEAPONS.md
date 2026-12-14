# REQ-WEAPONS: Weapon Mechanics (Heroes)

**Date:** 2026-12-12
**Status:** Requirements stated by the operator on 2026-12-12 (the Weapon
Mechanics (Heroes) note). Scope and values decided with the operator the
same day. Not built. The specification lists the state of each requirement
and the test run that backs it.

## 1. Scope

This contract binds the controlled hero's weapon feel: the magazine and its
reload, the reload animation, the shot recoil and dispersion, the drawn
crosshair, and the grenades as an ability.

In scope:

- the magazine count on the Attack & Cooldown button and the Weapon Reload
  ability beside it;
- the reload cast, its cooldown, and its upper-body animation;
- ammo consumption: each shot spends a round, the reload refills, infinite
  reserve;
- recoil and dispersion of shots, copied from CS 1.6, with the slow walk in
  place of the crouch;
- the crosshair drawn by the map, its gap following the dispersion;
- the grenades as an ability with a button, type cycling, and a targeting
  phase with a flight path and a targeting texture.

The magazine, the reload and the recoil bind Tosh only (operator
2026-12-12). Kerrigan, the driven squad members and the Point & Click
attack orders keep their behavior. The grenades stay Tosh's (REQ-UPGRADES
R-UPG-30).

Out of scope: weapon damage and ranks (REQ-PROGRESSION, REQ-UPGRADES), the
aim camera and the pick ray (REQ-TPS), the cinematic letterbox
(REQ-CINEMATIC).

Implementation lives in [SPEC-WEAPONS](../specifications/SPEC-WEAPONS.md).

## 2. Definitions

- **Magazine**: the loaded ammo count of Tosh's rifle. Its capacity is the
  clip size.
- **Reload**: the Weapon Reload ability's cast. It fills the magazine.
- **Spread**: the cone a shot may deviate from the aim ray, in radians.
- **Recoil index**: the count of shots in the current burst. It drives the
  burst part of the spread. Shooting does not shake the camera (R-WPN-32).
- **Targeting phase**: the grenade ability's target mode, or the held-G
  aim. The throw pose, the flight path and the targeting texture show in it.
- **Drawn crosshair**: the TPS crosshair built from map UI frames in place
  of the stock cursor texture.

## 3. Requirements

### 3.1 Magazine and Weapon Reload

| ID | Requirement |
| --- | --- |
| R-WPN-1 | A number MUST sit ABOVE the custom Attack & Cooldown button, keeping its horizontal place, in a large font (operator 2026-12-12). It MUST be the currently loaded ammo of the controlled Tosh. |
| R-WPN-2 | A second ability named Weapon Reload MUST sit in the 2nd slot to the right of the Attack button (command card row 0, column 1). Its icon MUST be a magazine clip built from the operator's reference image (`assets/ui/reload-clip.jpeg`, a grayscale-to-alpha mask; operator 2026-12-12). A large font number MUST sit ABOVE it: the clip capacity. A `/` separator MUST sit between the loaded and capacity numbers (operator 2026-12-12). |
| R-WPN-3 | Clicking Weapon Reload MUST reload. A right click on it MUST toggle auto-reload. Pressing R MUST reload. R MUST NOT keep its old unbound state (REQ-SQUAD R-SQUAD-18). |
| R-WPN-4 | Reloading MUST have a 1 s cooldown and a cast time. The cast time is 1.5 s (operator 2026-12-12). A reload inside the cooldown MUST NOT start. A reload on a full clip MUST NOT start (operator 2026-12-12). |
| R-WPN-5 | The clip capacity is 30 (operator 2026-12-12). |
| R-WPN-6 | A shot MUST NOT fire during the reload cast. |
| R-WPN-7 | Running out of ammo MUST trigger the reload automatically, regardless of the auto-reload toggle (operator 2026-12-12). An empty magazine after a shot MUST start a reload on its own. Active now consumption is on (R-WPN-20). |

### 3.2 Reload animation

| ID | Requirement |
| --- | --- |
| R-WPN-10 | The reload animation MUST be a transition to and back from the stand / idle animation, UPPER BODY ONLY, for the duration of the reload cast. The right hand and weapon MUST point up in the air while every other bone holds the stand idle (operator 2026-12-12). The turn MUST come from the shoulder joint (`BoneArmR`); the clavicle (`BoneShoulderR`) shrugs the neck and MUST NOT drive the turn (operator 2026-12-12). The left hand MUST stay attached to the weapon, gripping near the right hand's handle rather than far along the barrel (operator 2026-12-12). The legs MUST keep their walk or stand clips. It MUST play on every reload (the second and later too; operator 2026-12-12). |
| R-WPN-11 | The reload MUST be indicated with an animation on the Reload Ammo button itself. The engine cooldown clock of the cast counts as part of it; the rest is an operator check (O-WPN-3). |
| R-WPN-12 | Dropping the aim to a regular stand or walk mid-cast MUST NOT interrupt the reload: the upper-body reload clip MUST keep playing and the cast MUST complete (operator 2026-12-12). |

### 3.3 Ammo consumption

| ID | Requirement |
| --- | --- |
| R-WPN-20 | Consumption is on (operator 2026-12-12): each shot MUST spend one loaded round, the count dropping from the capacity toward 0. An empty clip MUST NOT fire. The reload MUST refill the clip; the reserve is infinite, so a reload is always available. The reload MUST still cast, cool down and animate. `c_MAG_INFINITE` toggles consumption off (the count stays at the capacity). |

### 3.4 Recoil and dispersion (CS 1.6)

| ID | Requirement |
| --- | --- |
| R-WPN-30 | The dispersion MUST copy the CS 1.6 AK-47 source: accuracy `n^3/200 + 0.35` (n the shot count), capped at 1.25 (reached at the sixth shot), deploy accuracy 0.2; the cone is the stance factor times the accuracy. The first shot after a pause is the most accurate; 0.4 s after the last shot the count steps down once per 0.0225 s until the first-shot accuracy returns. Sources: SPEC-WEAPONS 9. |
| R-WPN-31 | Moving MUST worsen the spread. The slow walk MUST stabilise the aim in place of the CS 1.6 crouch (operator 2026-12-12): its spread MUST NOT exceed the standing one. Airborne MUST be the worst state. |
| R-WPN-32 | Shooting MUST NOT shake the camera (operator 2026-12-12). The CS 1.6 view punch (`KickBack`) and its decay are removed: the TPS orbit camera is not at the gun, so a view punch reads as a whole-view lurch, rather than recoil. The dispersion (R-WPN-30, 31, 33) stays. The weapon model keeps its kick animation. Camera shake is reserved for damage and environmental effects (the quake system). |
| R-WPN-33 | A shot MUST deviate from the aim ray within the current spread cone. An enemy under the crosshair MUST therefore be missable. This changes R-TPS-52 to 54: the hit is no longer guaranteed by the crosshair alone. The crosshair colour still reads the true crosshair ray. |
| R-WPN-34 | The recoil and the dispersion MUST bind Tosh's aim shots only: the aim click and the held-left chain, in both control modes' aim. Point & Click attack orders, Kerrigan and driven squad members MUST keep their behavior. |

### 3.5 The drawn crosshair

| ID | Requirement |
| --- | --- |
| R-WPN-40 | The TPS crosshair MUST be drawn by the map in place of the stock cursor texture it uses now: a centre dot and four arms, as the cinematic crosshair is drawn (R-CINE-12). |
| R-WPN-41 | The gap between the centre and the arms MUST follow the current spread: the same value the shot uses. It MUST grow through a burst, shrink as the index recovers, stand wider while moving, and tight while slow walking or standing. |
| R-WPN-42 | All parts MUST take the crosshair colours of R-TPS-23 to 26 by kind. |
| R-WPN-43 | Cinematic mode MUST keep its minimal pixel crosshair (R-CINE-12): fixed gap, no spread arms. The drawn crosshair replaces the regular one only. |
| R-WPN-44 | No part of the drawn crosshair MUST take mouse input (R-TPS-85). Its show and hide states MUST stay as R-TPS-22, R-TPS-32 and the cinematic and input-hold rules state them. |

### 3.6 Grenades as an ability

| ID | Requirement |
| --- | --- |
| R-WPN-50 | The grenades MUST become an ability. Its button MUST sit below the custom Attack & Cooldown button (command card row 1, column 0). One button per type shares the slot; only the chosen type with a rank above 0 MUST show. |
| R-WPN-51 | G, Ctrl+G, or holding G and scrolling the mouse wheel MUST cycle between the grenade types the body has. The wheel while G is held MUST NOT zoom the camera. |
| R-WPN-52 | The targeting phase MUST show the grenade throw pose, the flight path of the projectile, and a targeting texture like abilities usually have. A press of the ability button and a hold of G past the tap time both MUST enter it. |
| R-WPN-53 | A left click in the targeting phase MUST throw the chosen type at the aim point. A point past the range MUST land at range 10 on the line to it (O-UPG-25). The hero MUST NOT move for it. That click MUST NOT fire the weapon and MUST NOT set the UI target. |
| R-WPN-54 | Each type MUST keep its own 8 s cooldown, shown on its button. A throw MUST cost no energy. A type with rank 0 MUST NOT be thrown or chosen (R-UPG-30, 35). |
| R-WPN-55 | Tosh's death, a hero switch and an input hold MUST end the targeting phase. No grenade MUST be thrown by the end (R-UPG-41). |
| R-WPN-56 | A grenade MUST NOT hurt or stun Tosh, his player's units or allied units (R-UPG-40). |
| R-WPN-57 | The flight path MUST follow the arc the grenade's mover flies (Ballistic, Gravity 12, FlightTime 0.5). It MUST update while the aim point moves and MUST be gone when the phase ends. Its look is an operator check (O-WPN-4). |

### 3.7 Weapon sounds (CS 1.6)

| ID | Requirement |
| --- | --- |
| R-WPN-60 | The reload cast MUST play the CS 1.6 reload foley (operator 2026-12-12; the generic reload, `cstrike/sound/weapons/generic_reload.wav`). It plays once at the cast start for the reloading seat. How it sounds is an operator check (O-WPN-9). |
| R-WPN-61 | Tosh's rifle shots MUST overlay the CS 1.6 unsilenced M4A1 fire sounds on the weapon's muzzle flash (operator 2026-12-12). Both variations (`m4a1_unsil-1.wav`, `m4a1_unsil-2.wav`) MUST be used, picked at random per shot. The foley MUST ride the weapon's launch assets (the muzzle flash) of both the ground and the air shot, so it emits from the gun rather than the target hit effect. Tosh's aim shots only; other heroes and driven members keep their own sound. How it sounds is an operator check (O-WPN-10). |

## 4. Open Points

The operator has not decided these. The specification names the assumption
it uses for each.

| ID | Point |
| --- | --- |
| O-WPN-1 | Which stock icon the grenade buttons use. Assumption: the grenade icons of SPEC-UPGRADES 4 for the types. The Weapon Reload icon is resolved: a magazine clip built from the operator's reference image (R-WPN-2). |
| O-WPN-2 | The font and size of the two button numbers. Assumption: a stock bold centered style, larger than the engine's charge count. |
| O-WPN-3 | What the animation on the Reload button itself looks like. Assumption: the engine cooldown clock plus a pulse of the clip number while the cast runs. |
| O-WPN-4 | The flight path's dot model, count and colour. Assumption: small stock glow dots, 12 of them, team-tinted. |
| O-WPN-5 | The feel of the recoil: cone sizes and the weapon model's kick, with a steady camera. Assumption: the CS 1.6 rifle dispersion numbers of SPEC-WEAPONS 5, mapped to Tosh's speeds; no view shake from shooting. |
| O-WPN-6 | The crosshair gap scale: pixels per radian of spread. Assumption: SPEC-WEAPONS 6's constants. |
| O-WPN-7 | Whether the cinematic crosshair should also show the spread. Assumption: no. It stays minimal (R-WPN-43). |

## 5. Acceptance Criteria

| ID | Criterion |
| --- | --- |
| AC-WPN-1 | Tosh selected: the loaded number sits above the Attack button and the capacity above the Reload button (row 0, column 1), with a `/` between them; both read 30. Ten aim shots: the loaded number falls. |
| AC-WPN-2 | R, a click on Reload: the cast runs 1.5 s, then the 1 s cooldown. A second reload inside the cooldown does not start. No aim shot fires during the cast. |
| AC-WPN-3 | A right click on Reload toggles auto-reload; the autocast state reads back. |
| AC-WPN-4 | During the cast the upper body holds the idle clip and the legs keep walking; after it the weapon pose returns. |
| AC-WPN-5 | Standing, paused: the first aim shot at an in-range enemy hits. A held burst of eight: later shots miss more than the first. After a pause the first-shot accuracy returns. |
| AC-WPN-6 | Walking spread > standing spread; slow walk spread <= standing; airborne spread > walking. The crosshair gap orders the same way. |
| AC-WPN-7 | Shooting does not move the camera: the engine pitch and yaw are the same before and during a burst. The spread still grows through the burst and recovers after a pause. |
| AC-WPN-8 | The TPS crosshair is the drawn one: dot and four arms, no stock texture. The cinematic crosshair is unchanged. No part takes mouse input. |
| AC-WPN-9 | The grenade button sits in row 1, column 0. G tap, Ctrl+G and hold-G wheel each cycle the owned types; the wheel does not zoom while G is held. |
| AC-WPN-10 | In the targeting phase: the pose holds, the path dots lie on the mover's arc to the aim point, the targeting texture shows. A left click throws once; the type's button shows its 8 s cooldown; the hero does not move. |
| AC-WPN-11 | A point past 10 lands at 10. A second throw inside the cooldown throws nothing. Rank 0 types never show or throw. The hero, an own unit and an allied unit lose nothing. |
| AC-WPN-12 | Death, a hero switch and an input hold end the phase with no throw and no path dots left. |
| AC-WPN-13 | Mid-cast, dropping the aim to a stand and then a walk keeps the reload clip playing and the cast completes; the hero walks while reloading. |
