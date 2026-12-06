# SPEC-RESHADE-CRT: The SCOBA CRT Wrap

**Date:** 2026-12-05
**Requirement:** [REQ-RESHADE-CRT](../requirements/REQ-RESHADE-CRT.md).

## 1. The chain

StarCraft II renders with Direct3D 9 (`GraphicsApi=Direct3D9` in
`Variables.txt`). Under GE-Proton the prefix's `d3d9.dll` is DXVK's. The
CRT launch stages ReShade's `ReShade64.dll` as `d3d9.dll` beside
`SC2_x64.exe` in `Versions/Base*`; Wine loads the app-local native DLL
first (`WINEDLLOVERRIDES=d3d9=n,b`), and ReShade hooks the system
`d3d9.dll` (DXVK) underneath:

```
SC2_x64.exe -> d3d9.dll (ReShade) -> system32\d3d9.dll (DXVK) -> Vulkan
```

ReShade's FX compiler needs the native Microsoft `d3dcompiler_47.dll`;
Proton ships only the Wine builtin, so the native one is staged beside it
(`d3dcompiler_47=n,b`).

`RESHADE_BASE_PATH_OVERRIDE` points at the install's `game` folder as a
Windows path (`Z:\...`, the prefix maps `Z:` to `/`). ReShade reads
`ReShade.ini`, the preset, the shaders and writes `ReShade.log` there; the
game folder stays clean of it. Only the two DLLs are staged per launch.

## 2. The install

`scripts/setup/reshade.sh`, sourced by `deps.sh`, run by
`make install-reshade`. Installs to `SC2_BUILD/reshade`:

| File | Source | Pin |
| --- | --- | --- |
| `ReShade64.dll` | `ReShade_Setup_6.8.0.exe` (7z extract) | sha256 of the setup and of the DLL |
| `d3dcompiler_47.dll` | Firefox 62.0.3 win64 installer, `core/d3dcompiler_47.dll` (the winetricks source) | sha256 of the installer and of the DLL |
| `game/reshade-shaders/Shaders/crt-royale.fx` + `crt-royale/` | crt-royale-reshade v2.1.0 tarball | sha256 of the tarball and of the `.fx` |
| `game/reshade-shaders/Shaders/ReShade.fxh` | crosire/reshade-shaders master | sha256 of the content |
| `game/ReShade.ini`, `game/ReShadePreset.ini` | `scripts/setup/reshade/` | the repo's bytes |
| `game/LICENSE-crt-royale.TXT` | the tarball | GPL-2.0 |

`pins.txt` records every pin, the sha256 of the two repo templates and of
each patch in `scripts/setup/patches/crt-royale/`. A run skips when
`pins.txt` matches and the key files exist; a changed template or patch
makes a new install. The launcher reads the two DLL lines to know which
staged files are its own.

The config skips ReShade's tutorial (`[OVERLAY] TutorialProgress=4`, the
value "Skip Tutorial" writes), so no banner shows on load (R-CRT-8). The
overlay itself opens only on the Home key.

### 2.1 The DX9 patch

crt-royale v2.1.0 (and upstream master) aliases `texMaskedScanlines` onto
`texBeamConvergence` under DX9 to save a buffer. The `applyPhosphormask`
pass samples `samplerBeamConvergence` while rendering into that same
texture: D3DCompile reports X3020 and the read is undefined, which blacks
out the masked image (operator 2026-12-05: "broken af"). The patch
`0001-dx9-masked-scanlines-own-texture.patch` gives the buffer its own
texture unconditionally. No pass samples both textures at once, so the
DX9 sampler limit is not reached. Applied with `patch -p1` (the unpacked
archive is no git work tree).

## 3. The launcher

`scripts/launch-scoba.sh`, after the window log, before `DRY_RUN`:

- `SCOBA_RESHADE` (0 or 1, default 0; any other value stops the launch).
- `RESHADE_HOME` = `SCOBA_RESHADE_HOME` or `SC2_BUILD/reshade`.
- With 1: find the `Versions/Base*` folder holding `SC2_x64.exe`; fail
  when the install is missing (`make install-reshade`) or the prefix maps
  no `Z:`; copy the two DLLs when they differ; export
  `RESHADE_BASE_PATH_OVERRIDE` and `WINEDLLOVERRIDES`; log
  `reshade: CRT_Royale preset, base <path> (d3d9=n,b;d3dcompiler_47=n,b)`.
- With 0: remove each staged DLL whose sha256 matches its pin line
  (`ReShade64.dll` for `d3d9.dll`); log `reshade: removed staged <name>`.
  A file that does not match is never touched.

## 4. The entry

`scripts/install-dock-icon.sh` sources `scripts/paths.sh` and writes
`scoba-crt.desktop` (`SCOBA CRT`) beside the plain and FG entries: same
icon, same three actions, `SCOBA_RESHADE="1"` (and `SCOBA_RESHADE_HOME`
when set at install time) in every Exec line, through the launch dialog.
It fails before writing any entry when the install is missing. The entry
is added to the GNOME favorites. `scripts/launchui/actions.js` carries the
hint for the missing-install failure.

## 5. Tests

Host (`make host-test ARGS=...`):

- `testkit.tests.test_install_dock_icon`: the CRT entry, its environment
  on all four Exec lines, the favorites, the GPU and home overrides, the
  missing-install refusal; the plain and FG entries carry no
  `SCOBA_RESHADE`.
- `testkit.tests.deps.test_deps_reshade`: the provisioning steps and
  their order, the pins record, the applied patch, the idempotent second
  run, a changed hash, a missing tool, a patch that does not fit, the
  check lines.
- `testkit.tests.test_launch_reshade`: `DRY_RUN` staging against a
  scratch game and prefix; the base path and overrides in the log; the
  un staging; a foreign DLL kept; the missing-install and bad-value
  refusals; the home override.

In game (R-CRT acceptance): a `SCOBA_RESHADE=1` launch of the built map,
then a plain launch. The proof is ReShade's log and the staged files; a
screenshot proves nothing here. The look is O-CRT-1.

## 6. Runs

| Run | What it showed |
| --- | --- |
| 2026-12-05 23:27 (first CRT launch) | ReShade 6.8.0 loaded from the staged `d3d9.dll`, hooked Direct3DCreate9, compiled crt-royale.fx **with X3020**; the image was black (operator). |
| 2026-12-05 23:33 (patched CRT launch) | crt-royale.fx compiled with no X3020; game process alive. Operator: "looks good". |
| 2026-12-05 23:39 (overlay-hidden CRT launch) | Config carries `[OVERLAY] TutorialProgress=4`; compiled with no X3020; no tutorial banner on load. |
| 2026-12-05 23:40 (plain launch, negative) | Removed both staged DLLs (`reshade: removed staged ...`), started a new game process, and left the earlier ReShade log byte-for-byte unchanged (no ReShade loaded). |
