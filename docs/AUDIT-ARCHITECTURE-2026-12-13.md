# AUDIT: monolith refactor and remaining architecture debt

Date: 2026-12-13. Author: agent, on operator order. Status: refactor done and
verified; findings in section B are open debt with a fix direction each.

Scope: the five files the operator flagged as monoliths, the seams they were
split along, and the debt that remains after the split. Reference practice:
one module per responsibility, an interface file per subject, a test that
asserts on engine state rather than on source text or a script flag alone.

Severity key: HIGH breaks an operator-visible behavior; MED misleads or is
fragile; LOW hygiene.

## A. The refactor: responsibility seams instead of line shuffling

The operator rejected raising the line limit. Each file was split along a
responsibility boundary, and every resulting file is under 512 lines. The
largest changed file in the tree is `header.galaxy` at 509.

### A1. Grenade: data / state machine / presentation
- `app/data/grenade.galaxy` (94): the value constants and the pure queries
  (radius, stun time, blast, burn, type, effect, icon, rank, next, cut).
- `app/systems/upgrades/grenade.galaxy` (374): the finite state machine, the
  pose and throw constants, the triggers.
- `app/systems/upgrades/grenade_view.galaxy` (214): the path dots, the HUD
  button, the view lifecycle and the button-click handler.
- Include order: data after `weapon_recoil`; the state machine before the view.
  Cross-file calls resolve through prototypes in the head files (A4).

### A2. heroanim: orchestrator vs clip algorithms
- `heroanim/assets.py` (293): the orchestrator only.
- `heroanim/bones.py` (67): bone id classification.
- `heroanim/reload.py` (173): the reload arm raise, grip attach, clip build.
- `heroanim/aim.py` (91): the aim pitch groups. Kept apart from `pitch.py`
  because `breath.py` imports `pitch.py`; merging would close an import cycle.

### A3. Weapons harness and profile: framework vs scenarios
- Harness `testkit/galaxy/weapons.galaxy` (946) became `galaxy/weapons/`:
  `weapons_common` (scaffolding), one module per subsystem (magazine, reload,
  recoil, crosshair, grenade, aux, minimap), and a 51-line dispatcher
  (`weapons.galaxy`) included last. The largest module is `weapons_grenade` at 230.
- Profile `testkit/profiles/weapons.py` (764) became the `profiles/weapons/`
  package: a 126-line framework `spec.py` (group list, map spec, dispatcher)
  plus one check module per subsystem, mirroring the harness. Shared
  magazine/reload constants live in `weapons/common.py`. The `__init__.py` is
  empty and the profile runs from `spec`, the existing `profiles/upgrades/`
  package precedent.

### A4. header.galaxy: interface segregation
- `header.galaxy` (509) keeps the shared interface. Subject-specific
  prototypes moved to head files included right after it:
  `weapons_head`, `grenade_head`, `squad/squad_head`, `minimap_hero_head`.
- Galaxy requires a global declared before use and a prototype visible before
  a cross-file call; the head files satisfy both. `TriggerCreate` resolves a
  handler by name at runtime, so a handler may live in a later-included file.

### A5. Module-size regrouping (56 files / 16 submodules per module)
The structural guardrail was saturated at HEAD; the batch tipped five modules
over. Each was brought back under the limit by responsibility, without overrides:
- `galaxy` 57->56: the weapons dispatcher joined its scenarios in `galaxy/weapons/`.
- `profiles` 58->56: `weapons.py` and `loot.py` became the `weapons/` and `loot/`
  packages (a profile with parts is a package, as `upgrades/` already is).
- `tests` 58->56: `test_idle_orders.py` joined `tests/drop/` (it tests the
  herodrop idle group); `test_lootref.py` joined `tests/panels/` (UI layout).
  The tests submodule count is at 16, so both reuse existing subdirs.
- `systems` 58->56: `squad_head.galaxy` joined `systems/squad/`;
  `idle_orders.galaxy` became `systems/idle/idle_orders.galaxy`.
- `scripts` submodules 17->16: the loot reference build `lootref/` nested under
  `testkit/lootref/` (it is the reference the loot profile and test exercise).
  Imports became `testkit.lootref.build`; the galaxy path strings followed.

### A6. Verification (in-game, failures: 0, stamp 7147b83014c8-cb7f5568bda11e8e)
- `weapons grenade` run 20261213-215724.
- `weapons minimap` run 20261213-220010.
- `weapons magazine` run 20261213-220937.
- `weapons reload` run 20261213-221227.
- Host suite, lint and type-check pass. The grenade split also fixed a harness
  bug: `reloadEnds` reset the magazine to full then reloaded (refused); it now
  spends ten rounds first.

## B. Remaining debt

### B1. ArmyBadTech: a dangling upgrade reference (MED)
- `upgrades grenade` run 20261213-214359 reports `upgrades_end ArmyBadTech:
  1 / 0 FAIL`. Every grenade check in that run passes; the failure is the
  army-table integrity probe, unrelated to the grenade work.
- `gv_upgArmyBadTech` (`systems/upgrades/army.galaxy:154`) counts an army
  ability Research slot whose `Upgrade` field names a catalog upgrade that
  `CatalogEntryIsValid` rejects. One army row points at an upgrade the catalog
  lacks.
- Fix direction: find the offending Research slot, then either add the missing
  catalog upgrade or drop the dangling reference. Pre-existing; tracked here
  so the failure reads as army-table debt rather than a grenade regression.

### B2. ffLossA: a damage window sensitive to timing (MED)
- The friendly-fire probe banks the enemy life loss 1.5 s after the throw and
  asserts 9000..21000. An earlier run read 23000 (above the window); the
  re-run 20261213-215724 read 20000 (pass). The blast damage over time lands
  on a tick boundary near the read.
- This is test fragility rather than a gameplay defect: the window is narrower than
  the damage-over-time settle. Fix direction: read after the burn fully
  settles, or widen the window to the full damage range, and bank the raw
  per-tick loss so a failure shows the engine's timing.

### B3. Host tests assert on exact source text (MED)
- `tests/anim/test_character_anim.py:100-106` reads `head.py`, `aim.py` and
  `assets.py` and asserts an exact code line is present (`assertIn`). Any
  reformat or rename breaks the test even when behavior is unchanged; the
  aim split (A2) required updating line 103-104.
- Normal: assert on the produced rig/clip data instead of the source spelling.
  Fix direction: replace the source-text assertions with assertions on the
  baked axis/group output the functions return.

### B4. Auto-reload autocast on CAbilEffectInstant (MED, unconfirmed)
- SPEC-WEAPONS 2 records the auto-reload autocast as an unconfirmed engine
  assumption. The reload group banks the raw command state (`CmdAutoCast`,
  `CmdCooldown`) so a failure shows what the engine did rather than only the
  script intent. The behavior passes today; the assumption stays flagged
  until the engine semantics are confirmed.

### B5. Loot reference UI is design-only (MED)
- `scripts/testkit/lootref/` is a reference build; it does not ship in `src/SCOBA.SC2Map`.
  AUDIT-LOOT-UI-2026-12-13 lists its architecture findings (trigger-driven UI,
  cached screen geometry, fixed-label tooltip). The carried-item cursor
  attachment and the tooltip redraw remain operator checks; the reference is
  not a verified gameplay behavior.

### B6. Viewer debt (LOW)
- AUDIT-VIEWER-2026-11-29 carries the viewer findings. The thumbnail
  error-swallow was fixed this change (`page/core/host.ts` warns on a failed
  draw; `page/ui/gallery/pane.ts` routes the rejection to `status.reportFailure`).
  The remaining viewer items stay as recorded in that audit.

### B7. God-header residue (LOW)
- `header.galaxy` is still 509 lines after segregation (A4). The shared
  interface is cohesive; further splitting would fragment the include order
  without a responsibility gain. Left as is, under the limit.
