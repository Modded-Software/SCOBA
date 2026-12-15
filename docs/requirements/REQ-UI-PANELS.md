# REQ-UI-PANELS: stats and abilities panels

Scope: the stats panel and the abilities panel (with its key column), opened
from the HUD buttons.

- R-UI-1 An open panel stays open while the hero gains XP or levels up. It
  closes only when its player closes it (HUD button or close button).
- R-UI-2 XP and level-ups never open a closed panel. They update the point
  counts on the HUD buttons and show the buttons.
- R-UI-3 Spending the last stat point keeps the stats panel open. With 0
  points a stat click spends nothing.
- R-UI-4 Opening or closing a panel affects only the player who did it.
  Another player's XP or level-up does not change it.
- R-UI-5 The minimap only displays. Clicking it does not move the camera. Implemented in `UI/Layout/Custom/ScobaMinimap.SC2Layout`
  (`Minimap` frame `AcceptsMouse` false). Operator check.

- R-UI-6 Hovering a skill in the abilities panel shows its normal tooltip,
  beyond the name alone: the name, the energy cost and the cooldown, and the
  description its command button has. A skill whose
  ability is not in the game data keeps its name alone. How the hover looks
  is an operator check (O-UI-1 in OPERATOR-CHECKS).

- R-UI-7 The stats, abilities and upgrades panels can be open at the same
  time without covering each other. An ability
  button is the size of a command card button (76, as an upgrade cell).
  The abilities panel and its key column, to its left, are centred at the
  top as one, below the bars. The upgrades panel is on the right edge of
  the view, below the reinforcements line. The stats panel stays at the
  bottom centre. Positions: SPEC-UI-PANELS section 5. How they look and
  that nothing is covered is an operator check (O-UI-2).
  In the abilities panel: the tree names (Support,
  Defense, Offense, Specialist) and the level keys ("Lv. X (key)") are
  labels that cannot be clicked, in a smaller font. Every skill shows its
  hover text, also one that cannot be picked: closed or learned skills keep
  their button, disabled.

- R-UI-8 Space closes every open panel (stats, abilities with its key
  column, upgrades) of the player who pressed it.
  A press that closes a panel only closes: it does not jump or climb in
  flight, also while the key stays down. With no
  panel open, Space jumps, or climbs in flight. Each of the three panels
  has an X button at its top right; a click closes that panel only. The X
  look is an operator check (O-UI-3); the press as felt is O-UI-5.

- R-UI-10 Every map tooltip looks like a stock game tooltip: a title in the stock header style, a key in gold brackets
  where the button has one, cost and cooldown icons on a sub line, and the
  body in the stock tooltip style. This covers the ability tree too. The
  Upgrades HUD button shows the level-up icon
  (`btn-ability-zerg-dehaka-levelup`). The look is an
  operator check (O-UI-4).

- R-UI-11 The stock chat display (zone and player chat lines) sits on the
  left edge of the view, below the health and energy bars, at 66 % of its
  stock size: box and font. Its top edge is fixed;
  new lines grow it downward. The chat input bar stays where it is. The
  intro still hides it (R-INTRO-18). The look is an operator check (O-UI-6).
- R-UI-12 The stock error text (red, e.g. "Target is out of range") sits
  horizontally centred near the bottom edge of the view, at its stock size. It stands clear of the minimap. The look is
  an operator check (O-UI-6).
- R-UI-13 Every map message MUST be in English. An
  error state (no skill or stat points, too few minerals, one companion
  only, a reset line, no ground for Guardian Angel) and every player notice
  (the reset hint, order mode, a HUD button not ready) MUST go to the error
  area. Chat carries only player chat and
  the zone lines of R-ZONE-9. A message MUST leave the chat untouched.

- R-UI-14 The minimap reads 50 % transparent to the actual scene. The minimap's metal backing model (`ConsolePanel/MinimapModel`)
  is hidden so the world shows through, and the terrain is 50 % transparent
  (`Minimap` frame Alpha 128 of 255). The terrain is 90 % of the panel (270 of
  300 px), centred with a 15 px inset so it fits inside the border. A minimal SC2 panel border stands 6 px
  outside the map (`ScobaMinimapBorder`): the stock dialog
  frame with its whole interior backing cleared by the build
  (`mapgen/minimap_border`), so only the metal outline draws and the scene shows
  through the middle. It is a sibling of the panel at a lower render priority
  and takes no mouse. The stock camera view projection
  (`CameraViewFrustumFrame`) is hidden: it does not fit the free TPS camera
  (`UISetMiniMapCameraFoVVisible` false). In its place the controlled unit
  shows a direction arrow (`ScobaHeroArrow`, 29 px, the HotS hero tracker
  texture) at the unit's minimap spot, rotated to its facing, hidden when the
  unit is dead. Placement and rotation are read from the engine (`weapons`
  group `minimap`); the scene-through fade, the arrow look, its on-screen
  direction and the border look are an operator check (O-UI-8).

The rows of the stats panel and what a stat point buys: REQ-PROGRESSION
section 3.3.

The third HUD button is "Upgrades", with a panel of its
own: REQ-UPGRADES section 3.1. That panel follows
R-UI-1 to R-UI-4.

Verification: profile `ui` (`scripts/playtest.sh ui`). Panel visibility is
read from the engine with `DialogIsVisible`. How the panels look is an
operator check.
