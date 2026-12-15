# AUDIT: test negatives, history checks and narrative leftovers

Date: 2026-12-15. Author: agent, on operator order. Status: fixed in the same change;
host tests run. This file records the findings as verified before the fix.

Source: two prior reports (Report I and Report II) consolidated here. Every entry below was
re-read against the working tree on 2026-12-15. Wrong line numbers and mislabels from the
prior reports are corrected; rejected entries are kept in section F.

Paths are under `scripts/testkit/tests/` unless prefixed `profiles/` (`scripts/testkit/profiles/`)
or `scripts/`.

Severity key: HIGH a test that can never fail or proves nothing about the project;
MED a test that only records past history or a dev mistake; LOW hygiene / naming.
"weak" means it can fail, but the chance is low.

## A. Fake or constant-only tests (cannot fail on project behavior)

- A1 (HIGH) `progress/test_squad.py:59-61`: `50 * 3 == 150`, `10 * 3 == 30`, `50 * 3 != 50`. Literals.
- A2 (HIGH) `test_intro_shots.py:68`: `12.0 / cam.BEAT` off-grid. Pure arithmetic about the old table.
- A3 (HIGH) `test_intro_shots.py:99`: hardcoded `(180, 118)` inside `JUNGLE_LEFT`. Does not compare S8 to the old path. (Prior report said 103-104; wrong.)
- A4 (HIGH) `test_intro_shots.py:112-114`: builds a local lerp and asserts it breaks the invariant. Tests its own math. (Prior report said 121-122; wrong.)
- A5 (HIGH) `anim/test_character_anim_jump.py:277-279`: `0.25*667/133≈1.25`, `0.35*667/400≈0.58`. Arithmetic on old clips.
- A6 (MED) `cinematic/test_cine_bars.py:45`: `assertNotEqual(h, 60)` after `h == 120`. Old-value folklore.
- A7 (weak) `panels/test_minimap_border.py:80-81`: calls `minimap_border.texture()` twice and compares. Determinism of a pure function; can fail only on nondeterminism.
- A8 (MED) `test_loading_screen.py:197-200`: compares `map_hash()` to an old formula copied into the test. Historical formula as an oracle.
- A9 (HIGH) `test_resources.py:359`: `2.75 + 2.75 < 6 - 0.45`. Literals with no call into project code.
- A10 (HIGH) `cinematic/test_cine_hud.py:157`: `1 * 1080 / 1200.0 < 1.0`. Literals.
- A11 (MED) `panels/test_panel_layout.py:21,169`: `RESET_FONT > OLD_RESET_FONT`. Two test-file constants.
- A12 (MED) `progress/test_progress_xp.py:106-109`: old formula against new formula, both in the profile. Checks only that the two constants differ.
- A13 (MED) `progress/test_progress_xp.py:187-189`: `kill_xp(35.0, 1.0)` not in `(70, 210, 35)`. Calls real code; near-redundant with the exact check at `:185`. Not constant-only (Report II misfiled it).

## B. Tautology: negative right after an exact positive

- B1 (LOW) `anim/test_character_anim.py:92`: not `"Y"` after exact `("X", -1.0)` at `:90`.
- B2 (LOW) `anim/test_character_anim.py:124`: not `"Y"` after exact `("Z", 1.0)` at `:122`.
- B3 (LOW) `cinematic/test_cine_bars.py:45`: already in A6.
- B4 (LOW) `test_melee_map.py:77`: `"7"` absent after exact owner list at `:76`.
- B5 (LOW) `progress/test_progress_balance.py:267`: `"R"` absent after exact equal at `:265`.
- B6 (LOW) `progress/test_squad_attack_status.py:56,58`: negatives after exact `held == {"Tosh", "Kerrigan"}` at `:54` and list at `:50`.
- B7 (LOW) `profiles/unitscale/spec.py:33,83-84`: "no player at 200" after `eq Limit 300` at `:80-81`.
- B8 (LOW) `profiles/upgrades/upgrades_panel.py:91-97`: old name absent after exact `eq` texts.
- B9 (LOW) `profiles/jump_rates.py:29,138`: `took < OLD_LAND_MS` beside the window check.
- B10 (LOW) `test_unitscale_plan.py:111-112`: "no longer skipped" after values are asserted written at `:106-109`.

## C. Memorial: asserts a removed thing stays absent (source text)

High-value finds; kept, but they prove source text alone.

- C1 (MED) `drop/test_wave_medic_source.py:98-102`: no `UnitGroupLoop`/`PickEachUnit`. Real engine constraint (nested loop script error); comment cites a run.
- C2 (MED) `test_aim_clear.py:153-155,199-201`: no `gv_unitTarget` in gate; no `UnitGroupLoop`. Real rules.
- C3 (MED) `test_blood_ground_only.py:27-34,52-53`: spurt, geyser, `AnimPlay`, `SetHeight` absent.
- C4 (MED) `anim/test_character_anim_jump.py:89-93`: `JUMP_DONORS`, `spectre.m3`, `"unload end"` absent.
- C5 (MED) `progress/test_squad.py:399-400`: `gv_sqpAttackDlg`, `gv_sqpAttackBtn` absent.
- C6 (MED) `progress/test_squad.py:313`: `"c_SQP_MARGIN, 140"` absent.
- C7 (MED) `drop/test_pod_spacing.py:70-71`: `lv_i < 4` absent.
- C8 (MED) `panels/test_panels_close.py:193-196`: `gv_abilitiesSelectionDialogCloseButton` absent.
- C9 (MED) `test_pncprobe_groups.py:62-73`: deleted probe names absent.
- C10 (MED) `panels/test_lootref.py:16-23,44,84,150,165-166`: `OLD_DRAG_GUESSES`, banned functions, `name="Slot0"`, single write site.
- C11 (MED) `test_loading_screen.py:82`: `"Two control modes"` absent.
- C12 (MED) `test_camera_heights.py:123-124`: `SCOBAVikingHero` names absent.
- C13 (MED) `models/test_hero_throw.py:223`: old literal `1.0` form absent.
- C14 (MED) `test_unitscale_units.py:215-219`: Queen floor check only; name says "no ground unit".
- C15 (MED) `zones/test_zones.py:100-114`: banned APIs and deleted `zones_panel.galaxy` / `zones_icons.galaxy`.
- C16 (MED) `upgrades/test_upgrades.py:273-275` and `profiles/upgrades/upgrades_base.py:21`: `OLD_NAME = "inventory"`.
- C17 (MED) `mapcheck/test_upgrades_check.py:37-66,129-133`: old name and table names banned.
- C18 (MED) `panels/test_panel_layout.py:218-222`: old 104 px layout would overlap.
- C19 (LOW) `progress/test_progress_xp.py:149-159`: `* 298`, `Pow(2` absent from source.
- C20 (LOW) `progress/test_progress_reset.py:261-263`: `c_RESET_HOLD`, `TriggerAddEventMouseClicked` absent.
- C21 (LOW) `test_scaled_footprints.py:336`: earlier 8x8 row absent.
- C22 (LOW) `progress/test_squad.py:100-101,154-160,200,222,283,303-306,312-313,331-332,352-359,387-390`: source bans. Some are requirement negatives (R-SQUAD-16 worker refusal; no script hides an ability); the rest are refactor history. Label mixed.

## D. Old-value constants in in-game profiles and rejection suites

Host tests that feed old values into checkers are valid rejection tests (AGENTS.md requires a
negative case). Only names and fixtures are historical. Do not delete the host tests; rename
symbols if desired.

- D1 `profiles/progress/progress_xp.py:31,157,178-186,226-229`: `old_level_cost`, "not the old award".
- D2 `profiles/progress/progress_floater.py:31,41,222`: `ARC_OLD_HEIGHT_1000`, `ARC_OLD_APART_1000`.
- D3 `profiles/jump_rates.py:29,138`: `OLD_LAND_MS`.
- D4 `profiles/intro_parts/intro_loop.py:23,133`: `OLD_LOOP_MS`.
- D5 `profiles/camheight.py:33,106`: `OLD_ARM1000`. Beside it, no exact check on Kerrigan's arm value; the negative is the only upper bound there.
- D6 `profiles/combat_parts/combat_button.py:13,52`: `OLD_RING_AT_500_MS`.
- D7 `profiles/unitscale/spec.py:33,83-84`: `OLD_SUPPLY_MAX`.
- D8 `profiles/defenses/spec.py:208`: old 2x cannon scale gone.
- D9 `profiles/upgrades/upgrades_panel.py:96` and `upgrades_base.py:21`: old name absent.
- D10 `profiles/progress/progress_wol.py:32,77-78`: `OLD = ("Nova", "Siphon")`.
- D11 `profiles/herodrop.py:193-199`: run id and "old design" in comments.

Rejection-suite hosts (keep, MED hygiene):
`progress/test_progress_balance.py:130,165-188`, `progress/test_progress_tree.py:89-113`,
`progress/test_progress_wol.py:70-75`, `progress/test_progress_xp.py:106-121,187-189,233-242`,
`progress/test_progress_floater.py:48-50,269-270`, `models/test_kerrigan_profile.py:276-283`,
`upgrades/test_upgrades_buy.py:220-222,290-292`, `upgrades/test_upgrades_panel.py:174-178`,
`mapcheck/test_upgrades_check.py:53-66`, `harness/test_defenses_profile.py:160-163`,
`drop/test_pod_actor.py:30-32`, `drop/test_drop_path.py:35-38`, `test_ui_tips.py:131-132`,
`test_unitscale_profile.py:51`.

## E. Leaked failure or development narrative (comments and fixtures)

- E1 (MED) `test_bullet_time.py:51-53`: names the build mistake (`*_rev.ogg` vs `*Rev.ogg`). Real positive test beside it.
- E2 (MED) `drop/test_wave_medic_source.py:99-100,118-120`: cites medic run 2026-12-09 and tps run 2026-12-10. Guard is real.
- E3 (MED) `progress/test_squad.py:189`: cites run 20261206-221107.
- E4 (MED) `progress/test_squad_attack_status.py:84,216,260`: cites 20261206-202852, 20261206-221107, squad/20261210-042112, -081910.
- E5 (MED) `keys/test_combat_keys_race.py:170`: cites 20261127-193353.
- E6 (MED) `panels/test_panel_layout.py:133-135,218-222`: negative built from screenshot 2026-12-02 and old 104-button layout.
- E7 (MED) `test_loading_screen.py:80,86-98,345`: operator 2026-11-26 and old 2018 tips as fixtures/oracle.
- E8 (MED) `test_hit_volumes.py:389-415`: `test_old_origin_misses` tests the old ray origin still misses.
- E9 (MED) `upgrades/test_upgrades_grenade.py:397`: "the bug of 2026-12-02".
- E10 (MED) `flora/test_unitscale_pace.py:87`: "defect of 2026-12-08".
- E11 (MED) `flora/test_crushtest_pace.py:53,84,170,236,248,259`: run ids as fixtures; `QUEEN_RUN`, `QUEEN_OLD`. Prior reports missed 84, 236, 248, 259.
- E12 (MED) `anim/test_character_anim_jump.py:128-131`: cites ScriptError 2026-11-16.
- E13 (MED) `cinematic/test_cinematic_expansion.py:56,107-109`: `DENSE_PLAN = 215`, "before 2026-11-30".
- E14 (LOW) `test_air_creep.py:95`: "no longer outranges" wording with real assert.
- E15 (LOW) `models/test_hit_volume_data.py:267-268`, `textures/test_sc2_packaged.py:82-83`: "found by the hdbake run 2026-11-25".
- E16 (LOW) `test_sync_height.py:54`: comment only, assertion fine.
- E17 (LOW) `progress/test_progress_wallet.py:216-229`, `upgrades/test_upgrades_save.py:132-138`: old-save load tests. Real behavior; asserts real results.

## F. Rejected or corrected items from the prior reports

- `test_sc2_configure.py:45-48`: real behavior. Tool must replace `shadowmapsize=4096`. Legit.
- `panels/test_minimap_border.py:80-81`: weak determinism test, a real check (A7).
- `progress/test_progress_wallet.py:305`, `progress/test_progress_save.py:400`: harness must not touch the played save. Legit.
- `harness/test_galaxy_source.py:41`: name-prefix collision guard. Legit.
- `progress/test_squad.py:100-101,154-160,200,283,303-306`: requirement negatives, distinct from old-code bans (see C22).
- `test_weapon_counts.py`: path is `scripts/testkit/tests/panels/test_weapon_counts.py`. Nothing fake found.
- `test_itemprobe_host.py`: nothing fake found.
- `test_squad.py:259-262` (Report II): wrong file. Run ids are at `progress/test_squad_attack_status.py:260`.
- Report I line errors: `test_intro_shots.py` (correct lines 99 and 112-114, versus 103-104 and 121-122); `drop/test_wave_medic_source.py` (correct lines 118-120, versus 131-135).

## G. Judged legit without full audit

`test_install_dock_icon.py`, `mapcheck/test_map_checks.py:239,279-285`, `scripts/launchui/tests/window_test.js:122`, `drop/test_pod_actor.py:30`, `test_skybox_flip.py:116`. Not re-read in this pass.

## H. Coverage limits

- Profile checks: only OLD-named symbols and "old" wording were checked.
- Harness Galaxy (`scripts/testkit/galaxy`, `scripts/testkit/lootref`) was not audited by either report.
- Untracked files checked by grep only. `test_bullet_time.py` is untracked and has E1.
- Tests were not run. Every verdict is from reading source.
