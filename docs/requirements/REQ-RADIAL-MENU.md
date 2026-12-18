# REQ-RADIAL-MENU: Radial Menu Prototype

**Status:** Prototype. Requirements stated by the operator (2026-12-15);
the wording here is the agent's.

## 1. Requirements

| ID | Requirement |
|---|---|
| R-RAD-1 | Ctrl+Tab MUST open the Squad Controls menu (REQ-SQUAD R-SQUAD-19) for the played seat that pressed it (operator 2026-12-17; it was Tab). A menu may require Ctrl on its open key (`gf_RadialMenuKeyCtrl`); then the key alone does nothing. |
| R-RAD-2 | Ctrl+Tab or Esc MUST close it; Space closes it at the top menu (R-RAD-14). The Space does nothing else (no jump, no climb). |
| R-RAD-3 | While open, the scene behind MUST blur: strong near and far DOF (R-DOF-9). It comes in and goes out over 1 real second. The near blur covers the hero, with the aim camera values (operator 2026-12-15). |
| R-RAD-4 | Opening MUST turn bullet time on (REQ-BULLET-TIME ramp). Closing MUST turn it off. |
| R-RAD-5 | While open, the cursor MUST be hidden and the mouse MUST NOT turn the camera. After a close, the TPS middle click MUST still free and hide the cursor (operator 2026-12-15). |
| R-RAD-6 | The arc in the mouse's direction from the screen centre MUST be highlighted; each arc covers 360 / N degrees (operator 2026-12-16). A left click MUST pick it (R-RAD-15). |
| R-RAD-7 | N arcs, each 360 / N degrees, around the screen centre (R-RAD-12). |
| R-RAD-8 | Each arc MUST hold two lines of text and a resource cost row. The name lines are big; the cost row is the resource icon and number, no words (operator 2026-12-15). An arc with no cost shows no cost row. |
| R-RAD-9 | While open, no key or click reaches the hero, except W, A, S, D: the hero walks on (operator 2026-12-15). The pick click stays held until its button is let go. |
| R-RAD-10 | The highlighted arc's name MUST be bold; the cost row keeps its style (operator 2026-12-15). |
| R-RAD-11 | Each arc MUST show its number, 1 to N clockwise from the top, as a keycap above its name: a 32 x 32 key background with a black 16 high label. Keys 1 to N MUST pick that arc (operator 2026-12-15). With the menu closed they do nothing here. The keycap is a reusable utility: the background, its size and the label style are parameters, for other key shapes or gamepad buttons. |
| R-RAD-12 | The menu MUST be a generic engine: any feature registers its own menus. Each menu has 2 to 8 arcs, each 360 / N degrees, arc 0 at the top (operator 2026-12-16). |
| R-RAD-13 | Each menu MUST set for itself: bullet time on open, scene blur, its open key and hold mode (top menus only), the cost row, and number keys (operator 2026-12-16). |
| R-RAD-14 | An arc MAY lead to a sub-menu. Picking it MUST show the sub-menu in place of the arcs. Right click or Space MUST go back one level; at the top menu they close it (operator 2026-12-16). |
| R-RAD-15 | A pick MUST run the menu's own callback trigger with the menu, the arc and the player (operator 2026-12-16). An action arc closes the menu. A sub-menu arc runs no callback. |
| R-RAD-16 | An arc MAY be a toggle: a pick flips its checked state, runs the callback and leaves the menu open. More than one toggle may be on (operator 2026-12-16). |
| R-RAD-17 | An arc MAY show an icon in place of its name lines, and MAY be disabled: a disabled arc is dimmed and its pick does nothing (agent). Every text MUST stay 100 % white, on disabled arcs too: only the arc dims (operator 2026-12-16). |
| R-RAD-18 | A menu MAY fill its arcs per player when it is shown: their count, names, icons, costs, toggles and disabled state (agent: the squad's arcs depend on the squad). |

## 2. Implementation

- `core/radial_menu.galaxy`: limits (2 to 8 arcs, 8 menus, depth 4), state,
  close reasons (`c_RADIAL_BY_BACK`, `c_RADIAL_BY_CODE` added), root menu
  and depth, menu DOF constants and the 1 s DOF mix (`gf_RadialDofMix`).
- `ui/radial_def.galaxy`: the menu registry. `gf_RadialMenuCreate(name,
  arcs)`, `gf_RadialMenuFlags(m, bulletTime, blur, cost, numbers)`,
  `gf_RadialMenuKey(m, key, hold)`, `gf_RadialMenuKeyCtrl(m, ctrl)`, `gf_RadialMenuOnPick/OnFill(m,
  trigger)`, `gf_RadialArcSet/Cost/Sub/Toggle/Icon`. The fill trigger sets
  the shown arcs per player (`gf_RadialShowArcs/Text/Icon/Cost/Kind/On/Off`).
  Callbacks read `gv_radialEvPlayer/Menu/Arc/On`. Toggle states are kept per
  player and menu.
- `ui/radial_view.galaxy`: the dialog, 8 arc slots (image, name, cost,
  icon, toggle box, keycap), layout per arc count: text centre 290 from the
  screen centre at 360 / N degrees. Title up to two lines, wrapped, in a
  76 high box; cost row below; widths 196 (2 to 5 arcs), 190, 194, 170
  (6, 7, 8): the widest that fits every arc (operator 2026-12-16: use the
  room). One title line wraps; two given lines break between them.
- `ui/radial_menu.galaxy`: open, show, refresh, back, pick, close, and a
  real-time DOF tick (62.5 ms) while the mix moves.
- `ui/radial_input.galaxy`: each menu's open key (down/up, hold mode), Esc,
  mouse move, left press/release, right press (back), keys 1 to 8, and
  `gf_RadialInit`. Menus register after it.
- `systems/squad/squad_orders.galaxy`: the Squad Controls and Unit
  Selection menus (REQ-SQUAD R-SQUAD-19 to 26).
- Highlighted arc: the angle of the mouse from the screen centre, 360 / N
  degrees per arc (operator 2026-12-16), with a 30 UI unit dead zone at the
  centre. Arc 0 at the open until the mouse moves. Mouse UI positions lie
  in a 1600 x 1200 space for any window (probe run 20261216, window
  1928 x 1114), so x and y scale apart; the angle uses the screen's width
  over height, `c_RADIAL_ASPECT` 1.78 (16:9). The script cannot read the
  aspect: on another aspect the arc borders are off.
- Cursor: after a mouse look change (the menu's close, a TPS middle
  click) the cursor state is sent again one real tick later
  (`gf_CursorReshowLater`, systems/controls); after the menu's open, every
  tick for 1 s (`gf_CursorReshowTicks`, 16 ticks). Sent in the same call,
  the engine ignored it (operator 2026-12-16: cursor stayed hidden after
  the menu). One re-send left the first open's cursor shown (build
  a011ec217be42d10); the cause is unconfirmed.
- `core/input_hold.galaxy`: `gf_InputMoveHeld` (the scene hold only) gates
  the walk, so W, A, S, D work under the menu. Gate rule:
  `scripts/input_gate_check.py`.
- Keys 1 to 8 without Ctrl or Alt (`gt_RadialNumber`), on menus with
  number keys; Alt+1 to 4 stay the hero switch. Close reason
  `c_RADIAL_BY_NUMBER`.
- Highlight style `SCOBARadialNameHot` (bold) on the name label only.
- Keycaps: `ui/keycap.galaxy` `gf_KeycapCreate(dialog, anchor, x, y,
  label, background, size, style, priority)`; `gf_KeycapCreateKey` is the
  keyboard key (`Ico\ScobaKeycap.dds`, 32, style `SCOBAKeycap`, 16 high,
  black). Backgrounds: `scripts/mapgen/key_caps.py` `BACKGROUNDS`, one row
  each (source in `assets/ui/`, texture `Ico/ScobaKey*.dds`, size); the
  keyboard key's source is `assets/ui/keycap-bg.png` (operator image).
  Build step "key caps", checked in validate.
- `core/input_hold.galaxy`: `gf_InputHeld` is true while the menu is open
  or its pick click is held. `gf_InputSceneHeld` is the scene hold alone.
- `systems/controls.galaxy`: `gf_ControlApply` sends no mouse look and a
  hidden cursor while the menu is open.
- `ui/panels_close.galaxy`: `gf_PanelsSpaceTake` goes back one level (or
  closes) first and takes that Space press. Once per press: three Space
  triggers ask for the same press (run 20261216-191549 went back twice).
- `systems/camera/dof.galaxy`: R-DOF-9.
- Bullet time: open starts the on ramp when it is off. Close starts the
  off ramp when it is on, also when the backquote key turned it on.
- `scripts/mapgen/radial_arc.py`: `Ico/ScobaRadialArc{N}.dds` for N 2 to
  8, one white ring sector of 360 / N degrees less a 1.5 degree gap each
  side, inner 0.42 and outer 0.98 of the half side. Build step "radial
  arc", validated in `world`.
- Text: the name in two lines, style `SCOBARadialName` (26 high), over a
  cost row in `SCOBARadialCost` (the wallet's line style, 22 high). The
  cost row is the wallet's resource icon and number per resource, no
  words (`gf_WalletIcon`), set at each open (the gas icon is the race's).
  Minerals and gas only.
- Arc alpha 86 idle, 96 highlighted (operator 2026-12-15: more opaque).
- A disabled arc: its arc at alpha 55; names, cost rows and icons stay
  100 % white (operator 2026-12-16: readability); its pick counts in
  `gv_radialPickRefused` and does nothing.
- Esc also opens the game menu. A script cannot stop that (operator
  2026-12-15). The tests do not press Esc.

## 3. State

Profile `radial` (`scripts/testkit/profiles/radial/spec.py`, checks in
`checks.py`, harness `scripts/testkit/galaxy/bullet/radial.galaxy`), real keys
and mouse from the host. Groups `keys`, `pick`, `walk`, `middle`, `hold`,
`nav`, `back`, `squad`, `area` and `probe`; the menu engine groups'
harness is `radial_menus.galaxy`, checks `checks_menus.py`. Host tests: `scripts/testkit/tests/panels/test_radial_arc.py`,
`scripts/testkit/tests/panels/test_key_caps.py`.

| ID | State | Evidence |
|---|---|---|
Full run of all nine groups: build stamp `25a1ba774bb6-5cc110fb3c3a182c`,
run 20261216-214529, failures 0 (507 checks); the group runs named in the
rows came before it on this branch. Earlier, on build stamp
`a7583f44ce03-dfff24b8ab339b78`, failures 0:
`keys` 20261216-092757, `pick` 20261216-092120, `walk` 20261216-093047,
`middle` 20261216-091834. `keys` 20261216-092405 on the same build had 34
failures: a real click and mouse moves came in (realClicks 1) and the
test's keys after the first Tab never arrived; the rerun passed.
`pick` run 20261215-220047 (an earlier build) had 14 failures: the mouse
moves came late and a click at the open spot picked arc 0. Cause not
found; the rerun passed.

| ID | State | Evidence |
|---|---|---|
| R-RAD-1 | verified | `keys`: opens 1 then 3, dialog visible |
| R-RAD-2 | verified in part | Tab and Space: `keys` 20261216-192902 (Space closes, jumpStarts 0). Esc: implemented and untested (it opens the game menu) |
| R-RAD-3 | verified | `keys`: near 1.5, far 10.0 (far blur 0.25 to 1.2 past the focus); focus 3.50 past the hero at arm 1.50 with near end 1.8, so the hero is in full near blur; after close the focus is the arm again; mix linear, done at about 1.05 s open and 1.01 s close |
| R-RAD-4 | verified | `keys`: speed 0 open, 2 after close |
| R-RAD-5 | verified (script state) | cursor and mouse look sent false; `pick`: engine camera yaw and pitch unchanged by the mouse moves. `middle`: in TPS, middle clicks before, after and across the menu toggle the free cursor, and the cursor and mouse look sent to the engine follow; 6 clicks and 2 menu cycles send the cursor again 40 times (1 per click and close, 16 per open). Relative mouse mode cannot hide the cursor in the menu: it stops the mouse moved events (run 20261215-231422). On screen: operator 2026-12-16, after a menu the middle click works again (Build A and the re-send build); the first open showed the cursor (fix pending check, O-RAD-4) |
| R-RAD-6 | verified | `pick` 20261216-193228: from the screen centre arc 2 then 5, dead zone holds arc 0, a click on the disabled arc 5 is refused, a click on arc 3 picks it and closes; opened off centre toward arc 4 and nudged, arc 4 at once (negative of the open-spot rule) |
| R-RAD-7 | verified (host) | `test_radial_arc`: for every N, the gap between two arcs and the centre are clear, the sector is 360 / N less the gap |
| R-RAD-8 | verified | `test_radial_arc` (host): for every N the name box (two 26 high lines) and the cost row lie inside every arc, keycap, name and cost do not overlap. Cost row the wallet icon and number only: `nav` 20261216-185336 (75 minerals), `squad` 20261216-203750 (100 and 20); no row on a free arc: `keys` 20261216-192902, `nav`, `squad` |
| R-RAD-9 | verified | `pick`: hero order count 0, hero still. Run 20261215-203626 saw one hero order after the pick click; cause not found. `walk`: no key, hero still; W held 1 s under the open menu, 12 steps, 0.41 world units (bullet time on), menu stays open |
| R-RAD-10 | verified (script state) | `pick`: bold flags 100000, 001000, 000001, then none after close. How bold looks: O-RAD-1 |
| R-RAD-12 | verified | `nav` 20261216-185336: 3 arcs with the 3-arc texture, turns 0/120/240, other slots hidden; 8 arcs with the 8-arc texture, turns every 45; `squad`: 6 and 3 arcs |
| R-RAD-13 | verified | `nav`: menu A has no bullet time, no blur, no number keys (keycaps hidden, key 2 picks nothing), cost row on; sub-menu B has keycaps. `back` 20261216-191927: A opens on its own key F8. Hold mode: `hold` 20261216-193919 |
| R-RAD-14 | verified | `nav`: sub-menu in place (depth 1, root kept), back to A, back at the top closes (reason 6). `back` 20261216-191927: real right clicks and Space taps, one level each, no hero order, no jump |
| R-RAD-15 | verified | `nav`: the action closes the menu (reason 3) and runs the callback with menu and arc; the sub-menu arc runs none |
| R-RAD-16 | verified | `nav`: a toggle flips on and off, runs the callback with its state, the menu stays open, the state is kept to the next open. `squad`: Unit Selection toggles the member's selection |
| R-RAD-17 | verified | `nav` 20261216-211928: the disabled arc 7 is refused, no callback; the engine's name and cost label colors are white on all 8 arcs, arc 7 too; `squad`: Unit Selection shows portraits (icon slots visible), Revive refused without a dead member. How a dimmed arc looks: O-RAD-1 |
| R-RAD-18 | verified | `nav`: B's fill runs once at its show and disables arc 7; `squad`: arc count from the seated members |
| R-RAD-11 | verified | `walk` 20261216-194234: keycap labels "1" to "6", engine control size 32 x 32 for key and label, no number left in the names; key 4 picks arc 3 and closes (reason 4); key 5 with the menu closed picks nothing, opens nothing. Host: `test_key_caps` (32 px texture from the source, style 16 high and black, background a parameter), `test_radial_arc` (each keycap inside its arc, above the name). How the keycap looks: O-RAD-1 |

## 4. Operator checks

| ID | Check | State |
|---|---|---|
| O-RAD-1 | The arcs, their turn, tint, highlight and text read right. | open |
| O-RAD-2 | The cursor is hidden while the menu is open. | open |
| O-RAD-4 | In TPS the cursor is hidden at every open, the first too, and after the menu a middle click shows it. | operator 2026-12-16: middle click works after the menu; first open showed the cursor; look again |
| O-RAD-5 | Titles wrap onto two lines inside their arc, nothing clipped, and every text reads 100 % white (operator 2026-12-16). | open |
| O-RAD-3 | The blur and its 1 s fade look right. | operator 2026-12-15: "perfect" after the hero near blur; far DOF moved closer after that, look again |
