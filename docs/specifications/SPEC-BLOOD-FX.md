# SPEC-BLOOD-FX

## Runtime (`scripts/app/systems/blood.galaxy`)

- Trigger `gt_BloodDamaged` on any unit damaged event.
- Filters: victim valid, damage > 0, type has `c_unitAttributeBiological`,
  source is not the victim, victim not on `c_BLOOD_COOLDOWN` (0.15 s).
- Nothing plays at the unit: the spurt of R-BLOOD-1 was withdrawn by the
  operator on 2026-12-06. `gf_BloodBleed` places ground splats only.
- The fountain the operator saw was the splat model itself:
  `ZergBuildingBloodHeavy` is the bleeding-building geyser, and its actor
  parent `ZergBloodModel` plays `$Birth` on creation. `c_BLOOD_SPLAT` is now
  the flat stock decal `BloodSplats` (`CActorDoodad`, 6 variations), and
  `gf_BloodFx` sends no anim message. The stock weapon hit blood stays
  (operator 2026-12-06).
- Splats: `c_BLOOD_SPLAT`, 1 to `c_BLOOD_SPLATS_MAX` (3), 0.2 to
  `c_BLOOD_SPLAT_REACH` (0.8) from the unit, life `c_BLOOD_SPLAT_LIFE` (8 s).
- Scale: linear from `c_BLOOD_SCALE_LO` (0.25) at 0 damage to
  `c_BLOOD_SCALE_HI` (0.6) at `c_BLOOD_DAMAGE_FULL` (100) and up
  (operator 2026-12-06: 0.6..1.6 was too big).
- Models are created for all players and kept in a 256-slot ring.
  `gt_BloodSweep` destroys expired models every 0.5 s.
- Counters: `gv_bloodSplats`, `gv_bloodSkipCooldown`.

## Status

Ground splats implemented; the spurt removed and the geyser model replaced
by the flat decal on 2026-12-06. Host pin:
`tests/test_blood_ground_only.py`. The absence of the fountain at the unit
is an operator look (O-BLOOD-1); the `hurt` run proves damage still lands
and the script compiles without the spurt.
Look of the models: operator check.
