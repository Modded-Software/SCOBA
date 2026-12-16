# REQ-RADIAL-MENU: Radial Menu Prototype

**Status:** Prototype. Requirements stated by the operator (2026-12-15);
the wording here is the agent's.

## 1. Requirements

| ID | Requirement |
|---|---|
| R-RAD-1 | Tab MUST open the radial menu for the played seat that pressed it. |
| R-RAD-2 | Tab, Esc or Space MUST close it. The Space that closes it does nothing else (no jump, no climb). |
| R-RAD-3 | While open, the scene behind MUST blur: strong near and far DOF (R-DOF-9). It comes in and goes out over 1 real second. The near blur covers the hero, with the aim camera values (operator 2026-12-15). |
| R-RAD-4 | Opening MUST turn bullet time on (REQ-BULLET-TIME ramp). Closing MUST turn it off. |
| R-RAD-5 | While open, the cursor MUST be hidden and the mouse MUST NOT turn the camera. After a close, the TPS middle click MUST still free and hide the cursor (operator 2026-12-15). |
| R-RAD-6 | The arc in the mouse's direction from the screen centre MUST be highlighted; each arc covers 60 degrees (operator 2026-12-16). A left click MUST pick it and close the menu. |
| R-RAD-7 | Six arcs, each 60 degrees, around the screen centre. |
| R-RAD-8 | Each arc MUST hold two lines of text and a resource cost row. The name lines are big; the cost row is the resource icon and number, no words (operator 2026-12-15). |
| R-RAD-9 | While open, no key or click reaches the hero, except W, A, S, D: the hero walks on (operator 2026-12-15). The pick click stays held until its button is let go. |
| R-RAD-10 | The highlighted arc's name MUST be bold; the cost row keeps its style (operator 2026-12-15). |
| R-RAD-11 | Each arc MUST show its number, 1 to 6 clockwise from the top, as a keycap above its name: a 32 x 32 key background with a black 16 high label. Keys 1 to 6 MUST pick that arc and close the menu (operator 2026-12-15). With the menu closed they do nothing here. The keycap is a reusable utility: the background, its size and the label style are parameters, for other key shapes or gamepad buttons. |

## 2. Implementation

- `core/radial_menu.galaxy`: state, close reasons, menu DOF constants and
  the 1 s DOF mix (`gf_RadialDofMix`, real time).
- `ui/radial_menu.galaxy`: the dialog, six rotated arc images and six
  labels, open, close and pick, and a real-time DOF tick (62.5 ms) while
  the mix moves.
- `ui/radial_input.galaxy`: triggers on Tab down/up, Esc, mouse move, left
  press/release and keys 1 to 6, and `gf_RadialInit`.
- Highlighted arc: the angle of the mouse from the screen centre, 60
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
- Keys 1 to 6 without Ctrl or Alt (`gt_RadialNumber`); Alt+1 to 4 stay the
  hero switch. Close reason `c_RADIAL_BY_NUMBER`.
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
- `ui/panels_close.galaxy`: `gf_PanelsSpaceTake` closes the menu first and
  takes that Space press.
- `systems/camera/dof.galaxy`: R-DOF-9.
- Bullet time: open starts the on ramp when it is off. Close starts the
  off ramp when it is on, also when the backquote key turned it on.
- `scripts/mapgen/radial_arc.py`: `Ico/ScobaRadialArc.dds`, one white
  ring sector, inner 0.42 and outer 0.98 of the half side. Build step
  "radial arc", validated in `world`.
- Text: the name in two lines, style `SCOBARadialName` (26 high), over a
  cost row in `SCOBARadialCost` (the wallet's line style, 22 high). The
  cost row is the wallet's resource icon and number per resource, no
  words (`gf_WalletIcon`), set at each open (the gas icon is the race's).
  Minerals and gas only.
- Arc alpha 86 idle, 96 highlighted (operator 2026-12-15: more opaque).
- Options are fixed sample entries. A pick shows a notice in the error area and
  sets `gv_radialPicked`. No pick has a game effect yet.
- Esc also opens the game menu. A script cannot stop that (operator
  2026-12-15). The tests do not press Esc.

## 3. State

Profile `radial` (`scripts/testkit/profiles/radial/spec.py`, checks in
`checks.py`, harness `scripts/testkit/galaxy/bullet/radial.galaxy`), real keys
and mouse from the host. Groups `keys`, `pick`, `walk`, `middle`, `hold`
and `probe`. Host tests: `scripts/testkit/tests/panels/test_radial_arc.py`,
`scripts/testkit/tests/panels/test_key_caps.py`.

| ID | State | Evidence |
|---|---|---|
Runs on build stamp `a7583f44ce03-dfff24b8ab339b78`, failures 0:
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
| R-RAD-2 | verified in part | Tab and Space: `keys` (Space closes, jumpStarts 0). Esc: implemented and untested (it opens the game menu) |
| R-RAD-3 | verified | `keys`: near 1.5, far 10.0 (far blur 0.25 to 1.2 past the focus); focus 3.50 past the hero at arm 1.50 with near end 1.8, so the hero is in full near blur; after close the focus is the arm again; mix linear, done at about 1.05 s open and 1.01 s close |
| R-RAD-4 | verified | `keys`: speed 0 open, 2 after close |
| R-RAD-5 | verified (script state) | cursor and mouse look sent false; `pick`: engine camera yaw and pitch unchanged by the mouse moves. `middle`: in TPS, middle clicks before, after and across the menu toggle the free cursor, and the cursor and mouse look sent to the engine follow; 6 clicks and 2 menu cycles send the cursor again 40 times (1 per click and close, 16 per open). Relative mouse mode cannot hide the cursor in the menu: it stops the mouse moved events (run 20261215-231422). On screen: operator 2026-12-16, after a menu the middle click works again (Build A and the re-send build); the first open showed the cursor (fix pending check, O-RAD-4) |
| R-RAD-6 | verified | `pick`: from the screen centre arc 2 then 5, dead zone holds arc 0, click picks 5 and closes; opened off centre toward arc 4 and nudged, arc 4 at once (negative of the open-spot rule) |
| R-RAD-7 | verified (host) | `test_radial_arc`: six turned copies, no overlap |
| R-RAD-8 | verified | `test_radial_arc` (host): each 190 x 92 text box lies inside its arc. `keys`: cost rows are the wallet icon and number only (arcs 0, 2, 3) |
| R-RAD-9 | verified | `pick`: hero order count 0, hero still. Run 20261215-203626 saw one hero order after the pick click; cause not found. `walk`: no key, hero still; W held 1 s under the open menu, 12 steps, 0.41 world units (bullet time on), menu stays open |
| R-RAD-10 | verified (script state) | `pick`: bold flags 100000, 001000, 000001, then none after close. How bold looks: O-RAD-1 |
| R-RAD-11 | verified | `walk`: keycap labels "1" to "6", engine control size 32 x 32 for key and label, no number left in the names; key 4 picks arc 3 and closes (reason 4); key 5 with the menu closed picks nothing, opens nothing. Host: `test_key_caps` (32 px texture from the source, style 16 high and black, background a parameter), `test_radial_arc` (each keycap inside its arc, above the name). How the keycap looks: O-RAD-1 |

## 4. Operator checks

| ID | Check | State |
|---|---|---|
| O-RAD-1 | The arcs, their turn, tint, highlight and text read right. | open |
| O-RAD-2 | The cursor is hidden while the menu is open. | open |
| O-RAD-4 | In TPS the cursor is hidden at every open, the first too, and after the menu a middle click shows it. | operator 2026-12-16: middle click works after the menu; first open showed the cursor; look again |
| O-RAD-3 | The blur and its 1 s fade look right. | operator 2026-12-15: "perfect" after the hero near blur; far DOF moved closer after that, look again |
