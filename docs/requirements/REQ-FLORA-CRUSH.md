# REQ-FLORA-CRUSH: crushable flora

Operator requirements.

1. Every unit of item 17 removes every generated flora doodad it walks into.
2. Other units (e.g. Marines) remove nothing.
3. Each removed plant plays a destruction effect at its spot:
   - `PhysicsImpactRockMassive` at impact;
   - `PhysicsImpactDustMassive` and `JumpLandDust` after a random 0.1-0.3 s delay each.
4. Effect size follows the plant's size, then 1.5x to 2.0x at random per clip.
5. Each clip's origin jitters randomly in x and y.
6. Effects play at 25 % animation speed and linger until done.
8. A crushed doodad fades out, sinks into the ground and falls over, all
   at the same time.
9. Over the sequence the plant sinks fully into the ground. The sink does not stop before opacity reaches 0.
10. The doodad actor is destroyed once it has faded out.
11. The whole sequence, fade included, takes 5 s. The plant falls over away from the crushing unit with a
    physically plausible, accelerating fall.
12. Lava hazards (`ZerusLavaGroundCrack`, `ZerusLavaGroundSpire`) keep a distance
   from water.

## Footfall effects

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
    patches (REQ-UNIT-SCALE R-USC-51): Goliath
    (medium), Predator (medium, 3 supply), Mitosaurus A/B/C (small, x2.5),
    Brakk (small, x2.2; its walk clip is read from its RequiredAnims
    `.m3a`). HybridUltraliskShackled does not walk; InfestedSiegeBreaker
    has tracks.
18. Size: by supply, 3 to 5 medium, 6 and up large. A unit that is in by
    its scale alone gets small (Queen x2.5). A unit's patch in
    `scripts/data/unit_patches.toml` overrides the size: the Viking
    Assault (x3) is medium.

## Stomps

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
23. Footprints: every
    footfall of a medium or large walker leaves a dirt splat at the foot,
    roughly foot shaped, random, long lived. Small walkers leave none.
24. Hero ring: each player's ground hero bends the
    grass, tall grass and small plants it brushes away from itself, a
    small lean after one brief shake. It crushes nothing.
25. Larger trees shake less: the footfall shake of a
    tree falls with its scale.

## Verification

- 1, 2: `scripts/playtest.sh crushtest` (in-game): Marine, Goliath, Queen.
  The units added by item 17 have a generated stomp row with crushing on;
  their crushing and camera shake are implemented and unverified.
- 3-6: operator check (looks and timing).
- 8-11: `crushtest` checks the counts, the sink height and that the doodad
  actor is gone after the fade. Unverified on the script-driven version.
  Look: operator check.
- 12: build check in `flora.build.check_flora`; lane walk in `scripts/playtest.sh flora`.
- 13, 14: host `test_footfall_fx.py`; build check `check_footfall_fx`;
  `scripts/playtest.sh crushtest foot` (in-game).
- 15: `crushtest foot`: the dust actor of every foot stands beside the
  walked path, with feet on both sides. That the dust sits exactly under
  each foot: operator check.
- 16: host `test_footfall_fx.py` (scales, layers, volumes). `crushtest
  foot`: the second sound layer shows for the Thor and the Ultralisk alone.
  Look and sound of every size: operator check.
- 17, 18: host `test_footfall_roster.py` (`scripts/footfall/roster.py`,
  `scripts/data/footfall_roster.json`, `make footfall-roster`); build check
  `check_footfall_roster`. `crushtest foot` walks every unit type of the
  table, and three that must show nothing: Marine, Roach (2 supply, x2:
  neither clause), Siege Tank.
- 19, 20: `crushtest foot` (`crushtest_footstep.py`): no footfall while
  standing; each dust landing has the clock's footfall of that foot within
  one tick, within max(1.5, 0.5 x radius) of the dust. `crushtest crush`:
  one shake kick per footfall for the Goliath and the Queen, none for the
  Marine; the Goliath and the Queen crush all 3 plants, the Marine none.
- 21, 22: `crushtest crush` (`crushtest_sway.py`): poses during the walk
  for the Goliath and the Queen, none for the Marine, none left leaned
  after (`swayLiveAfter` 0), no slot shortage. Tree and rock facing:
  `crushtest` section `solid`. Host `test_flora_solids.py` covers which
  doodads are solid. Look: operator check.
- 23: `crushtest foot` (`check_prints`): one print per footfall for
  medium and large walkers on dry ground, none for Queen and Viking
  (small), none without a row. Shape, look and lifetime: operator check.
- 18, 23 for the Viking Assault as medium (x3, patch): host
  `test_footfall_roster.py`, `test_unitpatch.py`. Its medium dust, stomp
  and prints in game: implemented and unverified.
- 17, 18 for the patched walkers (Goliath, Mitosaurus A/B/C, Brakk):
  host `test_footfall_roster.py`, `test_footfall_fx.py`,
  `test_crushtest_foot.py`; the build measures every foot (one landing per
  foot per clip; Brakk's `Cover Walk`, 1333 ms, from its `.m3a`). Every row
  lists its left foot first. In game: implemented and unverified.
- 24 (hero ring), 25 (tree shake damping): see SPEC-FLORA-CRUSH "Sway".
  Host `test_crushtest_sway.py`, `test_flora_solids.py`. The hero ring at
  its final values (reach 0.5 x radius, lean 4, entry shake 0.75) and the
  damping: implemented and unverified in game. Look: operator check.
