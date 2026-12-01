# Runs: viewer

The dated run log of `SPEC-VIEWER.md` (F55, operator 2026-11-29). The spec
cites a run by name here; the record lives in this file. Newest last.

Full runs, every test, `@slow` too:

| Run | Day | Closes | Result |
| --- | --- | --- | --- |
| `full85` | 2026-11-23 | the baseline | 273 passed |
| `full86` | 2026-11-23 | step 2 | 273 passed |
| `full88` | 2026-11-23 | step 3 | 297 passed |
| `full91` | 2026-11-23 | step 4a | 297 passed |
| `full93` | 2026-11-23 | steps 4b, 4c | 314 passed |
| `full94` | 2026-11-23 | step 5 | 314 passed |
| `full96` | 2026-11-23 | step 6 | 321 passed |
| `full99` | 2026-11-24 | step 7 | 349 passed |
| `full102` | 2026-11-24 | selected instances stay lit | 350 passed |

Since `full102` the full e2e runs are recorded in `RUNS-HD-TEXTURES.md`
(2026-11-26: 321 passed; the texture runs of 2026-11-29). The targeted runs
of 2026-11-24 covered 37 of the 71 spec files; three checks there still
named the shapes from before section 17 (`server`, `ghost-api`, `pick`).
Run logs are not kept in the repository. The step-by-step record is in
the spec file's git history.

| Run | Day | Closes | Result |
| --- | --- | --- | --- |
| Audit corrections 2026-11-29 | the viewer-audit pass (B13, B15-B19, D40, E45, O-VSPEC-7, A3, A8, F54, F55, F56): `make host-tests`; `make viewer-test`; `make viewer-test-e2e` (full); `make lint`; `make type-check` | Full host suite: 1624 tests, OK. Viewer unit: 147 passed. Viewer e2e, every spec: 327 passed. Lint and type-check clean. The A3 size-beside test was red before the code (`'pbrify' != 'pbrify~2'`); the B13 tests were red before their code; the A8 two-unit isolation test proves R-HD-141 already held. Not run: `launch-check`; no write to the live store. Look checks: operator check (`OPERATOR-CHECKS.md`) |
| D-items 2026-11-29 | D37/D38/D39/D41/D42/D43/D44: `terrainPackage` rename; `skin_names.json` canonical pattern; `hd_textures.py code` single-source hash; process-per-click design note; single-resolver and pick-model documentation. `make host-tests`; `make viewer-catalog`; `make viewer-test`; `make viewer-test-e2e` (full); `make lint`; `make type-check` | Full host suite: 1632 tests, OK (new `CodeTest`, the `code` command needs no dataset). Viewer unit: 147 passed (the `skin-choices` pattern-equality check was red before the anchor fix). Viewer e2e, every spec: 327 passed (`texture-index-code` starts a real server that reads the hash from the pipeline). Lint and type-check clean. Not run: `launch-check`; no write to the live store |