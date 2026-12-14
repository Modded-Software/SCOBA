# AUDIT: loot reference UI: implementation vs normal game-dev practice

Date: 2026-12-13. Author: agent, on operator order. Status: findings; fixes in section H.

Scope: `scripts/testkit/lootref/galaxy/loot_ui.galaxy`, `loot_data.galaxy`, `loot_backend.galaxy`,
`loot_init.galaxy`, `scripts/testkit/lootref/build.py`, the harness `scripts/testkit/galaxy/loot/loot.galaxy`,
the profile `scripts/testkit/profiles/loot/`, and the live map runs named below. Reference read:
WoW classic `Interface/FrameXML/GameTooltip.lua`, the SC2 layout/UI API, and the mouse probes.

Trigger: operator reports the carried item is far from the pointer, the engine arrow stays visible,
and the tooltip neither redraws nor repositions per hover. Operator order: audit every unmaintainable
practice against normal game dev, and answer how runtime screen position/size/resolution changes are handled.

Root cause in one line: the UI is built from trigger math and cached absolute geometry instead of the
engine's data+layout system, so it fights the engine on cursor attachment, resolution, and hover.

Severity key: HIGH breaks an operator-visible behavior; MED misleads or is fragile; LOW hygiene.

## A. Architecture: trigger-driven UI instead of engine UI

### A1. Item-on-cursor via a mouse-chased dialog (HIGH)
- `gt_LootMouse_Func` (`loot_ui.galaxy`) reads `EventMouseMovedPosXUI` and moves `gv_lootCursorDialog`.
  Pickup is state (`gv_lootCurItem`), but rendering the carried icon is trigger mouse math.
- Normal: the UI framework attaches the item icon to the cursor; pickup is a pure state change.
- Constraint found: the cursor catalog `Texture` field is NOT writable at runtime
  (`hoverprobe.galaxy:193-205`, proven run pncprobe/20261115-174020). A dynamic engine cursor is impossible.
- Fix: keep pickup as state; render the icon with a layout frame positioned from live events in the
  correct coordinate space (see C), rather than a cached/looping chase.

### A2. Custom tooltip from 12 fixed labels (HIGH)
- `gf_LootTipCreate` builds a panel of 12 fixed labels; `gf_LootTipShow` writes lines by index.
- Normal: a tooltip template + a data provider; rows grow with content.
- Consequence: no item level, stats, requirements, equip/use effects, durability, flavor text; the item
  schema (`loot_data.galaxy`) carries none of that data, so the tooltip cannot show it.
- Fix: item schema with the fields WoW shows; a tooltip row provider; template anchored to the owner.

### A3. Engine tooltip ignored (MED)
- Buttons are created with an empty tooltip param (`gf_LootSlotButton`); a custom tooltip was rolled instead.
- Normal: use the built-in dialog-item tooltip or a proper tooltip framework.

## B. Runtime screen position / size / resolution

### B1. Size cached once at init; stale on any runtime change (HIGH)
- `gf_LootScreenSize` reads edge markers once in `gf_LootUICreate`; `gv_lootScreenW/H` then feed bag
  spawn math and tooltip clamps. A runtime resize/move makes every cached value stale.
- The marker read also crashed: run 20261213-164127 ScriptError
  "Could not get 'property' ... DialogControlGetPropertyAsInt (value 19/20)" in `gf_LootScreenSize`
  The hooked marker control was invalid, so the whole run FAILED.
- Normal: never cache screen geometry. Use relative layout anchors (engine re-solves rects on resize)
  and read live size at use-time.

### B2. Hardcoded design resolution (HIGH)
- `c_LOOT_UI_SCREENW=1920`, `c_LOOT_UI_SCREENH=1200` (`loot_ui.galaxy:11-12`). The launch window is
  1920x1080 (`scripts/sc2-configure-window.py:9-10`), whose internal dialog space is 2133x1200, rather than 1920.
- Bag spawn centered on 1920 lands left of the true center; the bag bar (`c_anchorBottom`) auto-centers
  on the real width, so bags do not sit above their bar slots.
- Normal: design at <=1600 wide (safe for every ratio) and anchor to edges/relative, never absolute pixels.

### B3. What the engine actually does (research findings)
- SC2 dialogs use an internal pixel space: height always 1200; width 1600 (4:3), 1920 (16:10), 2133 (16:9).
  The client maps it to the window at render time. (ShadowDragonSC2 galaxy-ui skill; gaming.stackexchange 169131.)
- Layout frames resolve anchors at draw time / on resize. Relative anchors (to `$parent` or a named frame,
  including percent `pos="0.25"`) auto-adapt to resolution and to other frames. (sc2mapster.wiki.gg UI/Layout_Tutorial.)
- There is NO native resolution-change event. The community `getResolution` library detects a change with an
  invisible dialog button + a mouse-enter check, then reinitializes. (CurseForge getResolution v1.20; Sevion Screen Resolution.)
- Live UI iteration exists: Ctrl+Alt+F11 hot-reloads Game UI for minor size/offset changes when the map is
  launched via commandline (SC2Switcher) or layouts live in an included Mod. (sc2mapster UI/Layout_Tutorial.)
- Correct approach for this map: anchor bags above their bar slot via layout relative anchors; anchor the
  tooltip to the hovered slot; read live container size at show-time; detect resolution change with the
  dialog+mouse trick if a re-layout is needed; use Ctrl+Alt+F11 to iterate instead of 90 s rebuilds.

## C. Cursor tracking: coordinate space and suppression

### C1. MouseMoved is suppressed over mouse-accepting frames (HIGH)
- Click diagnostic (run 20261213-162657, bank `clickdiag`): at a slot click, `mouseX=845 ~ slotX=856`
  (same X space, no scaling) but `mouseY=781` vs `slotY=1054`. MouseMoved stopped reporting before the
  pointer reached the bag. `ticks=119` proves it fires over open ground.
- First mouse probe (run 20261213-155546): sweeping gave `ticks=79`, `maxX=885` while the pointer went
  further; tracking stops past a point. Holding still gave `ticks=0` (run 20261213-161831): MouseMoved
  fires only on movement.
- Consequence: the carried icon freezes at the last ground position while the engine arrow keeps moving.
  This is the "item far from mouse" screenshot.
- Normal: the engine owns the cursor; UI does not poll mouse position.
- Fix: drive the icon from MouseMoved over ground AND snap on slot MouseEnter/Click (events that fire over
  the bags). `gf_LootCursorPlace` + `gt_LootTipEnter_Func` now do this; needs live verification.

### C2. Coordinate space confirmed shared, but width assumption wrong (MED)
- `mouseX ~ slotX` shows MouseMoved UI coords and layout-frame offsets share one space; no per-axis scale
  is needed for the cursor. The earlier "large offset" was suppression (C1), rather than a scale factor.
- The hardcoded 1920 (B2) still corrupts centering/clamping even though the cursor space is shared.

### C3. Engine cursor not reliably hidden (HIGH)
- `gf_LootUIRefresh` calls `UISetCursorVisible(false)` + `UISetCursorAutoHide(false)` while carrying, yet the
  arrow stayed visible in the operator screenshot. SCOBA's proven pattern is `controls.galaxy:66-78`.
- Fix: re-assert the hide on every cursor-place event (now in `gf_LootCursorPlace`); verify live.

## D. Tooltip behavior

### D1. Anchoring was mouse-based rather than owner-based (HIGH)
- Old `gf_LootTipShow` offset from a mouse/stale anchor; WoW uses `SetOwner(frame, "ANCHOR_RIGHT")`
  (classic `GameTooltip.lua:514`, default anchor `:108-117`), recomputed per hover, flipping at the edge.
- Fix applied: anchor to the hovered slot's right edge, flip left at `gv_lootScreenW`, clamp Y. Needs live verify.

### D2. Hover wiring never proven (HIGH)
- The tooltip test calls `gf_LootTipShow` directly; it never tests MouseEnter. Whether MouseEnter fires for
  controls created in a hooked layout panel was unverified, so "tooltip shows on hover" was never established.
- Fix: `hover` group banks `gv_lootHoverCount`, tooltip visibility, first line and position while the operator
  hovers (run pending). Assert the real interaction rather than a direct call.

### D3. Stale bag offset after engine drag (MED)
- `gf_LootTipAnchor` uses `DialogControlGetOffsetX(bagDialog)`, suspected stale after a native drag. If stale,
  the tooltip anchors to the spawn spot rather than the dragged spot. Must verify post-drag offset updates.

## E. State, structure, hygiene

### E1. Loose global arrays, no encapsulation (MED)
- Dozens of `gv_` arrays (`gv_lootMouseX[16]`, `gv_lootCurItem`, `gv_lootBagSlotBtn[7][32]`, ...). No ownership
  or module boundary; UI reads backend globals directly. Normal: structured state, clear model/view split.

### E2. Parallel arrays per slot (MED)
- `gv_lootBagSlotBtn/Icon/Count[7][32]` are three parallel 2D arrays. Normal: one slot record.

### E3. Duplicated slot geometry (MED)
- `BORDER + col*(SLOT+GAP)` recomputed in `gf_LootBagFrameCreate`, `gf_LootTipAnchor`, and the removed
  `gf_LootClickDiag`. Normal: one geometry function.

### E4. Magic numbers (LOW)
- Inline `48,4,8,20,24,300,250,12,16,500,900,950,1000`; only some are named consts.

### E5. Debug scaffolding in the hot path (MED)
- `gf_LootClickDiag` banked on every click (now removed). Mouse-probe scenarios live in the harness.
  Normal: diagnostics behind a flag, out of the click path.

### E6. No validity checks on hooked controls (MED)
- A failed hookup yields 0 without reporting and later crashes (B1). Normal: check `!= c_invalidDialogControlId`.

## F. Testing and process

### F1. Tests prove the wrong thing (HIGH)
- Tooltip test calls the show function directly (D2); cursor test checks a visibility flag rather than position;
  drag test checks spawn offsets rather than post-drag motion. Passing runs did not establish the reported behaviors.

### F2. Overclaiming "fixed" (HIGH)
- Reported cursor/tooltip fixed because `curX == lastX-24` numerically (run 20261213-155546), rather than because the
  icon was visually at the pointer. The screenshot disproved it. Normal: verify the actual interaction.

### F3. 90 s full rebuild per UI tweak (MED)
- Every `scripts/playtest.sh loot <group>` rebuilds SCOBA (~89 s). Normal: hot-reload UI (Ctrl+Alt+F11, B3)
  or an incremental layout build. The tooling forces full rebuilds; iteration should use hot-reload.

## G. Verified vs not (as of this audit)
- Verified programmatic: tooltip line formatting (run 20261213-155843), UI visibility flags (20261213-160117),
  dummy fill (20261213-160345/162657), catalog/equip (20261213-141501).
- NOT verified: cursor visually at pointer, engine arrow hidden, tooltip shows on hover, tooltip above bags,
  tooltip position per hover, post-drag anchoring, runtime resize behavior. The marker-based screen read
  currently crashes (B1); the hover run is the next check.

## H. Fixes (2026-12-13, second pass)

Design: SPEC-LOOT-UI section 2 (Cursor).

- C3 fixed: no `UISetCursorVisible`/`UISetCursorAutoHide` in the loot code.
  Host test `testkit.tests.panels.test_lootref` passed. Whether the cursor is on
  screen: operator check.
- A1/C1: the floating icon shows only over open ground with a fresh
  `MouseMoved` position. Over a slot the slot itself previews the item. The
  icon is never shown at a stale spot. Trailing by one game loop over ground
  is an engine limit.
- D1/D3: the tooltip attaches to the slot with `DialogControlSetPositionRelative`.
  No cached bag offset. The edge flip still reads the bag offset (D3 open).
- State: the hover is per player; a stale MouseExit is ignored; a ground move
  clears a missed exit; a bag close clears its hover; a scenario reset hides
  all frames. Paperdoll and bank slots now take clicks (they were ignored).
  Paperdoll slots reject the wrong item. Right click / Escape cancel the held
  item without loss. The pager now reaches page 1 (it always reset to 0). One
  bank dialog per player (it was overwritten).
- E1-E5 partly: the files are split under 512 lines (`loot_cursor`, `loot_ui`,
  `loot_ui_tip`, `loot_ui_carry`, `loot_ui_input`); there is one slot-geometry
  function and one slot-draw function; the click diagnostics are gone.
- Verified (programmatic, failures 0): `loot carry` 20261213-172404, `ui`
  20261213-172644, `cursor` 20261213-172907, `tooltip` 20261213-173134,
  `bags` 20261213-173358, `drag` 20261213-173629.
- Not verified: the right click, Escape and MouseEnter trigger wiring with real
  input, the tooltip flip after a drag, runtime resize (B1/B2 open).
- Operator check: the cursor stays visible; the icon follows the pointer; the
  slot preview and its red tint; the tooltip placement.
- Stale: the cursor design above was replaced by the grid carry (SPEC-LOOT-UI
  section 2). The operator finds the grid carry laggy (2026-12-13).

## I. Engine drag probes (2026-12-13)

- D3 settled: the offset of a hooked layout frame cannot be read at all
  (ScriptError, property 19/20), so no post-drag offset exists to be stale.
- A drop signal exists: a draggable Button sends Click on release; the slot
  hovered last, with a fresh hover event, names the target. Details and
  runs: SPEC-LOOT-UI section 14.
- Design D built: bag and paperdoll slots are draggable layout Buttons
  (`build.py` SLOT_FRAME); `loot_ui_drag.galaxy` applies the drop rule.
  Verified (programmatic, failures 0): `dragdrop` 20261213-212815; after the
  change `carry` 20261213-225222, `cursor` 225640, `ui` 230255, `bags`
  230515, `drag` 230736, `tooltip` 230957. Not verified: the rule against
  live drags. Operator check: drag feel, snap back, a real drop.