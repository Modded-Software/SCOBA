# REQ-FLORA-CRUSH: crushable flora

Operator requirements, 2026-11-16.

1. Goliaths and Queens remove every generated flora doodad they walk into.
2. Other units (e.g. Marines) remove nothing.
3. Each removed plant plays a destruction effect at its spot:
   - `PhysicsImpactRockMassive` at impact;
   - `PhysicsImpactDustMassive` and `JumpLandDust` after a random 0.1-0.3 s delay each.
4. Effect size follows the plant's size, then 1.5x to 2.0x at random per clip.
5. Each clip's origin jitters randomly in x and y.
6. Effects play at 25 % animation speed and linger until done.
8. A crushed doodad fades out, sinks into the ground and falls over, all
   at the same time (operator 2026-12-07).
9. Over the sequence the plant sinks fully into the ground (operator
   2026-12-07). The sink does not stop before opacity reaches 0.
10. The doodad actor is destroyed once it has faded out (operator 2026-12-07).
11. The whole sequence, fade included, takes 5 s. No rocking (operator
    2026-12-07). The plant falls over away from the crushing unit with a
    physically plausible, accelerating fall.
12. Lava hazards (`ZerusLavaGroundCrack`, `ZerusLavaGroundSpire`) keep a distance
   from water.

## Verification

- 1, 2: `scripts/playtest.sh crushtest` (in-game).
- 3-6: operator check (looks and timing).
- 8-11: `crushtest` checks the counts, the sink height and that the doodad
  actor is gone after the fade. Not run on the script-driven version. Look:
  operator check.
- 12: build check in `flora.build.check_flora`; lane walk in `scripts/playtest.sh flora`.
