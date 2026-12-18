# REQ-LANE-GATES: waves follow the lanes

Operator requirements.

1. Timer-spawned waves follow their curved dirt lane ("Zerus Dirt Medium")
   and do not cut through the jungle.
2. One extra point per half-lane, between each spawn and its X region, on the lane.
3. Each unit goes to a random point in each target area (gate, X region,
   enemy spawn), areas almost as broad as the lane, so units do not all walk
   the same line.
 4. Every Medic takes no lane order: start, drop, wave, Barracks and hired
    Medics all use one AI. It triages hurt biological allies within 32 of the
    Medic and its anchor; healthy units are ignored. It moves to the safe side
    of the hurt one, away from the nearest enemy and out of enemy weapon
    range, then heals at range rather than fleeing. Different Medics take
    different hurt units. With no hurt friend near it patrols around its
    anchor so the 32 reach shifts over time; a Medic with no friend or anchor
    goes home once and holds. They heal like a stock Medic: autocast, stock
    values. The heroes' Heal skill does not change.
5. A hero or a unit a player controls MUST take no lane order. Wave units keep their lane orders.
6. Idle lane units get their advance back. Every game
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
  (lane, follow, cast, hurt, back, avoid, spread, alone, far, leash, start);
  `escort` (`medicsListed`, one Medic). How the Medics look while they move,
  the heal animation and the beam are operator checks (O-LANE-1).
- 6: host tests (`test_idle_orders.py`). In game: `herodrop` group `idle`
  (advance from a direct step and the real tick; busy, wave-Medic, squad and
  hero units take no order). How the advance looks is an operator check.
