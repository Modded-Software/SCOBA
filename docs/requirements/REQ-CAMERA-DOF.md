# REQ-CAMERA-DOF: in-game camera depth of field

Scope: the in-game camera, PnC and TPS modes. Excluded: the intro and the hero drop.
Source: operator, 2026-11-17.

Camera distance range: 1 (minimum zoom) to 40 (maximum zoom).

- R-DOF-1 Near DOF, distance-based. Strength is slight at camera distance 1
  (operator 2026-11-27: near DOF even at the lowest zoom; was 0) and grows
  with distance. Its strongest value is at maximum distance (40).
- R-DOF-2 Near DOF, aim state. While right-click aiming in TPS, near DOF is
  as strong as the R-DOF-1 maximum (distance 40), regardless of the camera
  distance. Only while aiming.
- R-DOF-3 Far DOF, distance-based. Strength is 0 while camera distance < 3,
  and grows with distance. At maximum distance it is comparable in strength
  to the R-DOF-1 maximum near DOF.
- R-DOF-4 No far DOF while aiming.
- R-DOF-5 With both strengths 0, DOF is off. Since R-DOF-1 (2026-11-27)
  this happens only at strength multiplier 0.
- R-DOF-6 One strength multiplier scales the regular camera DOF, near and
  far, and leaves the aim DOF alone (operator 2026-11-27). Constant
  `c_CAM_DOF_STRENGTH`, default 1.

- R-DOF-7 Near DOF, cinematic mode (operator 2026-11-30; REQ-CINEMATIC
  R-CINE-13). While cinematic mode is on, near DOF is as strong as while
  aiming (R-DOF-2), at any camera distance, also when the player does not
  aim. The aim falloffs are set for the aim camera distance; without aim
  they keep their share of the camera distance (start 0.1, end 0.9 of it),
  so the blur covers the same part of the picture. Far DOF stays as
  R-DOF-3 and R-DOF-4 say. Not in a scene (intro, hero drop).

Verification: the applied state and values are recorded by the test
harness. How the blur looks is an operator check.
