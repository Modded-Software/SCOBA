# REQ-FLORA-CRUSH: crushable flora

Operator requirements, 2026-11-16.

1. Goliaths and Queens remove every generated flora doodad they walk into.
   From 2026-12-08: every unit of item 17 does.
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

## Footfall effects (operator 2026-12-08)

13. Footfall effects (dust, splash, ripple, sound) are three shared sets:
    small (the Queen's), medium (the Goliath's) and large. Every unit of a
    size plays the same set. No effect entry is made per unit.
14. A unit with any number of legs gets the effects from one table row: its
    size and one foot bone per leg.
15. Each effect plays at its foot: the unit model keeps one attach point per
    foot ("keep the attach points so it is accurate").
16. Large is bigger and louder than medium. Its footstep layers two sounds
    at a higher volume ("a more appropriate sound or layer two with higher
    volume").
17. Which units get footfall effects, grass crushing and camera shake
    ("ground units > 2 supply or scale > 2x stock"): every ground unit of
    the map's races that costs more than 2 supply (the stock ladder value),
    or whose size in the map is more than twice its stock size. Units
    without feet (Siege Tank, Cyclone) and forms that do not walk (burrowed,
    egg, cocoon) are excluded by name with a reason. A track effect is an
    open requirement. The map's hand-scaled walkers join by their scale
    patches (operator 2026-12-09; REQ-UNIT-SCALE R-USC-51): Goliath
    (medium), Predator (medium, 3 supply), Mitosaurus A/B/C (small, x2.5),
    Brakk (small, x2.2; its walk clip is read from its RequiredAnims
    `.m3a`). HybridUltraliskShackled does not walk; InfestedSiegeBreaker
    has tracks.
18. Size: by supply, 3 to 5 medium, 6 and up large. A unit that is in by
    its scale alone gets small (Queen x2.5). A unit's patch in
    `scripts/data/unit_patches.toml` overrides the size: the Viking
    Assault (x3) is medium (operator 2026-12-09: "medium ground stomps").

## Stomps (operator 2026-12-08)

19. Camera shake, crushing and the doodad shake fire on the real
    footfall; a timer never fires them.
20. Crushing happens around each footfall place; the unit centre plays no part.
21. Tilt ring: flora within 2 x the crush reach of a crushing walker
    leans away from it, pivot at the base, more when nearer, upright at
    the ring edge. It springs back when the walker leaves.
22. Shake ring: each footfall shakes the flora, trees and rocks within
    4 x the crush reach, a short fading wobble. Shakes add up, also on
    crushed and tilted doodads. Not shaken: waterfalls, rain and fog
    emitters, tar pits, lava.
23. Footprints (operator 2026-12-09, a test of the footfall clock): every
    footfall of a medium or large walker leaves a dirt splat at the foot,
    roughly foot shaped, random, long lived. Small walkers leave none.
24. Hero ring (operator 2026-12-09): each player's ground hero bends the
    grass, tall grass and small plants it brushes away from itself, a
    small lean after one brief shake. It crushes nothing.
25. Larger trees shake less (operator 2026-12-09): the footfall shake of a
    tree falls with its scale.

## Verification

- 1, 2: `scripts/playtest.sh crushtest` (in-game): Marine, Goliath, Queen.
  The units added by item 17 have a generated stomp row with crushing on;
  their crushing and camera shake are implemented and unverified (no
  in-game case yet).
- 3-6: operator check (looks and timing).
- 8-11: `crushtest` checks the counts, the sink height and that the doodad
  actor is gone after the fade. Not run on the script-driven version. Look:
  operator check.
- 12: build check in `flora.build.check_flora`; lane walk in `scripts/playtest.sh flora`.
- 13, 14: host `test_footfall_fx.py`; build check `check_footfall_fx`;
  `scripts/playtest.sh crushtest foot` (in-game).
- 15: `crushtest foot`: the dust actor of every foot stands beside the
  walked path, with feet on both sides. Passed in run
  `crushtest/20261208-162938`; run `crushtest/20261208-160153` failed it
  (dust at the unit origin). That the dust sits exactly under each foot:
  operator check.
- 16: host `test_footfall_fx.py` (scales, layers, volumes). `crushtest
  foot`: the second sound layer shows for the Thor and the Ultralisk alone
  (run `crushtest/20261208-183706`). Look and sound of every size: operator
  check.
- 17, 18: host `test_footfall_roster.py` (`scripts/footfall/roster.py`,
  `scripts/data/footfall_roster.json`, `make footfall-roster`); build check
  `check_footfall_roster`. `crushtest foot` walks every unit type of the
  table, and three that must show nothing: Marine, Roach (2 supply, x2:
  neither clause), Siege Tank. Run `crushtest/20261208-183706` passed for
  the eight unit types of the supply clause, Marine and Siege Tank. Run
  `crushtest/20261209-124040` (foot group, failures 0) adds the Viking
  Assault row and the Roach case.
- 19, 20: `crushtest foot` (`crushtest_footstep.py`): no footfall while
  standing; each dust landing has the clock's footfall of that foot within
  one tick, within max(1.5, 0.5 x radius) of the dust. Verified in run
  `crushtest/20261209-124040` for all 9 walkers (gaps 0.03 to 0.74). With
  this clock, `crushtest crush` (run `crushtest/20261209-130107`, failures
  0): Goliath 7 footfalls and 7 shake kicks, Queen 17 and 17, Marine none;
  Goliath and Queen crush all 3 plants, the Marine none.
- 21, 22: `crushtest crush` (`crushtest_sway.py`): poses during the
  walk (Goliath 330, Queen 858), none for the Marine, none left leaned
  after (`swayLiveAfter` 0), no slot shortage. Verified in run
  `crushtest/20261209-130107`. Tree and rock facing (`crushtest`
  section `solid`): verified in runs `crushtest/20261209-113427` and
  `20261209-124040`. Host `test_flora_solids.py` covers which doodads are
  solid. Look: operator check.
- Full suite: run `crushtest/20261209-130409`, 1 failure: the Ultralisk
  swerved 10.33 off its strip line (limit 8) and passed in the foot-only
  run. Cause not found yet; the probe now banks the units near each
  walker (`near<t>`).
- 23: `crushtest foot` (`check_prints`): one print per footfall for
  medium and large walkers on dry ground, none for Queen and Viking
  (small), none without a row. Verified in run
  `crushtest/20261209-124040`. Shape, look and lifetime: operator check.
- 18, 23 for the Viking Assault as medium (x3, patch): host
  `test_footfall_roster.py`, `test_unitpatch.py`; build passed. Its
  medium dust, stomp and prints in game: implemented and unverified (no
  run yet).
- 17, 18 for the patched walkers (Goliath, Mitosaurus A/B/C, Brakk; the
  Predator is excluded, operator 2026-12-09): host `test_footfall_roster.py`,
  `test_footfall_fx.py`, `test_crushtest_foot.py`; the build measured every
  foot (one landing per foot per clip; Brakk's `Cover Walk`, 1333 ms, from
  its `.m3a`). Every row lists its left foot first. In game: the Brakk dust
  fires (run `crushtest/20261209-170748`); its footfall places are still
  off (gaps up to 3.2, limit 2.0).
- 24 (hero ring), 25 (tree shake damping): see SPEC-FLORA-CRUSH "Sway".
  Host `test_crushtest_sway.py`, `test_flora_solids.py`. The hero ring at
  its final values (reach 0.5 x radius, lean 4, entry shake 0.75) and the
  damping: implemented and unverified in game. Look: operator check.
