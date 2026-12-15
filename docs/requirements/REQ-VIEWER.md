# REQ-VIEWER: Asset Viewer


**Status:** Stated by the operator where the source column says
"operator". The rows marked "today" restate what the viewer already does, in
game-neutral words; they await individual operator review (O-VIEW-1). The
rows marked "derived" follow from the operator's goal and are the author's
wording. Built: two games (sc2, ghost) and two formats (m3, nod) run through
the extension points, and section 3.11 (textures) is built and tested
(SPEC-VIEWER 17.8). Open: R-VIEW-2 and 3 (not met, extension points planned,
A10), R-VIEW-10, 11 and 14 (step 8, tests converted last). SPEC-VIEWER
section 12 lists the state of each requirement.

## 1. Scope

This contract binds the web viewer under `webviewer/`: a page that shows game
assets in a 3D view, and the server that feeds it.

In scope:

- reuse: one viewer for several games and several asset formats;
- the extension points a new game or a new format plugs into;
- the language and structure of the viewer's code;
- the game tabs and the panel handles;
- the features every game gets: gallery, scene, selection, camera, view
  tools, saved state, failure reports;
- showing a game's textures and their upscaled results, and choosing what
  is packaged.

Out of scope:

- the rules of any one game. Each game has its own specification;
- how closely a renderer matches a game's own picture. That is tracked per
  format in the game specifications;
- tools that build catalogs from game data;
- how a texture is upscaled, kept and packaged. That is
  [REQ-HD-TEXTURES](REQ-HD-TEXTURES.md). Its words result, chain, pick,
  selection, package and blocked are used here as defined there.

No game is named in this document. A game is named only in its own
specification.

Implementation lives in [SPEC-VIEWER](../specifications/SPEC-VIEWER.md).

## 2. Definitions

- **Game**: one product whose assets the viewer can show.
- **Dataset**: one set of a game's data and assets. A game has one or more.
- **Category**: one kind of thing a game lists in the gallery.
- **Record**: one entry of a category, with the data that decides its look.
- **Asset**: a file a record or a model names: a model, a texture, an
  animation.
- **Format**: a file layout the viewer can read and draw.
- **Instance**: one placed copy of a model in the scene.
- **Scene**: all instances, of all games, in one 3D view.
- **Gallery**: the panel that lists what can be added.
- **Instances panel**: the panel that lists what is in the scene.
- **Drawer**: a panel that slides out of the window and back.
- **Handle**: the button that opens and closes a drawer.
- **Game tab**: the button that makes one game the gallery's game.
- **Capability**: something only some instances can do, such as a colour
  choice or a second texture set.
- **Core**: the viewer code that knows no game and no format.
- **Game module**: the code for one game.
- **Format module**: the code for one format.
- **Feature**: one user-facing function of core, such as selection or copy
  and paste.
- **Texture service**: what a game's server module offers so that the page
  can show texture states, start upscales and set picks.
- **Texture window**: the window that shows the textures of one thing.
- **Ground texture**: a texture that tiles, drawn on the ground of the view.

## 3. Requirements

### 3.1 Reuse and extension

| ID | Requirement | Source |
| --- | --- | --- |
| R-VIEW-1 | Core MUST NOT hold a name, a path, a data rule or a file format of any one game. | operator |
| R-VIEW-2 | Adding a game MUST take a game module for the page, a game module for the server, and one registration line for each. It MUST NOT take an edit to core or to another game. | operator; unmet: the second game (ghost) came with core edits (SPEC-VIEWER 12). Extension points to meet it are planned (A10). |
| R-VIEW-3 | Adding a format MUST take a format module and its registration. It MUST NOT take an edit to core or to another format. | operator; unmet by the second format (nod) as added. Extension points planned (A10). |
| R-VIEW-4 | Every extension point MUST be a written, typed interface. Core MUST reach games and formats through these interfaces only. | operator |
| R-VIEW-5 | Every feature MUST work on an instance of any game and any format, through one instance interface. | operator |
| R-VIEW-6 | A feature that needs a capability MUST ask the instance for it. For an instance without it, the feature's controls MUST be absent. They MUST NOT be shown and fail. | derived |
| R-VIEW-7 | Game modules MUST NOT depend on each other. Two games MAY share a format module. | derived |
| R-VIEW-8 | A game whose data is not on the machine MUST be reported with the reason. The other games MUST keep working. | derived |
| R-VIEW-9 | Game data MUST NOT be in the repository. Its place on the machine comes from machine settings. | today |

### 3.2 Code

| ID | Requirement | Source |
| --- | --- | --- |
| R-VIEW-10 | All viewer code that runs in the browser or in Node MUST be TypeScript, checked in strict mode: the page, the server, the Node tools and the tests. | operator |
| R-VIEW-11 | The page and the server MUST share one definition of every message they exchange. | derived |
| R-VIEW-12 | A module MUST state what it uses by import. No module may publish or read state through a shared untyped object. | operator |
| R-VIEW-13 | The type check MUST be part of the test run. A type error MUST fail the run. | derived |
| R-VIEW-14 | The page MUST offer one typed object for tests and debugging. Tests MUST NOT reach into module internals. | derived |

### 3.3 Games in the page

| ID | Requirement | Source |
| --- | --- | --- |
| R-VIEW-20 | The gallery MUST have one tab per registered game. The tabs MUST be vertical and sit at the top of the gallery's right edge. | operator |
| R-VIEW-21 | A game tab MUST make that game the gallery's game: its datasets, its categories, its lists. It MUST NOT change the scene, the camera or the selection. | operator |
| R-VIEW-22 | The chosen game MUST be kept over a reload. | derived |
| R-VIEW-23 | With the gallery closed, the game tabs MUST stay reachable at the window edge. A click on one MUST open the gallery on that game. | operator |
| R-VIEW-24 | The handle of the gallery and the handle of the instances panel MUST each sit at the bottom of its panel's right edge. | operator |
| R-VIEW-25 | The categories shown in the gallery MUST come from the chosen game. | operator |
| R-VIEW-26 | Instances of different games MUST stand in one scene, side by side. | operator |
| R-VIEW-27 | The tab of an unavailable game (R-VIEW-8) MUST be shown, MUST NOT open, and MUST state the reason. | derived |
| R-VIEW-28 | A closed drawer MUST NOT take the mouse or the keys. The view MUST use the space a closed drawer leaves: what stands there MUST be reachable by the mouse, and messages MUST centre on the free view. | today |

### 3.4 Datasets

| ID | Requirement | Source |
| --- | --- | --- |
| R-VIEW-30 | The gallery MUST list the datasets of its game and show the current one. The choice MUST be kept per game over a reload. | today |
| R-VIEW-31 | Each instance MUST keep the dataset it came from. Instances of different datasets MUST stand side by side. | today |
| R-VIEW-32 | An instance MUST be able to change dataset. Its place, angle, scale and id MUST stay. When the other dataset lacks its record, the instance MUST stay as it is and the reason MUST be shown. | today |
| R-VIEW-33 | Every asset a model names MUST be read from the instance's dataset. | today |
| R-VIEW-34 | When a dataset's files change on disk, the page MUST ask whether to reload the data. "Yes" MUST reload it. "No" MUST hide the question until the files change again. | today |

### 3.5 Gallery

| ID | Requirement | Source |
| --- | --- | --- |
| R-VIEW-40 | A category MUST offer a text search, the filters its game declares, a count, and a list that loads a page at a time. | today |
| R-VIEW-41 | A click on a record MUST show a preview of its data with an "add to scene" control. | today |
| R-VIEW-42 | A record MUST be draggable into the view. A preview MUST stand on the ground under the pointer. A drop MUST place it there as previewed. A drop off the ground MUST place nothing and say why. | today |
| R-VIEW-43 | "Add all" MUST ask first, with the count. It MUST add every listed record, lay the new instances out by size without overlap, put them next to those already there, and save the view as a named landmark. Records the game marks as not placeable MUST be left out and named in the question. | today |
| R-VIEW-44 | The game, rather than core, MUST decide how a record becomes an instance: which file, which scale, which height, which angle, which animation. | derived |
| R-VIEW-45 | A game MAY mark a record as a backdrop. Added or dropped, such a record MUST become the backdrop and MUST NOT be placed. | today |

### 3.6 Scene

| ID | Requirement | Source |
| --- | --- | --- |
| R-VIEW-50 | The instances panel MUST list every instance with its name, a remove control, its position, angle and scale, and its animation. It MUST show a further control only for a capability the instance has. | today |
| R-VIEW-51 | The instance search MUST hide the rows that do not match. It MUST NOT change the scene or the selection. | today |
| R-VIEW-52 | The mouse MUST find an instance by its drawn solid surface at the pixel. See-through parts MUST NOT count. | today |
| R-VIEW-53 | The instance under the mouse MUST be marked. A click MUST select it. Shift MUST add to or take from the selection. A dragged rectangle MUST select what is inside. A row click MUST select the same way. Every selected instance MUST be marked, in another way than the one under the mouse. | today |
| R-VIEW-54 | Selected instances MUST be movable, turnable and removable as a group. | today |
| R-VIEW-55 | The selection MUST be copyable, cuttable and pastable. A copy MUST keep everything that defines the instance. A paste MUST keep the shape of the group, put it under the pointer, or where it was copied from when the pointer is off the view, and select the copies. | today |
| R-VIEW-56 | An instance MUST offer a menu of its animations: play one once, or make it the looping one. After a play-once the instance MUST go back to its looping one. | today |
| R-VIEW-57 | "Clear" MUST ask before it removes every instance. | today |
| R-VIEW-58 | The instances panel MUST offer a way to point the camera at one instance. | today |
| R-VIEW-59 | A key command MUST NOT act on the scene while a text field has the keys. | today |
| R-VIEW-138 | The menu of R-VIEW-56 MUST be movable by dragging its title. It MUST stay open while moved, and still close on Escape or a click outside it. Its title MUST stay on the page. | operator |
| R-VIEW-139 | The skin list of R-VIEW-113 MUST stay open when a skin is chosen in it. Only a click on the list's own button MUST close it (and Escape, or a click outside the menu that closes the menu). | operator |
| R-VIEW-140 | Every drop-down and every number input of the page MUST step its value by the mouse wheel while the pointer is over it, and by the Up and Down keys while it has the focus. The wheel there MUST NOT scroll the page. A step MUST stop at the first and last choice and skip disabled ones. A step MUST act as a choice made by hand. | operator |
| R-VIEW-142 | A left, middle or right press on the view MUST stay a click until the pointer has travelled at least 2 pixels from the press point and the press has been held at least 150 ms, or has travelled at least 12 pixels at any time. Only then MUST it start a drag (camera, instance move, select rectangle). A fast move MUST always be detected as a drag. Before that nothing MUST move, so a click, a double-click and a right click are never taken for a drag. What a drag moves MUST NOT jump or snap: a slow drag starts from where the pointer is when it becomes one, a fast drag from the press point. One shared rule MUST decide it for every such drag. | operator; details agent |
| R-VIEW-143 | Mouse-look (turning the view around the eye) MUST be Alt + middle drag instead of Ctrl + middle. Ctrl held during a left, middle or right camera drag MUST make that movement slower, for precision. | operator; details agent |
| R-VIEW-144 | A saved landmark MUST keep the camera's exact parameters (target, yaw, pitch, distance), unrounded, as the view settles: during a zoom glide, the distance it ends at. Going to it MUST give back exactly that view. | operator |
| R-VIEW-141 | The stepping of R-VIEW-140 MUST be one shared component, used by every drop-down and number input. Dragging by a title (R-VIEW-138, the floating windows) MUST be one shared component too. | operator |
| R-VIEW-159 | With instances selected, Ctrl+E MUST hold their animations at the frame they show. Pressed again, it MUST let them run on from that frame. An unselected instance MUST NOT change. With nothing selected the key MUST pause nothing. The key MUST be a binding of the input map (R-VIEW-154). The pause MUST NOT be kept with the scene. | operator; details agent |

### 3.7 View

| ID | Requirement | Source |
| --- | --- | --- |
| R-VIEW-60 | The mouse MUST pan, orbit, turn and zoom the camera. The eye MUST NOT go under the ground. | today |
| R-VIEW-61 | A ground grid MUST be available and switchable. It MUST show at every zoom. It MUST mark the place under the pointer and the place of every instance. | today |
| R-VIEW-62 | A backdrop MUST be choosable from those the games offer. | today |
| R-VIEW-63 | Camera views MUST be savable as named landmarks, reachable again, and deletable after a question. | today |
| R-VIEW-64 | Every message and every failure MUST be shown to the user and kept in a message log the user can open. None may be dropped. | today |
| R-VIEW-65 | The view MUST follow the window size. | today |
| R-VIEW-66 | Ctrl+/ MUST switch the triangle edges of the selected instances on or off, all the same way. The edges MUST be drawn as thin green lines over the model, follow its pose, and show only where nothing is in front of them. An instance far from the eye MUST show no edges. The choice MUST NOT be kept over a reload or in a copy. The key MUST work whatever game tab is chosen, and after a click on the view following typing in a field. | operator |
| R-VIEW-153 | On an instance showing its edges (R-VIEW-66), the triangle under the mouse MUST glow and MUST shimmer like glass while it is under the mouse. A triangle the mouse left MUST keep its glow and fade it out over 0.5 s. Only triangles of instances showing edges, within the edges range, MUST glow. | operator; details agent |

### 3.8 Saved state

| ID | Requirement | Source |
| --- | --- | --- |
| R-VIEW-70 | A scene MUST be kept as a scene document in the browser's database. Each instance MUST name its game, its dataset and its record or file. A reload MUST show the same scene. | operator |
| R-VIEW-71 | A scene document MUST carry a version and be checked against one written type. A document of another version, or one that fails the check, MUST be refused with a message naming the fault. It MUST NOT be read in part. | operator |
| R-VIEW-72 | The camera, the open drawers, the grid, the ground texture, the backdrop, the landmarks, the chosen game, the chosen datasets and the open scene MUST be kept over a reload. | operator |
| R-VIEW-73 | An invalid stored value MUST be refused and reported. It MUST NOT be replaced by a default or by another value: the page MUST NOT start. It MUST list each refused key with its stored value and the reason, and offer to clear exactly those keys. A stored game, dataset or scene the server or the scene store does not have MUST be refused the same way. A value with nothing stored MUST read its declared default. | operator |
| R-VIEW-74 | The page address MUST NOT hold the scene or any part of it. An address that holds a scene in an older form MUST be refused with a message and cleared. | operator |
| R-VIEW-75 | There MUST be several named scenes. The user MUST be able to make a new one, rename one, open one and delete one. A delete MUST ask first. The scene open last MUST open after a reload. | operator |
| R-VIEW-76 | A scene MUST be exportable as a file and importable from one. An import MUST pass the check of R-VIEW-71. A refused import MUST change nothing. | operator |
| R-VIEW-77 | A scene that fails its check MUST NOT stop the other scenes from opening. | derived |

### 3.9 Failures

| ID | Requirement | Source |
| --- | --- | --- |
| R-VIEW-80 | An asset that cannot be read MUST be reported and MUST NOT be added. | today |
| R-VIEW-81 | A model with parts the renderer cannot draw MUST be added, and the parts MUST be named. | today |
| R-VIEW-82 | A format module MUST refuse, with a message, a file version or a record layout it does not read. It MUST NOT draw data it guessed. | derived |

### 3.10 Proof

| ID | Requirement | Source |
| --- | --- | --- |
| R-VIEW-90 | Every requirement MUST have a test a program decides, with at least one negative case. | today |
| R-VIEW-91 | Every extension interface MUST have at least two implementations under test. One implementation does not prove an interface. | operator |
| R-VIEW-92 | Every format MUST have a survey tool that reads every file of that format in a dataset and reports each file it cannot read. | today |
| R-VIEW-93 | What only a person can judge MUST be listed as an operator check and MUST NOT be reported as verified. | today |

### 3.11 Textures

Every row holds for any game that offers a texture service. Words as in
[REQ-HD-TEXTURES](REQ-HD-TEXTURES.md) section 2: variant, skin, owner,
bake, problem, preview.

Source: operator statements and reviews. The rows below hold the current required behaviour. "agent" marks an agent row.

| ID | Requirement | Source |
| --- | --- | --- |
| R-VIEW-100 | A game MAY offer a texture service. For a game without one, every control of this section MUST be absent. They MUST NOT be shown and fail. | agent |
| R-VIEW-113 | An instance whose owner has textures MUST offer a skin choice: **Original**, then each skin of its owner in its dataset, the New Skin N ones too (R-HD-137). The choice MUST change that instance only. It MUST be kept with the scene and in a copy. | operator |
| R-VIEW-114 | Next to the skin choice there MUST be an **Upscale Skin** button, a **Bake Skin** button, and a badge with 🍞 and the name of the baked skin while the owner has a bake. Without a bake the badge MUST be absent. | operator |
| R-VIEW-126 | Each skin in the choice but Original MUST have an edit icon and a trash icon. The edit icon MUST set the instance to that skin, then open the texture window on the instance. The trash icon MUST ask first, then delete the skin. The trash of the baked skin MUST be disabled and say why. Original MUST have neither. There MUST be no save icon. The last entry MUST be **Add New Skin…**, which MUST make the next New Skin N from the skin the instance shows (R-HD-137), set the instance to it, and open the texture window on the instance, asking nothing. There MUST be no skin editor window. | operator |
| R-VIEW-158 | An instance on a skin its owner does not have MUST show that name, marked missing in red, on the menu's button and as the first, disabled row of the list, with the reason. It MUST show its model's own textures and MUST say so once. Bake Skin, Upscale Skin, Add New Skin… and Rename Skin… MUST be disabled with the reason. Nothing MUST put another skin in its place; the scene MUST keep the name until a person chooses a skin. Choosing a skin the owner does not have MUST be refused before anything changes. | operator |
| R-VIEW-131 | The first tile of a texture in the texture window MUST be **In game**: the file the game shows for that texture after a build (the owner's bake, else the bake below, else the original). It MUST name no skin as its choice; a line MUST name the owner and skin whose bake it shows. When the package does not hold that file, the tile MUST say so in amber: with a bake of the owner in the package but not this one, that the baked texture was modified externally and is not in the package yet; with none, that the package lacks it so far. `held` MUST follow the bake the owner shows (its own or one below) and MUST compare the packaged file's hash with the variant file's current hash (R-HD-160). Its background MUST differ from the other tiles'. | operator |
| R-VIEW-132 | The texture window MUST show a texture's choices as tiles: In game, Original, each variant, the open requests, Upscale. The picked tile MUST have the blue outline. Each tile that shows a variant MUST have the **Edit Texture** button of REQ-PHOTOCRAFT (R-PC-20) while PhotoCraft is installed. | operator |
| R-VIEW-133 | A click on a tile MUST only preview it and mark it picked. It MUST change no skin, no bake and no instance. The picks of a window MUST be kept per texture until saved or reverted. **Save to Skin…** MUST ask first in one dialog: the target as two separate choices, a new skin under the name the pipeline gives next (made then, from Original) or an existing skin of the owner, each change from and to, whether a skin is made, and which instance shows the target. Only then MUST it set each pick in the target. The save MUST NOT bake or unbake: a bake stays a separate act (**Bake Skin**, R-VIEW-122), so changing a skin does not change a bake until it is baked again (R-HD-136, R-PC-56). **Revert Changes** MUST drop the picks. Cancel MUST change nothing. A pick MUST be a change against the same baseline the dialog counts: what the game shows while a bake stands, else what the target the dialog offers first names, so the window's count and the dialog's count MUST agree. | operator |
| R-VIEW-134 | "used by" MUST have a fixed height and scroll inside. | operator |
| R-VIEW-160 | The thumbnail of each row in the texture window's list MUST carry a badge with the number of model files that read the texture, when it is 2 or more. Its hover MUST name them. A texture one model file reads MUST have no such badge. | operator |
| R-VIEW-161 | The details of a texture MUST list each owner of the dataset whose bake or skin names a variant of it: the owner, the skin, the variant, and whether it is the bake. A row of a texture that a bake of another owner names MUST say so on its thumbnail badge. | agent, for R-VIEW-160 |
| R-VIEW-162 | The Delete Variant dialog MUST list, before it acts, each other owner whose bake or skin names the variant it removes, with the skin. Without such an owner it MUST say that no other owner names it. The warning MUST NOT block the action. | operator |
| R-VIEW-135 | The info mark of a tile MUST NOT change the cursor. On hover it MUST show a tooltip that says amber is near a limit, red misses a limit, and which numbers miss. | operator |
| R-VIEW-136 | A button or icon that deletes or discards MUST be red, in every window and dialog. | operator |
| R-VIEW-137 | The skin choice MUST start with a skin icon and end with a down arrow, so it reads as a drop-down. | operator |
| R-VIEW-127 | Original MUST show the game's textures only. A change saved from Original MUST go to the next New Skin N, made then (R-HD-137). A New Skin N MUST be baked as any skin. | operator |
| R-VIEW-156 | The texture window on an instance with skins MUST show the skin the instance shows and a **Rename Skin…** button. It MUST ask the new name in a dialog that refuses, while typed and with the reason, the same name, a taken name (ignoring case), `original` and a name that is no skin name (R-HD-137). Answered, the skin MUST carry the new name, and so MUST every instance on it, the window's title and the bake that names it. On Original the button MUST be disabled and say why. Cancel MUST change nothing. | operator |
| R-VIEW-157 | The instance menu MUST close when another window opens, and on a press inside a window's frame (the texture window). A press inside the menu MUST keep it open. | operator |
| R-VIEW-128 | A button name MUST be a verb and the thing it acts on (**Rename Skin**, **Delete Skin**, **Upscale Texture**). Every dialog title and button MUST start with a capital letter. A question MUST say what will happen in plain words. | operator |
| R-VIEW-129 | **Upscale** in the texture window MUST be a tile as large as a texture preview tile. | operator |
| R-VIEW-115 | **Upscale** MUST open a dialog with three choices: the input variant, the model (`pbrify`, `fast`, `seedvr2`) and the factor: 2x or 4x of the input's longest side (R-HD-121, R-HD-123). | operator |
| R-VIEW-116 | The dialog MUST NOT let `seedvr2` be chosen for a data texture, and MUST say why. On an instance, `seedvr2` MUST be choosable; the dialog MUST say that its data textures get `fast`. A size the input cannot reach (R-HD-123) MUST NOT be choosable. | operator, R-HD-122 |
| R-VIEW-117 | **Upscale** on an instance MUST make the next New Skin N of its owner (R-HD-137), from the skin the instance shows, and queue a variant of each of its textures. The input of each is its variant in that skin. The instance MUST show the new skin. The skins made before MUST NOT change. | operator |
| R-VIEW-118 | Skins MUST be edited in the texture window (R-VIEW-130 to 133); a save from Original MUST go to the next New Skin N. Every instance that shows the target skin MUST show the saved change without a page reload. | operator |
| R-VIEW-119 | The texture window MUST have an **Upscale Texture** tile per texture. It MUST open the dialog of R-VIEW-115 for that one texture. The variant it makes MUST appear in the texture's tiles. | operator |
| R-VIEW-120 | Each variant MUST show its input, model, size and quality numbers. A number that is a problem MUST show red, a number near its limit amber, others green. A problem MUST carry an info text that names the limit and what it means. | operator |
| R-VIEW-121 | A variant that is queued or being made MUST show as such, with its state, until it is done or has failed. A failure MUST show its reason. A request MUST go on when the editor or the page is closed. | agent |
| R-VIEW-145 | Texture upscaling MUST have a responsive UI with progress indicators. The Upscale dialog MUST show at once and MUST NOT freeze while it reads or sends. While it sends, its button MUST say so and MUST NOT be pressed twice. It MUST say that it may be closed and that the progress shows on the tile. Each open request's tile MUST show a progress bar and its stage: queued, the step of all steps, the planes done of all, encoding; and how long it has run. The tiles MUST follow the state without a reload. | operator; details agent |
| R-VIEW-146 | A failed request's tile MUST offer **Ask Again**, which asks for the same input, model and size with no dialog, and **Open Log**, which shows its log. | operator |
| R-VIEW-147 | Each variant tile MUST have a red trash icon that asks first, then removes the variant (R-HD-146). The trash MUST be disabled, and say why, for the variant picked and a baked variant. A variant a skin names MUST be deletable; the dialog MUST say that the skin uses the original after. In game and Original MUST have none. | operator |
| R-VIEW-148 | While Ctrl +. is held, every selected instance with skins MUST show the Original skin. On release, each MUST show its own skin again. The hold MUST change no skin choice, no scene and no bake. | operator |
| R-VIEW-149 | When an instance is highlighted by the mouse at a press, it MUST be the centre of that mouse interaction in place of the ground point under the pointer: a middle drag orbits around it, a left drag holds it under the pointer. With no instance highlighted, the ground point MUST be used. | operator |
| R-VIEW-150 | Every mouse camera movement (left grab, orbit, mouse-look, pan, wheel zoom) MUST be 60% of its former rate by default. The Ctrl slowdown of R-VIEW-143 MUST still apply on top. The share MUST be a stored setting. | operator; details agent |
| R-VIEW-154 | The mouse buttons, modifiers and keys of the view's actions, the double press that opens a unit, the camera drag rates, the inversion of orbit, pan and the wheel zoom, zoom to the pointer, and the drag thresholds MUST be one stored input map. With nothing stored it MUST act as the default input map. A controls window MUST list every binding and rate, MUST rebind by a press of the new binding, and MUST reset one binding or all. A rebound action MUST act on its new binding and MUST NOT act on the old one. The cancel key (Escape) during a unit move or turn MUST put the units back. The page losing the focus MUST end any drag. | operator; details agent |
| R-VIEW-122 | **Bake Skin** MUST bake the skin the instance shows for its owner in its dataset, after a confirmation. With Original chosen the button MUST be **Unbake Skin**. The badge of R-VIEW-114 MUST show which skin is baked. A preview MUST NOT bake. A bake MUST NOT change the skin choice of any instance. | operator |
| R-VIEW-123 | A refused bake MUST change nothing and say why. | agent |
| R-VIEW-151 | For a game whose texture service bakes nothing (R-HD-115), **Bake Skin** and **Unbake Skin** MUST be shown disabled, with the service's reason as their title. A bake route call for such a game MUST be refused with that reason and MUST change nothing. Every other control of this section MUST work as for any game with a texture service. | operator |
| R-VIEW-152 | StarCraft: Ghost MUST offer a texture service (REQ-HD-TEXTURES 3.11). Its instances MUST show their skins. Its texture window MUST keep the material facts of SPEC-VIEWER-GHOST 8. | operator |
| R-VIEW-107 | A game MAY mark a category as ground textures. Its records MUST be listed in the ground button's dialog only, with no gallery tab. Such a record, added, MUST become the ground and MUST NOT be placed. | operator |
| R-VIEW-108 | The ground MUST show the chosen ground texture tiled. "No ground texture" MUST be choosable. The grid of R-VIEW-61 MUST be drawn over it and stay switchable on its own. | agent |
| R-VIEW-124 | The ground texture chooser and the skybox model chooser MUST show a preview of each entry. | operator |
| R-VIEW-125 | A ground texture MUST offer a variant choice, **Upscale** and **Bake** per texture (R-HD-145). | operator |
| R-VIEW-110 | Adding an instance MUST NOT wait on a texture state. An instance MUST be added, drawn and usable while the texture service is slow, failing or absent. Its skin choice MAY appear later. | operator |
| R-VIEW-111 | The viewer MUST get a texture state by reading what the texture store holds. It MUST NOT run the texture tooling to show a state. A read of the states of one model's textures MUST be responsive, on a store read for the first time too. | operator |
| R-VIEW-112 | The viewer MUST take the original of a texture from the file the texture tooling names for it. The viewer and the tooling MUST NOT each decide which stored file an asset is. | operator |
| R-VIEW-101 | The texture window MUST open on a record, on an instance, or on a model file. It MUST list every texture that thing names, the original beside each of its variants, for comparison. It MUST NOT set a pick or a default. It MUST change a skin only as R-VIEW-130 says. | agent |
| R-VIEW-130 | In the texture window, each tile that shows a variant MUST have an **Include in preview** checkbox. Every checked tile MUST be shown in the picture beside the original, any number at once. The original's box MUST be checked and fixed. A change of the box MUST NOT pick. A click on a tile MUST pick it and check its box. For a thing with a texture owner, the picks MUST be saved only by **Save to Skin…** (R-VIEW-133); the dialog MUST say that the save changes no bake: a bake stays a separate act (R-VIEW-122). Without an owner there MUST be no Save to Skin. | operator |
| R-VIEW-163 | The gallery MUST offer a texture browser: a category that lists every texture file the dataset can serve, with a group filter (button icons, ui, terrain, other) and a search. Each row MUST show a thumbnail decoded from the file itself. A click MUST preview the texture. A double-click MUST open the texture window on that one file. A texture the state index does not hold MUST be shown bare there, with no states and no variants. The list MUST load when its category is first shown. At startup it MUST load nothing. A texture MUST be placeable as a sprite (R-VIEW-165). | operator; details agent |
| R-VIEW-164 | The gallery's categories MUST be chosen with one drop-down, for every game, in place of a row of tab buttons. Choosing a category MUST show its pane and hide the others. The chosen category MUST stay when a new dataset has it. A ground category MUST have no option (R-VIEW-107). | operator |
| R-VIEW-165 | A bare model file and a texture of the browser MUST be draggable into the view and placeable. A dragged row MUST show a preview on the ground under the pointer; a drop MUST place it there looking as the preview did. A texture MUST place as a camera-facing sprite of its file, alpha blended, standing on its ground point. A sprite with a flipbook grid MUST cycle its cells at the grid's rate; a whole image MUST hold still. A double-click on a model file MUST open the texture window on every texture its model names. | operator; details agent |
| R-VIEW-166 | Each row of the models list MUST show a thumbnail of the model, drawn in the page from its rest pose. The thumbnail MUST load when its row scrolls into view and MUST be cached for the pane's life. A model that cannot load MUST keep the empty box. | operator; details agent |
| R-VIEW-167 | A selected list row MUST be marked with a border traced on all four sides, or with no border; it MUST NOT show a border on only some sides. | operator |

## 4. Operator checks

Only a person can judge these:

- whether a variant looks better than its original, in the texture window,
  on a model and on the ground;
- whether the In game tile's background and the Include in preview boxes
  read well, and whether the skin
  choice, its icons, the bake badge, the Upscale dialog and tiles, the
  Bake Skin control, the dialogs, the tile outline and the info tooltip,
  the red of delete buttons, the skin choice's icon and arrow, the ground chooser and the skybox
  chooser read well and are easy to use;
- whether the previews and the quality colours read well;
- whether the users badge on a list thumbnail, its amber, the "named by"
  row and the shared-variant warnings of the dialogs read well
  (R-VIEW-160 to 162);
- whether the game tabs and the handles look right and are easy to hit;
- whether the scene list looks right and is easy to use;
- whether dragging the menu by its title, and stepping a drop-down or a
  number by the wheel, feel right (R-VIEW-138, R-VIEW-140);
- whether a model looks as it does in its game;
- animation, effects and colours as a picture.

## 5. Open points

| ID | Point |
| --- | --- |
| O-VIEW-1 | The rows marked "today" were written from the current code and its test titles. The operator has not reviewed them as requirements. Review individually. |
| O-VIEW-2 | R-VIEW-10 names the tests. They are converted last, so that they keep proving behaviour while the code under them moves. Confirmed by the operator: convert last, as planned. |
| O-VIEW-4 | R-VIEW-28, 45, 58, 59 and 65, and R-VIEW-53, 55, 56, 60, 61, 63 and 64, restate what the current page does. Their numbers and inputs are in section 16 of the specification. Review individually with O-VIEW-1. |
