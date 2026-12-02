# AUDIT: viewer requirements, specifications and implementation

Date: 2026-11-29. Author: agent, on operator order. Status: findings only, no fixes applied by this document.

Scope read in full: `docs/requirements/REQ-VIEWER.md`, `docs/requirements/REQ-HD-TEXTURES.md`,
`docs/requirements/REQ-PHOTOCRAFT.md` (viewer rows), `docs/specifications/SPEC-VIEWER.md` (1572 lines),
`docs/specifications/SPEC-HD-TEXTURES.md` (1106 lines), the hdtex and webviewer implementation behind
every finding, and the live texture store (read-only).

Trigger: a 2x upscale ask on `assets\textures\belshirtreea_diffuse.dds` produced a second variant
(`pbrify~2@1024`) beside the kept one, while the window listed further sizes. Operator order:
one ask produces exactly the selected variant, no side effects.

Root cause in one line: the layout migration wrote `tiles: true` into old entries; the tiling
heuristic now says false for many of them; R-HD-91/158 then force a beside-revision for every
request on them; and the window lists every kept size of every recipe, including pre-fix
leftovers. No auto-retry exists anywhere in the code.

Severity key: HIGH breaks an operator rule or produces wrong data; MED misleads a reader or an
operator; LOW hygiene.

## A. Requirements that contradict each other

### A1. R-HD-124 vs R-HD-158/91 (HIGH)
- R-HD-124 (`REQ-HD-TEXTURES.md:114`): two requests with the same input, model and resulting
  size MUST give one variant.
- R-HD-158 (`REQ-HD-TEXTURES.md:139`) and R-HD-91 (`:130`): a request of a kept variant whose
  edges are of the other rule MUST make a new revision id beside it, never overwrite.
- Both rules are obeyed at once today: `pbrify@1024` and `pbrify~2@1024` exist for the same
  input, model and size. The rules cannot both hold.
- Fix: operator decision. Proposed: revise R-HD-158 so an unnamed kept variant is remade in
  place; named or baked variants keep the beside-revision rule.

### A2. R-HD-97 vs SPEC-HD-TEXTURES 4.3 (HIGH)
- R-HD-97 (`REQ-HD-TEXTURES.md`): nothing is upscaled unless asked for.
- SPEC 4.3 (`SPEC-HD-TEXTURES.md:148`): "A variant whose input is not made yet makes the input
  first." One ask produces extra variants the operator did not select.
- The chain input also gets a revision id different from the asked id, compounding A1.
- Fix: a request makes only its own variant; a missing input is a refusal with the reason, or
  an explicit separate ask. Operator decision.

### A3. R-HD-86 vs add_size and the migration (HIGH)
- R-HD-86: making one variant MUST NOT change another.
- `add_size` (`SPEC-HD-TEXTURES.md:389-397`) rewrites a kept entry to add a size.
- `storemigrate.py:52` rewrote every entry of the store.
- Fix: state the entry-rewrite exception in R-HD-86, or move sizes out of the shared entry.

### A4. R-HD-158 vs the operator order of 2026-11-29 (HIGH)
- R-HD-158 is an operator rule (never overwrite a kept variant). The new order (one ask, one
  variant, no side effects) cannot be met while 158 stands for unnamed variants.
- Fix: operator revises 158. This document does not change it.

### A5. R-HD-136 vs R-VIEW-133 as revised 2026-11-29 (HIGH)
- R-HD-136 (`REQ-HD-TEXTURES.md:163`): changing a skin MUST NOT change the bake until the
  operator bakes again. The bake is a snapshot.
- Today's Save to Skin change auto re-bakes (`REQ-VIEWER.md:303`, SPEC-VIEWER 17.6.2), so the
  bake always equals the last save. The snapshot rule is dead in practice.
- Fix: operator decision. Keep the re-bake and revise 136, or revert the re-bake.

### A6. R-PC-56 vs today's R-VIEW-133 (HIGH)
- R-PC-56 (`REQ-PHOTOCRAFT.md:178`, operator): a transfer MUST change no skin and no bake, and
  MUST NOT offer to. The edited variant is saved to a skin as any variant is.
- Saving an edited pick now re-bakes (A5), so the transfer path changes a bake indirectly.
- Fix: same decision as A5.

### A7. R-VIEW-115 vs R-HD-123/121 (MED)
- R-VIEW-115 (`REQ-VIEWER.md:316`): output size chosen from a list (1024, 2048, 4096).
- R-HD-123/121: factor 2x/4x of the input side, capped. The dialog offers factors
  (`SPEC-VIEWER.md:1341`); 115 was never revised.
- Fix: revise 115 to factor wording.

### A8. R-HD-141 vs SPEC 5.2 (HIGH)
- R-HD-141: a unit bake MUST change that unit only.
- SPEC 5.2 (`SPEC-HD-TEXTURES.md:733`, marked plan) admits a shared actor is not copied apart,
  so a unit bake changes every unit that uses the actor.
- Fix: copy the actor per baked unit, or revise 141. Operator decision.

### A9. R-HD-161 vs the live store (HIGH)
- R-HD-161 (`REQ-HD-TEXTURES.md:129`): a program MUST NOT write an entry that holds `accepted`.
- 244 live entries hold the program-written blanket mark "the map had it before the store had
  limits" (example: store `belshirtreea_diffuse.dds-729693c8f89a434c/pbrify/entry.json`).
- `store.write_recipe` now refuses the key, but the store still carries the marks.
- Fix: one-time remediation on explicit operator order; the store is read-only otherwise.

### A10. R-VIEW-2/3 vs history (MED)
- R-VIEW-2/3: adding a game or format MUST take no core edit.
- SPEC admits the second game came with core edits (`SPEC-VIEWER.md:532`).
- Fix: mark the rule as not met and plan the extension points, or revise the rule.

## B. Requirements the code or spec violates

### B11. R-VIEW-10: tests in TypeScript strict (MED)
- All viewer tests are `.mjs` JavaScript. SPEC admits it (`SPEC-VIEWER.md:538`).
- Fix: convert tests to strict TS, or revise the rule with operator word.

### B12. R-VIEW-14: tests must not reach internals (MED)
- Tests read internals; the typed test object is marked plan (`SPEC-VIEWER.md:541`).
- Fix: build the typed test surface, or revise.

### B13. R-VIEW-90: every requirement a deciding test with a negative (HIGH)
- SPEC 17.8 lists about 15 "Not tested" rows; section 12 says the passing runs cover "the
  today rows only" (`SPEC-VIEWER.md:571,1533-1545`).
- Fix: write the missing tests or record operator waivers per row.

### B14. R-VIEW-111: 250 ms bound untested (MED)
- SPEC states a time bound is not tested (`SPEC-VIEWER.md:508,1128`).
- Fix: a timing test with a window wider than the bound, or an operator waiver.

### B15. R-VIEW-111 vs the judge route (HIGH)
- The rule: MUST NOT run the texture tooling to show a state.
- The judge route runs `index --asset` to show states (`SPEC-VIEWER.md:1044,1232`).
- Fix: judge reads the index only; the index write moves to the change path.

### B16. R-VIEW-112: viewer must not decide the original itself (MED)
- 17.2 falls back to "the game's own listing" when the table lacks the asset
  (`SPEC-VIEWER.md:1132`).
- Fix: remove the self-decision path; an unknown asset is an error state.

### B17. R-VIEW-64: no message dropped (MED)
- The window's reread failure goes to `console.error` only and never to the page message log
  (`texturewindow.ts:234`).
- Fix: route it through the message log like every other failure.

### B18. Tiling rule rests on an agent heuristic (HIGH)
- R-HD-12/91 are operator rules about tiled edges. The tiling decision itself is a 1%
  triangle-share threshold chosen by the agent on 2026-11-26, with no operator number
  (`SPEC-HD-TEXTURES.md:667-696`, `scripts/hdtex/sc2/m3tex.py:39`, `modelindex.py:226`).
- The heuristic flipped for belshirtreea between 11-24 and 11-29; raw per-model values not
  yet collected.
- Fix: operator sets the rule or accepts the heuristic in writing; collect raw values first.

### B19. "held" semantics: spec vs code (HIGH)
- SPEC: held = the record names the variant AND the file at the recorded place has the
  recorded hash (`SPEC-VIEWER.md:1121`).
- `owner_state` compares only the variant map, no file hash (`view.py:269-271`).
- A replaced file with the same name reads as held. Fix: compare the hash.

### B20. O-VSPEC-7 still open after today's fix (HIGH)
- `held` and the new `packaged` flag are owner-only (`view.py:252`, `SPEC-VIEWER.md:626`).
- A unit showing its model's bake still gets the wrong amber line.
- Fix: resolve the bake chain per asset before deciding held/packaged.

## C. Spec vs code, and stale documents

### C21. SPEC-VIEWER 17.3 pick baseline stale (MED, agent omission of 2026-11-29)
- 17.3 still says the baseline is "the skin Save to Skin sets first"
  (`SPEC-VIEWER.md:1188-1195`); 17.6.2 now says `applyBase`, what the game shows
  (`:1461-1470`). One was updated today, the other was missed.
- Fix: align 17.3 with 17.6.2.

### C22. SPEC-VIEWER 17.2 owner table lacks `packaged` (MED, agent omission of 2026-11-29)
- The field was added to `owner_state` today; the table at `SPEC-VIEWER.md:1094-1102` does
  not document it. Fix: add the row.

### C23. SPEC-VIEWER header and section 12 status stale (MED)
- Header says section 17 "not built"; section 12 rows are marked plan
  (`SPEC-VIEWER.md:4-7,575-576,986-988`), while 17.8 lists passing runs of 2026-11-26 and
  2026-11-29. Fix: sync status to the run record.

### C24. SPEC-VIEWER 11 Save to Skin test row stale (LOW)
- Says no e2e test "since skin-editor deleted" (`SPEC-VIEWER.md:489`); 17.8 now names
  `texture-save-apply`. Fix: update the row.

### C25. SPEC-VIEWER 13 full-run record stops at 2026-11-24 (MED)
- `full102` is the last recorded full run (`SPEC-VIEWER.md:599-604`); SPEC-HD-TEXTURES 10
  records full e2e runs of 11-26 (321 passed). Fix: one run record, referenced from both.

### C26. Patch count stale (LOW)
- SPEC-VIEWER 9 says "56 today" (`:336`); the build holds 59. Fix: update or derive the count.

### C27. O-VSPEC-2 stale (LOW)
- "Hooks have not been seen on .ts" (`SPEC-VIEWER.md:623`); hooks run on every commit now.
  Fix: close the point with the evidence.

### C28. SPEC-HD-TEXTURES header plan marks stale (MED)
- 4.3/4.6/4.8/4.9/5.2/7 marked plan (`:4-6`); all built and host-tested except the 5.2 actor
  copy (A8). Fix: sync, keep 5.2 honest.

### C29. REQ headers "not built" stale (LOW)
- `REQ-VIEWER.md:9-11`, `REQ-HD-TEXTURES.md:7-8` for sections long built. Fix: sync.

### C30. SPEC-VIEWER 16.14 says "size", code says factor (LOW)
- `SPEC-VIEWER.md:967` vs 17.5 and the dialog. Fix: factor wording (with A7).

### C31. Mis-citations (MED)
- `requests.py:369` cites R-HD-123 for keep-one-size; R-HD-123 is size/cap only. The
  keep-one-size choice was the agent's, admitted to the operator on 2026-11-29.
- SPEC-VIEWER 17.4 (`:1330`) cites R-HD-137 for "no skin offered for a bake"; 137 is the
  New Skin N rule.
- Fix: correct both citations; give keep-one-size its own id and authorship.

### C32. SPEC 4.7 "never written again" vs add_size (MED)
- `SPEC-HD-TEXTURES.md:389-400`: kept variants are never written again, then add_size writes
  a kept entry two paragraphs later. Fix: state the exception (with A3).

### C33. One size per request vs accumulated sizes (HIGH)
- A request keeps one size, but `size_refusal` accepts any offered half by id
  (`variants.py:288-341`), entries accumulate sizes across requests, and the window lists
  them all (`view.py:79`). The operator sees "all variants" after one ask.
- Fix: decide the listing rule (asked size only, or all kept sizes labelled by age) and the
  removal path for old sizes; operator decision.

## D. Convoluted mechanisms

### D34. The migration invents data (HIGH, root cause)
- `storemigrate.py:52`: every pre-key entry got `tiles: true` blanket. The tiling heuristic
  now says false for many of them, so they read edges-off, so every request on them makes a
  beside-revision (A1). This is the systemic cause of the 2026-11-29 screenshot.
- Fix: correct `tiles` from the heuristic in a one-time remediation on operator order; never
  invent data in a migration again.

### D35. Four size notions (HIGH)
- Factor size, recipe own size, offered halves, kept files. `offered_sizes`, `sizes_of`,
  `factor_side`, `size_refusal`, `add_size` each decide a different subset
  (`variants.py:269-341`, `store.py:151-161`).
- Fix: one size model, one place; the others derive from it.

### D36. Three revision/serve notions (HIGH)
- `results.served` loop (`results.py:108-124`), the server-side remake skip, and the 30 s
  wait. The same rule lives in Python and TypeScript (`SPEC-VIEWER.md:1054-1066`).
- Fix: one decision point in Python; the server only reports it.

### D37. Three pick notions in the window (MED)
- `picks`, `compared`, `highlighted`/`baseOf` (`texview/main.ts:110-146,192`).
- Fix: one selection model with derived views.

### D38. Two `packaged` shapes for one word (MED)
- Owner boolean vs texture object `{variant,held}` (`shared/textures.ts:150,236`).
- Fix: one shape, or two names.

### D39. "In game" means after-build instead of what shows (HIGH)
- `tiles.ts:121-135`, `REQ-VIEWER.md:301`. Today's amber warning patches the lie instead of
  fixing the meaning. Fix: show the current package state; label the build state separately.

### D40. `baked` true when the bake names original (MED)
- The tile can read "original, baked" plus a not-packaged warning about a bake that does not
  affect the asset (`tiles.ts:124`). Fix: baked means this asset's pixels come from a bake.

### D41. Three sources of truth (HIGH)
- Store files, sqlite index copy, package record; plus a code hash of every `.py` duplicated
  in TS to decide reindex (`SPEC-HD-TEXTURES.md:511-614`, `SPEC-VIEWER.md:1019-1031`).
- Fix: files are the truth; the index is a cache with one invalidation rule in one language.

### D42. Process-per-click architecture (MED)
- Every change spawns the CLI; requests outlive the server; state read by polling
  `request.json` + pid + start time; WAL busy waits; a schema mismatch empties the whole
  index (`SPEC-HD-TEXTURES.md:363-405,599-607`).
- Fix: acceptable for a single-operator tool, but document it as the design instead of as accidents.

### D43. Skin-name rule implemented twice (MED)
- Python `check_name` and TS `skinNameRefusal`, kept in sync by a shared json and tests
  (`SPEC-HD-TEXTURES.md:265-266`). Fix: one implementation; the other calls it.

### D44. Three "what shows" resolutions (HIGH)
- Bake chain, skin chain, preview chain each resolve differently (`view.py:235-241`,
  `SPEC-HD-TEXTURES.md:722-723`, `SPEC-VIEWER.md:1307-1323`).
- Fix: one resolver, used by all three.

## E. Poor practices

### E45. Dataset fingerprint uses mtime instead of content (HIGH)
- `datasets.ts:171` (`signature()` hashes map file mtimes). Any rebuild or touch marks every
  dataset changed; on 2026-11-29 two unit specs failed until `make viewer-catalog` ran.
- Fix: content hash, or an explicit rebuild step with a clear error.

### E46. Test base store kept between runs (MED)
- A stale catalog signature turns environmental drift into apparent code failures
  (`SPEC-VIEWER.md:500-505,1030`). Fix: rebuild the base store per run, or check the signature
  before the suite and fail with the reason.

### E47. Agent numbers inside operator rules (HIGH)
- Near bands, 250 ms, 1% tile share, revision naming, served loop, drag 12 px/150 ms: all
  marked agent but binding (O-VIEW-6/7, O-HD-9/10, `SPEC-HD-TEXTURES.md:416-420,684`).
- Fix: operator accepts each number in writing, or the rule moves to agent-authored status.

### E48. Open points never closed (MED)
- O-HD-9, O-HD-10, O-VIEW-6, O-VIEW-7, O-VSPEC-1/3/6/7 open after weeks; O-VSPEC-7 re-bit on
  2026-11-29. Fix: close or schedule each with a date.

### E49. Tests deleted with a feature (HIGH)
- "Not tested (removed 2026-11-25)" rows leave operator requirements unproven: R-VIEW-34
  page question, 138-140, 142-143, 145-146, 150, 154 partly (`SPEC-VIEWER.md:546,1533-1545`).
- Fix: rewrite the tests against the surviving surface, or record waivers.

### E50. Blanket accepted marks (HIGH)
- See A9. A guard now forbids what a program already wrote 244 times. Fix: remediation on
  operator order.

### E51. Cross-frame untyped channel (MED)
- `Reflect.get/set(window,'hdtex')`, `window.scobaeditor` globals against R-VIEW-12's "no
  shared untyped object" (`texturewindow.ts:110-124`, `texview/main.ts:468`).
- Fix: a typed message channel, or revise R-VIEW-12.

### E52. e2e fragility accepted as normal (MED)
- Serialized browser starts after lost GL contexts (runs e2e17-23); known-failing specs
  under load are listed instead of fixed (`SPEC-VIEWER.md:494-521`).
- Fix: fix the context loss or quarantine with an operator-visible reason and a date.

## F. Unmaintainable structure

### F53. Size hooks shape the design (MED)
- The 512-line / 56-file limits drove the 2026-11-29 split into `combat/`, `combat_parts/`,
  `tests/keys/`, `recorders/`. The split satisfies counters and misses cohesion.
- Fix: accept the constraint, but split by responsibility rather than by line count alone.

### F54. God objects and functions (MED)
- `TileState` about 20 fields (`tiles.ts:25-47`); `saveTo` about 100 lines of dialog closures
  (`skins/actions.ts:196-260`); `texview/main.ts` at 507 lines, one under the limit.
- Fix: split by responsibility before the next change forces it.

### F55. Specs as append-only logs (HIGH)
- SPEC-VIEWER 1572 lines, SPEC-HD-TEXTURES 1106: run tables, withdrawn ids and stale status
  headers mixed into normative text; the same fact stated in 3-4 places drifts (C21-C33).
- Fix: normative text in one place per fact; run records in a separate dated file.

### F56. Duplicated normative prose (MED)
- REQ and SPEC restate each rule twice; the 2026-11-29 change needed edits in 5 places and
  still missed 2 (C21, C22). Fix: SPEC cites the REQ id instead of restating it.

## Live-store evidence (read-only, 2026-11-29)

Asset folder: `belshirtreea_diffuse.dds-729693c8f89a434c` under
`/mnt/ws-fast/sc2work/build/texture-store/sc2/variants/`.

- `pbrify/`: `1024.dds` and `2048.dds`, both 2026-11-24 17:37 (pre keep-one-size).
  `entry.json` rewritten 2026-11-26 13:44 by the migration; `tiles: true`; blanket
  `accepted` mark. Both sizes read `edgesOff: true` against today's `tiles: false`.
- `pbrify~2/`: made 2026-11-29 11:01 by the 2x ask; one file `1024.dds`; `tiles: false`;
  blocked (`fidelity_corr` 0.568, `seam` 33.787). This is the beside-revision of A1/D34.
- `pbrify@2048+seedvr2/`: `request.json` open at 11:05, a separate ask.
- No auto-retry exists; Ask Again is manual.

## Decisions needed from the operator

1. A1/A4: remake unnamed kept variants in place (revise R-HD-158), or keep beside revisions.
2. A5/A6: keep the save re-bake (revise R-HD-136, R-PC-56), or revert it.
3. A2: a missing chain input is a refusal, or an explicit separate ask.
4. A9/D34/E50: one-time store remediation (strip blanket marks, correct `tiles`), run by the
   operator; the store stays read-only otherwise.
5. C33: listing rule for accumulated sizes, and the removal path for old sizes.
6. B18/E47: accept or replace the agent numbers (tile share, bands, timings).

## Proposed execution order (after the decisions)

1. Doc repairs: C21-C32, then the rule revisions the operator chose. Docs first.
2. Red tests with negatives: one ask one variant; in-place remake; named/baked beside;
   no pruning inside a request; held hash; packaged consistency; listing rule.
3. Code: `results.served`, `view.owner_state`, tile state, dataset signature, message log.
4. Tiling diagnosis: raw per-model values for belshirtreea, recorded before any store write.
5. Runs: one scenario group while iterating, full suite once, read summary.txt before
   reporting. No game launch without the operator's word.

## Resolution log (operator decisions and work, 2026-11-29)

Operator decisions:
- A1/A4: keep beside revisions (R-HD-158 stands). O-HD-11 closed.
- A5/A6: revert the save re-bake (R-HD-136, R-PC-56 stand). Done in code and tests.
- A2: keep make-input-first (R-HD-97 revised).
- A3: sizes moved out of the shared entry (R-HD-86 revised). Done in code and tests:
  a new size is a revision variant beside (`results.served`, `keptrecipe.beside`), the
  kept entry is never rewritten. No live-store migration needed.
- A7: R-VIEW-115 revised to factor. A8: R-HD-141 stands; the copy is already per unit
  (the owner model links each unit to the actor of its own id, so no actor serves two
  units). Proven by a two-unit isolation test; the misleading [plan] corrected. In-game
  showing (E-1/E-2) is an operator check. A10: R-VIEW-2/3 marked not-met, extension points planned.
- C33: the window lists every file the store holds. O-HD-12 closed.
- O-HD-9 (refuse unless accepted), O-HD-10 (fast for pbrify data), O-VIEW-7 (keep band),
  O-PC-14 (approve words), O-PC-16/O-PCS-5 (share sessions), O-VSPEC-1/3 (keep): closed.
- O-VIEW-6: the 250 ms deleted. O-VSPEC-2: closed. O-VSPEC-7: fix held + name the baker.
- B18/O-HD-14: the 1% tile rule accepted; raw values prove belshirtreea does not tile.
- Look-checks O-HD-1..8 / O-PC-1..6 accepted, moved to OPERATOR-CHECKS.md.

Done and verified (final 2026-11-29: host 1632 OK, viewer unit 147, full viewer e2e 327,
lint + type-check clean):
- C21-C32 doc sync; rule revisions; open points closed; look-checks moved.
- A3/D35 size model: a new size is its own revision variant beside the kept ones
  (`results.served` passes over a sound recipe lacking the size; `requests._make` cuts
  the revision via `keptrecipe.beside`). The kept entry stays byte for byte; no job when
  planes are kept; the new variant carries no acceptance mark. `store.add_size` is no
  longer used by a request. Tests rewritten to the beside model: `test_requests`,
  `test_requests_kept` (`OneSizeTest`, `ChainTest`), `test_index`, `test_removal`,
  `test_sc2_owners`. The viewer reads the index's variant ids, so it follows unchanged.
- Save-to-Skin re-bake reverted (picks-only); `texture-save-apply` rewritten.
- B15 show path reads index only (judge is a change); B16 viewer reports unknown instead of
  guesses (404); B17 reread failure to the message log; B19 held compares the file hash.
- O-VSPEC-7 held follows the bake below; `baker` names the baker; `test_view_owner` 10 tests.
- D40 baked is per asset; E45 dataset fingerprint is a content hash (catalog rebuilt).
- B13 done: stepping logic (`stepper`, unit), Include in preview (`texture-save-apply`),
  R-VIEW-139 skin list open (`texture-skins`), R-VIEW-138 menu drag (`texture-skins`),
  R-VIEW-142 click/drag and R-VIEW-143 Ctrl quarter (`camera`), R-VIEW-150 stored
  sensitivity (`viewer`) and Ctrl-on-stored (`camera`).
- D36 found already consolidated: the server reads the pipeline's `remake`, it does not
  re-derive the serve rule. No code change needed.
- F54: `saveTo` split into `prepareDraft` (dialog setup and controls) and the save action
  (`skins/actions.ts`); type-check and `texture-save-apply`/`texture-skins` e2e pass.
  `TileState` is left flat: it is the deliberate test-read snapshot (R-VIEW-14) and no
  god object; nesting it would break the test contract. `texview/main.ts` is under the limit.
- F55: run logs extracted to dated files `RUNS-HD-TEXTURES.md` and `RUNS-VIEWER.md`; the
  specs keep a pointer and cite runs by name. New A3/A8/F54 rows added there.
- F56: both spec headers state the cite-don't-restate convention (a rule lives once in its
  REQ; the spec cites the id). Stale status headers synced (A3/A8 built, O-VSPEC-7 closed).
- Store remediation scripts written and dry-run verified: `scratch/store_remediate.py`
  (244 blanket marks), `scratch/store_tiles.py` (155 wrong tiles). Operator runs --apply.
- Tiling probe `scratch/tiling_probe.py`: belshirtreea 23050 triangles, 0 spans.

D-items done and verified (2026-11-29):
- D38: the texture-level object is now `terrainPackage`; the owner/In-game boolean keeps
  `packaged`. Two names, one word each. Host (`test_index`, `test_index_sync`), type-check,
  viewer unit pass.
- D43: `skin_names.json` holds the canonical `pattern` (single source). `skins.check_name`
  reads it; the viewer's `SKIN_NAME` is proven equal to it (`skin-choices` unit). Host skin
  tests pass.
- D41: the code hash lives only in Python (`view.code`, new dataset-free `hd_textures.py code`
  command). The server's `pipelineCode` reads it from the pipeline instead of re-hashing the
  files. Host `CodeTest`, type-check, `texture-index-code` e2e (real server) pass.
- D42: process-per-click documented as the chosen design of a single-operator tool (SPEC 4.7).
- D44: the bake chain has one resolver, `view.shown_now`, written as `owner.shows` and read by
  the viewer everywhere (In game, `applyBase`, tile actions). The skin chain and preview
  availability rules are presentation and add no second resolution. Documented at the resolver.
- D39: the In game tile labels two axes apart: the variant the bake chain resolves now, and the
  build state of the package (`gameNote`: none yet, or modified externally). Documented.
- D37: the pick model is one selection (`picks`) with derived views (`compared`, `pickedOf`,
  `shownOf`, highlight); `baseOf` delegates to the shared `applyBase`, the single baseline the
  save dialog also uses. Documented.

Remaining (operator):
- Individual review of the code-written requirement rows (O-VIEW-1/4, O-VSPEC-6): with the
  operator, now that the code work is done.
- Store remediation `--apply` (store_remediate.py, store_tiles.py): the operator runs it.