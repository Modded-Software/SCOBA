# SPEC-UI-PANELS: stats and abilities panels

Implements REQ-UI-PANELS.

## 1. Cause of the closing panels

`gf_AwardExperience` (`systems/progress/xp.galaxy`) runs on every kill and every heal
of an ally. It ends with `gf_ShowStasLevelingInterface` and
`gf_ShowAbilityLevelingInterface`. The stats one hid the panel for all
players.

## 2. Behaviour

- `gf_ShowStasLevelingInterface(p)`: if the stats panel is open for `p`,
  `gf_UnitSelectionDialogRefresh(p)` (value column, points label). Then show the
  HUD stats button with the point count. Visibility is not changed (R-UI-1,
  R-UI-2).
- `gf_ShowAbilityLevelingInterface(p)`: same, with
  `gf_AbilitiesSelectionDialogRefresh(p)` (buttons, icons, points label).
- `gf_StatsPanelToggle(p)`, `gf_AbilitiesPanelToggle(p)`: the HUD buttons.
  Open or close for `p` only (R-UI-4).
- `gf_AbilitiesSelectionDialogHide(p)`: hides the panel and the key column
  for `p` only (R-UI-4). The X button and Space use it (section 6).
- `gf_UnitSelectionSpend(p, button)`: one stat click on the "+" button of a
  row. Returns false and spends nothing at 0 points. Never hides the panel
  (R-UI-3). What a point buys and what the rows show: SPEC-PROGRESSION
  section 3.
- The dialog click triggers only map the clicked control to these functions,
  so the test calls the same code a click runs.
- The abilities button loops run over 0.. n - 1. Index n has no control.

## 3. Skill hover text (R-UI-6)

`ui/abilities_dialog.galaxy`, read once when the panel is made:

- `gf_AbilityButtonFace(ability)`: the ability's command button,
  `CmdButtonArray[Execute].DefaultButtonFace`; `[On]` for a behavior
  ability (class `CAbilBehavior`, a cloak). "" for an ability absent
  from the data.
- `gf_AbilityCostLine(energy, cooldown10)`: `Energy: 50   Cooldown: 10.0 s`.
  A part that is 0 is left out. Read from `Cost[0].Vital[Energy]` and
  `Cost[0].Cooldown.TimeUse`, only when `gf_AbilityHasCost` says the
  ability has a cost entry: reading a field of a missing entry
  is a trigger error (3 of the 24 skills).
- `gf_AbilityTooltip(i)`: the skill's name, the cost line, a blank line,
  and the stock text of the button (its `Tooltip` field, a
  `Button/Tooltip/...` key). The engine fills the data references of that
  text when it draws it.
- The key column keeps the name alone.
- The values read are kept in `gv_abilityTip*` for the test. The engine
  gives no dialog text back.

## 4. Test (profile `ui`)

Scenarios, each starting with both panels closed and 0 points:
`xp_stats`, `lvl_stats`, `abil` (R-UI-1), `closed` (R-UI-2, negative),
`other` (R-UI-4, negative: player 2 levels), `spend` (R-UI-3), `toggle`
(R-UI-4), `kill` (R-UI-1 integration: the hero kills a zergling; XP comes
from the engine damage and death events).

`tips` (R-UI-6): for each of the 24 skills, the button read from the data
is a button of the engine catalog, its text key is a `Button/Tooltip/` key,
and the cost line fits the energy and cooldown read. Raw: the ability
class, and the skills that cost more energy than the hero's full bar.
Negative: an ability absent from the data has no button; a cost of 0
gives no line.

All 24 skills have a button and a text key; `SummonCompanion` has its own
button `SCOBASummonCompanion` (R-PROG-87); every skill costs energy
(R-PROG-80), and no skill costs more than the hero's 100 energy (the
highest is `BlindingCloud`, 100). What the hover draws is O-UI-1.

Slot 2 is `MindBlast` (50 energy) and slot 6 is `Implosion` (75 energy).
In the offensive tree `MindBlast` is slot 10
and `Implosion` slot 18 (SPEC-PROGRESSION 9).

The stats and abilities panels have a Reset button at the bottom centre
(R-PROG-68), the X button at the top right (`ui/panels_reset.galaxy`, R-PROG-65,
SPEC-PROGRESSION 9). The upgrades panel has none.

## 5. Layout (R-UI-7)

The three panels open at the same time and do not
cover each other. Dialog units; the engine scales them to the view.

| Panel | Anchor, offset | Size | Where it is set |
| --- | --- | --- | --- |
| Abilities | top, x `gf_AbilitiesPanelX` +66, y `c_ABIL_PANEL_Y` 66 | 382 wide; 612 high with 24 skills in 4 columns | `ui/abilities_dialog.galaxy` `gf_AbilitiesSelectionDialogCreate` |
| Key column | top, x `gf_AbilitiesColumnX` -195, y 66: left of the abilities panel by `c_ABIL_COLUMN_GAP` 8 | 124 wide | `gf_AbilitiesSelectionDialogAddKeyColumn` |
| Upgrades | top right, x `c_UPG_PANEL_X` -10, y `c_UPG_PANEL_Y` 122 | 464 wide, 498 high | `ui/upgrades_dialog.galaxy` `gf_UpgPanelCreate` |
| Stats | bottom, x 0, y 20 (unchanged) | 592 wide, 396 high | `ui/unit_selection_dialog.galaxy` |

- A skill button is 76, its icon 70, the gap 6, the border 30
  (`core/constants.galaxy`): the size of a command card button and of an
  upgrade cell. The four category buttons are one column wide (76) over the
  columns.
- Centring: the key column, gap and panel are one block, 508 wide, centred.
  The panel is moved right by half of column plus gap, (124 + 8) / 2 = 66.
  The pair spans -257 to +257 from the centre.
- The points line spans the inside of the panel (width less both borders).
- Tree names and level keys: disabled buttons (`DialogControlSetEnabled`
  false) with the font styles `SCOBAAbilTree` (15) and `SCOBAAbilKey` (16)
  in `FontStyles.SC2Style`; `TalentTreeButtonText` is 18. The tree names
  keep white text when disabled; the stock style draws disabled text black.
  The level keys are gold
  (255,210,60) with a black outline of 2, enabled or not, and draw above
  the slot's dark overlay image (`c_ABIL_KEY_PRIORITY` 530, default 512).
  Host test: `test_panel_layout`. How they look is an operator check. Their
  hover texts stay.
- Skill buttons: every button is shown. Enabled only for a skill the
  player can pick (`gf_AbilitiesSelectionDialogUpdateButtonsandIcons`).
  A closed or learned skill keeps a disabled button, so it shows its hover
  text.
- Test, `ui` scenario `layout`: offsets and widths of both dialogs from
  the engine (`DialogGetOffsetX`, `DialogGetWidth`); the pair centred
  within 1; the gap 8; each tree name and level key shown and not enabled;
  a closed skill's button shown and not enabled. Negative: the panel at
  offset 0. Group `skills` of `progress` banks `Button` (enabled) and
  `Shown` per skill. Whether the engine draws a hover text over a disabled
  button is O-UI-2.
- y 66 is the top of the reinforcements line (`ui/player_bars`), below the
  bars at the top. The upgrades panel starts 4 below that line (66 + 52).
- By the numbers, in a 1200 high view: the abilities panel ends at 678,
  the stats panel starts at 784; on a 1920 wide view the abilities panel
  ends at x 1151 and the upgrades panel starts at 1446. Not read from the
  engine. That nothing is covered on screen is O-UI-2.
- The boss bar is also at the top centre (`ui/boss_bar`, y 50). While it
  shows, it lies over the top of the abilities panel. Not asked and
  unchanged.

## 6. Closing: Space and the X buttons (R-UI-8)

Module `ui/panels_close.galaxy`.

- Panels: `c_PANEL_STATS` 0, `c_PANEL_ABILITIES` 1 (with its key column),
  `c_PANEL_UPGRADES` 2. `gf_PanelDialog(panel)` gives the dialog.
- `gf_PanelClose(p, panel)`: hides one panel for `p` only.
- `gf_PanelsCloseAll(p)`: hides every open panel of `p`; returns how many
  were open.
- Space: `gt_PanelsSpace`, a key-down trigger on `c_keySpace`, calls
  `gf_PanelsSpaceTake(EventPlayer)`. It has no input hold check: a panel
  close is no game action.
- `gf_PanelsSpaceTake(p)`: if the key is not marked held, it closes every
  panel; with one closed, it marks the key held (`gv_panelSpaceHeld`).
  While held, every press is taken (`gv_panelSpaceTaken` counts them) and
  the function returns true. The jump (`gt_JumpKey_Func`) and the flight
  climb (`gt_FlightUpPress_Func`) call it first and return when it is true.
  All three triggers fire on the same press; whichever runs first closes
  the panels, the others see the mark.
- `gt_PanelsSpaceUp`, a key-up trigger, calls `gf_PanelsSpaceRelease(p)`:
  the mark goes, the next press jumps again.
- X button: `gf_PanelCloseButtonAdd(panel)`, a 32 square button with the
  text "X" and the hover "Close", anchored top right, 10 in from the
  corner, render priority 520, font style `SCOBAPanelClose`. Made by
  `gf_PanelCloseButtonsCreate`, last in `gf_InitializeLevelingInterface`.
- `gt_PanelsCloseClick` passes each dialog click to
  `gf_PanelCloseClick(p, control)`: an X closes its own panel and returns
  it; any other item returns -1.
- Test, profile `ui`:
  - `space_real` (integration): the three panels open, the host presses
    the real Space key once (`on_ready`). Every panel is closed after.
    Negative: no jump start and no jump press; the key is let go (no mark
    left). Raw: the Space presses seen, the panels closed, the presses
    taken, the key-ups the engine reported (`upsSeen`) and the wait for it.
  - Engine fact (ui runs): a window focus call
    between the host's key down and key up loses the key up; the engine
    reports none. The host sends both edges with no focus between
    (run one key up).
  - `space_take` (unit): `gf_PanelsSpaceTake` with panels open closes them
    and takes the press; a second press while held is taken; after
    `gf_PanelsSpaceRelease` with no panel open it passes. Negative:
    player 2's press leaves player 1's panels open and is not taken.
  - `close` (unit): `gf_PanelsCloseAll`, each X through
    `gf_PanelCloseClick`, each X shown and enabled. Negative: player 2's
    close leaves player 1's panels open; an X leaves the other panels
    open; a click on an item that is no X closes nothing.
  - How the X looks is O-UI-3.
- Engine fact (ui run): `DialogControlIsVisible` and
  `DialogControlIsEnabled` are a trigger error ("Could not get 'property'",
  values 12 and 13) on a control whose state was never set. So the X
  buttons, tree names and level keys set both for all players when made.
- State: R-UI-8 verified (closing and no jump), `ui`. The
  press as felt is O-UI-5.

## 7. Tooltips (R-UI-10)

Module `ui/tooltips.galaxy`, included right after
`header`. Font styles are the stock ones of `core.sc2mod`
(`UI/FontStyles.SC2Style`).

- `gf_Tip(title, body)`: title in `StandardTooltipHeader_White`, a half
  line gap (`StandardTooltipHalfSize`), body in `StandardTooltip`.
- `gf_TipKey`: the key in gold, `ffd200`, in brackets after the title.
- `gf_TipLine`: a sub line in `StandardTooltipHeaderSub`; `gf_TipIcon`
  draws `icon-energy-terran`, `icon-time-terran` or
  `icon-mineral-terran`, 18 square. `gf_TipWarn`: red, `fb0808`.
- Users: skill buttons and the key column (`gf_AbilityTooltip`), tree
  names, HUD buttons (`gf_HudModeTip`), stats rows, upgrade cells and tabs,
  hire and order buttons, the X and Reset buttons.
- The Upgrades HUD button icon: `c_HUD_ICON_UPGRADES`,
  `btn-ability-zerg-dehaka-levelup.dds`.
- Test, `ui` scenario `tip_look`: 12 hovers read from the engine
  (`c_triggerControlPropertyTooltip`); each starts with the title style;
  the ones with a body have the body style; the skill hover has the gold
  key from `StringExternalHotkey` and its cooldown icon; the Upgrades icon.
  Negative: no hover is plain text; no Predator icon shows.
- State: verified as text, `ui`. How it looks is O-UI-4.

## 8. Chat and error text (R-UI-11, R-UI-12)

Layout `UI/Layout/Custom/ScobaMessages.SC2Layout`,
included in `DescIndex.SC2Layout`. It overrides two stock frames of
`GameUI/UIContainer/FullscreenUpperContainer`.

Facts, stock `core.sc2mod` (`ui/layout/ui/gameui.sc2layout`,
`ui/fontstyles.sc2style`, extracted with `make game-res`):

| Frame | Type | Stock place | Size | Style |
| --- | --- | --- | --- | --- |
| `ChatDisplay` | `GameMessageDisplay`, area `Chat` | bottom at `Max -380`, centred | 720 x 300 | `ChatDisplay`: height 22, `vjustify` Bottom |
| `ErrorDisplay` | `GameMessageDisplay`, area `Error` | left 10, top under `AlertPanel` | 550 x 106 | `ErrorDisplay`: height 24, red |

Design:

- `ChatDisplay`: all four sides anchored to the parent's top left. Left 14,
  top 120 (the energy bar dialog ends at 10 + 60 + 52 = 112 in
  `ui/player_bars.galaxy`, plus 8). Size 475 x 198 (66 % of 720 x 300,
  rounded). Style `SCOBAChat`: template `ChatDisplay`, height 15 (66 % of
  22, rounded), `vjustify` Top, so lines start under the bars.
- `ErrorDisplay`: left and right at the parent's middle, -275 and +275;
  bottom 80 above the parent's bottom edge, top 106 above that. 80 clears
  the intro prompt (bottom 24, height 48, gap 8). Style unchanged.
- Both keep `AcceptsMouse` false. The chat input bar is not touched.
- The intro's hide (`gf_IntroChatHide`) hooks the same path; unchanged.

Checks:

- Build: `scripts/mapgen/checks/messages_layout.py` fails the build if an
  anchor, size or style differs from the numbers above, if the chat top no
  longer matches the bar numbers in `ui/player_bars.galaxy`, or if a frame
  accepts the mouse. Host test: `scripts/testkit/tests/test_messages_layout.py`.
- In game: `ui` scenario `msg_frames`: both frames hook by path (valid
  ids), the intro's hide flag is off outside the intro (negative), a chat
  line and an error line are sent, and the run has no script error.
  `DialogControlIsVisible` on a hooked frame whose visibility was never set
  is a script error (run 13.06.19), so the test skips it. A
  hooked layout frame gives no size back (`DialogControlGetHeight` errors,
  see `testkit/galaxy/cinematic.galaxy`): the place and size are proven by
  the build check alone.
- Limits: no stock frame override has yet been seen to fail without a
  message; if the
  engine ignored it the build check would still pass. Where the text shows
  is O-UI-6.

## 9. Message areas (R-UI-13)

The one Bulgarian line, `Param/Value/CE73F468`
(skill pick with no point), reads "No skill points".

| Message | Area |
| --- | --- |
| Not enough minerals or gas, No skill points, No stat points, one companion only, Guardian Angel without ground, upgrade too poor | error |
| Every reset line (done, nothing, minerals needed), the Ctrl + click hint, order mode, HUD button not ready | error |
| aim log mark (developer recorder) | subtitle |
| zone gained and lost (R-ZONE-9) | chat |

A message clears only its own areas (`gf_ResetClearSaid`: error and
subtitle); `c_messageAreaAll` clears the chat too and is not used. The intro
clears chat on purpose (R-INTRO-18).

Host test: `scripts/testkit/tests/panels/test_message_areas.py` (no
Cyrillic in the English strings or the scripts; each error in the error
area; every reset line and notice in the error area; only the aim log a
subtitle; chat only in
`zones.galaxy`; negative: no `c_messageAreaAll`). Unrun in game; a run
waits for the operator's approval. How the lines look is an operator check.

## 10. Minimap: scene-through fade, frustum, hero arrow (R-UI-14)

Layout `UI/Layout/Custom/ScobaMinimap.SC2Layout`:

- `ConsolePanel/MinimapModel` `Visible` false: the minimap's own metal
  backing model (a Model frame in the stock `ConsolePanel`, separate from the
  info and command console models). Hidden so the actual scene shows through
  the minimap rect; the rest of the console keeps its backing.
- `Minimap` `Alpha` 128 of 255: the terrain is 50 % transparent, so the world
  behind it reads through. A black shade overlay was tried first and rejected: it faded to black, rather than to the scene.
- `Minimap` is 270 px a side, 90 % of the 300 px panel, inset 15 px on every
  side so it is centred and fits inside the border's metal edge (operator). `c_ZONE_MINIMAP_SIZE` 270 and `c_ZONE_MINIMAP_INSET` 15
  (`ui/zones_minimap`) match the layout; the zone flags and the hero arrow are
  placed with the same inset and scaled to 90 % (flag 25 px, arrow 29 px).
- The panel border (`ScobaMinimapBorder`) has a hollow centre: the map draws
  at 50 % alpha, so a dark centre fill behind it shows through. A lower
  render priority does not hide it.
  The frame is an Image sibling of `MinimapPanel` under `ConsoleUIContainer`,
  anchored 6 px outside the panel on every side, `TextureType` Border, `Tiled`,
  render priority 400 (below the panel's 512), `AcceptsMouse` false. Its texture
  is the stock dialog frame with its whole interior backing cleared (below), so
  only the metal outline draws.
- `CameraViewFrustumFrame` `Visible` false; the script also calls
  `UISetMiniMapCameraFoVVisible(false)` (`systems/gui_environment.galaxy`),
  the only API that stops the engine drawing the projection.
- `ScobaHeroArrow`: an Image child of the panel, 29 px, texture
  `Ico\ScobaHeroArrow.dds`, render priority 601, placed and rotated by
  `ui/minimap_hero.galaxy` exactly as the zone flags (`ui/zones_minimap`):
  hooked by name, then position, rotation and visibility only.

Texture: `scripts/mapgen/hero_arrow.py` (the stock HotS hero tracker arrow
`assets/ui/hero-arrow-source.dds`, margin trimmed, square padded, scaled with
the colour weighted by alpha as the zone flag, DXT5). A build step in
`scripts/mapbuild/layers.py`, held by `scripts/mapbuild/validate.py`.

Border texture: `scripts/mapgen/minimap_border.py`. Source
`assets/ui/minimap-border-source.dds`, the stock dialog frame
`ui_frame_default_terran.dds` (the `@@UI/TriggerDialogFrameBackground` asset,
300 x 496 uncompressed RGBA). It is a filled dialog frame: the metal outline and
its accent lights are opaque (alpha 255), while the whole interior backing
(the centre fill and the inner part of every corner and edge cell) is a
semi-transparent dark green at alpha 207-208. Clearing only the centre fill cell
left the corners' and edges' backing as a green band. The build instead clears the alpha of the whole fill band (190-220) to 0
across the texture, keeping the metal and its anti-aliased margin, then encodes
it DXT5 to `Ico\ScobaMinimapBorder.dds`. The band holds only the dark-green
backing, no metal colour, so the metal outline is untouched. A build step in
`scripts/mapbuild/layers.py`, held by `scripts/mapbuild/validate.py`. A source
with no fill band is rejected.

Placement: `gf_ZoneMinimapPx` maps a world point to minimap px (long side
full, short side centred) in the 270 px terrain; screen y is flipped. The arrow
top left is the inset (15) plus the spot minus half its size. Rotation
`libNtve_gf_SetDialogItemRotation`, `rot = 180 - facing` (the texture points
west, map facing 0 is east and 90 north). A 0.1 s tick (`gt_MmHeroTick`)
refreshes seats 1 to 7 (`gv_tPSUNIT` is `unit[8]`); a dead or absent unit hides
the arrow. Globals in `core/globals.galaxy`; the module is in the `main.galaxy`
include list.

Test: `weapons` group `minimap` (`wp_minimap`, tags north, east, moved,
dead) reads the engine spot, facing, rotation, visibility and the frustum
hook. Run: the spot tracks the unit (205 to 212
on a move), facing 90 gives rot 90 and facing 0 gives rot 180, a dead unit
hides the arrow, the frustum is hooked and invisible. The border (tag border)
is hooked (present in the running UI) and the minimap panel is shown. The border
is a pure layout frame the script never initializes, so its property getters
(visibility, image) error; a hooked layout frame also has no engine geometry
getter (`DialogControlGetOffsetX/GetWidth` error there). The border's 6 px
outset, its lower render priority, its hollow centre and the 90 % terrain inset
are the host test's:
`scripts/testkit/tests/panels/test_minimap_border.py` (the whole fill band
decodes to alpha 0, every other pixel is the source, the metal outline survives
DXT5, the layout frame is a sibling behind the panel with no mouse, and the
terrain is 270 px inset 15 in the 300 px panel). The fade, the arrow look, its
on-screen direction and the border look are an operator check (O-UI-8).
