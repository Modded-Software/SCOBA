# REQ-RESHADE-CRT: A SCOBA CRT Launcher Icon

**Date:** 2026-12-05
**Status:** Asked by the operator on 2026-12-05: provisioning for another
SCOBA launcher icon that wraps the game into ReShade and enables the best
possible free CRT shader. The agent's wording rather than a quote.

The specification lists the state of each requirement.

## 1. Scope

In scope:

- the dock entry `SCOBA CRT` and its actions;
- the provisioning of ReShade, the native HLSL compiler, the CRT shader
  and its preset (`make install-reshade`);
- the staging of ReShade beside the game executable for a CRT launch, and
  its removal for every other launch.

Out of scope:

- the look of the CRT effect: an operator check (O-CRT-1);
- the plain `SCOBA` and `SCOBA FG` entries beyond staying clean of ReShade;
- ReShade's in-game overlay and its tuning by hand.

## 2. Definitions

- **ReShade**: crosire's post-processing injector, version 6.8.0, loaded as
  a `d3d9.dll` proxy beside `SC2_x64.exe`. The game runs Direct3D 9
  (`GraphicsApi=Direct3D9`); under GE-Proton the system `d3d9.dll` is
  DXVK's, so ReShade sits above DXVK.
- **CRT shader**: `crt-royale` v2.1.0, the ReShade port by akgunter of
  TroggleMonkey's libretro shader, GPL-2.0. The package crosire's own
  `EffectPackages.ini` names. Free and the most complete CRT simulation
  available for ReShade.
- **The install**: `SC2_BUILD/reshade`, made by `make install-reshade`.
- **Staged files**: `d3d9.dll` (ReShade64.dll) and `d3dcompiler_47.dll`
  (the native Microsoft compiler) in the game's `Versions/Base*` folder.

## 3. Requirements

| ID | Requirement |
| --- | --- |
| R-CRT-1 | The installers MUST provision a third entry `SCOBA CRT` beside `SCOBA` and `SCOBA FG`, with the same three instant-launch actions, through the launch dialog, and add it to the GNOME favorites. |
| R-CRT-2 | The CRT entry MUST set `SCOBA_RESHADE=1`. With it, the launcher MUST stage the two DLLs beside `SC2_x64.exe`, set `RESHADE_BASE_PATH_OVERRIDE` to the install's game folder and `WINEDLLOVERRIDES` to `d3d9=n,b;d3dcompiler_47=n,b`, and name both in its log. |
| R-CRT-3 | `make install-reshade` MUST download ReShade 6.8.0, the native `d3dcompiler_47.dll` (from the Firefox 62.0.3 installer, the winetricks source), crt-royale v2.1.0 and `ReShade.fxh`, each checked against a pinned sha256, apply the DX9 patch, and install the config and the preset. A second run MUST do no work. A changed download MUST stop the install. |
| R-CRT-4 | The preset MUST enable the `CRT_Royale` technique. The effect MUST compile without the X3020 error: the DX9 patch gives the masked-scanlines buffer its own texture instead of aliasing it onto the texture the mask pass samples. |
| R-CRT-5 | Every launch without `SCOBA_RESHADE=1` MUST remove the staged DLLs when they match the pins, and MUST NOT touch a `d3d9.dll` or `d3dcompiler_47.dll` that does not match. The plain and FG entries MUST NOT set `SCOBA_RESHADE`. |
| R-CRT-6 | The dock installer and a `SCOBA_RESHADE=1` launch MUST fail before writing an entry or starting the game when the install is missing, naming `make install-reshade`. Any other `SCOBA_RESHADE` value MUST stop the launch. |
| R-CRT-7 | `make deps-check` MUST report the install as OK when it matches its pins, OPTIONAL otherwise. |
| R-CRT-8 | The config MUST skip ReShade's tutorial (`[OVERLAY] TutorialProgress=4`), so no banner shows on load (operator 2026-12-05). The overlay opens only on its key (Home). |

## 4. Acceptance

| ID | Check |
| --- | --- |
| AC-CRT-1 | Host tests: the entry, its environment, the favorites, the missing-install refusals (`test_install_dock_icon`); the provisioning steps, pins and failures (`test_deps_reshade`); the staging and un staging (`test_launch_reshade`). |
| AC-CRT-2 | In game: a `SCOBA_RESHADE=1` launch of the built map starts the game, ReShade's log names the staged `d3d9.dll`, hooks Direct3D 9 and compiles `crt-royale.fx` with no X3020. With `SkipLoadingDisabledEffects=1` a compiled effect proves the preset's technique is enabled. |
| AC-CRT-3 | In game: a plain launch after a CRT launch removes the staged DLLs, starts the game, and leaves the earlier ReShade log untouched. |
| AC-CRT-4 | O-CRT-1: the CRT look. Operator check. |

## 5. Open points

| ID | Point |
| --- | --- |
| O-CRT-P1 | The preset ships the shader author's defaults. Tuning by hand (ReShade overlay, Home key) is the operator's; a tuned preset can replace `scripts/setup/reshade/ReShadePreset.ini`. |
| O-CRT-P2 | The DX9 patch is local. Upstream master carries the same aliasing bug; a fixed upstream release would retire the patch. |

Implementation lives in
[SPEC-RESHADE-CRT](../specifications/SPEC-RESHADE-CRT.md).
