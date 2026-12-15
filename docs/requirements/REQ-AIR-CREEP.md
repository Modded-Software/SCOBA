# REQ-AIR-CREEP: Mutalisks vs Wraiths (proof of concept)

Operator requirements.

| ID | Requirement |
|---|---|
| R-AIR-1 | Two new unit types: one based on the Mutalisk, one based on the Wraith. |
| R-AIR-2 | Both fly at height 72. |
| R-AIR-3 | Both are 5x the scale of the stock unit. |
| R-AIR-4 | Mutalisks spawn at the Overmind (south-west corner). Wraiths spawn at the Psi Destroyer (north-east corner). |
| R-AIR-5 | Mutalisks belong to Kerrigan (player 4). Wraiths belong to Tosh (player 1). |
| R-AIR-6 | Every 20 s each side spawns one wave. The Terran waves come 10 s after the Zerg waves. The timer runs in real time, like the reinforcement timer. |
| R-AIR-7 | No wave at 0 s. One early wave of each side: Mutalisks 5 s after map start, Wraiths at 10 s. The first timed wave is Mutalisks and comes 1 s into the first S7 of the intro, the shot that looks up at the Overmind (S7 starts at 50 s, so at 51 s), so their Birth shows in that shot. The Wraiths come one slot later (61 s). Then the 20 s period of R-AIR-6. |
| R-AIR-8 | A wave is two formations: one goes to X Top, one goes to X Bottom. A Terran formation has 3 units. A Zerg formation has 4 to 6 units, chosen at random, 5 on average. On arrival each unit patrols between X Top and X Bottom. |
| R-AIR-9 | No ground attack. |
| R-AIR-10 | They fight only each other, and only when they meet. |
| R-AIR-11 | At most 32 live air creeps per player. |
| R-AIR-12 | The intro is not changed. |
| R-AIR-13 | Faster than the stock units: Mutalisk 3x, Wraith 6x speed and acceleration. |
| R-AIR-14 | Mutalisk air weapon range 20x the stock range. Wraith air weapon range equal to the Mutalisk range, 60. |
| R-AIR-15 | Wraith projectiles fly at 2x the stock speed. |
| R-AIR-16 | Air balance. Before each wave, count the live air creeps of both sides. Only Mutalisks and Wraiths count. A side with fewer than the enemy spawns 2 more units in that wave. A side with more spawns 2 fewer. Equal counts change nothing. |
| R-AIR-17 | Every Mutalisk of an air creep wave MUST play its birth animation when it appears, every wave. |

## Verification

- R-AIR-2, 4 to 11, 16: in-game profile `aircreep`, run with
  `scripts/playtest.sh aircreep`.
- R-AIR-1, 3, 13, 14, 15: host test `testkit.tests.test_air_creep`, which reads
  the data. The engine cannot read an actor's scale, so how big the units
  look is an operator check.
- Whether the formations look right in flight: operator check.
- Animation, attack effects and sound: operator check.
