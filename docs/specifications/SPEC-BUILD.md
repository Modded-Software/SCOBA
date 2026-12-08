# SPEC-BUILD: The Map Build

**Date:** 2026-12-08
**Requirements:** `docs/requirements/REQ-BUILD.md`
**State:** P1 to P5 done but for R-BLD-23 (partly). The layered design of
section 7 (R-BLD-50 to 55): R0 to R5 done; the in-game runs (AC-BLD-6) and
R6 open. Section 1 holds the state per requirement.

## 1. Requirement state

Runs named here: `p3`, `p5`, `v1` and `v2`, section 6.3.

| ID | State | Evidence |
| --- | --- | --- |
| R-BLD-1 | done | `uv run python -m mapbuild`; no step starts Python or `uv`. The model index reads unread model files in a process pool (`hdtex.sc2.modelindex._read_all`); in a build every file is in the index, so no pool starts. |
| R-BLD-2 to 5 | done | `mapbuild/layers.py`; `test_build_layers.py` (markers, switches, times file, failing step, order) |
| R-BLD-6 | done | `make map-stage` runs `mapbuild stage` |
| R-BLD-7 | done | `testkit/hdbake_prep.py` runs the module `mapbuild` (`build --out`) in its own interpreter |
| R-BLD-10 | done | `mapbuild/source.py` copies the files `git ls-files` lists |
| R-BLD-11 | done | stale `src/SCOBA.SC2Map/Assets/` and `.character_anim_assets` deleted; `git status --ignored src` lists nothing |
| R-BLD-12 | done | manifest of 6.2: `build_stamp.galaxy` is CRLF |
| R-BLD-13, 14 | implemented, no host test | `publish.build_lock`; `__main__.build` removes the staging folder on any failure |
| R-BLD-15 | done | `p3`, `p5`, `v1`, `v2` and the P2 run: the same manifest |
| R-BLD-16 | done | `launch-scoba.sh` launches the built map only |
| R-BLD-20 | done | log `stock models: 13 files in one extraction` |
| R-BLD-21 | done | F7, F20, F8 hero model loads (6.3) |
| R-BLD-22 | done | F5, F9 to F11, F14, F15 |
| R-BLD-23 | partly | profile list and uv lookup written once. The root lookup stays in five launch scripts (F13) |
| R-BLD-30 | done | `markers_test.js`, in the `v2` host suite |
| R-BLD-31 | done | `actions.js` seconds = 6.3 |
| R-BLD-40, 41 | done | 6.1, 6.3 |
| R-BLD-50 | done | 7.2, 7.5: `ctx.ground_offset`, `ctx.resources`, `ctx.cine_grass`; no step reads a report |
| R-BLD-51 | done | 7.4: `make build-access-check` 0 undeclared; `test_build_access.py` (8 checker tests, the trace test, a mutation that fails it) |
| R-BLD-52 | done | 7.3: `mapbuild/document.py`; the HD pack is the stated exception |
| R-BLD-53 | done | 7.5: 13 markers gone (manifest 7.7); unit scale finds its note (`apply.applied`); the cinematic set finds its report |
| R-BLD-54 | done | 7.6: `mapbuild/reports.py`, `steps.json`; `test_tree_sink` reads it |
| R-BLD-55 | done | 7.8: no step module at the top of `scripts/`; each step command line has a make target |

## 2. Findings

What the build did on 2026-12-07, before this change. Evidence: the files
named, and the baseline runs of 6.1.

| ID | Finding | Evidence |
| --- | --- | --- |
| F1 | Line endings: one `uv run python normalize_eol.py` per text file, about 950 processes, 14.1 s. Each run appends its lines to `$SC2_OUT/.build.log`, which nothing reads or trims. | `scripts/build.sh` 67-70 |
| F2 | Manifest: one subshell and one `sha256sum` per file, 4.2 s. | `build.sh` 76-83 |
| F3 | The stamp is written after the line endings, with `newline="\n"`: `build_stamp.galaxy` is the one LF text file of the map. | `build-stamp.py` 79 |
| F4 | Stock models: 13 `extract_model` calls, each a new Python interpreter running `sc2res.py extract` and a stormex start, about 0.85 s each. Five generators, five temporary folders, two copies of `extract_root()`. `mapgen/unitscale/apply.py` already extracts in one batch (`hdtex.sc2.casc.Casc`). | `character_anim_assets.py` 425-442, gaps in `expand_unbuf.txt` |
| F5 | The six asset generators (`character_anim_assets`, `slow_death_assets`, `skybox_flip`, `footfall.fx`, `model_backfaces`, `skybox_rotate`) skip when a version marker is in the map, with a `force` switch. The build copies a fresh source, so the guard never fires in a build; the markers ship in the map; their `main()` command lines have no make target. The markers of the placement steps (`.flora`, `.rim_falls`, ...) carry reports that tests and later steps read: they stay (P2). R3 removed them (7.5). | marker list in 6.1 |
| F6 | `src/SCOBA.SC2Map` holds ignored, stale generator output: `Assets/Units/*/*SCOBA.m3` (2026-11-11) and `.character_anim_assets` (`1`). `shutil.copytree` copies them into every build, and the stamp hashes them. | `git status --ignored`, `.gitignore` 14-15 |
| F7 | The HD texture pack builds the game's model index (22278 model files) twice in one build. | `hdtex.sc2.modelindex` lines in the build log |
| F8 | The validation takes 20.6 s, a sixth of the build. Its parts are measured in 6.2. | baseline |
| F9 | Four copies of the build sequence: `build.sh` (bash), `expand_map.py` (with its own unused swap, `swap_in`), `testkit/hdbake_prep.build_map` (subprocesses), `make map-stage`. | files named |
| F10 | Eight wrappers repeat `testmap.py`: `build-test-map.py`, `build-{aim,controls,motion}-test-map.py`, `run-map-test.py`, `run-{aim,controls,motion}-test.py`. Nothing calls them. | `rg` |
| F11 | `skybox_rotate.py` has no caller. | `rg` |
| F12 | The profile names are listed three times in `playtest.sh` and once in `testkit/profiles/registry.py`; the case timeouts are a 50-line bash `case`. | `playtest.sh` 125-196, 246-252 |
| F13 | The `uv` lookup is written three times (`build.sh`, `playtest.sh`, `launch-scoba.sh`); the project root lookup five times, as four-candidate loops. | files named |
| F14 | `launch-scoba.sh` launches `src/SCOBA.SC2Map`, the unbuilt 128 map, when the built map is missing. | `launch-scoba.sh` 42-48 |
| F15 | `launch-scoba.sh` stages the map with a Python process (`stage-map.py`) that only copies. | `launch-scoba.sh` 95 |
| F16 | The launch dialog shows the bash phases: "Expand the map" is 66 % of the build in one step; "Normalize line endings" is a step only because of F1. | `scripts/launchui/actions.js` 11-17 |
| F17 | Python output is block-buffered in a pipe: the build log reaches the dialog in bursts, late. | timestamps of `base1.txt` |
| F18 | The build is deterministic: two runs, the same manifest. | 6.1 |
| F19 | `mapbuild --profile` had no entry point that passed it. | `rg -e --profile` |
| F20 | The HD texture pack lists every model file and reads the terrain textures a second time to copy the shown models. | build log, 6.2 |

### 2.1 What was done

| ID | Done | Phase |
| --- | --- | --- |
| F1, F2 | Line endings and manifest in process (`mapbuild/package.py`) | P1 |
| F3 | The stamp is written before the line endings | P1 |
| F4 | `mapbuild/stock.py`: one `Casc().extract` for the 13 stock files; the five generators take the extracted paths | P2 |
| F5 | Markers, `force`, `main()` and their helpers gone from the five generators; `skybox_rotate.py` gone | P2 |
| F6 | Stale `src` files deleted; the source copy takes git-listed files only | P1, P2 |
| F7, F20 | `owned.Packaging` carries the game's read model files and terrain textures; `modelindex.shown_files` filters them | P3 |
| F8 | Each hero model loaded once in the validation (6.3); the flora re-plan and the copy re-reads are the checks themselves | P3 |
| F9 | One build: `build.sh`, `expand_map.py`, `expand_helpers.py` gone; `hdbake_prep` and `map-stage` run `mapbuild` | P1 |
| F10 | The eight wrappers gone | P2 |
| F11 | `skybox_rotate.py` gone | P2 |
| F12 | Profiles, maps, banks and timeouts in `registry.py`; `playtest.sh` asks `testmap.py check`. Fixed on the way: `unitscale` was refused and `squad` had no dispatch | P2 |
| F13 | `paths_uv` in `paths.sh`, used by `playtest.sh`, `launch-scoba.sh` and `launch-and-check.sh`. `install-dock-icon.sh` keeps its own: the entries pin the uv found on `PATH`, whatever `UV_BIN` the caller has. The root lookup stays: the scripts also run as `/proc/self/fd/N`, where `BASH_SOURCE` names no project (a one-line lookup broke the build) | P2 |
| F14 | The launcher takes the built map only | P2 |
| F15 | `stage-map.py` gone; `cp -a` | P2 |
| F16 | Dialog steps = layers | P4 |
| F17 | Line-buffered output | P1 |
| F19 | `SC2_BUILD_PROFILE=1 scripts/playtest.sh build`; `make build-profile-report` | P3 |

## 3. Design

### 3.1 Pattern

The build is a **pipeline of layers**, a composite of **commands**:

- `Step`: a name, the function it runs on the build context, and its
  switch (`SC2_NO_<NAME>`) when it has one. A command.
- `Layer`: an id, a title, its steps. A composite of steps.
- `Pipeline`: the layers in order. It runs a prefix of them (stage) or all
  of them, prints the layer markers, times every step, writes the times.
- `BuildContext`: the source folder, the staging folder, and the values
  steps hand on: the stock models of one batched extraction (`ctx.stock`,
  R-BLD-20), the ground offset, the placed halls and zones, the jungle grass
  (7.5), and what each step returned (`ctx.results`). Steps get what they
  need from it; none reaches for a global.

The order lives in one file, `scripts/mapbuild/layers.py` (R-BLD-2). A step
module holds what the step does. It does not know where it runs.

### 3.2 Layers

| Layer | Concern | Steps |
| --- | --- | --- |
| `source` | A clean copy of the source | bootstrap include, copy the files git lists (R-BLD-10) |
| `terrain` | The 128 map's components doubled to 256 | engine ground out, map info, document header, player slots, terrain XML, height map, cell flags, cell attributes, cliff levels, texture info, texture masks, vertex colours, fluff, hard tile, water, objects, regions, minimap, ground calibration |
| `data` | Catalog and script edits | melee map, GUI triggers, bootstrap, water splashes, attack cooldown link, squad attack status, WASD hotkeys, unit scale |
| `assets` | Files the map gets made for it | cinematic dot, zone flag, hurt textures, stock models, hero rigs, slow deaths, skybox flip, footfall effects, back faces, audio |
| `world` | What stands on the map | props, Psi Destroyer scale, doodad lift, water features, spores, resources, rim falls, intro tree clearing, scaled footprints, jungle grass, flora, tree sink |
| `finish` | Passes over the whole finished map | doodad occlusion off, unit silhouettes off, Psi Destroyer slowdown, HD texture pack, engine ground |
| `package` | The bytes of the shipped map | build stamp, line endings, stamp file, manifest |
| `validate` | The checks of `mapbuild/validate.py` | structure, data, models, HD textures, world, flora, features, stamp |
| `publish` | The swap into `$SC2_BUILT_MAP` | swap, stamp record |

Two moves against the old order: the minimap went to the end of `terrain`;
the dot, flag and hurt textures went after the catalog edits. The manifest
of 6.2 shows the moves change no byte.

The engine ground check reads the switch of its step
(`pipeline.switched_off("SYNC_HEIGHT")`): a build with
`SC2_NO_SYNC_HEIGHT=1` must ship no `t3SyncHeightMap`.

### 3.3 Files

| File | Role |
| --- | --- |
| `scripts/mapbuild/__main__.py` | The command line: `build [--out]`, `stage --out`, `--profile` |
| `scripts/mapbuild/pipeline.py` | `Step`, `Layer`, `Pipeline`, `BuildContext`, the timer |
| `scripts/mapbuild/layers.py` | The layers and steps in order: the one place of the order |
| `scripts/mapbuild/source.py` | The source layer |
| `scripts/mapbuild/terrain.py`, `terrain_grid.py` | The terrain layer (from `expand_map.py`, `expand_helpers.py`) |
| `scripts/mapbuild/stock.py` | `extract`: one batched extraction of the generators' stock files into `ctx.stock` |
| `scripts/mapbuild/audio.py` | The map's own sounds (from `expand_helpers.py`) |
| `scripts/mapbuild/package.py` | Stamp, line endings, manifest |
| `scripts/mapbuild/validate.py` | The validation (from `validate-map.py`) |
| `scripts/mapbuild/publish.py` | Lock and swap |
| `scripts/mapbuild/profile_report.py` | The heaviest calls of profiled steps (`make build-profile-report`) |
| `scripts/mapbuild/document.py` | The shared text documents: one reader and writer (7.3) |
| `scripts/mapbuild/trace.py`, `trace_report.py` | The file access of every step, recorded (7.4); `make build-trace-report` |
| `scripts/mapbuild/access.py` | Declared access against the trace (7.4); `make build-access-check` |
| `scripts/mapbuild/world.py` | The world steps that hand values on (7.5) |
| `scripts/mapbuild/reports.py` | The reports beside the map (7.6) |

Gone: `scripts/build.sh`, `expand_map.py`, `expand_helpers.py`,
`normalize_eol.py`, `build-stamp.py`, `validate-map.py`, `stage-map.py`,
`skybox_rotate.py`, the eight wrappers of F10.

### 3.4 Entry points

- `scripts/playtest.sh build` runs `uv run python -m mapbuild build`.
  Nothing else changes for the operator.
- `make map-build`: the same. `make map-stage OUT=<folder>`: the module
  `mapbuild` with `stage --out <folder>` (R-BLD-6).
- `testkit/hdbake_prep.py` runs the module `mapbuild` with `build --out
  <folder>` and its texture store (R-BLD-7).
- `SC2_BUILD_PROFILE=1 scripts/playtest.sh build` writes one cProfile file
  per step into `$SC2_OUT/build-profile`; `make build-profile-report
  ARGS="<step> ..."` prints the heaviest calls (F19).

### 3.5 Launch dialog

The `launch` action's build steps are the layers of 3.2, started by the
marker `layer <id>: <title>` (R-BLD-30). The step name is the layer
title. `launchui/tests/markers_test.js` reads the `Layer(...)` entries of
`layers.py` and fails when ids, order, titles or markers differ.
`test_build_layers.py` tests the pipeline itself: markers, switches, step
times, a failing step, duplicate names. The first-run estimates are the
times of 6.3 (R-BLD-31).

## 4. Plan

| Phase | Work | Check |
| --- | --- | --- |
| P1 | The pipeline, the layers, the CLI; the source, terrain, package, validate and publish steps moved in; `build.sh` gone | manifest equal but for F3 and F6 |
| P2 | Redundancy out: F4 (batched stock models), F5 (generator guards), F9 to F15 | manifest equal but for the F5 markers |
| P3 | Optimisations from the step profile (6.2): F7, F8 and what the profile shows | manifest equal |
| P4 | Launch dialog steps and their test; entries | `test_build_layers.py`, dialog tests |
| P5 | Measure after (6.3), docs, every gate | AC-BLD-1 to 4 |
| R0 | Trace every step's file access; the dependency table (7.1) | trace of a full build |
| R1 | One ground offset as a value; steps that read final values moved first; the document module | manifest diff explained (7.7) |
| R2 | Every step declares its access; the checker | 0 undeclared |
| R3 | No markers; reports beside the map; values in the context | manifest diff explained (7.7) |
| R4 | Loose step modules into packages; step command lines get a make target or go | 7.8; manifest equal |
| R5 | The access check as a host test on the fresh build's trace | `test_build_access.py`, a mutation |
| run | Every in-game profile on the layered build | AC-BLD-6, open |
| R6 | Caching between builds, after the in-game runs | open |

## 5. Risks

- A step that depends on an earlier step's result: R1 moved the Psi
  Destroyer scale and the doodad lift right after the props, so the water
  features, rim falls and border trees read final values and no marker.
- Moving steps between layers: each move is checked against the manifest.
- The source copy needs git. The repository always has it; the build fails
  with the reason when git fails.

## 6. Measurements

### 6.1 Before

Machine: the operator's workstation, 2026-12-07, no game running, two runs
of `scripts/playtest.sh build` back to back. Phase times from the time of
each output line.

| Phase | Run 1 (s) | Run 2 (s) |
| --- | --- | --- |
| expand (`expand_map.py`) | 77.5 | 77.7 |
| line endings | 14.1 | 14.3 |
| stamp | 0.2 | 0.2 |
| manifest | 4.4 | 4.0 |
| validate | 20.5 | 20.6 |
| **total** | **117.0** | **117.0** |

Manifest sha256 of both runs:
`97b0a19d4ef03cc457f755e8f9355fe2be8dd678f3259a0cca0e740d41234c69`.

Inside the expand phase (unbuffered rerun, gaps over 0.5 s): 14.9 s before
the first line (copy, terrain, data steps, unit scale deaths), the 13 model
extractions of F4, the HD texture pack about 33 s with two model indexes.

### 6.2 Step profile

After P1, 2026-12-07, one run of `scripts/playtest.sh build`: 96.2 s wall,
95.5 s in the pipeline. Steps under 0.5 s are left out.

| Layer | Total (s) | Steps over 0.5 s (s) |
| --- | --- | --- |
| source | 0.15 | |
| terrain | 3.77 | texture masks 3.60 |
| data | 9.36 | unit scale 9.30 |
| assets | 21.39 | slow deaths 6.34, hero rigs 5.51, hurt textures 5.17, footfall effects 2.01, back faces 1.46, skybox flip 0.89 |
| world | 8.50 | flora 5.26, scaled footprints 1.91, jungle grass 0.54, water features 0.53 |
| finish | 34.35 | hd textures 34.27 |
| package | 0.75 | manifest 0.59 |
| validate | 17.23 | models 6.92, flora 5.09, world 2.63, features 1.62, hd textures 0.55 |
| publish | 0.04 | |

Against 6.1: line endings 14.2 s to 0.02 s (F1, one process), manifest
4.2 s to 0.59 s (F2, hashed in process). Validation 20.6 s to 17.2 s (one
process, the map script read once).

Manifest against 6.1: every file equal but `BuildStamp.txt` and
`scripts/app/core/build_stamp.galaxy`. The galaxy file is CRLF now (F3).
The stamp digest hashes the git-listed files only (F6). F6 shows in no other
file: the build writes the ignored `*SCOBA.m3` files of `src` new under the
same names.

### 6.3 After

2026-12-08, same machine, no game running. Run `v1`:
`scripts/playtest.sh build`, 81.4 s wall. Run `v2`: the build of
`scripts/playtest.sh host-tests`. Pipeline times from `build times`. Runs
`p3` and `p5` (2026-12-07) are before the hero model loads were shared.

| Layer | 6.2 (s) | `p3` (s) | `p5` (s) | `v1` (s) | `v2` (s) |
| --- | --- | --- | --- | --- | --- |
| source | 0.15 | 0.14 | 0.14 | 0.15 | 0.14 |
| terrain | 3.77 | 3.69 | 3.70 | 3.72 | 3.73 |
| data | 9.36 | 9.45 | 9.35 | 9.77 | 10.04 |
| assets | 21.39 | 11.35 | 11.36 | 12.26 | 11.65 |
| world | 8.50 | 8.53 | 8.44 | 8.50 | 8.44 |
| finish | 34.35 | 31.70 | 31.65 | 31.80 | 31.81 |
| package | 0.75 | 0.73 | 0.73 | 0.74 | 0.74 |
| validate | 17.23 | 17.29 | 17.28 | 13.75 | 13.71 |
| publish | 0.04 | 0.04 | 0.04 | 0.04 | 0.04 |
| **total** | **95.5** | **82.9** | **82.7** | **80.7** | **80.3** |

Against 6.1: 117.0 s to 81.4 s wall, 30 % less (AC-BLD-3).

- Assets 21.4 s to about 11.5 s: one extraction of the 13 stock files,
  1.37 s (F4); the slow death step no longer writes its 3000-line particle
  dump.
- Finish 34.4 s to 31.7 s: the game's model index and the terrain index are
  read once (F7, F20).
- Validate 17.2 s to 13.7 s: each hero model is loaded once (F8).

Manifest sha256 of `p3`, `p5`, `v1`, `v2` and the P2 run:
`c1fa2e9a46db9604b9bb9804d74f0848fa68833f3f8cf463169817f1fff02e30`.
Against 6.1: `BuildStamp.txt` and `build_stamp.galaxy` (6.2), and the five
generator markers gone (F5: `.character_anim_assets`, `.slow_death_assets`,
`.skybox_flip`, `.footfall_fx`, `.model_backfaces`). Every model file is
byte-equal.

F8, the validation (profiled with F19; cProfile about doubles the times):

- models 7.1 s to 3.35 s: Tosh and Kerrigan were each loaded by three or
  four checks (`check_jump`, `check_heroes`, `donor_check`,
  `check_animation_names`). `heroanim.validate.load_heroes` loads each once;
  the checks take the loaded models. No check changes a model: only the
  `make_*` builders and `jumpanim.donor.write_clip` do, and only the
  generator (`heroanim/assets.py`, `heroanim/head.py`) calls them.
- flora 5.2 s: `check_flora` plans the flora again and compares the plan
  with what was placed. That is the check. Kept.
- hd textures in finish: each copied model is loaded again after its
  rewrite, to check it names the new textures. That is a check. Kept.

## 7. Layered design (R0 to R6)

The operator, 2026-12-08: P1 to P5 fixed the step order but kept one
shared folder that every step edits in place. R-BLD-50 to 55 ask for a real
layered design. Byte-equal output is not required; every manifest change is
listed in 7.7 with its cause.

### 7.1 What the steps shared (R0)

A full traced build listed, for each step, the steps whose files it read
(`make build-trace-report`). Findings that drove R1 and R3:

- The Psi Destroyer scale and the doodad lift ran in `finish`, after the
  water features, rim falls and flora had measured the unscaled, unlifted
  doodads.
- Each step fitted its own ground offset from the height map.
- Resources, jungle grass and flora passed the halls and the grass through
  report files in the map (`base_sites_report.txt`,
  `cinematic_expansion_report.txt`), and every placement step wrote a
  marker file that shipped in the map.

### 7.2 Ground (R1)

The terrain layer fits the ground offset once, at its end, into
`ctx.ground_offset`. Steps take it as a value (`layers.on_ground`). Tools
outside the build read it with `mapbuild.terrain.built_ground_offset()`.
The Psi Destroyer scale and the doodad lift moved to the start of `world`,
right after the props: every later step reads final scales and heights.

### 7.3 Documents (R1)

`mapbuild/document.py` reads and writes `Objects`, `Preload.xml` and the
catalogs: `read`, `write`, `edit`, `read_catalog`. Text is LF in memory and
on disk until the package layer sets CRLF (R-BLD-12). A document is read
from disk once while its file stat is unchanged. The HD texture pack keeps
its own XML writer (R-BLD-52); the stat key sees its writes. Read-only
checks may still read files directly.

### 7.4 Declared access (R2, R5)

Each `Step` has `reads` and `writes`: glob patterns over the tracer's names
`map:` (staging folder), `src:` (source map), `rep:` (reports, 7.6). `*`
crosses `/`. A write pattern also covers reading, listing and removing.
`out:` and other files are not checked.

The tracer (`trace.py`) is a Python audit hook. It is on by default
(`SC2_BUILD_TRACE=0` turns it off) and costs no measurable time: 80.5 s
traced, 81.1 s untraced. It writes `$SC2_OUT/build-trace.json`; a build
deletes a stale one at its start. Files opened by other processes (the
storage extractor, a process pool) are not seen.

`access.undeclared` lists each traced access no pattern covers. `make
build-access-check` prints them. `test_build_access.py` fails when the
trace is older than the manifest, lacks the last step, or holds an
undeclared access. Mutation check: dropping the `map:Regions` read of the
melee map step made the test fail.

### 7.5 Values, no markers (R3)

- `world.resources` stores the placed halls and zones (`Placed`) in
  `ctx.resources`. Jungle grass, flora and the validators take them from
  there.
- `world.jungle_grass` stores the placed grass in `ctx.cine_grass`; flora
  takes it from there.
- A step runs once on a fresh staged map. The 13 markers are gone with
  their second-run guards and the tests of those guards.
- Kept: `.hd_prior`, the HD pack's undo record, which the repack tool reads
  (R-BLD-53 exception).
- Unit scale (R-USC-2) finds its own work by its note in the catalogs. It
  merges every catalog before it writes any, so a hand value (R-USC-10)
  leaves no half-applied map. The cinematic set (R-INTRO-26) finds its
  grass by its report.
- Step command lines with no make target went: `props_expand` and
  `spore_scale` mains. `scene.load` takes the halls as a required argument.

### 7.6 Reports beside the map (R3)

`mapbuild/reports.py`: a step's report goes to `<map folder>.reports`
(`.build-tmp.reports` while the build runs, `SCOBA256.SC2Map.reports` after
publish, which moves it with the map). The game never sees it. The build
clears it at its start. After the run it writes what each step returned as
`steps.json`. Tools and tests read published values with
`read_placed(map)`, `cine_grass_rows(map)` and `built_inputs(map)`.

### 7.7 Manifest changes

| Phase | Manifest sha256 | Change against the phase before |
| --- | --- | --- |
| P2 to P5 | `c1fa2e9a…02e30` | (6.3) |
| R1 ground | `2ff644e4…389afc` | `Objects`: 3428 doodads differ in z by 0.0002 to 0.0006, none in x or y (one offset instead of one per step). Through them: `WaterData.xml`, `flora_crush.galaxy`, `t3SyncHeightMap`, and the reports `.rim_falls`, `.water_features`, `cinematic_expansion_report.txt`. |
| R1 reorder | `7c521fe6…60c42` | Reports only: `.doodads_lifted` (409 lifted, 717 before: the lift now runs before the steps that place their own doodads at final height), `.rim_falls` (heights rounded at the second decimal). `Objects` equal. |
| R1 document, R2, R5 | `7c521fe6…60c42` | none |
| R3 | `00005394…659ee0` | Removed from the map: 13 markers (`.cinematic_expansion`, `.doodads_lifted`, `.flora`, `.props_expanded`, `.psi_destroyer_scaled`, `.psi_destroyer_slowed`, `.resources_applied`, `.rim_falls`, `.scaled_footprints`, `.spore_scaled`, `.trees_sunk`, `.unit_scale`, `.water_features`) and 5 reports (`base_sites_report.txt`, `cinematic_expansion_report.txt`, `flora_report.txt`, `footprint_report.txt`, `unit_scale_report.txt`). Every other file equal. |
| R3, rest of R-BLD-52 | `00005394…659ee0` | none |

The reports beside the map hold the same text as before, LF. Checked:
`rim_falls_report.txt` and `water_features_report.txt` equal the old
`.rim_falls` and `.water_features` byte for byte; the base sites, flora,
footprint and unit scale reports equal the old ones once CR is removed. The
cinematic report differs from the oldest staged copy (`stage-base`, before
R1) only in z, by the R1 change; its z values equal the grass in `Objects`.

### 7.8 Packages and command lines (R4)

Every step module lives in a package (R-BLD-55):

| Was | Now |
| --- | --- |
| `attack_cooldown_link.py`, `water_splashes.py`, `strip_gui_triggers.py`, `bootstrap_galaxy.py` (data layer) | `mapgen/` |
| `props_expand.py`, `cinematic_expansion.py` (world), `doodad_occlusion.py` (finish) | `mapgen/` |
| `slow_death_assets.py`, `skybox_flip.py` (assets) | `mapgen/` |
| `character_anim_assets.py` (assets: the hero rigs) | `heroanim/assets.py` |

Command lines of steps:

| Command line | Now |
| --- | --- |
| `attack_cooldown_link`, `water_splashes`, `strip_gui_triggers`, `bootstrap_galaxy`: apply to a map | gone; the build runs them |
| `doodad_occlusion`: apply to a map | gone |
| `doodad_occlusion --refresh`: rewrite `silhouette_models.json` | `make silhouette-models` |
| `cinematic_expansion` | `make cinematic-expansion` (R-INTRO-26) |
| `audit_water_splashes.py` | `make water-splash-audit` |
| `mapgen.resources.build`, `flora.crush`, `flora.gates`: the empty tables in `src/` | `make src-empty-tables` |
| `squad_attack_status`, `wasd_hotkeys`, `unitscale` | unchanged: `make squad-attack-units`, `wasd-hotkeys`, `unit-scale` |

`make src-empty-tables` rewrote the four tables with no byte changed (the
build stamp stayed `b9c12a2e37fd76a2`). Host tests now hold each `src/`
empty table equal to its generator (`test_flora_crush`, `test_lane_gates`,
`test_resources`; `test_zones` had one).
