# SPEC-VIEWER: Asset Viewer, Core and Interfaces

**Date:** 2026-11-24
**Status:** Built through step 7: two games (sc2, ghost) and two formats
(m3, nod) run through the extension points. Section 17 (textures) is built
and tested; 17.8 lists the passing runs. Not built: step 8 (tests converted
to TypeScript, the typed test object), kept last by O-VIEW-2. Section 12
gives the state of each requirement.
**Requirements:** [REQ-VIEWER](../requirements/REQ-VIEWER.md)
**Runs:** [RUNS-VIEWER](RUNS-VIEWER.md).

Game specifications: [SPEC-VIEWER-SC2](SPEC-VIEWER-SC2.md),
[SPEC-VIEWER-GHOST](SPEC-VIEWER-GHOST.md).

This document names no game rule. Names and types of every interface are
in the code files each section names. This document states duties and
rules. A normative rule lives once, in the requirement it cites (R-...);
this spec states only how the code meets it and cites the id, it does not
restate the rule (F56, operator 2026-11-29).

## 1. Principle

- Core knows games and formats only as interfaces (R-VIEW-1, R-VIEW-4).
- A game is two modules, page and server, each registered in one line
  (R-VIEW-2).
- A format is one module. A game lists the formats it uses (R-VIEW-3).
- The server describes a game's gallery as data. The page builds the
  gallery from it (R-VIEW-25).
- The game's page module holds only what data cannot say: how a record
  becomes an instance (R-VIEW-44).
- Features see instances through one interface and ask for capabilities
  (R-VIEW-5, R-VIEW-6).

## 2. Labels

- **[verified]**: a Playwright test passed in a run named in section 12.
- **[today]**: the code does it and the named test files passed in a full
  run of section 13. No one has checked that they assert every clause.
- **[plan]**: not in the code.
- **[operator]**: only a person can judge it.

## 3. Layers

All under `webviewer/src/`.

| Layer | Side | Holds |
| --- | --- | --- |
| `shared` | both | ids and messages |
| `page/core` | page | render host, scene, camera, events, store, status, registries |
| `page/features` | page | one folder per feature |
| `page/ui` | page | components, drawers, game tabs, gallery, instances panel |
| `formats/<id>` | page | one format |
| `games/<id>` | both | one game: `page`, `server`, `shared` |
| `server/core` | server | HTTP, routes, static files, game registry |
| `tools` | Node | surveys, fixtures, the build |

Import rule, checked in every test run (section 9):

- `shared` imports nothing of the viewer. `core` imports `shared`.
- `features` and `ui` import `core` and `shared`. `features` may import
  `ui`, never the reverse.
- `formats/<id>` imports `core` and `shared`.
- `games/<id>` imports `core`, `shared` and the formats it lists, never
  another game (R-VIEW-7).
- `core`, `features` and `ui` never import a game or a format.
- Only `page/main.ts` and `server/main.ts` import games.
- Page code and server code never import each other. Neither do a game's
  `page` and `server`; both may import its `shared`.
- `tools` may import `shared`, formats, a game's `shared` and `server`,
  `server/core` and the renderer library, never page code.
- The renderer library is imported only by `page/core`, formats and
  `tools`.
- An import that leaves `src/` is refused, except the renderer library and
  the packages of `package.json`.

## 4. Source layout

Besides `src/`, under `webviewer/`:

| Path | Holds |
| --- | --- |
| `public/` | the HTML, style sheets, shaders, and the page bundle |
| `tests/` | Playwright tests |
| `scripts/` | shell entry points |
| `ref/`, `patches/` | the renderer library's repo and its commits as files (section 9) |
| `build/` | bundles; outside git |

Adding a game adds `src/games/<id>/` and one line in each `main.ts`.

## 5. Shared types

`src/shared/`. Both sides compile against them (R-VIEW-11).

| Type | Holds |
| --- | --- |
| ids | game, dataset, category, format: the id rule of section 8 |
| game info | id, label, tab text, available, the reason when not, whether it has a texture service. |
| dataset info | id, label, built-in, the signature loaded, the signature of its sources now, whether they differ |
| category info | id, tab label, noun, filters, whether "add all" is offered. The page's game plugin says whether its records are ground textures. |
| filter info | query parameter, label, buttons or select, values with labels |
| page | total and items |
| record summary | id, name, the grey line under it, icon, placeable, the word for it when not |
| record detail | the summary, game, dataset, category, servable model files (one per variant), picture, the game's own data. A ground record: its colour file and its normal map, as the texture service names them. |
| backdrop | id, name, game, dataset, file |
| asset kind | model, texture, animation, material |
| error | the error text and context fields |

## 6. Page interfaces

`src/page/core/plugin.ts` and `context.ts`.

### 6.1 Model and instance

Every format's model and instance offer these. Features use nothing else.

| Of | Offers |
| --- | --- |
| model | its format; culling sphere; rest-pose box; whether it has geometry; the parts not drawn (R-VIEW-81); the texture references it names; a new instance |
| instance | its model; its sequences with lengths; place, turn, scale; a sequence to play, looped or held at its end, and a time scale; the playhead and whether it passed the end; show and hide; attach to and detach from a scene; whether the last frame drew it; mouse-over brightness; solid parts only; a draw alone for the outline; a draw in one flat colour for the pick |

- Sequences are on the instance. Two items may share a model file and
  differ in animations, when a game keeps animations outside it (6.4).
- m3: an adapter closes the gaps to the library's classes. The library is
  not changed for them. The adapter keeps the library object as `m3`.

### 6.2 Capabilities

Optional. A missing one means the instance cannot do it (R-VIEW-6).

| Capability | Does | m3 | nod |
| --- | --- | --- | --- |
| `teamColor` | each team's colour (the list the shaders use); set by index | 14 colours (`M3_TEAM_COLORS`, patch 0059) | no |
| `tint` | set a colour or none | the vertex colour | no |
| `textureOverride` | lists slots, each with its in-model path and its own texture's longest side; puts another texture into a slot or takes it out; counts the slots that hold another | one slot per active layer that names a texture file | no |
| `edges` | draws the triangle edges as lines in one flat colour; returns the lines drawn. `triangles` counts the element list's triangles; `drawTriangles` draws runs of them, each in a flat colour with alpha (16.13) | yes (patches 0056, 0058) | yes |

- An item without `teamColor` has no team control.
- An instance row's remove button is the trash icon (`ui/icons.ts`
  `TRASH`), as on the landmarks and the scenes.
- `edges` draws each edge once, with the format's own vertex shader, so
  the lines follow the pose. The caller sets depth and blend state.
- A new capability is a new optional member and the feature that uses it.
  Existing formats are not edited.

### 6.3 Format module

| Member | Duty |
| --- | --- |
| id, extensions | |
| handlers | the renderer library's model and texture readers |
| `adopt` | the library's loaded resource as this format's model, or nothing |
| `parse`, optional | the bytes of a model file as the object its handler takes |
| `attachClips`, optional | give an instance animations kept outside its model file; returns the clips left out, each with its reason |
| `capabilities` | those of an instance |
| `postPasses`, optional | draws after the scene, each with an id and a switch |
| `inspect`, optional | what only the format knows, for `state()` |
| `probes`, optional | inspection for tests |

- The library picks a handler by a file's bytes, never by its name. A
  format without a magic number gives `parse`: core picks the format by
  the file's extension, parses, and hands the result to the library.
- Core loads every model through one call and keeps one model per game,
  dataset signature and file.
- Core asks each format to adopt a loaded file. The first that does owns
  it. None: the load fails.
- A format refuses what it cannot read, naming the file, the record and
  the version (R-VIEW-82). The load fails with that message. A failed
  fetch gives "cannot load <file>".
- Clips for a format without `attachClips` are a failure, reported. A
  clip that fails is left out and named; the others are kept. The rest
  animation waits for the clips.
- Core sums what the post passes drew per frame. A test turns a pass off
  by its id.
- Probes are reached as `scobaeditor.probe(format, name, ...)`. An unknown
  format or name is an error that names it.
- The `sprite` format (R-VIEW-165, `formats/sprite`) places a texture as a
  camera-facing quad. It registers no reader: it adopts the DDS texture the
  m3 format's DDS handler loaded, and its shaders load when its first model
  is made. The quad is alpha blended and stands on its ground point. A
  flipbook grid (cols x rows cells at fps) cycles the cells; a 1x1 grid
  holds the whole image. Its capabilities are empty (no team colour, tint,
  texture override or edges). `probe('sprite', 'setGrid', id, cols, rows,
  fps)` sets the grid; `probe('sprite', 'sprite', id)` reads it, the cell
  and the playhead. The pipeline stores no flipbook grid for a browse
  texture, so a placed texture is a whole image until a grid is set.

### 6.4 Game plugin

| Member | Duty |
| --- | --- |
| id, formats | |
| categories | each category's route name and noun. The noun names the row's data attribute, the drag type and the item's key in `state()`. |
| `checkRecord` | checks what the server sent, field by field |
| `describe` | the lines of the preview card |
| `place` | how a record becomes an instance |
| `placeFile` | how a bare file becomes one |
| `playRate` | the speed of one animation of an item |
| `restSequence` | the animation an instance starts with, or none |
| backdrop word | what a backdrop record is called |

A placement holds: the model file; the variant and how many there are;
scale; height; angle; tint; pick, which chooses inside data ranges;
whether it becomes the backdrop; clips; radius, for the grid glow and the
room in a row; hit radius; whether the team control shows; icon.

- Core applies a placement. It does not read a record's data.
- No variant wished: a random one, the map editor's rule. A wished variant
  the record lacks is refused, on an add, a dataset swap and the variant
  select: "<id> has no variation N (it has M)".
- An instance's sequences are those of its model file, then the clips.
- The server resolves asset paths. The page has no resolver.

### 6.5 Scene item

`core/types.ts`. An item holds: id; game; dataset; its source, a category
and record or a bare file; placement; model; instance; capabilities;
place, angle, scale; sequence; one-shot; team; skin; the largest
texture side it shows; options.

- Options are checked by the game. An unknown key refuses the item, with
  its name; the item is not added. Neither game has options of its own.
- `team` and the skin are item fields instead of game options: the team
  colour is a format capability, the skin core's (17.4). The scene
  document keeps the skin as the option `skin`. A `team` other than a
  whole number, or a skin other than a name, refuses the item.
- A team or an animation the model does not have refuses the item, with
  the number; neither is replaced.
- A scene document keeps them all in the item's options.

### 6.6 Features

A feature has an id and an install that takes the context. The context
gives: games, render host, scene, selection, camera, status, store,
events, the API client, UI, the texture window, the skins, and the
test API builder.

- A feature takes what it needs from the context. There is no page object
  and no shared untyped state (R-VIEW-12).
- Features talk through events and services. A feature never imports
  another feature.
- Row controls and menu entries are added through the UI service, each
  with a test of the item. A capability control tests for the capability.
- `main.ts` builds the services in order. Then each game installs and
  gives its parts. Then each feature installs.
- Features: `dataset-reload`, `controls`, `landmarks`, `add-all`, `drag`,
  `sky`, `pick`, `select`, `playback`, `clipboard`, `inspect`, `scenes`,
  `edges`, `skins`, `edits`.
- A game's parts: its glow class, its facts, its options check, the
  texture service's name of a texture an instance names (absent: no
  service), and what a double-click on an item or a record opens.
- A game or feature adds test members through the test API builder. They
  make `window.scobaeditor` and `window.SCOBAEdit`. A member given twice
  throws.

Events (`core/bus.ts`): item added, removed, swapped, changed; scene
edited; selection, game, dataset, view, landmarks, camera changed; frame;
scene drawn, after which a listener may draw over the scene with its
depth; startup and flush, which collect work. A listener that throws is
reported. The others still run.

## 7. Server interface

`src/server/core/backend.ts`. A backend answers in values and throws for a
reply other than a success. It never sees a request, except in its
extensions.

| Member | Duty |
| --- | --- |
| id, label, tab text, default dataset | |
| datasets | list them with their problems; say whether one exists; reload one |
| categories, summary | of a dataset. The summary is the game's own counts. |
| list, record | one page of a category; one record. Either may answer later (a promise). |
| file, asset, icon | a file on disk or nothing: a raw file by its servable path, a reference a model uses, an icon |
| backdrops | one page |
| extensions | routes below `/api/<game>/x/` |
| textures | the texture service (section 17). Absent: the game has none. |

- A game whose data is not on the machine is listed as not available,
  with the reason. The server starts without it (R-VIEW-8).
- Only the icon names a dataset's index lists are served.
- Core's own settings: `PORT` (4517; tests use 4518) and `HOST`
  (`127.0.0.1`). Every other setting is a game's.

## 8. Protocol

Replies are JSON unless a file is served.

| Method and route | Reply |
| --- | --- |
| `GET /api/health` | each game's id and whether it is available; `photocraft` (SPEC-PHOTOCRAFT 7) |
| `GET /api/games` | the default game and every game's info |
| `GET /api/<game>/datasets` | default, datasets, problems |
| `POST /api/<game>/datasets/<id>/reload` | the dataset's info |
| `GET /api/<game>/categories?dataset=` | category infos |
| `GET /api/<game>/summary?dataset=` | the game's counts |
| `GET /api/<game>/records/<category>?dataset=&q=&offset=&limit=&<filter>=` | a page of record summaries |
| `GET /api/<game>/record/<category>?dataset=&id=` | a record detail |
| `GET /api/<game>/file?dataset=&path=&v=` | the file |
| `GET /api/<game>/asset?dataset=&kind=&ref=&v=` | the file, or JSON for a material |
| `GET /api/<game>/icon/<name>?dataset=` | the image |
| `GET /api/<game>/backdrops?q=&offset=&limit=` | a page of backdrops |
| `any /api/<game>/x/<name>` | the game's own |
| `GET /api/<game>/textures?dataset=&asset=` | texture states (17.2) |
| `POST /api/<game>/textures/judge?dataset=` | has the named assets judged; their states (17.2) |
| `POST /api/<game>/textures/request?dataset=` | queues an asset, an input, a model and a `factor`; or a `size` a factor gives now (Ask Again of a known id); one of the two. The request's state |
| `GET /api/<game>/textures/owner?dataset=&owner=` | an owner's state (17.2); null when the index holds no such owner with textures |
| `POST /api/<game>/textures/skin?dataset=` | a skin change of 4.8 of SPEC-HD-TEXTURES; the owner's state |
| `POST /api/<game>/textures/bake?dataset=` | bakes an owner's skin, or a terrain texture's variant; the state |
| `POST /api/<game>/textures/unbake?dataset=` | removes a bake; the state |
| `POST /api/<game>/textures/remove?dataset=` | removes one variant of an asset (R-HD-146); the texture's state |
| `GET /api/<game>/textures/log?dataset=&asset=&recipe=` | the log of an open or failed request, as text; 404 when the state has no such request |
| `GET /api/<game>/textures/file?dataset=&asset=&variant=&v=` | a variant's file |
| `any /api/<game>/textures/edit…` | the edit sessions (SPEC-PHOTOCRAFT 7) |
| `GET /photocraft/<file>` | a file of the PhotoCraft editor site (SPEC-PHOTOCRAFT 7) |
| `GET /texture-viewer.html`, `/vendor/texview.js` | the texture window's page and its script |

- `dataset` is required wherever it appears.
- `limit` is 1 to 500, 60 when absent. `offset` is 0 when absent.
- `v` is the dataset's signature. It only makes the URL change on a
  reload.
- An extension gets the rest of the path and answers 404 for what it does
  not have.
- Errors: 400 a missing or bad parameter; 404 an unknown game, dataset,
  category, record, file or asset kind the game lacks; 405 a wrong method;
  503 an unavailable game; 500 anything else.
- The route is matched on the raw URL, so an encoded `..` reaches no
  route.
- The id rule: `^[a-z0-9][a-z0-9_-]{0,39}$`.

## 9. Build and code rules

- TypeScript in strict mode, with `noUncheckedIndexedAccess` and
  `noImplicitOverride` (R-VIEW-10). Node 24.11.1, compiler 7.0.2.
- No `any`. No cast that hides a type error. No file over the line limit.
- `src/tools/build.ts` bundles the page into `public/vendor/renderer.js`
  and the server into `build/server.js`, with esbuild.
- When the page bundle does not load, a few lines in `index.html` show the
  failure and name the file.
- `scripts/tool.sh <name>` bundles and runs `src/tools/<name>.ts`.
- `scripts/typecheck.sh` runs the compiler on three settings files (Node
  code, page code, the library) and then the import rule of section 3. It
  runs first in `scripts/test.sh`. An error ends the run (R-VIEW-13).
- Python and shell tools stay as they are.

The renderer library, `mdx-m3-viewer`, is viewer code (operator
2026-11-23):

- It is bundled from its source in `ref/`. There is no global renderer
  object.
- A change to it is a commit in the ref repo and a file in `patches/`, 59
  today. The build refuses a ref repo with uncommitted changes and writes
  the patches from the commits. The commit hooks do not see the ref repo.
- Only the code we bundle is type-checked, under the library's own flags.
  It does not pass `noUncheckedIndexedAccess` (O-VSPEC-1).
- Our code reads the library's declaration files. `core/events.d.ts`
  declares the part of the `events` package the page uses. A file named
  `events.ts` would hide it, so the bus is `bus.ts`.

## 10. Page layout and saved state

### 10.1 Panels

- `#side` is the left column: `#gallery` on top, `#instances` below, each
  half the window height.
- `#game-tabs`: one button per game, stacked, vertical text, at the top of
  the gallery's right edge (R-VIEW-20). The chosen tab is bold.
- `#gallery-handle` and `#instances-handle` sit at the bottom of each
  panel's right edge (R-VIEW-24).
- With the gallery closed, its tabs and handle stay clickable at the
  window edge. A tab click opens the gallery on that game (R-VIEW-23).
- The tab of an unavailable game is disabled. Its title is the
  reason (R-VIEW-27).
- Inside the gallery: the dataset select, one category drop-down
  (`#category-select`, R-VIEW-164) for every game, and one pane per
  category built from its filters. Choosing an option shows that pane and
  hides the others; a ground category has no option (R-VIEW-107).

### 10.2 Scene documents

`src/shared/scene.ts` holds the document type and its check. The page and
an exported file use the same ones (R-VIEW-70).

| Field | Rule |
| --- | --- |
| format, version | `viewer-scene`, 1 |
| id | `s-` then 1 to 40 of a-z and 0-9; unique in the database |
| name | 1 to 80 characters, trimmed |
| created, modified | ISO 8601 UTC |
| items | at most 20000 |

| Item field | Rule |
| --- | --- |
| game, dataset | ids |
| source | a category, a record and a variant or none; or a file |
| x, y, rot | finite; rot in degrees |
| scale | finite, above 0 |
| sequence | an integer, -1 or more |
| pick | 0 to 1 |
| options | the game's own item values |

- The check returns the document or names the first fault by its path. A
  document that fails is not read in part. An unknown field is a fault
  (R-VIEW-71).
- A later version adds a migration from the one before.
- An item whose game, category or record the server lacks is reported and
  not added. The others are added (R-VIEW-80).
- Store: IndexedDB database `viewer`, object store `scenes`, one record
  per scene.
- At startup every record is checked. One that fails is listed as refused,
  with its reason, and can only be deleted (R-VIEW-77).
- The scene to open is the stored id. A stored id that names no scene, or
  a refused one, stops the start with the refused-settings panel (10.3,
  R-VIEW-73). Nothing stored: the newest good scene opens. With none, an
  empty "scene 1" is made.
- Every change writes the document. Writes run one after another. While a
  scene's items are being added, one write follows at the end.
- The scene list is in the view tools: open, rename, delete after a
  question, new, export, import (R-VIEW-75). Export downloads the document
  as stored. An import is checked, given a new id and a free name, stored
  and opened. A refused import changes nothing and says why (R-VIEW-76).
- The page never writes a scene into its address. An address with a `#`
  part is refused with a message and cleared (R-VIEW-74).

### 10.3 Settings

`core/settings.ts` holds every key, its parser and its default. Keys, all
under `viewer.`:

| Key | Holds | Nothing stored |
| --- | --- | --- |
| `camera` | yaw, pitch, distance, target | the origin from the south: yaw -pi/2, pitch 0.5, distance 9, target (0, 0, 0.8) |
| `drawers` | which drawers are open | both open |
| `game` | the chosen game (R-VIEW-22) | the server's default game |
| `dataset.<game>` | the chosen dataset of a game | the game's default dataset |
| `view` | the grid switch, the backdrop and the ground texture (17.7) | grid on, no backdrop, no ground texture |
| `landmarks` | the landmarks and the chosen one | none but the origin, none chosen |
| `scene` | the id of the open scene | the newest scene, else a new one |
| `mouse.sensitivity` | the share of every mouse camera movement and wheel step, 0.05 to 4 (R-VIEW-150) | 0.6 |
| `input` | the changed part of the input map: `mouse`, `keys` and `rates`, each of only the actions or rates changed (16.3, R-VIEW-154) | every binding and rate as in 16.3 and 16.6 |
| `edits.offered` | by edit session, the rendered planes whose transfer was offered (SPEC-PHOTOCRAFT 9.3) | none offered |

- Each key has one parser. An object must have exactly its keys: a
  missing or an unknown key is refused. A backdrop and a ground texture
  name their game and dataset. The chosen landmark is the origin (0) or
  one of the list.
- Before the page starts, `main.ts` checks every stored `viewer.*` key
  (`refusedSettings`). A key the page does not know, text other than
  JSON, and a value its parser refuses are refused.
- At start the game, dataset and scene choices are checked against what
  exists: a game the server cannot open, a dataset the game does not
  list, a scene that is missing or fails its check. These are refused
  the same way (`SettingsRefused`).
- A refusal stops the start (R-VIEW-73). Nothing is put in place of the
  refused value, and `ready` stays unset. The panel `#settings-refused`
  (`core/refusals.ts`) lists one row per key: the key, the stored text
  and the reason. "Clear refused settings"
  (`#settings-refused-clear`) removes exactly those keys and reloads.
  Every other key is kept.
- A read gives the stored value, or the declared default when nothing
  is stored. The camera and the landmarks tell which (`cameraStart`,
  `landmarkState().start`: `stored` or `default`).
- A write is checked by the same parser first. A module cannot store
  what it could not read back.
- The server's default game that cannot open is an error instead of a
  refusal: it names no stored key.
- Only a choice is stored as the game. The startup pick is not.
- The camera, the grid, the backdrop and the landmarks are global instead of per
  scene.

## 11. Tests

- Runner: Playwright, through `scripts/test.sh`. A program decides pass or
  fail. A picture never does.
- **A full run needs the operator's permission** (operator 2026-11-23).
  Since 2026-11-24: targeted spec files only.
- Two projects (`playwright.config.mjs`):
  - `unit` (`tests/unit/`, `make viewer-test`): no browser. The tools'
    own checks; page and game logic bundled for Node by esbuild
    (`tests/unit/source.mjs`); the server's routes asked directly.
  - `e2e` (`tests/e2e/`, `make viewer-test-e2e`): the page in a browser.
  - `ARGS=<filter>` runs only the spec files that match.
  - `@slow` tests run only with `make viewer-test-all`.
- Where a test goes: logic that needs no DOM, storage or WebGL when it is
  called is a unit test. A rule (a setting's check, the scene document
  check, the zoom, the add-all layout, the list names) is tested there, every
  case. An e2e test shows only that the page wires the rule in: one case,
  and the negative.
- One test per stored thing and reload: the scene store
  (`scenes.spec`, every field and item kind), the view settings
  (`landmarks-store.spec`). No other test reloads to check what was
  kept.
- Every problem fails the test unless the test names it (`tests/fixtures.mjs`, the `page` fixture).
  Every e2e test fails on any of these, unless the test names it with
  `allowErrors(pattern)`:
  - an uncaught page error;
  - a console error, or any `viewer:` / `scobaeditor:` report;
  - a reply of 400 or more, or a request with no reply (not an abort);
  - an error line in the worker server's log.
  An allowance that matches nothing fails the test too.
  `clean-load.spec` loads real units (among them the ones that failed on
  the dev service on 2026-11-25) and a doodad with no allowance. Its
  negative case answers textures with 500 and requires the fixture to
  record it.
- The texture pipeline flows have one e2e test each (operator
  2026-11-25): Save to Skin (`texture-save-apply`, picks-only after the
  re-bake revert of 2026-11-29), the owner Upscale
  (`texture-variants`), Bake (`texture-bake`), the texture window
  (`texture-window`), the ground picker (`ground-texture`). Their rules
  are unit tests (`texture-service-api`, `skin-choices`).
- The e2e browser renders WebGL on the GPU (`playwright.config.mjs`;
  `gpu.spec` fails on a software renderer). The workers' browsers start
  one at a time, and each must link a WebGL program before its tests run
  (`tests/fixtures.mjs`, the `browser` fixture). Four starting at once
  sometimes gave one page a lost context (runs e2e17, e2e18, e2e21,
  e2e23).
- Isolation (11.1): each worker has its own server, texture store,
  datasets folder and texture launch logs (`TEXTURE_LOGS`, beside the
  server's log; `tests/fixtures.mjs`). Global setup
  (`tests/global-setup.mjs`) makes the base store's state index once;
  each worker copies it. A server refuses a port that already answers: a
  killed run can leave one there.
- No fixed sleep and no wall-clock bound: a test waits for frames, idle or
  a state. A time a test measures depends on the load of the run, so no
  millisecond bound is tested. R-VIEW-111 asks for a responsive read, with
  no number (the agent's 250 ms was deleted 2026-11-29, O-VIEW-6).
- Tests use the page's test object and the DOM (R-VIEW-14).
- Contract tests run once per available game: every route of section 8
  answers in its shape, and a record is previewed, added, selected, moved,
  copied, pasted, stored and removed (`contract.spec`).
- Two implementations (R-VIEW-91): the contract tests pass for two games,
  the instance tests for two formats.
- Mixed scene: instances of two games are selected, moved and copied
  together (`ghost-mix.spec`).
- Game not available: its tab is disabled with the reason and the other
  game still passes (`ghost-unavailable.spec`).
- Known to fail under machine load: `pick-pixel.spec` `@slow` (timeout),
  `particle-motion.spec`. `fresnel.spec` compares two frames with a small
  tolerance (operator 2026-11-23).
- Each game specification lists its own tests.

## 12. Requirement state

Nothing is [verified]. [today] rows passed in run `full102` or an earlier
full run of section 13.

| R-VIEW | State | Where |
| --- | --- | --- |
| 1 | [today] | `core-names.spec`: core code holds no game id and no game file extension. Comments still do. The test objects are `scobaeditor` and `SCOBAEdit`; the spec allows no name. |
| 2, 3 | [plan] | Not shown: the second game and format came with core edits. |
| 4, 7 | [today] | the import rule; `import-rule.spec` |
| 5, 26 | [today] | `contract.spec`, `ghost-mix.spec` |
| 6, 21 | [today] | `ghost-mix.spec` |
| 8, 27 | [today] | `ghost-unavailable.spec`, `game-tabs.spec` |
| 9 | [today] | `local.env`, `.gitignore` |
| 10, 11 | [plan] | The page, the server and `src/tools` are TypeScript. The surveys under `tools/` and the tests are not. |
| 12 | [today] | Typed services, no page object. No test asserts the clause. |
| 13 | [today] | `typecheck.spec` |
| 14 | [plan] | Tests still read item internals. |
| 20, 22 to 24 | [today] | `game-tabs.spec`, `side.spec` |
| 25 | [today] | `units-ui.spec`, `doodads-ui.spec`, `datasets-ui.spec` |
| 28, 51, 64 | [today] | `side.spec` |
| 30 to 33 | [today] | `datasets-ui.spec`, `datasets-api.spec` |
| 34 | [today] | `datasets-change.spec` (unit: the server sees the change and reloads). The page's question, Yes and No: not tested (removed 2026-11-25) |
| 40, 41 | [today] | `units-ui.spec`, `doodads-ui.spec`, `paged-list.spec` |
| 42 | [today] | `drag-preview.spec`, `units-ui.spec`, `doodads-ui.spec` |
| 43 | [today] | `add-all.spec` (unit and e2e), `add-all-view.spec`, `landmarks.spec`, `skybox-units.spec` |
| 44 | [today] | `units-ui.spec`, `ghost-gallery.spec` |
| 45 | [today] | `skybox-units.spec` |
| 50 | [today] | `viewer.spec`, `instances.spec` |
| 52 | [today] | `pick-pixel.spec`, `cutout.spec` |
| 53 | [today] | `pick.spec`, `multi-select.spec`, `instances.spec` |
| 54 | [today] | `move.spec`, `clipboard.spec`, `pick.spec`, `multi-select.spec` |
| 55 | [today] | `clipboard.spec` |
| 56 | [today] | `pick.spec` |
| 57, 65, 80 | [today] | `viewer.spec` |
| 58 | [today] | `scene-focus.spec` |
| 59 | [today] | `clipboard.spec`, `multi-select.spec`, `texture-skins.spec` (Ctrl+L) |
| 60 | [today] | `camera.spec`, `zoom.spec` (unit and e2e), `viewer.spec` |
| 61 | [today] | `ground-sky.spec`, `grid-levels.spec` |
| 62 | [today] | `ground-sky.spec`, `skyboxes.spec` |
| 63 | [today] | `landmarks.spec`, `landmarks-store.spec` |
| 66 | [plan] | Implemented and unverified. `edges.spec`: 8 of 9 passed in one run; the ninth passed alone after a test fix. |
| 70 | [today] | `scenes.spec` |
| 71, 74 to 77 | [today] | `scenes.spec`, `scene-document.spec` (unit) |
| 72, 73 | [today] | `settings.spec` (unit), `landmarks-store.spec`, `side.spec`, `scenes.spec`, `game-tabs.spec` |
| 81 | [today] | `displacement.spec`, `particles.spec` |
| 82 | [today] | nod: `ghost-look.spec`, `ghost-anim.spec`. m3: not asserted. |
| 90 | [today] | for the [today] rows only |
| 91 | [today] | `contract.spec`. The capability part is `ghost-mix.spec`. |
| 92 | [today] | the game specifications |
| 93 | [today] | `AGENTS.md` |
| 100, 107, 108, 110 to 112 | [today] | 17.1, 17.2, 17.7; built and tested. 17.8 lists the passing runs (v4 to v10 of 2026-11-24, and the texture runs of 2026-11-26 and 2026-11-29). |
| 101, 113 to 137 | [today] | 17.3 to 17.7; built. 17.8 lists the passing texture runs of 2026-11-26 and 2026-11-29. R-VIEW-111's 250 ms deleted 2026-11-29; R-VIEW-115 now factor; R-VIEW-133/130 re-bake reverted 2026-11-29. The rows written from code await individual review (O-VIEW-1). |
| 163 | [today] | 17.9; built and tested 2026-12-13: `textures-api` (unit), `texture-browser` (e2e). Placement as a sprite added 2026-12-13 (R-VIEW-165). |
| 164 | [today] | 10.1, 16.8; built and tested 2026-12-13: `doodads-ui`, `texture-browser`, `contract` (e2e). |
| 165 | [today] | 6.3 (sprite), 16.8, 17.9; built and tested 2026-12-13: `texture-browser`, `models-place`, `units-ui` (e2e). The flipbook grid is set by probe; the pipeline stores none for a browse texture. |
| 166 | [today] | 16.8; built and tested 2026-12-13: `model-thumbnails` (e2e). |
| 167 | [today] | theme.css `.rows > li.selected`; the border traces all four sides. How it looks: operator check. |

## 13. Migration and runs

Steps 1 to 7 are done: tooling, typed page modules, the server core and
one backend, the protocol, scene documents, the interfaces, the generic
gallery and game tabs, the second game and format. Step 8 is open: tests
in TypeScript and the typed test object.

Full runs, every test, `@slow` too, are recorded in `RUNS-VIEWER.md`
(F55, operator 2026-11-29): one place per run record, cited here by name.
Since `full102` the full e2e runs are in `RUNS-HD-TEXTURES.md`. Run logs are
not kept in the repository; the step-by-step record is in this file's git
history.

## 14. Operator checks

- The look and the feel of the game tabs, the handles and the scene list.
- Whether the gallery of a game reads well.
- The edges of Ctrl+/: thin, green, no flicker on the surface they lie on,
  and whether 100 is a good range.
- The hovered triangle of R-VIEW-153: whether the glow and the glass
  shimmer look right, and whether the fade reads as 0.5 s.
- Section 17: whether a variant looks better than its original; the look
  of the texture window, the skin choice, the Upscale dialog, the skin
  editor, the quality colours, the ground and skybox previews.

## 15. Open points

| ID | Point |
| --- | --- |
| O-VSPEC-1 | Closed (operator 2026-11-29): keep the author's reading. The library is checked without `noUncheckedIndexedAccess`; the operator ruled only that it is viewer code. The library code we do not bundle is not checked. |
| O-VSPEC-2 | Closed (operator 2026-11-29): the commit hooks run on `.ts` files at every commit; seen on the build of 2026-11-29. |
| O-VSPEC-3 | Closed (operator 2026-11-29): keep deferred. A capability for a format's own effects (particles, lights) stays with probes and post passes until a second format needs it. |
| O-VSPEC-6 | Section 16 was written from the page code and the test titles. What no test asserts there is read from the code. Review individually with O-VIEW-1, after the code work of 2026-11-29. |
| O-VSPEC-7 | Closed (operator 2026-11-29): `held` follows the bake below (a unit showing its model's bake reads held when the package holds that file), and the In game tile names which owner and skin baked what it shows (`baker`). Done in code and tests: `view.owner_state(..., current_sha)` compares the serving bake's file hash, `statewriter._current_sha`, `OwnerState.baker`, the In-game tile "baked by <owner> · <skin>"; `test_view_owner` (10 tests). Was [agent] 2026-11-26: an owner's `held` was true only when the owner itself had a bake the package holds, so a unit showing a bake below read false and its tile wrongly said "not in the package yet". |
| O-VSPEC-8 | [closed] 2026-11-29, operator: a pick of the original must apply. While a bake stands in the owner's chain the picks count against what the game shows now (`applyBase`); that baseline stays. The auto re-bake on save and the Original save target added the same day were reverted (operator: keep R-HD-136 and R-PC-56); Save to Skin… sets picks only, a bake stays a separate act. 17.6.2. Was: [agent] 2026-11-26, the texture window on a unit whose model file is baked (`unit:Barracks`) showed no draft bar after a click on the tile the game shows: a pick was counted against the target Save to Skin… offers (`baseOf`, R-VIEW-133) instead of In game. |

## 16. Feature behaviour

What the page does. A number here is a constant of the code.

### 16.1 Status messages

- A message shows as a toast at the top centre of the free view (16.2).
- It stays 5 s, a failure 9 s. Messages in a row replace each other; each
  shows at least 0.1 s.
- A click on the toast opens the message log. The log holds every message
  in order, with its time and a failure mark (R-VIEW-64).

### 16.2 Drawers

- The gallery and the instances panel are drawers. A handle slides its
  drawer out and back. The choice is stored.
- A closed drawer takes no mouse and no keys (R-VIEW-28).
- The free view is the window without the open drawers. The toast and the
  camera framing centre on it.
- An instance behind an open drawer is not under the mouse.

### 16.3 Mouse

| Input | Does |
| --- | --- |
| Left drag | pulls the map; at sensitivity 1 the ground point under the pointer stays under it |
| Ctrl + left, held, with a selection | turns the selected instances to face the pointer |
| Alt + left drag on an instance | moves it, and the whole selection when it is selected |
| Alt + left drag off an instance | draws the select rectangle |
| Middle drag | orbits around the ground point under the pointer, 0.004 rad per pixel; from the sky, around the camera target |
| Alt + middle drag | turns the view around the eye |
| Ctrl held during a left, middle or right camera drag | a quarter of the movement (the rate `preciseShare` 0.25, 16.3.1), read on every move (R-VIEW-143). A left grab with Ctrl moves the ground a quarter of the sensitivity share of the pointer's way, without a jump when Ctrl is pressed or released. Ctrl + left with a selection still turns the units (above) |
| Right drag | pans, 0.0006 x the camera distance per pixel |
| Wheel | zooms, gliding over a few frames; less per notch near the ground; a quarter with Ctrl; distance at most 2000. Down moves away, along the view line; the map can turn the direction and zoom to the pointer (16.3.1) |
| Left click | selects |
| Right click on an instance | opens its animation menu |
| Double-click on a record or an instance | the game's own. On an instance in the view it is the action `open` of the map (16.3.1); on a row it is the browser's |

The eye never goes under the ground.

The rates above are at sensitivity 1. Every camera drag (left grab,
middle orbit, Alt + middle look, right pan) and every wheel step is
scaled by the stored setting `mouse.sensitivity`, 0.6 when none is
stored (10.3, R-VIEW-150). A left grab then moves the map that share of
the ground the pointer crossed. Ctrl's quarter comes on top. It is read
at each press and each wheel step. A unit move, a turn to face the
pointer and the select rectangle follow the pointer exactly and are not
scaled. The controls window (16.3.1) changes it.

With an instance under the mouse (the one with the hover outline) at the
press, that instance is the centre in place of the ground point
(R-VIEW-149). Its centre is the middle of its rest-pose vertex box
(`restBox` in `core/geometry.ts`), the point a row focus aims at. The
culling sphere is not used: it holds every animation and puts the centre
far above a unit. A middle drag orbits around it. A left drag
holds the level plane through it, so the instance stays under the pointer.
A slow left drag takes the plane point again where it becomes a drag
(R-VIEW-142); a Ctrl left drag moves that plane a quarter of the way.
With no instance under the mouse, the ground point as above. The wheel
takes no instance under the mouse: it zooms along the view line, or, with
`zoomToPointer`, to the ground point under the pointer (16.3.1).

A press on the view is a click until it becomes a drag (R-VIEW-142). It
becomes a drag at the first pointer move that is either:

- at least 2 pixels from the press point (`dragSlop`) and at least
  150 ms after the press (`dragHoldMs`): a slow drag; or
- at least 12 pixels from the press point (`fastSlop`), at any time: a
  fast drag. A fast flick is never missed.

The rule is in `core/press.ts`; the three numbers are rates of the input map (16.3.1). Until then nothing moves: no camera,
no instance, no rectangle. A press released before that is a click: left
selects, right opens the menu, two quick presses of the button of `open`
(left) are a double press.
A slow drag holds what is under the pointer when it starts: the ground
point for a grab, the pointer's offset from the instance for a move. The
move that starts it moves nothing, so nothing jumps or snaps. A fast drag
acts from the press point, so it does not lose its quick travel. The select rectangle
still starts at the press point. One rule for the left, middle and right
button, in `features/controls`, `features/pick` and `features/select`.
Ctrl + left with a selection is a hold instead of a drag: it turns the units
from the press on.

The cancel key (Escape) during a unit move or turn puts every unit it
changed back where it was at the press, and ends the drag; the scene is
not edited. It acts with any modifiers held, since the drag holds its own. The page losing the focus ends any drag as a release does.

#### 16.3.1 The input map

The buttons, modifiers and keys in 16.3 and 16.6, the rates (0.004,
0.0006, the quarter, the precision modifier Ctrl) and the three drag
numbers are the defaults of one input map, `core/input.ts` (R-VIEW-154).
Inversions of orbit left and right, orbit up and down, pan and the wheel
zoom are in it too, and zoom to the pointer; all are off when nothing is
stored. The stored setting `viewer.input` (10.3) holds what was changed;
the rest is the default. Each press, each key and each wheel event reads
it.

- Actions: press actions move, rect, face, grab, look, orbit, pan; click
  actions select, addSelect, menu; the double press action open; key
  actions remove, copy, cut, paste, loop, playPause, edges, original,
  cancel.
- A mouse binding is a button and modifiers. It matches when its button
  is pressed and its modifiers are held; others may be held. Of the
  matching press actions the one with the most modifiers wins, then the
  first in the list. Move needs an instance under the pointer, rect needs
  none, face needs a selection. A press that is face is no click.
- A key binding is a code, the character it types, and modifiers. Ctrl,
  Alt and Meta must be exactly the binding's; Meta also meets a Ctrl.
  By the code, Shift must be exact. By the typed character, Shift must be
  exact for a letter and is free for a sign.
- The double press that opens what a game shows is the action `open`:
  left, no modifiers, when nothing is stored. It is the release of the
  press the browser counts as the second of two (`MouseEvent.detail` 2),
  on the button and modifiers of `open`. The double-click time and
  distance are the browser's, on any of the three buttons
  (`features/pick`, `input.opens`).
- The small gear button at the bottom right of the view opens the
  controls window above it; a second click closes it. Its body scrolls,
  so every row is reachable at any window size. Labels, headings and
  button names start with a capital; a binding reads like "Alt+Middle". It lists
  every action with its binding, then the rates and the mouse
  sensitivity. A click on a binding listens. The next press of a mouse
  button on that binding, with its modifiers, or the next key, is the new
  binding. Escape while listening for a mouse binding stops listening.
  **default** on a row puts back that binding. **reset all** clears
  `viewer.input`. A rate out of its range is not written; the status line
  says the range.
- The wheel has two flags in the rates, read at each wheel event
  (`core/zoom.ts`). `invertZoom`: the wheel the other way round.
  `zoomToPointer`: the ground point under the pointer stays under it; the
  target, on the ground, moves towards that point by the share the
  distance changes. With the pointer on the sky, or a view line that does
  not meet the ground, the zoom is along the view line as above. The
  steps, the glide and the height floor are the same with either flag.

### 16.4 Pick and selection

- The instance under the mouse is the one whose solid surface is drawn at
  that pixel (R-VIEW-52).
- Under the mouse it is drawn brighter, with a feathered green glow around
  its outline.
- A click selects it. A click on the ground clears. Shift + click adds or
  takes out. A drag does not select.
- Every selected instance gets a ring and stays brighter, without the
  glow.
- A click on a row name selects the same way. Ctrl + click also points the
  camera at the instance.
- The rectangle selects every instance whose foot, middle or top is
  inside. With shift it adds. An empty one clears. It shows only once
  the press is a drag (16.3); before that it is a click.
- The selection survives a new instance. A removed instance leaves it.

### 16.5 Animation menu

- A right click on an instance opens a menu of its animations. It stays
  open until Escape or a click elsewhere.
- Its title line moves it: a left drag on the title moves the menu with
  the pointer (R-VIEW-138). The title has the move cursor. At least 80
  pixels of the title stay on the page, as for a floating window. The
  drag is `ui/components/drag.ts`, the same as the floating windows'
  (R-VIEW-141). A press on the title does not count as a click outside.
- Choosing one plays it once. Then the instance goes back to its looping
  one.
- With the menu's "loop" box checked, the chosen one becomes the looping
  one.
- Capability controls and a game's own entries stand in the same menu.

### 16.6 Keys

| Key | Does |
| --- | --- |
| Delete | removes the selected instances |
| Ctrl+C, Ctrl+X, Ctrl+V | copy, cut, paste |
| Ctrl+L | switches the menu's "loop" choice, with a selection |
| Ctrl+E | holds the animations of the selected instances at their frame, or lets them run on (16.6.1, R-VIEW-159) |
| Ctrl+/ | switches the edges of the selected instances (16.13) |
| Ctrl+. held | the selected instances with skins show Original while it is held (R-VIEW-148). The release of "." or Ctrl, or the page losing the focus, ends it. Their skin choice stays; the scene is not edited. The instances held are those selected at the press |
| Escape | closes the open menu, dialog or floating window; during a unit move or turn, cancels it (16.3) |
| Up, Down | on a focused drop-down or number input: the choice before or after, the number one step down or up (16.14) |

- Every key in this table but Escape's closing and Up, Down is a default
  of the input map (16.3.1) and can be rebound.
- No key acts on the scene while a text field has the keys (R-VIEW-59).
- A Ctrl key the viewer owns never reaches the browser, wherever the keys
  are.
- A game adds its own keys through the UI service.

#### 16.6.1 Play and pause

The key is the input map's `playPause` (16.3.1): Ctrl+E when nothing is
stored (`features/playback`, R-VIEW-159). The keyboard's media play/pause
key is not used: the browser takes it before the page.

- A paused item has `paused` true and its instance's time scale 0. Its
  frame stays. `scene.setPaused` sets both; played again, the time scale
  is the game's rate of the animation it shows.
- The selection acts as one. While any selected instance plays, the key
  pauses them all. With all of them paused, it plays them all.
- A paused one-shot (16.5) stays a one-shot and does not end while held.
- An animation started after ends the pause: a choice in the menu,
  restart, a swap of the item's model.
- With nothing selected the key pauses nothing; the status line says
  "Ctrl+E: select an instance first". A text field keeps the key. Else
  the page takes it (`preventDefault`), with or without a selection, so
  the browser's own Ctrl+E does not act. A key held down counts once.
- The status line says "paused N instance(s)" or "playing N instance(s)".
- The pause is not in the scene document and not in a copy.
- The state has `paused` per item; `rate` is 0 while paused.

### 16.7 Clipboard

- The clipboard is kept in the page. It is separate from the system clipboard.
- A copy keeps what defines the item: game, dataset, record or file,
  variant, scale, angle, animation, pick, options.
- A paste keeps the shape of the group. Its centre goes under the pointer,
  or where it was copied from when the pointer is off the view. The copies
  become the selection.

### 16.8 Gallery

- A list loads a page at a time as it is scrolled. A new search starts at
  the first page. The total is shown. A hidden list loads its first page
  only, and the next once it is shown and scrolled.
- A category may be `loadsWhenShown`: its first page loads when its tab
  is first shown. At startup it loads nothing (the texture browser,
  17.9: a page of large files).
- A click on a row shows the preview with "add to scene". A double-click
  opens what the game shows for the record. A record the server marks not
  placeable has no "add to scene" in its preview and its row is not
  draggable (an SC2 skybox unit). A texture of the browser is placeable as
  a sprite (R-VIEW-165, 17.9).
- A `files` category lists model file paths. A click adds the file; a
  double-click opens its textures (the game's `openFile`); a drag places
  the file with a preview (`dragPreview.kind` is `file`). Each row shows a
  thumbnail of the model drawn offscreen from its rest pose
  (core/render/thumbnail.ts, R-VIEW-166), lazily when the row scrolls into
  view, cached for the pane's life; a model that cannot load keeps the
  empty box.
- A row's icon box is the record's icon, or, when the record names a
  `texture` file, a thumbnail decoded from that file in the page
  (core/previews.ts), with the file's alpha applied: a texture whose shape
  lives in its alpha keeps that shape. The preview card's picture is the
  same. The decoded pictures are freed when the pane is rebuilt.
- A drag shows the record's (or file's) model on the ground under the
  pointer. Above the horizon there is no ground: no preview, and a drop
  places nothing and says why.
- A drop places what the preview showed: the same variant and angle.
- A backdrop record has no preview. Added or dropped, it becomes the
  backdrop.
- "Add all" asks first, with the count, and names what it leaves out.
  Declined, it changes nothing.
- It reads the list 500 at a time and loads 6 models at once.
- It lays the new instances out by size, without overlap, next to those
  already there. Then the camera frames them and a landmark is saved,
  named after the filters.

### 16.9 View tools

- Landmarks: "origin" is always there and cannot be deleted. The pin asks
  for a name and saves the view as it was when the pin was pressed: the
  target, yaw, pitch and distance, each as the camera holds it, with no
  rounding. During a zoom glide the distance is the one the glide ends
  at. Going to it sets exactly those values and stops a glide
  (R-VIEW-144). The trash asks, then deletes. The wheel
  over the landmark button, or Up and Down on it, goes to the landmark
  before or after (16.14). The scene button steps the same way through
  the scenes.
- Grid: hexagonal, on at first. Its cell size follows the zoom, so it
  shows at every distance. It glows under the pointer and around every
  instance. A game may give an item another glow class. It needs the GL
  extension `OES_standard_derivatives`.
- Backdrop: chosen in a dialog, drawn behind everything.
- Ground texture: 17.7.
- The canvas follows the window size.

### 16.10 Datasets in the page

- The page asks for the datasets every 3 s.
- A dataset that changed raises a question. Yes reloads the data and the
  page. No hides it until the files change again (R-VIEW-34).
- Every asset URL carries the dataset's signature.
- An instance row has a dataset select (R-VIEW-32).

### 16.11 Frame

Order: clear; the backdrop and its post passes; depth clear; the grid; the
scene; the post passes; the edges; the outline of the instance under the
mouse. One step of animation time is at most 100 ms.

### 16.12 Components

Paged list, dialog, picker dialog, confirm dialog, toast, drop-down,
floating window, title drag (`drag.ts`), stepper (`stepper.ts`, 16.14):
`page/ui/components/`.

### 16.13 Edges

`features/edges` (R-VIEW-66).

- Ctrl+/ switches the edges of the selected instances that have the
  `edges` capability. All go the same way: off when the one selected last
  shows them.
- The status line names the count, or says why nothing happened.
- The lines are 1 pixel, colour (0.2, 1.0, 0.3), drawn after the post
  passes with the depth test on and depth write off. The depth range is
  pulled to `[0, 1 - 5e-5]`, so a line wins over the surface it lies on.
  What is hidden is not drawn.
- An instance farther than 100 from the eye draws no edges. It keeps the
  choice.
- The key works in every game tab, on an instance of any game.
- A press on the view takes the focus from a field or button
  (`core/host.ts`). The canvas takes no focus itself, so without this a
  search box clicked before keeps Ctrl+/ and the other page keys.
- The hovered triangle (R-VIEW-153, `core/render/triangleglow.ts`). Each
  frame, on the instance under the mouse, when it shows edges and is in
  range, the triangle drawn at the mouse pixel is found. The `edges`
  capability's `drawTriangles` draws runs of triangles in flat colours
  with the format's own vertex shader. A triangle's number is its first
  element index / 3. A one-pixel buffer with depth is read twice: runs of
  √N triangles, then the triangles of the run found.
- That triangle glows: colour (0.35, 0.9, 0.45), added at strength 0.55,
  over its surface with the lines' depth pull. Its glow also marks the
  stencil buffer (the canvas is made with one). A full-screen glass pass
  (`shaders/glass.frag`: two sweeping bands, a fine ripple, a faint
  rainbow tint, added) is drawn inside that mark only.
- A triangle the mouse left fades: its strength falls from 0.55 to 0 in
  a straight line over 500 ms, then it is dropped. It does not shimmer.
  One the mouse comes back to stops fading. Edges switched off drop the
  item's hover and fades at once.
- The glows are drawn before the lines, so the lines stay on top.
- Tests read `state().edges.hover`, `fading`, `glow`, `shimmer`,
  `stencil`, and `scobaeditor.edgesCovers(item, triangle, x, y)`: whether
  that triangle alone covers the page pixel.
- The choice is not in the scene document and not in a copy.
- Tests read `scobaeditor.state().edges` and `scobaeditor.edgePixels()`.

### 16.14 Stepping drop-downs and number inputs

One component, `ui/components/stepper.ts`, gives every drop-down and
number input of the page the same steps (R-VIEW-140, R-VIEW-141).

- The wheel over the control steps it, without a focus: away from the
  user (deltaY < 0) is the choice before, or the number one step up;
  toward the user the choice after, or one step down. The page does not
  scroll then. One wheel event is one step.
- Up and Down step it while it has the focus. Up is the choice before
  or one step up.
- A step stops at the first and the last choice. It skips a disabled
  choice. A number input steps by its `step` and keeps to its `min` and
  `max`.
- A step fires the control's `input` and `change` events, so it does
  what a choice by hand does. A step that does not move fires none.
- Three kinds use it:
  - a native `<select>`: the instance rows (animation, variation,
    dataset), the dataset of the view tools, the gallery filters, the
    upscale dialog (input, model, factor), the ground variant, the Save to
    Skin target;
  - a number input: the instance rows' position, facing and scale;
  - a list drop-down (`ui/components/dropdown.ts`): the skin list, the
    scene list, the landmarks and the team of an instance row
    (`ui/components/swatchpicker.ts`: each entry and the button show a
    colour box in the team's shader colour before its name; open, its list
    sits on the page body under the button, or above it with no room
    below, so the drawer does not cut it off). A step chooses the entry before or
    after the chosen one: it opens that scene or goes to that landmark.
- A native select opens and closes as the browser does.

## 17. Textures

R-VIEW-100, 101, 107, 108, 110 to 125, 151, 152; their state is in section 12.
Both games offer the service: SC2 (SPEC-VIEWER-SC2 8.2) and Ghost
(SPEC-VIEWER-GHOST 8). How a
variant is made, kept, put in a skin and baked is
[SPEC-HD-TEXTURES](SPEC-HD-TEXTURES.md). Its words are used here. Status:
17.1 and 17.2 reading are built and were tested. Skins, the dialog, the
editor, bake and previews are built, and their specs (17.8) have not
passed yet.

### 17.1 Parts

| Part | Where | Holds |
| --- | --- | --- |
| Shared types | `src/shared/textures.ts` | 17.2, the routes as the page builds them |
| Routes | `server/core/textureroutes.ts` | the texture routes of section 8, over a game's texture service |
| Service over the pipeline | `server/core/textures.ts` | runs `scripts/hd_textures.py` only to change something (below). A game registers it in one line. |
| Index reader | `server/core/textureindex.ts` | reads the pipeline's state index (below) |
| Owner of a record | the game's server module | which owner a record or an instance is (SPEC-VIEWER-SC2 8.2) |
| Owner of an instance | the game's page part `textureOwner` | the owner id of an item, or none |
| Texture window | `page/core/texturewindow.ts`, the page `texture-viewer.html` with `page/texview` | 17.3; compare, pick, Save to Skin… |
| Texture browser | SC2: `games/sc2/server/textures.ts`, the gallery's `textures` category; the pane's decoded thumbnails are core's (16.8) | 17.9; every servable DDS file, in groups |
| Skins of an instance | `page/core/skins.ts`, the instance menu in `features/pick/menu.ts` | 17.4 |
| Upscale dialog | `features/skins/upscale.ts`, its choices in `features/skins/choices.ts` | 17.5 |
| Skin dialogs | `features/skins/actions.ts`; edit opens the texture window (`features/skins/index.ts`) | 17.6, 17.6.2 |
| Tiles of a texture | `page/core/tiles.ts`, their look in `public/theme.css` | 17.6.1, both windows |
| Icons | `page/ui/icons.ts` | the pencil, trash and skin icons |
| Previews | `page/core/previews.ts` | a small picture decoded in the page from a file |
| Ground and skybox | `page/core/render/ground.ts`, `page/core/sky.ts`, `features/sky`, its ground row in `features/sky/groundrow.ts` | 17.7 |
| Texture editing | `server/core/photocraft.ts`, `editroutes.ts`, `textureedits.ts`; `page/core/editorwindow.ts`, `features/edits`, `page/texview/edits.ts` | SPEC-PHOTOCRAFT 7 and 9 |

- A game without a texture service gets no control of this section, and
  its texture routes answer 404 (R-VIEW-100).
- A state, a listing, an owner, a variant's file and an original's place
  are read from the state index in the texture store (SPEC-HD-TEXTURES
  4.9), with the statements of `sql/texture-index/`, read once when the
  service starts. The file is opened read-only for each read, with a busy wait of
  200 ms. A read that cannot be made in that time fails and says so. The
  service keeps nothing between reads and runs no pipeline code to answer
  one (R-VIEW-111).
- Built only when missing or out of date (operator 2026-11-25,
  2026-11-26). At start the server indexes a dataset the state index does
  not hold yet, or whose head names other pipeline code. The head's
  `code` is the hash of every `.py` under `scripts/hdtex/` and every file
  under `sql/texture-index/` (`view.py` `code`); the server reads that same
  hash from the pipeline at its start (`hd_textures.py code`, `textures.ts`
  `pipelineCode`, D41: the rule lives in one language). So a change of
  the pipeline needs no step of a person. Only the start compares it: a
  head that a newer pipeline wrote while the server runs is served. A
  dataset of this code is not synced at start; a reload of the dataset
  syncs it. The game storage's file list is kept in
  `$WEBVIEWER_CACHE/storage-listing.txt`, made when missing; delete it
  after a game update. The tests' base store is kept between runs; delete
  `$TEXTURE_STORE` (the test one) to build it again.
- The reader is Node's own `node:sqlite`. Node 24.11.1 marks it
  experimental and says so once in the log at start.
- A change made past the viewer (the CLI, a map build) shows on the next
  read.
- The service applies one rule of its own, the reader's rule of
  SPEC-HD-TEXTURES 4.9: a request whose process is gone shows as failed,
  and its variant may be asked for again.
- The service runs these pipeline commands, each as a process:

| Command | When |
| --- | --- |
| `index` | the server starts; a dataset is reloaded. One at a time per dataset. |
| `index --asset` | the judge route; a request for a texture not judged yet |
| `upscaler` | before a request. It names the worker's command; the service starts the worker when none runs. |
| `request` | the request route. It outlives the server (R-VIEW-121). |
| `skin` | the skin route. `skin upscale --defer` writes the skin and starts no request; the service then starts one `request` per texture it names, side by side, each outliving the server, and answers once the index shows each. Each such `request` carries `--owner` and `--skin` of the skin the upscale made: the pipeline puts a texture's input back in that skin when the variant made misses a limit without the accepted mark (R-HD-162, SPEC-HD-TEXTURES 4.6). The owner's state is written by that request, after the reply. |
| `bake`, `unbake` | their routes |
| `edit` | the edit routes (SPEC-PHOTOCRAFT 10): `open` and `discard` waited for; `check` started and not waited for; `transfer` outlives the server |

- At start, a dataset the index never held is indexed before the server
  listens. A dataset it holds is indexed while the server serves.
- A failed `index` is logged. The states stay as the index holds them.
- A request, and each request of a skin upscale, answers once the index shows it or its variant, at most 30 s
  after its process started. What the index held of that variant before,
  an attempt that failed or a stale variant, does not count.
- A variant made and fresh, with no open request of its recipe, is not
  asked for again: such a request writes nothing the index would show, so
  the wait ran out after 30 s and the skin upscale reported it failed
  (`ghost-upscale`, 2026-11-26).
- The server follows the variant's `remake` (SPEC-HD-TEXTURES
  4.7, 4.9): the id that serves a request of it. It waits for that id or
  a request of its recipe, and skips the request when that id is made,
  serves itself and is not asked for. A variant the index does not hold
  is its own `remake`. The server works no revision out itself
  (`texture-service-api.spec.mjs`, 2026-11-26).
- The launch output of the worker and the requests (`worker.log`,
  `worker.out`, `requests.out`, `transfers.out`) goes to
  `$TEXTURE_LOGS/<game>` when it is set, else to `textures/` below the
  game's cache. A test server sets its own (`tests/fixtures.mjs`), so a
  test run never writes into the operator's folder.
- An index of another schema is an error on every read. The pipeline
  rebuilds it on its next write.

### 17.2 States

What the server says of one texture:

| Field | Meaning |
| --- | --- |
| asset, kind, users | from the pipeline's description |
| judged | the pipeline has read its role and size. Not judged: `reason` and `models` are empty. |
| reason | why it cannot be upscaled, or none |
| colour | whether it has a colour plane |
| variants | per variant: id, input, models per plane, size, file hash, numbers each with bound, band (`ok`, `near`, `problem`; `none` on a user-made variant) and info text; stale; accepted; whether it is user-made (`edited`); its reference |
| models | per model: whether a request may ask for it, else why |
| factors | per model and factor (2, 4): the size it gives, at most `maxSide`, and why it cannot be asked for, or empty |
| requests | those not done, by recipe: `state`, `reason`, `step`, `steps`, `planes`, `done` (planes whose job is done in this step), `variant` (the id it was asked as; empty for the transfer of an edit), `since` (its start, seconds since 1970; null when not known). The log's path stays on the server: the log route serves it |
| bake | for a terrain texture: the baked variant, and whether the package holds its file |
| namedBy | each owner of the dataset whose bake or skin names a variant of it other than `original`: `{owner, skin, variant, baked}`; `baked` true for the bake, false for a skin. Sorted by owner, bake first (R-HD-156) |

What the server says of one owner:

| Field | Meaning |
| --- | --- |
| owner, title, layer | from the index |
| below | the owners below it, each with its bake |
| textures | its textures' assets; their states come by the textures route |
| skins | per stored skin: name and the variant per asset (`{name, textures}`). New Skin N ones are skins like any (SPEC-HD-TEXTURES 4.6) |
| next | the name the next skin made without one gets (`New Skin N`); the page shows it and works out none |
| shows | per asset, what the owner shows now: its bake, else the nearest bake below, else the original. The In game tile of both windows reads it (17.6.1) |
| bake | the baked skin's name and map, or none; whether the package holds it |
| held | the package holds the bake the owner shows (its own or one below) as it is: the map matches and the packaged files' hashes match the variant files now (R-HD-160, B19). Added 2026-11-29. |
| packaged | whether the package holds the bake the owner shows (its own or one below, O-VSPEC-7). The In game tile's amber line reads it with `held` (17.6.1, R-VIEW-131). Added 2026-11-29. |
| baker | the owner and skin whose bake the owner shows (`{owner, skin}`); null: no bake. The In game tile names it (O-VSPEC-7). Added 2026-11-29. |

- With the states come the factors, `maxSide`, the models and the limits
  with their bands and info texts, and `bake`: why the dataset's game
  bakes nothing, or empty (R-HD-115). The page reads `bake` from every
  head it gets, the owner route's too. A head without `bake` was written
  by an older pipeline: the server counts that dataset as not indexed,
  indexes it again at its start, and answers its states 503 until then.
- `maxSide` is the server's setting `TEXTURE_MAX_SIDE` (1024, 2048 or
  4096; unset, 4096; another value stops the server at its start). The
  server passes it to the pipeline. A head written with another `maxSide`
  is not current either: at its start the server runs `index --states`,
  which writes the head and the states again without listing files. If
  that fails, it logs why; there is no second run (R-HD-123).
- An index run that ends with a head the server would not serve (no
  `bake`, another `maxSide`, another code) is a failed run: the server
  logs it with the head's values. A test server that logs a failed start
  run does not start (tests/fixtures.mjs `startServer`), so no spec meets
  a 503 from a stale head.
- "Held by the package" is decided by the file: the package record names
  it, and the file at the recorded place has the recorded hash.
- A refused request, skin change or bake is a 400 with the pipeline's
  reason. Nothing changes (R-VIEW-123).
- The pipeline judges a texture when it has a variant or is asked for by
  name. Judging is a change: it reads the role and size and writes the
  index. The judge route asks for a list of textures by name, runs that
  change, and answers with their states. A name that is no texture of the
  dataset is refused. Showing a state (the states route, the window's
  listing) reads the index only and runs no tooling (R-VIEW-111, B15).
- A read of the states of one model's textures is responsive, on a store
  read for the first time too (R-VIEW-111; the agent's 250 ms was deleted
  2026-11-29, O-VIEW-6).
- An original is served by the asset route. For a texture it is the file
  the index's origin table names for the asset in that dataset
  (R-VIEW-112, R-VIEW-33). The viewer does not decide the original itself:
  an asset the table does not hold is reported as unknown instead of guessed from
  the game's listing (B16, 2026-11-29).

### 17.3 Texture window

One window for every game, a floating window with the texture page in its
frame. The page is viewer code. It compares; it changes a skin only by
**Save to Skin…** (R-VIEW-101, R-VIEW-130, R-VIEW-133).

- Its title is "textures · <name>". Opened on an instance with a texture
  owner (a double-click, or the skin list's edit icon), it adds the skin
  the instance shows: "textures · Battlecruiser · Original".
- It first opens right of the open panels, below the view tools, 1100 x
  760 px, or smaller where the page is smaller (operator 2026-11-25: "make
  the default size of the textures / skin viewer a bit larger"; was 900 x
  620). A move or a resize after that is kept while the page is open.
- It opens on a record, an instance or a model file, by a double-click.
  Without a rule of the game's own, the textures are those the model
  names.
- The list has one entry per texture and plane: a small picture, the size,
  and state badges. Chips filter by kind and plane; a search by name.
- Users badge (R-VIEW-160, `.users-badge`): on the bottom right of the
  thumbnail, the number of `users` (the model files that read the
  texture; SC2 and Ghost alike) when it is 2 or more. Its title: "read by
  <n> model files", then one file per line. Amber (`.shared-bake`) when a
  `namedBy` entry is a bake of another owner than the window's
  (R-VIEW-161); the title then adds "baked by <m> other owners" ("1 other
  owner"), one owner per line. Without a state: no badge. Units and
  doodads are not counted (operator 2026-11-26: model files only).
  A window on no owner takes every bake as another's.
  `[agent]` One model file reads it and another owner bakes it (a unit
  over its model file's bake): the badge has no count; it reads "baked",
  amber, with the bakers in its title. R-VIEW-160 gives such a texture no
  count; R-VIEW-161 asks that the row say who bakes it.
  `usersBadge` and `namedByLines` (`shared/textures.ts`) work both out
  from the state.
- Below the view: the details of the chosen texture (format, kind,
  "used by" with its count, "named by", why it cannot be upscaled, its
  bake, the game's facts), then its tiles (17.6.1, R-VIEW-132).
  "named by" lists `namedBy`, one line each: "<owner> · <skin> ·
  <variant>", the bakes first, marked "baked"; in a box like "used by"
  (R-VIEW-161). Without an entry the row is absent.
  "used by" lists one user per line in a box 72 px high (about 4.5 lines)
  that scrolls (R-VIEW-134). A game's fact (Ghost's `material <name>`)
  takes two lines: its name, then its value below, each the panel's full
  width (operator 2026-11-26). The other rows keep two columns.
- The view shows the original on the left and, beside it, every variant
  whose **Include in preview** box is checked, in tile order, parted by
  lines that can be dragged. Zoom, pan, 1:1, tile and fit. At first the
  variant picks are counted against is included (below).
- Each tile that shows a variant (In game, Original, each variant) has an
  **Include in preview** checkbox (R-VIEW-130). Checked, the variant is
  in the view; any number at once. The original's box is checked and
  disabled: it is always the left side. A change of a box picks nothing.
- A click on a tile picks it and checks its box. The picked tile has the
  blue outline; In game too when it is the same variant (R-VIEW-133).
- A pick is a change against the same baseline the dialog counts
  (`applyBase`, 17.6.2): while a bake stands in the owner's chain (its own
  or one below), what the game shows now (`shows`); else what the target
  **Save to Skin…** offers first names (`namedInto`). With nothing picked,
  the variant the baseline names has the outline and is in the view.
  Picking it drops the texture's pick. So the bar and the dialog count the
  same picks. Without an owner, the base is In game. (Ghost bakes nothing:
  In game is always Original, so a base of In game counted every variant
  of a skin as a change the dialog then did not find; operator
  2026-11-26. Aligned with `applyBase` 2026-11-29, C21.)
- When the instance's skin is set (`skin-set`), the window's title names
  the new skin and the page counts its picks against it.
- On an instance with skins, a line under the header (`#skin-line`) says
  "Skin: <name>" (`#skin-name`) with **Rename Skin…** (`#skin-rename`,
  R-VIEW-156). On Original the button is disabled; its title says
  "Original names nothing; pick or make a skin first". On a skin the
  owner does not have, the name reads "(missing)" in red and the button
  is disabled with the reason (R-VIEW-158). A click sends the page event
  `texture-rename`; the viewer asks in the dialog `skin-rename-dialog`: a
  name box (`#skin-rename-name`) filled with the name, and a line that
   says why the name is refused while it is (`renameRefusal`: the same
   name, `skinNameRefusal` of `shared/textures.ts`, taken ignoring case;
   its `SKIN_NAME` is the canonical pattern of `hdtex/core/skin_names.json`,
   which `skins.check_name` reads, D43).
  **Rename Skin** is disabled while it is. Answered, the skin route
  `rename` runs; the instances on the skin, the line and the title show
  the new name; the bake follows in the pipeline. A refusal shows in the
  window.
- **Upscale Texture** is the last tile (R-VIEW-129). It sends the page
  event `texture-upscale` with the game, dataset and asset; the viewer
  opens 17.5 on it.
- With a PhotoCraft install, each tile that shows a variant has an
  **Edit Texture** button, a list row of a texture with an edited
  session has the badge EDIT, and the bar has **Manage Edits…** while
  the dataset has a session (SPEC-PHOTOCRAFT 9.1, 9.5).
- When the thing has a texture owner (SC2: a unit, a doodad's actor, a
  bare model file; a ground texture has none), a bar above the tiles says
  "<n> textures picked" with **Save to Skin…** and **Revert Changes**,
  while there is a pick. A list row with a pick has the badge PICKED.
  **Save to Skin…** sends the page event `texture-save` with the game,
  dataset, owner, the picks and the instance the window was opened on, if
  any; the viewer asks in the dialog of 17.6.2. Saved, the picks are
  dropped. **Revert Changes** drops them; nothing else changes. Without an
  owner there is no bar.
- When a texture changes for its game and dataset (`textures-changed`),
  the window reads the states again.
- Every picture is decoded in the page from the file itself.
- It has no key of its own. Ctrl+L stays the viewer's inside it.
- On opening, it shows the states at once, then calls the judge route
  for the textures not judged and does not wait.
- While a shown texture has an open request, the states are asked for
  once a second.

### 17.4 Skins of an instance

The skin choice of an instance (R-VIEW-113).

- The instance's owner comes from the game. An instance without an owner
  with textures has no skin controls.
- The item's choice is a skin name. Absent means `original`. It is kept
  in the scene document as the option `skin`, and in a copy. It changes
  no other instance.
- `set` refuses a skin the owner does not have before it changes
  anything (`hasSkin`). Set, the item is on the chosen skin; a texture
  file that does not load is said as a failure.
- An item that names a skin its owner does not have (read from a scene,
  or its skin deleted elsewhere) is missing (R-VIEW-158): `missingSkin`
  in its state, no slot overridden, the model's own textures. The status
  line says once "<title>: skin "<name>" does not exist in <dataset>; it
  shows its own textures until another skin is chosen." The menu's
  button shows "<name> (missing)" in red; the list's first row is that
  name, red and disabled, its title the reason. Bake Skin, Upscale Skin,
  Add New Skin… and Rename Skin… are disabled with the reason. The scene
  keeps the name. Nothing chooses another skin for it.
- A delete in this page first sets every instance of the owner on that
  skin to Original, then changes the skin; a refused change sets them
  back.
- The menu row: the skin list, **Upscale Skin**, **Bake Skin**, and a
  badge (R-VIEW-114, 126). The list is a button: a skin icon, the chosen
  skin's label, and a down arrow (R-VIEW-137). A click opens its rows:
  - **Original** first, with no icon;
  - each skin of the owner, New Skin N ones too, with an edit icon and a
    red trash icon;
  - **Add New Skin…** last.
- The list is a list drop-down (`ui/components/dropdown.ts`). A click on
  its button opens it; a second click closes it. Choosing a skin keeps it
  open and marks the new choice (R-VIEW-139). The edit and trash icons
  and Add New Skin… close it: they open a window or a dialog. Escape or a
  click outside the menu closes the menu and the list. So does another
  window opening (`WINDOW_OPENED`, sent by `FloatingWindow.open`) and a
  press inside a window's frame (the page loses the focus to the frame)
  (R-VIEW-157). A press inside the menu keeps it. The wheel over
  the button, or Up and Down on it, chooses the skin before or after
  (16.14).
- A click on a row's label chooses the skin for the instance. The edit
  icon sets the instance to that skin, then opens the texture window
  (17.3) on the instance. The trash icon asks "Delete Skin"; answered,
  the instances on it show Original. The trash of the baked skin is
  disabled; its title says "baked: unbake it or bake another skin
  first". **Add New Skin…** asks nothing: it copies the skin the instance
  shows into the next New Skin N (skin route `copy` with no name), sets
  the instance to it and opens the texture window on the instance.
- The bake button says **Bake Skin**, or **Unbake Skin** while Original
  is chosen. Unbake Skin is disabled while the owner has no bake. A New
  Skin N bakes as any skin (R-VIEW-127).
- A game whose head names a bake reason (17.2, `bake`; SPEC-HD-TEXTURES
  6.5) shows **Bake Skin** and **Unbake Skin** disabled, the reason as
  their title (R-VIEW-151). The reason wins over every other block. The
  bake route of such a game answers 400 with the reason, from the
  pipeline, and nothing changes.
- The badge shows 🍞 and the baked skin's name. It is absent while the
  owner has no bake.
- **Bake Skin** asks to confirm, naming the owner, the skin and the
  dataset, then calls the bake route (R-VIEW-122). **Unbake Skin** asks
  "Remove the bake of <title> in <dataset>? It will show its original
  textures." A refusal shows its reason; nothing changes (R-VIEW-123).
- Dialog titles and buttons start with a capital letter and name what
  they act on: **Bake Skin**, **Unbake Skin**, **Delete Skin**,
  **Rename Skin**, **Save to Skin**, **Cancel** (R-VIEW-128). A button that deletes is red
  (R-VIEW-136).
- An instance shows its own textures at once. Adding it makes no call of
  the texture service and waits for none (R-VIEW-110). Its skin follows
  when the owner is in; `idle()` waits for it.
- A slot shows the variant the skin names, at its size. A texture the
  skin does not name shows its original. Original names nothing: every
  slot shows the original, whatever is baked (R-VIEW-127).
- A named variant with an open request: the slot shows the model's own
  texture until it is made (below). A named variant that is stale, has a
  problem not accepted, or is not made with no request: its slot shows
  the model's own texture, and the other slots show their variants. The
  status line says it once, as a failure, in plain words: "Nova, New
  Skin: novareduxfinal.dds keeps its original texture. Its upscale failed
  the seam check (6.41, limit 4.93): its edges would show as lines where
  it repeats." Each limit has its own plain meaning; a stale or unmade
  variant says so. The instance's state lists
  it in `unshown` while it holds. Setting such a skin is no refusal
  (operator 2026-11-26: one Nova texture with a seam problem threw on
  every reapply and left the skin's other five textures unshown). A skin
  the owner does not have is missing (above). A file that cannot be
  loaded is said as a failure.
- When a skin or a variant changes for its game and dataset, the skin is
  applied again to every instance that shows it.
- While an instance's skin names a variant with an open request, the
  states of those textures are read again once a second, and the skin
  applied again, until the variant is made or its request failed.
- What is baked shows on an instance only through a skin: the baked
  skin. No skin is offered for a bake (R-HD-136: a bake names the skin it
  was made from).

### 17.5 Upscale dialog

One dialog, opened from an instance (whole owner) or a texture (one
texture) (R-VIEW-115 to 117, 119).

| Choice | One texture | Whole owner |
| --- | --- | --- |
| Input | a select of its variants, `original` first | the skin shown now; each texture's input is its variant there |
| Model | `pbrify`, `fast`, `seedvr2`; those the state refuses are disabled, with the reason | all three; with `seedvr2` or `pbrify`, a line says how many data textures get `fast` |
| Factor | 2x, 4x, each labelled with the size it gives (`2x: 512`); those the state refuses are disabled, with the reason; a line says "At most N per side." | both; a line says how many textures cannot have it and keep their variant (each with its reason in the tooltip); "N textures get a request" (each with its size in the tooltip); "Each texture gets Fx its side, at most N." |

- The button is **Upscale Texture** on one texture, **Upscale Skin** on
  an owner. Submit on one texture calls the request
  route with the factor. Submit on an owner calls the skin route with
  `upscale`, the factor and no name; the pipeline makes the next New Skin
  N and answers it (`made`). The instance then shows it, and the status
  line says "<made> made (N requested, M kept)". The dialog says "The
  result goes to a new skin, <next>; rename it at will.", `next` from the
  owner's state. On a missing skin the dialog does not open; the button
  is disabled with the reason (R-VIEW-158). The skins
  made before do not change. When no texture would get a request, the button is
  disabled; the server refuses such an upscale too and stores no skin
  (R-HD-134).
- The dialog closes when the call answers. A refusal keeps it open with
  the reason.
- It opens at once (R-VIEW-145). While the texture is not judged yet, a
  line says "Reading what can be made…" and the choices fill in when the
  judge answers.
- While the call is out the button says **Requesting…**, is disabled, and
  has a running stripe. The × and Escape still close the dialog; the
  request goes on (R-VIEW-121). A refusal that answers after the close
  goes to the status line.
- A line under the choices says: "You can close this dialog. The progress
  shows on the texture's tile in the texture window."
- The dialog says nothing of other owners: a request changes no kept
  variant, so it changes nothing another owner shows (R-HD-158,
  SPEC-HD-TEXTURES 4.7).

### 17.6 Skin editing

There is no skin editor window (operator 2026-11-25: "delete the skin
viewer, re-use the texture viewer exactly"). A skin is edited in the
texture window (17.3): picks, then Save to Skin… (17.6.2), Revert
Changes, Upscale Texture (R-VIEW-118, 119). The skin list's edit icon and
Add New Skin… open it (17.4). Delete Skin is the skin list's trash icon.
**Rename Skin…** is in the texture window (17.3, R-VIEW-156). No save
asks for a name: a skin made without one is New Skin N (R-HD-137).

#### 17.6.1 Tiles of a texture

The texture window shows these tiles, in this order (R-VIEW-131,
R-VIEW-132):

- **In game**: the variant the owner shows now (`shows`: its bake, else
  the bake below, else the original). Without an owner (a ground
  texture), the texture's own bake, else the original. The second line is
  the size and "baked" or "not baked". It names no skin. When a bake is
   there and the package does not hold it as it is (owner `held` false, or
   texture `terrainPackage.held` false), an amber line says so. Two cases
  (operator 2026-11-29): the package holds a bake of the owner but not
  this one (`packaged` true, `held` false), the bake was made or changed
  outside the editor since the last build: "the baked texture was
  modified externally: not in the package yet: build the map"; the
  package holds none of it (`packaged` false): "not in the package yet:
  build the map". Its background is a dark green, set apart from the
  other tiles.
- Each tile that shows a variant starts with the **Include in preview**
  checkbox, above its preview (17.3, R-VIEW-130). A click on the box does not reach the tile.
- **Original**, then each variant: a preview, the id, the size, and the
  numbers, each coloured by band (R-VIEW-120). The variants are ordered
  by recipe name, then by size, smallest first (`shownOrder`): `pbrify@1024`
  before `pbrify@2048` (operator 2026-11-25: "always order the textures /
  variants in the preview by name and then by their side dimension"). The
  picture beside the original uses the same order. A stale or blocked variant
  has an amber title.
- The numbers of a user-made variant have no band and no colour
  (SPEC-PHOTOCRAFT 10).
- A tile with a number in the near or the problem band has an info mark
  "i" on the top right corner of its preview. It keeps the
  arrow cursor. On hover a tooltip says "Amber: near a limit. Red: misses
  a limit." and names each such limit, its number, its bound and what a
  miss looks like (R-VIEW-135).
- Each variant tile has a red trash icon at the bottom right of its
  preview (R-VIEW-147). A click asks first ("Delete Variant", red), then
  calls the remove route; a click on it picks nothing. It is disabled,
  with the reason as its tooltip, when the variant is picked now, the
  owner's bake or the texture's bake names it, an edit session is open on
  it, another variant is made from it, or a request of its recipe is
  open. A skin that names it does not disable it
  (operator 2026-11-26): the dialog says the skin uses the original for
  the texture after, and the pipeline makes it so. The pipeline refuses
  the rest (a skin or bake of another dataset, R-HD-146); the refusal
  shows in the window. In game and Original have no trash.
  The Delete Variant dialog lists each `namedBy` entry of the
  variant, of another owner than the window's, one per line, the bakes
  first: "<owner> · <skin>", with " (baked)" for a bake
  (`.variant-named`). The line above them gives their number. Without
  one it says "No other owner names it." (R-VIEW-162). It reads the
  texture's state when it opens. The list disables nothing; the pipeline
  still refuses a bake (R-HD-146).
- Each open request (R-VIEW-145): the recipe, a stage line and a bar.
  | State | Line | Bar |
  | --- | --- | --- |
  | `queued` | "Queued · step i of n" | empty, a moving stripe |
  | `upscaling` | "Upscaling · step i of n · planes d of p" | filled by steps and planes, a moving stripe |
  | `encoding` | "Encoding · step i of n" | filled to the step's end, a moving stripe |
  | `failed` | "Failed: reason" | red, full |
  The fill is `(i - 1 + d / p) / n` while upscaling and `i / n` while
  encoding. Under it, the time since the request started (`since`), as
  "1 min 05 s", counted each second. The window reads the states once a
  second while any request is not failed (17.3).
- A failed request has **Ask Again** and **Open Log** (R-VIEW-146). Ask
  Again calls the request route with the request's own variant (`variant`:
  input, model, size), with no dialog; the button says "Asking…" while the
  call is out. A request with no `variant` (the transfer of an edit) has
  no Ask Again. The model it sends is the step's model without
  its revision (`pbrify` of `pbrify~2@512`); the pipeline picks the id
  that serves it (`skin-choices.spec.mjs`, 2026-11-26; the button itself
  is not tested with a revision). Open Log opens the log route in a new tab. A request tile
  cannot be clicked.
- Last, **Upscale Texture**, as large as a preview tile (R-VIEW-129).

#### 17.6.2 Save to Skin dialog

One dialog for both windows (R-VIEW-133).

- The target is one of two radio choices (`SaveInto` of
  `shared/textures.ts`):
  - **New skin: <next>** (`#skin-save-new`): `next` is the name the
    owner's state says the pipeline gives (SPEC-HD-TEXTURES 4.9). The page
    works out no name.
  - **Existing skin** (`#skin-save-existing`) with a select of the
    owner's skin names (`#skin-save-skin`), and nothing else. Disabled
    when the owner has none.
  - There is no Original target: Original cannot be changed (R-HD-132).
    The Original save target and the auto re-bake added 2026-11-29 were
    reverted the same day (operator: keep R-HD-136 and R-PC-56).
- First (`firstSaveInto`): the instance's skin when the owner has it and
  it differs from Original; else the new skin.
- What a pick changes against (`applyBase`): while a bake stands in the
  owner's chain (its own or one below), what the game shows now
  (`shows`), for the window's bar and the dialog alike; else what the
  target names (`namedInto`). So a click on Original while the game shows
  a bake is a change, and the bar shows it (O-VSPEC-8, closed
  2026-11-29).
- One line per pick: the texture, the variant it changes from, and the
  pick. A pick the baseline names already says "no change". A new skin
  is made from Original, so it names the original (`namedInto`).
- "<title> (<owner>) in <dataset>." Then: "The save changes no bake. A
  bake stays a separate act (Bake Skin); the game shows the change after
  you bake the target and build." "<next> will be made from Original; the
  textures not picked show their original." for the new skin; the save
  makes it (skin route `copy` of Original, no name), takes the name the
  route answers (`made`), then sets the picks. "This instance will show
  <target>." for an instance; else "No instance changes its skin."
- **Save to Skin** is disabled while no line is a change. It calls the
  skin route `set` once per change, in order (a pick of `original` clears
  the skin's entry), then sets the instance's skin to the target. It calls
  no bake or unbake route. A refusal stops there and shows its reason in
  the window. **Cancel** changes nothing.

### 17.7 Ground texture and skybox

- A ground category lists ground textures, each row with a preview and a
  state badge (R-VIEW-107, R-VIEW-124). Its records are not placeable.
- It has no gallery tab: the ground button below is the one place to
  choose a ground texture (operator 2026-11-25).
- Such a record, added, becomes the ground.
- The ground is held with the grid and the backdrop: stored and global.
- The view tools get a ground button beside the grid button. Its dialog
  lists the ground records of the gallery's game and dataset, "none"
  first, each with a preview. The chosen one has a variant select,
  **Upscale**, **Bake** and a badge (R-VIEW-125). The button says
  **Unbake** while the select shows the bake. The badge shows 🍞 and the
  baked variant. It is hidden when the texture has no bake.
- The texture is drawn on the ground, repeated by world position, under
  the grid. One repeat is 8 world units, for every game (SPEC-VIEWER-SC2
  O-SC2-4). It fades out to the ground's rim and is drawn with the grid
  off too. The grid switch is unchanged (R-VIEW-108).
- It is the chosen variant of the record's colour file; none chosen, its
  terrain bake; no bake, its original. A chosen or baked variant that
  cannot be shown is reported as a failure and no ground is drawn.
- Only the colour is drawn. The ground is not lit.
- The skybox chooser shows a preview of each model: its colour texture,
  else a rendered picture of the model.
- The buttons are there only for a gallery game with a texture service
  and a ground category.

### 17.8 Tests

Each with a negative case. The base test store is built only when
missing and kept between runs: its state index and the game's index of
its model files (17.1). No test writes to it; each worker copies it.
The runner enlarges by pixel repeat (`HDTEX_RUNNER=repeat`): no test
enlarges on a GPU.

| Area | Proves | Negative | Spec |
| --- | --- | --- | --- |
| Routes | the page and its script are served | the pick, default and chain routes: 404 | `texture-service-api` (unit) |
| Start | the server lists every dataset in a state index that was missing | a name that is no texture is unknown | `texture-service-api` (unit) |
| State read | the states of one model's textures are read from the index, the same each time (the 250 ms bound is not tested, section 11) | no read fails beside eight writers | `texture-service`, `texture-service-api` (unit) |
| Judge | the route has a texture judged | an unknown name: 400 | `texture-service-api` (unit) |
| Instance add | the instance is added and usable while states stall or fail | no skin controls until the owner is in | `texture-service` |
| Gone request | a killed request shows as failed and may be asked again | while it runs it shows no failure | `texture-service-api` (unit) |
| Request | input, model and factor give the variant; it is listed | `seedvr2` on a data texture: 400, nothing queued; 3x, a size no factor gives, a body with factor and size: 400 | `texture-service-api` (unit) |
| Largest side | `TEXTURE_MAX_SIDE=1024`: the head says 1024; every factor's size is at most it; the states are written again at the start without a whole index | a size past it: 400, nothing queued; an owner upscale that asks for nothing: 400, no skin stored, the dialog's button disabled | `texture-max-side` (e2e, its own server) |
| Dialog | the disabled models and factors match the state, each factor with its size; submit queues | `pbrify` and `seedvr2` on a data texture cannot be chosen; a factor no texture can have asks for nothing | `skin-choices` (unit); the owner dialog in `texture-variants`. The texture card's dialog in the page: not tested (removed 2026-11-25) |
| Owner upscale | New Skin 1 names a variant of every texture at 2x of its side; each is made; the instance shows each one on a slot of its model without a reload; the status line counts requested and kept; beside New Skin 1 the next makes New Skin 2 | data textures with `pbrify`: `fast`; no other skin and no bake; New Skin 1 unchanged by New Skin 2 | `texture-variants` |
| New Skin N | Add New Skin… makes New Skin 1, then New Skin 2, each shown at once with the window open on it; Save to Skin… on Original offers "New skin: <next>" with `next` from the owner's state, and makes it with the picks | nothing asked; the skin made before unchanged; the existing-skin select holds skin names only | `texture-new-skins` (R-HD-137, R-VIEW-126, 127, 133), run 2026-11-26 |
| Rename Skin | Rename Skin… renames the skin; the instance, the window's line and title, and the bake follow | the same name, a taken name, `original` and a bad name keep the button disabled with the reason; Original's button disabled | `texture-new-skins` (R-VIEW-156), run 2026-11-26 |
| Menu close | the instance menu closes as a window opens and on a press inside the texture window | a press inside the menu keeps it open | `texture-new-skins` (R-VIEW-157), run 2026-11-26 |
| Stored `new` | a skin stored as `new` and a scene item on it read as `new`: the list and the button say `new` | not missing; nothing renamed | `texture-new-skins`; `test_skins.py` (host), run 2026-11-26 |
| Missing skin | an item on a skin its owner lacks: `missingSkin`, no override, said once; red "(missing)" button and a first, disabled row with the reason; choosing a real skin ends it | Bake Skin, Upscale Skin, Add New Skin… disabled with the reason; the scene keeps the name; `set` refuses an unknown skin before any change | `texture-new-skins` (R-VIEW-158), run 2026-11-26 |
| Name rule | Python and the page agree on every row of `skin_names.json` | each refused row is refused by both | `test_skins.py` (host), `skin-choices` (unit), run 2026-11-26 |
| Skin choice | the list has Original and each skin of the owner with edit and trash, Add New Skin… last; the button has its icon and arrow; a choice changes the overrides of that instance; kept in the scene | Original has no icon; Original holds no override; an unknown item option, a bad team, animation or skin type refuses the item | `texture-skins`, `texture-bake`, `scenes`. Not tested (removed 2026-11-25): the trash dialog, a skin showing its variant, a skin of one dataset on another, the 2048 glow |
| Skin edit | the edit icon and Add New Skin… open the texture window on the instance | no skin editor window | Add New Skin…: `texture-new-skins`. The edit icon: not tested (the skin editor and `skin-editor` deleted 2026-11-25) |
| Skin list open | choosing a skin keeps the list open and marks the row; a second click on its button closes it | a choice does not close it | `texture-skins` (R-VIEW-139), run 2026-11-29 |
| Precise drag, Alt look | Ctrl makes a left, middle or right camera drag a quarter; Alt + middle looks around | Ctrl + middle no longer looks around; without Ctrl the same drag turns four times as far | `camera.spec` (Alt + middle looks around; Ctrl quarter, R-VIEW-143, run 2026-11-29), `landmarks-store.spec` |
| Click or drag | a press becomes a drag after 2 px and 150 ms, or after 12 px at once; nothing jumps when it starts | a quick press with under 2 px of travel moves no camera and is a click; a fast 12 px flick is a drag | `camera` (R-VIEW-142), run 2026-11-29. The e2e drags make their first move 12 px or more, so they are fast drags and keep their exact rates |
| Menu drag, stepping | a drag on the menu title moves the menu and keeps it open, Escape closes it; the wheel and Up/Down step every drop-down and number input (16.14); the next choice skips disabled ones and stops at the first and last | the menu stays open while dragged; a step past the last choice moves nothing; no usable choice gives none | the choice logic: `stepper` (unit, R-VIEW-140); the menu drag: `texture-skins` (R-VIEW-138), run 2026-11-29. The wheel/keys on a control: e2e |
| Dialogs | each dialog's title and buttons start with a capital letter and name what they act on; delete and discard buttons are red | no dialog button in lower case; a button that keeps is not red | `texture-bake`, `scenes` |
| Window tiles | In game is first; "used by" has a fixed height and scrolls; the info mark's tooltip names amber and red; Include in preview: a box shows a variant in the picture and picks nothing, the original's box is checked and fixed, a tile click picks and checks its box | no Use button; a click on In game changes no skin; a cursor of help; unchecking takes the variant out, still no pick | `texture-window`; Include in preview: `texture-save-apply` (R-VIEW-130), run 2026-11-29 |
| Shared textures | a texture two model files read has the users badge with 2 and their names; a texture another owner bakes has it amber and the "named by" row lists that owner as baked; the Delete Variant dialog lists the other owner | a texture one model file reads has no badge; a texture no other owner names: no amber, no "named by" row, the dialog says no other owner names it; the warning disables nothing | R-VIEW-160, 161: `texture-shared` (e2e) and `skin-choices` (unit), run 2026-11-26: each row of the Corruptor has the badge with its state's count and the files in its title; a skin of another owner gives a "named by" line and no amber; its bake turns the badge amber, names the owner in the title and lists the bake first; unbaked, the amber is gone. Negative: no bake, no amber and no "named by" row; another texture's badge does not change; the unit gets no skin and no bake. One model file, no badge: unit only (no texture of the test's unit has one reader). R-VIEW-162: `texture-shared` (e2e) and `skin-choices` (unit), run 2026-11-26 (SPEC-HD-TEXTURES 10, "Delete dialog"): the Delete Variant dialog lists the other owner's skin, then its bake first and marked, with their number; Delete Variant stays enabled; cancelled, the variant is still there. Negative: nobody names the variant, it says so and lists nobody; the window's own owner and another variant of the texture are not listed (unit). How the badge and the dialog's list look: operator check |
| Save to Skin | the picks of the window go to the chosen target in one dialog; the instance shows it; the save writes no bake (R-HD-136, R-PC-56), so the game shows the change only after the target is baked and built | Cancel changes nothing; Revert Changes drops the picks; a second save to a new skin writes skins only and leaves the bake; no bar without an owner; no Original target | `texture-save-apply` (e2e), `texture-window` (no bar without an owner), `skin-choices` (unit: `applyBase`, `gameNote`); `test_view_owner.py` (host: `packaged`, `held`, `baker`). The external-bake amber line: unit and host only, the e2e store holds no package record. Run 2026-11-29 (re-bake reverted; SPEC-HD-TEXTURES 10) |
| Mouse sensitivity | an orbit, a look and a wheel step are 0.6 of the sensitivity-1 rates; a left grab moves the map 0.6 of the ground crossed; a stored sensitivity scales the drag rates; Ctrl quarters a stored sensitivity too | none | `camera.spec`, `zoom.spec` (e2e), `zoom.spec` (unit, at sensitivity 1); a stored value: `viewer.spec`; Ctrl on a stored value: `camera` (R-VIEW-150, R-VIEW-143), run 2026-11-29 |
| Input map | the default map decides every press, click and key as before; a stored binding acts and the old one does not; the controls window rebinds and resets; Escape puts a moved unit back; a faulty stored map is refused; the double press opens on the binding of `open`; zoom to the pointer keeps the ground point under the pointer; invert zoom turns the wheel round; the controls window sets both wheel flags | a rebound key with the default key pressed; the old mouse button with the camera unchanged; a double left press with `open` on the middle button; a double middle press with nothing stored; the wheel with nothing stored: the target stays and the point leaves the pointer; the pointer on the sky: the target stays | `input.spec` (unit and e2e), `zoom.spec` (unit: the wheel flags), `centre.spec` (R-VIEW-149: middle and left on a hovered unit, the vertex box middle; negative: bare ground). Not tested: the invert rates of orbit and pan, a rebound rate, the blur end of a drag, the turn cancel, the per-row default, a double right press in the page (its first press opens the animation menu over the place) (R-VIEW-154, 2026-11-26) |
| Play and pause | the key holds the selected instance at its frame and its time scale is 0; again, it runs on from that frame; a mixed selection pauses all, then plays all; a held one-shot stays one; a menu choice and restart end the pause; a held key counts once; a rebound key acts | the unselected instance plays on; nothing selected: nothing pauses, the status says to select first; a text field keeps the key; Ctrl+E after a rebind; no other default key is Ctrl+E | `play-pause.spec` (e2e), `input.spec` (unit: the binding). Not tested: a model swap ending the pause, the pause left out of a saved scene and a copy (R-VIEW-159, 2026-11-26) |
| Unit centre | with an instance under the mouse, a middle drag orbits around its centre and a left drag keeps it under the pointer | with none under the mouse, the ground point is used | Not tested (R-VIEW-149, 2026-11-25) |
| Original peek | Ctrl+. held shows Original on the selected instances; the release shows their skins again | the skin choice and the scene are unchanged; an unselected instance keeps its skin | Not tested (R-VIEW-148, 2026-11-25) |
| Upscale progress | a request tile shows its stage, step, planes, bar and time; the tiles follow the state; the dialog says it may be closed and its button is busy while it sends | a done request leaves no tile; a failed one has Ask Again and Open Log, a running one has neither | Not tested (R-VIEW-145, 146, 2026-11-25) |
| Variant removal | the trash asks, then the variant is gone from the store, and New Skin 1, which named it, names the original (`ghost-upscale`) | the picked variant has a disabled trash (`ghost-upscale`); the pipeline refuses a variant a bake or another dataset's skin names (`test_removal`) | R-VIEW-147, R-HD-146, 2026-11-26 |
| Quality | each number has a band; a problem has its info text | a variant that misses no limit has no number in the problem band | Not tested (`skin-editor` deleted 2026-11-25) |
| Bake | the bake route writes the bake; the badge shows it; Unbake on Original unbakes | choosing a skin writes no bake; Original shows no bake; a cancelled or refused bake changes nothing; another dataset unchanged | `texture-bake`, `texture-service-api` (unit). A New Skin N bakes and the bake follows a rename: `test_new_skin.py` (host). No skin is offered for an actor's bake: `test_index.py` (host) |
| Ground | a ground record becomes the ground | "none" gives the bare ground; Ghost has no button | `ground-texture`, `ghost-textures`. Not tested (removed 2026-11-25): a blocked variant cannot be baked or chosen |
| Previews | the ground rows carry a preview image of the entry's file | "none" shows no picture and no broken image | Not tested (removed 2026-11-25) |
| Texture editing | SPEC-PHOTOCRAFT 12 | SPEC-PHOTOCRAFT 12 | `texture-edit-button`, `texture-edit-window`, `texture-edit-offer`, `photocraft-site`; `texture-edits-api`, `photocraft-absent` (unit) |
| Doodad owner | a doodad's owner is its actor | | Not tested (`skin-editor` deleted 2026-11-25) |
| Texture browser | the listing groups every servable DDS file; the group filter, search and pages; a record's file is served; a map layer texture is the layer's file; the category loads when shown, the thumbnails decode with the file's alpha applied (an alpha-shaped icon has holes and solid parts), the preview offers add, a double-click opens the window (bare for a button icon, with asset and tiles for an indexed one); a texture places as a sprite and a flipbook grid animates its cell | an unknown id and a file that is no texture: 404; an unknown group: 400; a search word no button icon holds: 0; a button icon has no state; nothing is listed before the category is shown; a whole-image sprite holds cell 0 and does not animate | `textures-api` (unit), `texture-browser` (e2e), run 2026-12-13 (R-VIEW-163, 165) |
| Category dropdown | one drop-down chooses a category for every game; choosing shows its pane and hides the others; the choice stays over a dataset change | a ground category has no option | `doodads-ui`, `texture-browser`, `contract` (e2e), run 2026-12-13 (R-VIEW-164) |
| Model placement | a model file row shows a rendered thumbnail; a double-click opens its textures; a drag shows a `file` preview and the drop places the file at the ground point | the preview is not a scene item before the drop | `model-thumbnails`, `models-place`, `units-ui` (e2e), run 2026-12-13 (R-VIEW-165, 166) |

### 17.9 Texture browser

R-VIEW-163. A `textures` category of the SC2 gallery: every DDS file the
dataset can serve, one record per in-model asset path, so a person can
look at e.g. button icons only.

- The files are the game storage's (`storage.stored`) and the dataset's
  map layer, the layer first. The sorted key list is kept per dataset
  until its reload; the files change only then.
- Each file lies where the pipeline's origin table says (R-VIEW-112):
  `reader_origins.sql`, read whole per request. A `dataset\` origin is the
  layer's own servable path. The record's `file` and `texture` name it;
  the page fetches it by the file route and decodes the thumbnail.
- `indexed`: the pipeline's state index holds a texture row for the asset
  (`reader_assets.sql`, asset and kind, no states). The window opens with
  the asset as its pipeline name only then; else the file is shown bare
  (no states, no variants, no tiles).
- The groups, in the filter's order: `buttons` (the file name begins
  `btn-`), `ui` (`ui_`), `terrain` (the pipeline's kind), `other` (the
  rest). The filter is a button bar; the search holds every word in the
  asset path. The row's grey line names the group, the map layer, and
  "not in the texture index" when it holds none.
- The record is placeable as a sprite (R-VIEW-165, 6.3): "add to scene"
  and a drag place a camera-facing quad of the file. A double-click opens
  the texture window on the one file, with no owner: nothing to save to a
  skin. The pipeline stores no flipbook grid, so the sprite is a whole
  image until a grid is set by the probe.
- The category is `loadsWhenShown` (16.8): its first page loads when the
  category is first shown. A page is 60 rows; each thumbnail is decoded in
  the page with the file's alpha applied (16.8).
- The reads run no pipeline code (R-VIEW-111): two whole-table reads of
  the index, origins and assets, beside the kept key list.
