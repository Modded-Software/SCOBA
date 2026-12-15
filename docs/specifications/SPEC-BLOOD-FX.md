# SPEC-BLOOD-FX

## Runtime (`scripts/app/systems/blood.galaxy`)

- Trigger `gt_BloodDamaged` on any unit damaged event.
- Filters: victim valid, damage > 0, type has `c_unitAttributeBiological`,
  source is not the victim, victim not on `c_BLOOD_COOLDOWN` (0.15 s).
- `gf_BloodBleed` places ground splats only. The stock weapon hit blood
  stays.
- `c_BLOOD_SPLAT` is the flat stock decal `BloodSplats` (`CActorDoodad`,
  6 variations). `gf_BloodFx` sends no anim message.
- Engine fact: `ZergBuildingBloodHeavy` is the bleeding-building geyser. Its
  actor parent `ZergBloodModel` plays `$Birth` on creation, so it shows a
  fountain. It is unfit as a splat.
- Splats: `c_BLOOD_SPLAT`, 1 to `c_BLOOD_SPLATS_MAX` (3), 0.2 to
  `c_BLOOD_SPLAT_REACH` (0.8) from the unit, life `c_BLOOD_SPLAT_LIFE` (8 s).
- Scale: linear from `c_BLOOD_SCALE_LO` (0.25) at 0 damage to
  `c_BLOOD_SCALE_HI` (0.6) at `c_BLOOD_DAMAGE_FULL` (100) and up.
- Models are created for all players and kept in a 256-slot ring.
  `gt_BloodSweep` destroys expired models every 0.5 s.
- Counters: `gv_bloodSplats`, `gv_bloodSkipCooldown`.

## Status

Ground splats implemented. Host pin: `tests/test_blood_ground_only.py`.
The `hurt` profile proves damage still lands. The look of the splats is an
operator check (O-BLOOD-1).
