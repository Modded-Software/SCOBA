# REQ-UI-PANELS: stats and abilities panels

Scope: the stats panel and the abilities panel (with its key column), opened
from the HUD buttons. Source: operator, 2026-11-18 ("panels close in 0.5-2
seconds by themselves").

- R-UI-1 An open panel stays open while the hero gains XP or levels up. It
  closes only when its player closes it (HUD button or close button).
- R-UI-2 XP and level-ups never open a closed panel. They update the point
  counts on the HUD buttons and show the buttons.
- R-UI-3 Spending the last stat point keeps the stats panel open. With 0
  points a stat click spends nothing.
- R-UI-4 Opening or closing a panel affects only the player who did it.
  Another player's XP or level-up does not change it.
- R-UI-5 The minimap only displays. Clicking it does not move the camera
  (operator 2026-11-18). Implemented in `UI/Layout/Custom/ScobaMinimap.SC2Layout`
  (`Minimap` frame `AcceptsMouse` false). Operator check.

- R-UI-6 Hovering a skill in the abilities panel shows its normal tooltip,
  not the name alone: the name, the energy cost and the cooldown, and the
  description its command button has (operator 2026-11-30). A skill whose
  ability is not in the game data keeps its name alone. How the hover looks
  is an operator check (O-UI-1 in OPERATOR-CHECKS).

The rows of the stats panel and what a stat point buys: REQ-PROGRESSION
section 3.3.

Verification: profile `ui` (`scripts/playtest.sh ui`). Panel visibility is
read from the engine with `DialogIsVisible`. How the panels look is an
operator check.
