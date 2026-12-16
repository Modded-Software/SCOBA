# AUDIT: useless host tests inventory

Date: 2026-12-15. Author: agent, on operator order. Status: inventory only. No tests deleted.

Scope: `scripts/testkit/tests/`, 204 files, 3561 tests. Report I/II findings from earlier were
limited to old-value negatives. This pass inventories host tests that:
- pin pixel offsets, fonts, colours, anchors, strings;
- pin authored data: sizes, distances, positions, costs, speeds, timings, icon names;
- mirror source lines or copy a formula into the test;
- prove only what the test file itself writes.

Keep boundary: tests that call a parser, planner, checker, transform, or host tool; tests of
refusal paths; round-trip and idempotence tests; generated-artifact tests consumed by the build.

## A. Pixel, UI layout, fonts, colours, authored text (DELETE)

| File | Tests | Inventory |
|---|---:|---|
| `panels/test_panel_layout.py` | 12 | Whole class `PanelLayoutTest`: reimplements panel geometry in the test and pins anchors, gaps, sizes, fonts, `KEY_GOLD`. |
| `panels/test_messages_layout.py` | 11 | Whole class: pinned chat/error positions and font sizes. |
| `panels/test_ui_layout_check.py` | 7 | Checker only validates the same hardcoded layout values. |
| `panels/test_weapon_counts.py` | 11 | Whole file: style names, colours, baseline alignments, glyph widths, label clipping. |
| `panels/test_lootref.py` | 11 | Layout literal checks, slot names, source text bans, state-write regex. |
| `panels/test_message_areas.py` | 9 | Exact message wording and Cyrillic scans. |
| `panels/test_panels_close.py` | 21 | `test_the_x_is_at_the_top_right`, close-style constants, source-line pins. |
| `test_ui_tips.py` | 16 | `TipLookTests`: exact colours, icons, title styles; `TooltipModuleTests` constant mirror. Keep `CostLineTests` and refusal cases only if the formatter is used. |
| `radial/test_key_caps.py` | 10 | `TableTest`: hardcoded 32 px, 16 px, black, 2 px offset; `PixelTest` file-format tests are tooling. |
| `radial/test_radial_arc.py` | 9 | Arc text boxes and key positions; pixel checks are asset tooling. |
| `cinematic/test_cine_bars.py` | 5 | Pinned bar height and layout. |
| `cinematic/test_cine_dot.py` | 12 | Pinned dot/gap pixels and positions. |
| `cinematic/test_cine_hud.py` | 24 | `test_a_dot_and_a_space_are_a_pixel_at_least_on_a_small_screen` and the HUD layout/style pins. |
| `test_loading_screen.py` | 39 | `TextTest` authored strings, names, locales, tips; `LayoutTest` source names; keep header/flag binary tooling tests. |
| `test_intro_shots.py` | 30 | Shot positions, tree half-cell offsets, pod/eye coordinates, lengths, tree clearing pins; keep generator/check tooling only. |
| `drop/test_pod_spacing.py` | 5 | Whole file: radius, hall radius, lag values, fixed buffer. |
| `test_sync_height.py` | 7 | `test_editor_map_layout` and hardcoded record bytes; keep encode/refusal tests. |

## B. Authored data values (DELETE data pins)

| File | Tests | Inventory |
|---|---:|---|
| `test_air_creep.py` | 12 | Whole `AirCreepDataTest`: parent types, height 72, speeds, ranges, actor scales, schedule constants. Keep registry/map-spec tests. |
| `test_unitscale_plan.py` | 13 | `PlanTest` pins checked-in plan JSON values (9000 life, 45 supply, 1200, 450, 18, 3.75, etc.). Keep `FootprintTest` and `DepotPatchTest` transforms. |
| `test_unitscale_units.py` | 35 | `ConfigTest` and profile-declaration pins; several `UnitFieldsTest` cases pin chosen values. Keep pure transform and refusal tests. |
| `test_scaled_footprints.py` | 24 | `LiveConfigTests`, fixed expected footprint IDs/sizes and apply expectations; keep scale/trace/blocker algorithm tests. |
| `test_hall_footprints.py` | 20 | `test_committed_model_scale_is_the_stock_0_8`, fixed leg/area/offset pins; keep parser and geometry failure tests. |
| `test_camera_heights.py` | 19 | `CommittedTests`: 0.9305, 0.675, Viking above Tosh; keep geometry/refusal helpers. |
| `test_resources.py` | 25 | `GasSizeTest` 6x6 footprints/shape/radius/model scale; `ScriptTest` source bans; geometry planner tests are tooling. |
| `test_melee_map.py` | 8 | Start/strip/depot authored values; keep apply/check/refusal tooling. |
| `test_psi_destroyer_scale.py` | 12 | Whole file: factor 2 and authored map scales; keep the scale transform helper tests only. |
| `test_hit_volumes.py` | 39 | `ENGINE_BANDS`, model picks and fixed 1.6 checks; keep parser/load/refusal tests. |
| `zones/test_zones.py` | 9 | Table literals, minimap flag layout, source template pins; keep table parser/round-trip/refusal. |
| `zones/test_zone_flag.py` | 14 | Texture pixel/size/colour pins; keep apply/check tooling. |
| `drop/test_pod_birth.py` | 9 | Authored path keys and actor scale pins; keep key parser/checker tests. |
| `test_blood_ground_only.py` | 5 | Source-text absence pins for spurt/geyser names. |
| `test_aim_clear.py` | 18 | Source-line and constant pins; in-game `clear` group covers behavior. |
| `drop/test_wave_medic_source.py` | 18 | Source-line pins; `medic` group covers behavior. |

## C. Profiles, progression and upgrades data tables (DELETE pins, KEEP tooling)

Data-pin suites that assert chosen game numbers in Python or map XML. Most duplicate in-game
profiles or only check authored tables.

| File | Tests | Inventory |
|---|---:|---|
| `progress/test_progress.py` | 18 | Arithmetic formula copies and map-text pins; keep registry/refusal. |
| `progress/test_progress_balance.py` | 34 | `BalanceData` exact table values and rejection fixtures. |
| `progress/test_progress_skills.py` | 64 | Hand-made bank data mirroring the harness scenario; pins scenario keys only, no engine state. |
| `progress/test_progress_stats.py` | 40 | Mocked bank pins for values/formulas already measured in-game. |
| `progress/test_progress_save.py` | 52 | Mocked save rows and exact text pins; keep bank parsing/refusal tooling. |
| `progress/test_progress_wallet.py` | 42 | Mocked wallet rows and exact amounts. |
| `progress/test_progress_tree.py` | 24 | Exact icons, slot, key values. |
| `progress/test_progress_wol.py` | 18 | Exact skill lists and energy costs. |
| `progress/test_progress_xp.py` | 34 | Exact XP/cost values and rejection fixtures. |
| `progress/test_progress_reset.py` | 21 | Exact prices, layout and tip strings. |
| `progress/test_progress_floater.py` | 38 | Exact arc/damage/height values. |
| `progress/test_squad.py` | 45 | Source-line pins; in-game squad profile covers behavior. |
| `progress/test_squad_attack_status.py` | 17 | XML/data pins and source bans. |
| `progress/test_skilltips.py` | 12 | Exact names, tooltips, icons. |
| `progress/test_skillsheet.py` | 16 | Exact rows and texts. |
| `progress/test_creep_cost.py` | 4 | Exact table costs. |
| `progress/test_stat_speed.py` | 9 | Exact speed values. |
| `progress/test_progress_skills_source.py` | 7 | Source-line pins. |
| `upgrades/test_upgrades.py` | 30 | Exact button/tab texts, icons, table values; in-game upgrades group covers behavior. |
| `upgrades/test_upgrades_buy.py` | 51 | Exact rank/cost/panel rows and rejection fixtures. |
| `upgrades/test_upgrades_panel.py` | 34 | Exact panel text/state fixtures. |
| `upgrades/test_upgrades_passive.py` | 30 | Exact passive numbers. |
| `upgrades/test_upgrades_army.py` | 39 | Exact army values and source pins. |
| `upgrades/test_upgrades_dash.py` | 56 | Exact dash/pose numbers. |
| `upgrades/test_upgrades_grenade.py` | 48 | Exact grenade numbers and pose fixtures. |
| `upgrades/test_upgrades_jump.py` | 33 | Exact jump numbers and source pins. |
| `upgrades/test_upgrades_angel.py` | 44 | Exact angel numbers. |
| `upgrades/test_upgrades_save.py` | 20 | Mocked save fields and exact ranks; keep save parser tooling. |

## D. Flora, water, hurt and model authored values (DELETE data pins)

| File | Tests | Inventory |
|---|---:|---|
| `flora/test_crushtest_foot.py` | 44 | Run constants, radii, strip geometry, fixed footprint values. |
| `flora/test_crushtest_footstep.py` | 21 | Fixed footstep timing/positions. |
| `flora/test_crushtest_pace.py` | 29 | Measured run constants and chosen clip laws; keep pure law-function tests only. |
| `flora/test_crushtest_strip.py` | 11 | Run speeds and strip layout. |
| `flora/test_crushtest_sway.py` | 13 | Fixed lean/shake thresholds. |
| `flora/test_footfall_fx.py` | 36 | Fixed volume, unit roster, thresholds. |
| `flora/test_footfall_points.py` | 8 | Fixed crushing geometry values. |
| `flora/test_footfall_report.py` | 3 | Report constants. |
| `flora/test_footfall_roster.py` | 39 | Authored roster and sizes. |
| `flora/test_footfall_soles.py` | 11 | Fixed sole geometry. |
| `flora/test_footprint_splat.py` | 7 | Fixed decal pixel values. |
| `flora/test_tree_sink.py` | 5 | Fixed sink depths. |
| `flora/test_treevary.py` | 8 | Fixed tree scale/animation values. |
| `flora/test_flora.py` | 29 | Authored placement/size values. |
| `flora/test_flora_border.py` | 4 | Fixed border distances. |
| `flora/test_flora_crush.py` | 10 | Fixed crush radii/layout. |
| `flora/test_unitscale_pace.py` | 15 | Authored scale/speed rows and expected stock values. |
| `flora/test_unitscale_deathcopy.py` | 10 | Authored death-copy rows. |
| `water/test_rim_falls.py` | 33 | Fixed site positions/geometry values. |
| `water/test_water_features.py` | 29 | Fixed feature positions/pipeline values. |
| `water/test_flora_pools.py` | 8 | Fixed pool plant values. |
| `hurt/test_hurt_wiring.py` | 20 | Source wiring and fixed blur/colour values. |
| `models/test_hero_rig.py` | 24 | Fixed rig axes, bones, clip values. |
| `models/test_hero_throw.py` | 29 | Fixed throw clip/pose values. |
| `models/test_hit_volume_data.py` | 27 | Fixed model shape/reach values. |
| `models/test_kerrigan_profile.py` | 34 | Fixed talon profile values. |
| `keys/test_combat_keys.py` | 25 | Mock bank expectations. |
| `keys/test_combat_keys_race.py` | 34 | Host race sequence values. |
| `keys/test_combat_keys_real.py` | 35 | Real-client sequence fixtures. |

## E. Keep as tooling boundary

These test host tooling. Keep unless the tool is deleted:
- `textures/` codec, package, store, index, request, CLI tests.
- `mapcheck/` checker tests and `testkit/tests/test_build_*`, `test_bank.py`, `test_checks.py`.
- `testkit/tests/test_workpaths.py`, `test_install_dock_icon.py`, `test_sc2_configure.py`, `test_logs.py`.
- Parser/transform/refusal tests inside `test_scaled_footprints.py`, `test_hall_footprints.py`,
  `test_unitscale_apply.py`, `test_pod_actor.py`, `test_drop_path.py`, `test_sync_height.py`.
- Harness host tests that test the host runner itself.

## F. Summary

- 204 test files, 3561 tests total.
- 113 files above flagged as delete candidates or mixed; all target static data, layout,
  source text, or stand-in bank expectations.
- Next step: operator confirms delete scope. Then delete per file, keep tooling boundary,
  and move only uncovered requirements to targeted in-game profile checks.
