# REQ-LANE-GATES: waves follow the lanes

Operator requirements, 2026-11-16.

1. Timer-spawned waves follow their curved dirt lane ("Zerus Dirt Medium")
   and do not cut through the jungle.
2. One extra point per half-lane, between each spawn and its X region, on the lane.
3. Each unit goes to a random point in each target area (gate, X region,
   enemy spawn), areas almost as broad as the lane, so units do not all walk
   the same line.
 4. Wave Medics (operator 2026-12-09) take no lane order. One Medic per wave
    (operator 2026-12-10, was 2). It stays behind its own wave and heals hurt
    units near them. It stays on the far side of its friend from the nearest
    enemy, out of enemy weapon range, and keeps healing at range rather than
    fleeing (operator 2026-12-10: always in the back, avoid the line of fire).
    Different Medics take different hurt units. They do not attack-move into
    the enemy camp. With no friend near, they go back to their spawn. They
    heal like a stock Medic: autocast, stock values (operator 2026-12-10).
    The heroes' Heal skill does not change.
5. A hero or a unit a player controls MUST take no lane order (operator
   2026-12-10). At the X Center edge near (114.8, 106.6) the gate sent the
   walking hero back toward the spawn on every entry: it shook in place
   and looked like a tiny pathing blocker. Wave units keep their lane
   orders.
6. Idle lane units get their advance back (operator 2026-12-11). Every game
   second, each seat's living ground combat units are scanned. One with no
   order is attack-moved down its lane toward the enemy. A unit with an order
   keeps it. The hero and controlled units, squad members, wave Medics, air
   creeps, base-AI and hired units keep their own behavior and take no order
   here.

## Verification

- 2 and on-lane gates: build check (`flora.gates.problems`) and host tests
  (`test_lane_gates.py`).
- 1, 3 in game: not yet tested (planned profile `lanegates`).
- 4: host tests (`test_wave_medic.py`). In game: `herodrop` group `medic`
  (lane, follow, cast, hurt, back, avoid, spread, alone); `escort`
  (`medicsListed`, one Medic). How the Medics look while they move, the heal
  animation and the beam are operator checks.
- 6: host tests (`test_idle_orders.py`). In game: `herodrop` group `idle`
  (advance from a direct step and the real tick; busy, wave-Medic, squad and
  hero units take no order). How the advance looks is an operator check.
