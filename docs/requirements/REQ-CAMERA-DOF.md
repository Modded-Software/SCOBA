# REQ-CAMERA-DOF: in-game camera depth of field

Scope: the in-game camera, PnC and TPS modes. Excluded: the intro and the hero drop.

Camera distance range: 1 (minimum zoom) to 40 (maximum zoom).

- R-DOF-1 Near DOF, distance-based. Strength is slight at camera distance 1 and grows
  with distance. Its strongest value is at maximum distance (40).
- R-DOF-2 Near DOF, aim state. While right-click aiming in TPS, near DOF is
  as strong as the R-DOF-1 maximum (distance 40), regardless of the camera
  distance. Only while aiming.
- R-DOF-3 Far DOF, distance-based. Strength is 0 while camera distance < 3,
  and grows with distance. At maximum distance it is comparable in strength
  to the R-DOF-1 maximum near DOF.
- R-DOF-4 No far DOF while aiming. One exception: low health (R-DOF-8).
- R-DOF-5 With both strengths 0, DOF is off. By R-DOF-1
  this happens only at strength multiplier 0. Low health (R-DOF-8) adds
  its blur at multiplier 0 too: there DOF is off only at 60 % life and
  above.
- R-DOF-6 One strength multiplier scales the regular camera DOF, near and
  far, and leaves the aim DOF alone. Constant
  `c_CAM_DOF_STRENGTH`, default 1.

- R-DOF-7 Near DOF, cinematic mode. While cinematic mode is on, near DOF is as strong as while
  aiming (R-DOF-2), at any camera distance, also when the player does not
  aim. The aim falloffs are set for the aim camera distance; without aim
  they keep their share of the camera distance (start 0.1, end 0.9 of it),
  so the blur covers the same part of the picture. Far DOF stays as
  R-DOF-3 and R-DOF-4 say. Not in a scene (intro, hero drop).

- R-DOF-8 Low health (REQ-DAMAGE-FX). The blur grows
  as the player's hero loses life: nothing added at 60 % life and above,
  the most at 15 % and below, a line between. It applies everywhere, also
  while aiming. Near DOF rises toward
  `c_CAM_DOF_HURT_NEAR` (1.5, above the zoom cap); while aiming and in cinematic mode the
  near DOF stays as R-DOF-2 and R-DOF-7 say, already at aim strength. Far
  DOF rises toward `c_CAM_DOF_HURT_FAR` (2.5; the
  distance maximum is 1), also while aiming: at the lowest health only a
  band around the hero stays sharp. Only that player's camera. A scene
  (intro, hero drop) is left alone.

- R-DOF-9 Radial menu (REQ-RADIAL-MENU). While the menu is open, near
  DOF is 1.5 and far DOF 10.0 at any camera distance: the far blur starts
  0.25 and is full 1.2 past the focus (operator 2026-12-15: closer to the
  hero; was 4.0). The near blur covers
  the hero (operator 2026-12-15): the focus lies 2.0 past the hero (the aim
  focus distance) with the aim near falloffs (0.2 to 1.8 before the
  focus), so full near blur starts 0.2 past the hero. Aim ends when the
  menu opens. The menu DOF comes in and goes out over 1 real second as a
  linear mix with the DOF the camera has without the menu.

- R-DOF-10 Bullet time (operator 2026-12-16). While bullet time is on,
  a strong near DOF (1.5) covers the hero: the radial menu's near (focus
  2.0 past the hero, near falloffs 0.2 to 1.8). The far DOF blurs only the
  far background: it starts 30 past the focus (agent: 30) and is full about
  144 past it. It comes in and goes out over 2 real seconds from the
  press, eased in and out (smoothstep; operator 2026-12-16: the 1.5 s
  linear ramp was abrupt; the easing is the agent's). A press during the
  ramp turns it round from where it is. The radial menu's DOF mixes over
  it while the menu is open.
  Implemented; the run awaits a closed game.

Verification: the applied state and values are recorded by the test
harness. How the blur looks is an operator check.
