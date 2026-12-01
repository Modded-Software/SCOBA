# SPEC-UI-PANELS: stats and abilities panels

Implements REQ-UI-PANELS.

## 1. Cause of the closing panels

`gf_AwardExperience` (`systems/progress/xp.galaxy`) runs on every kill and every heal
of an ally. It ends with `gf_ShowStasLevelingInterface` and
`gf_ShowAbilityLevelingInterface`. Both used to hide the panel if it was
open, and the stats one hid it for all players. During fights XP comes in
every 0.5 to 2 s, so the panels closed.

## 2. Behaviour

- `gf_ShowStasLevelingInterface(p)`: if the stats panel is open for `p`,
  `gf_UnitSelectionDialogRefresh(p)` (value column, points label). Then show the
  HUD stats button with the point count. Visibility is not changed (R-UI-1,
  R-UI-2).
- `gf_ShowAbilityLevelingInterface(p)`: same, with
  `gf_AbilitiesSelectionDialogRefresh(p)` (buttons, icons, points label).
- `gf_StatsPanelToggle(p)`, `gf_AbilitiesPanelToggle(p)`: the HUD buttons.
  Open or close for `p` only (R-UI-4).
- `gf_AbilitiesSelectionDialogHide(p)`: close button. Hides the panel and
  the key column for `p` only (R-UI-4).
- `gf_UnitSelectionSpend(p, button)`: one stat click on the "+" button of a
  row. Returns false and spends nothing at 0 points. Never hides the panel
  (R-UI-3). What a point buys and what the rows show: SPEC-PROGRESSION
  section 3.
- The dialog click triggers only map the clicked control to these functions,
  so the test calls the same code a click runs.
- The abilities button loops run over 0 .. n - 1. Index n has no control.

## 3. Skill hover text (R-UI-6)

`ui/abilities_dialog.galaxy`, read once when the panel is made:

- `gf_AbilityButtonFace(ability)`: the ability's command button,
  `CmdButtonArray[Execute].DefaultButtonFace`; `[On]` for a behavior
  ability (class `CAbilBehavior`, a cloak). "" for an ability that is not
  in the data.
- `gf_AbilityCostLine(energy, cooldown10)`: `Energy: 50   Cooldown: 10.0 s`.
  A part that is 0 is left out. Read from `Cost[0].Vital[Energy]` and
  `Cost[0].Cooldown.TimeUse`, only when `gf_AbilityHasCost` says the
  ability has a cost entry: reading a field of an entry that is not there
  is a trigger error (3 of the 24 skills, ui run of 2026-11-30 20:22).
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
Negative: an ability that is not in the data has no button; a cost of 0
gives no line.

Run `ui` 20261130-202523 (failures 0): all 24 skills have a button and a
text key; 21 have a cost line (`heal`, `Siphon` and `SummonCompanion` have
no cost entry); no skill costs more than the hero's 100 energy (the highest
is `BlindingCloud`, 100). Known oddity: the stock button of
`SummonCompanion` is `Salvage2`, so its description is the Salvage text.
What the hover draws is O-UI-1.
