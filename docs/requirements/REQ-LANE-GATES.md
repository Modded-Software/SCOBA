# REQ-LANE-GATES: waves follow the lanes

Operator requirements, 2026-11-16.

1. Timer-spawned waves follow their curved dirt lane ("Zerus Dirt Medium")
   and do not cut through the jungle.
2. One extra point per half-lane, between each spawn and its X region, on the lane.
3. Each unit goes to a random point in each target area (gate, X region,
   enemy spawn), areas almost as broad as the lane, so units do not all walk
   the same line.
4. Wave Medics (operator 2026-12-09) take no lane order. They stay behind
   their own wave and heal hurt units near them. They do not attack-move
   into the enemy camp. With no friend near, they go back to their spawn.
   They heal like a stock Medic: autocast, stock values (operator
   2026-12-10). The heroes' Heal skill does not change.
5. A hero or a unit a player controls MUST take no lane order (operator
   2026-12-10). At the X Center edge near (114.8, 106.6) the gate sent the
   walking hero back toward the spawn on every entry: it shook in place
   and looked like a tiny pathing blocker. Wave units keep their lane
   orders.

## Verification

- 2 and on-lane gates: build check (`flora.gates.problems`) and host tests
  (`test_lane_gates.py`).
- 1, 3 in game: not yet tested (planned profile `lanegates`).
- 4: host tests (`test_wave_medic.py`). In game: `herodrop` group `medic`
  (lane, follow, cast, hurt, alone): passed, run herodrop/20261210-035659;
  `escort` (`medicsListed`): passed, run herodrop/20261210-040007.
  How the Medics look while they move, the heal animation and the beam
  are operator checks.
