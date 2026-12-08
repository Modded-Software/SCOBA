# REQ-BUILD: The Map Build

**Date:** 2026-12-08
**Status:** Asked by the operator on 2026-12-07: "go through all build
steps", delete all redundant logic, find and correct everything wrong in the
build tool and process (caching aside), refactor with a proper design
pattern and real build layers, measure the map build before and after, make
the GNOME launchers show the real logical build steps, "remove every trace
of horrible vibecoded slop", plan and document everything.

The specification (`SPEC-BUILD.md`) lists the findings, the design, the
measurements and the state of each requirement.

## 1. Scope

In scope:

- the map build: `src/SCOBA.SC2Map` to `$SC2_BUILT_MAP`, every step;
- its entry points: `scripts/playtest.sh build|launch|host-tests`, `make
  map-build`, `make map-stage`, and the code that repeats the build
  (`testkit/hdbake_prep.py`);
- the launch side the build feeds: `scripts/launch-scoba.sh` staging the
  map, the launch dialog steps (`scripts/launchui/`), the dock entries;
- the duplicated profile lists and wrappers around the test map build.

Out of scope:

- what a step makes (models, placement, data): each keeps its own
  requirement and output;
- caching between builds (operator: "outside of caching");
- the model viewer, the texture pipeline's own commands, the CI hooks.

## 2. Definitions

- **Step**: one named operation on the staging folder, such as "expand the
  height map" or "pack the HD textures".
- **Layer**: an ordered group of steps with one concern. The build is the
  layers in order.
- **Staging folder**: the folder the build writes, `$SC2_OUT/.build-tmp`.
- **Publish**: the atomic swap of the staging folder into `$SC2_BUILT_MAP`.
- **Equivalent build**: the same `BuildManifest.txt` bytes, except for the
  changes a requirement below asks for.

## 3. Requirements

### 3.1 Structure

| ID | Requirement |
| --- | --- |
| R-BLD-1 | The build MUST be one program, `uv run python -m mapbuild`. It MUST run every step in one process. No step MAY start a Python interpreter or a `uv` process of its own. |
| R-BLD-2 | The build MUST be a list of layers, each a list of steps (composite of commands). The order of the layers and steps MUST be declared in one place. |
| R-BLD-3 | The layers MUST be: source, terrain, data, assets, world, finish, package, validate, publish. Each layer MUST have one concern; the specification names it. |
| R-BLD-4 | A step that a switch can skip (`SC2_NO_<NAME>=1`) MUST declare its switch. Nothing else MAY read the switches. |
| R-BLD-5 | The build MUST print one marker line when each layer starts, and the time of every step when it ends. It MUST write the step times to `$SC2_OUT/build-times.json`. |
| R-BLD-6 | `make map-stage OUT=<folder>` MUST run the layers up to finish into that folder, no package, validate or publish. |
| R-BLD-7 | Every other program that builds a map (`hdbake_prep`) MUST run the same pipeline. It MUST NOT hold its own copy of the steps. |

### 3.2 Correctness

| ID | Requirement |
| --- | --- |
| R-BLD-10 | The source layer MUST copy only files git tracks or would track: no ignored file of `src/SCOBA.SC2Map` MAY reach the map or the stamp. |
| R-BLD-11 | No generated file MAY be written into `src/`. Stale generated files in `src/` MUST go. |
| R-BLD-12 | Every text file of the map MUST end its lines in CRLF, the stamp file too: line endings MUST be the last change to text files. |
| R-BLD-13 | The build MUST hold a lock for its whole run, so two builds never share the staging folder. |
| R-BLD-14 | A failed build MUST leave `$SC2_BUILT_MAP` as it was and remove its staging folder. |
| R-BLD-15 | Two builds of the same source MUST give the same manifest (deterministic). |
| R-BLD-16 | The launcher MUST launch only a built map. It MUST stop with an error when no built map exists; the unbuilt source map never launches. |

### 3.3 Redundancy

| ID | Requirement |
| --- | --- |
| R-BLD-20 | A stock model MUST be read from the game storage once per build, in one batched extraction for all steps that need models. |
| R-BLD-21 | Work one step already did in the build MUST NOT be redone by a later step or the validation when the result can be handed over (for example the texture model index). |
| R-BLD-22 | Code no entry point reaches MUST go: dead modules, unused command lines, wrapper scripts that repeat `testmap.py`, guards that cannot fire in a build from a fresh copy. |
| R-BLD-23 | A fact (the profile list, the uv lookup, the project root lookup) MUST be written once. |

### 3.4 Launchers

| ID | Requirement |
| --- | --- |
| R-BLD-30 | The launch dialog's build steps MUST be the build's layers, in their order, each started by the layer's marker line. A host test MUST fail when the two lists differ. |
| R-BLD-31 | The dialog's first-run time estimate per layer MUST come from a measured build. |

### 3.5 Layered design

Asked by the operator on 2026-12-08: P1 to P5 fixed the step order but kept
one shared folder that every step edits in place. The build MUST be a real
layered design. Byte-equal output is not required; every manifest change
MUST be known and shown with a diff.

| ID | Requirement |
| --- | --- |
| R-BLD-50 | A value one step makes and a later step uses (the ground offset, the placed halls and zones, the jungle grass) MUST travel in the build context. No step MAY read it back from a file another step wrote. |
| R-BLD-51 | Every step MUST declare the files it reads and writes: map, source and report files. The build MUST record every file access of every step, on by default. A host test MUST fail on an access no declaration covers. |
| R-BLD-52 | Every build step that edits a shared map document (`Objects`, `Preload.xml`, a game data catalog) MUST do it through one document module. The one exception is the HD texture pack (`hdtex`, its own tool, REQ-HD-TEXTURES): it writes catalogs with its own XML writer and stays free of the build's modules. |
| R-BLD-53 | A step MUST run once on a fresh staged map. It MUST NOT write a marker or a second-run guard. The one exception is the HD pack's undo record `.hd_prior`, which the repack tool needs. A command that also runs on a built map (R-INTRO-26, R-USC-2) MUST find its own earlier work by content. |
| R-BLD-54 | A step's report MUST go beside the map (`<map folder>.reports`), never into it. Publish MUST move the reports with the map. What each step returned MUST be written there as `steps.json`. |
| R-BLD-55 | Every step module MUST live in a package. A step's command line MUST have a make target or go. |

### 3.6 Measurement

| ID | Requirement |
| --- | --- |
| R-BLD-40 | The specification MUST hold the build time before and after, per layer, from runs on the same machine, two runs each, and the manifest of both. |
| R-BLD-41 | An optimisation MUST keep the build equivalent. A manifest difference MUST be explained by a requirement above. |

## 4. Acceptance

- AC-BLD-1: `scripts/playtest.sh build` passes; the manifest equals the
  baseline manifest but for the R-BLD-10/11/12 and R-BLD-22 differences the
  specification lists.
- AC-BLD-2: lint, type-check and the host tests pass.
- AC-BLD-3: the measured time after is lower than before; the table is in
  the specification.
- AC-BLD-4: the launch dialog test of R-BLD-30 passes. How the dialog looks
  is an operator check.
- AC-BLD-5: `make build-access-check` reports no undeclared access, and
  `test_build_access.py` passes on the fresh build's trace (R-BLD-51).
- AC-BLD-6: every in-game test profile passes on the map of the layered
  build, before any caching work.
