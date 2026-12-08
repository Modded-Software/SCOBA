# SPEC-LAUNCH-DIALOG: Launch Dialog of the Dock Icons

**Date:** 2026-11-26
**Requirements:** [REQ-LAUNCH-DIALOG](../requirements/REQ-LAUNCH-DIALOG.md)

## 1. Requirement state

States: `[built]` = code exists, no test passed; `[host]` = a host test
passed on 2026-11-26 (section 5 names the run); `[operator]` = only a
person can judge it.

The host tests run the real dialog on a display nobody sees, against
scripted commands. They do not build the map and do not start StarCraft II.
No test here clicked a dock icon.

| ID | State | Backed by |
| --- | --- | --- |
| R-DLG-1 | [host] [operator] | What the installers write: `test_install_dock_icon` `test_every_exec_line_goes_through_the_launch_dialog` (both entries, the entry and its action, no `playtest.sh` on an Exec line), `test_the_entry_opens_the_editor_through_the_launch_dialog`. Reinstalled on this machine (section 6). The click: AC-DLG-1, AC-DLG-3 |
| R-DLG-2 | [host] | `test_launch_dialog` `test_the_command_runs_in_the_root_with_the_environment_of_the_entry`: the command sees the window width and the frame generation switch of the dialog's environment, and runs in the project folder |
| R-DLG-3 | [host] [operator] | `tracker_test.js`: steps in order, a marker in the wrong source moves nothing, a missed marker closes the steps between. `markers_test.js`: each step line and each advice message is one the scripts print. `test_clean_start_closes_and_the_game_runs_on`: 8 steps, all done. How the rows look: AC-DLG-4 |
| R-DLG-4 | [host] | `tracker_test.js` `progress: never back, time left only with measured steps`. Dialog tests: fraction 1.0 after a clean start, below 1.0 after a failure; `dialog-times.json` written after a clean start |
| R-DLG-5 | [host] [operator] | `runner_test.js` `output, log file and exit code, in order` (lines from before the run are not reported). `tracker_test.js` `classify`. Dialog tests read the shown log. The colours: AC-DLG-4 |
| R-DLG-6 | [host] | `test_failed_build_stays_open_with_the_error`: the path and the saved text. `test_a_long_log_is_shown_in_time_trimmed_and_saved_whole`: 30 003 lines saved, at most 6000 shown, the last lines kept |
| R-DLG-7 | [host] | `runner_test.js`: a new target is seen once; one that ran before the start is not. `tracker_test.js`: code 0 and no target fails after 60 s |
| R-DLG-8 | [host] | Still open 4.5 s after the end: failed build, start with an error line, editor error, missing tool. `window_test.js`: still open 3 s after Cancel. `test_clean_start_closes_and_the_game_runs_on`: the dialog ends with code 0 by itself. `tracker_test.js`: warnings alone do not keep it open |
| R-DLG-9 | [host] | `test_failed_build_stays_open_with_the_error` (headline, error line with exit code, advice), `test_editor_error_in_its_log_file_is_shown`, `test_a_tool_that_is_not_there_fails_with_the_shell_message` |
| R-DLG-10 | [host] | `window_test.js`: `Copy Log`, `Retry` (second run, old log gone), `Launch Last Build` (runs `launch-built`; hidden after a launch failure) |
| R-DLG-11 | [host] | `window_test.js` `Cancel stops the build and what it started`. `runner_test.js`: the child of the command is stopped too; a command that ignores TERM is killed; also after a detach |
| R-DLG-12 | [host] | `window_test.js`: the question shows, `Keep Running` keeps the build, a later close asks again; `Stop` stops the build and the window closes |
| R-DLG-13 | [host] | `window_test.js`: `Hide` closes and the launcher runs on; a question left open is taken away at the hand-over, its `Stop` stops nothing, the dialog still closes. `test_clean_start_closes_and_the_game_runs_on`: the target runs after the dialog ended |
| R-DLG-14 | [host] [operator] | `test_a_long_log_is_shown_in_time_trimmed_and_saved_whole`: the end of 30 000 lines shows within 20 s. Whether the window answers a click during the flood: operator |
| R-DLG-15 | [host] | `test_install_dock_icon`: both installers fail before writing an entry. `test_deps`: `launch-dialog` is OK, or OPTIONAL with the reason. `make deps-check` on this machine: `OK launch-dialog gjs 18002, GTK 4.14.5, libadwaita 1.5.0` |
| R-DLG-16 | [host] | `test_launch_dialog` `test_check_loads_the_toolkit` |
| R-DLG-17 | [host] | `test_install_dock_icon` `test_the_two_sizes_are_borderless_and_the_rest_is_not`; `test_sc2_configure` `test_launch_sets_the_frame_on_every_launch`. Entries reprovisioned 2026-12-02. That the frame goes is AC-DLG-6, an operator check. |
| R-DLG-18 | [host] [operator] | `test_install_dock_icon`, run 2026-12-07, 24 tests, OK: `test_the_fg_entry_offers_720p_1080p_and_1200p_with_frame_generation_on_gpu0` (names, sizes, no frame, the frame generation switch, no GPU written; negative: `SCOBA` and `SCOBA CRT` get neither the actions nor the names), `test_fg_default_is_gpu0_with_the_game_on_gpu1`, `test_default_entries_leave_gpu_choice_to_the_launcher` (negative: frame generation is not on the game's GPU), `test_one_gpu_for_the_game_and_frame_generation_fails_before_writing_entries`, `test_a_frame_generation_gpu_with_no_render_node_fails_before_writing_entries`. With a wrong default forced (`SC2_DEFAULT_FG_GPU=0000:09:00.0`) 13 of the 24 tests fail. Entries reprovisioned 2026-12-07 15:02, installer log: game GPU `0000:09:00.0`, frame-generation GPU `0000:03:00.0`; `scoba.desktop` and `scoba-crt.desktop` came out byte for byte as before. No launch with this setup was checked: the sizes, the frames and the GPU load are AC-DLG-7, an operator check. |
| AC-DLG-1, 3, 4, 5, 7 | [operator] | Not checked |

## 2. Facts

| ID | Fact | Source |
| --- | --- | --- |
| F1 | This machine has gjs 1.80.2, GTK 4.14.5, libadwaita 1.5.0. libadwaita 1.5 has no `Adw.Spinner`; the step rows use `Gtk.Spinner`. | `scripts/launch-dialog.sh --check` |
| F2 | `gtk4-broadwayd` gives a GTK 4 display with no screen. A window there reports visible and mapped. | `test_launch_dialog` `DialogTest` |
| F3 | The launchers send their output to a log file (`exec >>`), away from the command's pipe. The dialog reads both. | `scripts/launch-scoba.sh`, `scripts/launch-editor.sh`, `markers_test.js` |
| F4 | While an `Adw.AlertDialog` is open on a window, libadwaita takes a close of that window for the dialog. The window's `close-request` handlers do not run. This holds while the dialog goes away too. | probe 2026-11-26; `window_test.js` failed on it before the fix |
| F5 | In the agent's shell a script runs as `/proc/self/fd/N`. `$0` is not its path there. Tests name `SC2_PROJECT_ROOT`, as the entries do. | `test_launch_dialog`, `test_install_dock_icon` red runs 2026-11-26 |
| F6 | The same shell answers a script that does not exist with `BLOCKED` and code 1 instead of bash's 127. The missing tool case is tested with a script that exists. | red run 2026-11-26 |

## 3. Design

### 3.1 Files

| File | Holds |
| --- | --- |
| `scripts/launch-dialog.sh` | The entry point of the entries: finds the project folder and `gjs`, starts `main.js`. `--check` loads the toolkit and opens nothing |
| `scripts/launchui/main.js` | Arguments, the application, one window per start |
| `scripts/launchui/actions.js` | The three actions: command, launcher log, target, steps with their lines. Error and warning patterns. Advice per known failure |
| `scripts/launchui/tracker.js` | The state of one run. No toolkit, no clock of its own |
| `scripts/launchui/runner.js` | The command, its output, the launcher log, the target process, stopping |
| `scripts/launchui/store.js` | The state folder, the step times, the saved log |
| `scripts/launchui/view.js` | The widgets |
| `scripts/launchui/window.js` | Ties them: one queue for lines, exit and target, so their order holds |

### 3.2 Actions and steps

| Action | Command | Launcher log | Target process |
| --- | --- | --- | --- |
| `launch` | `bash scripts/playtest.sh launch` | `launcher.log` | `SC2_x64.exe` |
| `launch-built` | `bash scripts/playtest.sh launch-built` | `launcher.log` | `SC2_x64.exe` |
| `editor` | `bash scripts/launch-editor.sh` | `editor.log` | `SC2Editor_x64.exe` |

Steps of `launch`. The first step begins with the command. The others begin
with their line. The build steps are the layers of the map build
(SPEC-BUILD 3.2, 3.5): the name is the layer's title, the line its marker.

| Step | Line | Where | Before the hand-over |
| --- | --- | --- | --- |
| Prepare the build | | | yes |
| Copy the source map | `layer source: ` | output | yes |
| Double the terrain to 256 | `layer terrain: ` | output | yes |
| Edit the catalogs and the script | `layer data: ` | output | yes |
| Make the map's models, textures and sounds | `layer assets: ` | output | yes |
| Place props, water, resources and flora | `layer world: ` | output | yes |
| Finish the map: occlusion, HD textures, engine ground | `layer finish: ` | output | yes |
| Stamp, line endings, manifest | `layer package: ` | output | yes |
| Validate the map | `layer validate: ` | output | yes |
| Publish the built map | `layer publish: ` | output | yes |
| Stage the map in StarCraft II | `<time> gpu: ` | launcher log | yes |
| Write the clip metrics | `<time> stamp: ` | launcher log | yes |
| Start StarCraft II | `<time> launching ` | launcher log | no |

`launch-built` has `Check the built map` and the last three. `editor` has
`Check the map and the editor` and `Start the editor` (`<time> command: `).

The hand-over is the start of the last step, or the end of the command
with code 0.

### 3.3 The run

- The command runs under `setsid`: a session and a process group of its
  own. The group is stopped as one. The target is in it and outlives the
  dialog.
- The launcher log is read from its size at the start of the run.
- The target is looked for with `pgrep -f`, once a second, from the last
  step on. Processes that ran before the start do not count.
- The end:
  - a new target process: done;
  - a code other than 0: failed, at once;
  - code 0 and no target in 60 s: failed;
  - Cancel, or Stop in the question: cancelled.
- A clean start closes the dialog 2.5 s later.
- Stopping sends TERM to the group, and KILL 3 s later if the command still
  runs.
- A close is asked every 100 ms until the window took it (F4).

### 3.4 Files it writes

In `~/.local/state/scoba/`, or under `XDG_STATE_HOME`:

- `dialog-<action>.log`: the log of the last run of that action;
- `dialog-times.json`: seconds per step of the last clean start, per
  action. The progress bar and the time left use them.

### 3.5 Arguments of `main.js`

- `--root <folder> --action <launch|launch-built|editor>`: what the entry
  point passes.
- `--process <pattern>`: another target pattern. `--report <file>`: the
  state of the dialog as JSON, written when the run ends and when the
  window closes. Both are for the host tests.
- `--check`: print the toolkit versions.

### 3.6 Entries

`scripts/install-dock-icon.sh` and `scripts/install-editor-dock-icon.sh`
write `Exec=env <environment> bash "<root>/scripts/launch-dialog.sh"
<action>`. The environment is the one the entries had. Both run
`launch-dialog.sh --check` first and fail when it fails.

Right-click actions of `SCOBA` and `SCOBA FG` (operator 2026-11-20 and
2026-12-02), each `launch-built` (no build):

| Action | Name | Window |
| --- | --- | --- |
| `built` | Instant Launch (no build) | 1920x1080, framed |
| `w1280` | Instant Launch 1280x800 Borderless | 1280x800, no frame |
| `w1920` | Instant Launch 1920x1200 Borderless | 1920x1200, no frame |

`SCOBA CRT` has the same three. `SCOBA FG` has five (R-DLG-18, operator
2026-12-07), `FG_ACTIONS` in the installer, each `launch-built`:

| Action | Name | Window |
| --- | --- | --- |
| `built` | Instant Launch (no build) | 1920x1080, framed |
| `p720` | Instant Launch 720p (1280x720) Borderless | 1280x720, no frame |
| `w1280` | Instant Launch 1280x800 Borderless | 1280x800, no frame |
| `p1080` | Instant Launch 1080p (1920x1080) Borderless | 1920x1080, no frame |
| `w1920` | Instant Launch 1200p (1920x1200) Borderless | 1920x1200, no frame |

GPUs of `SCOBA FG` (R-DLG-18): `env/gpu-env.sh` defaults the game to
`0000:09:00.0`, GPU 1, and frame generation to `0000:03:00.0`, GPU 0. The
entry writes no GPU unless `SCOBA_GAME_GPU` or `SCOBA_FG_GPU` is set at
install time; the launcher exports `LSFGVK_GPU` when `LSFGVK_ENV` is set.
The installer refuses one GPU for both. Frame generation is lsfg-vk. With
`LSFGVK_GPU` other than the game's PCI address, the layer's local patch
runs frame generation on that GPU ([read] `../lsfg-vk`
`lsfg-vk-layer/src/wrapper.cpp`, `gpuOverride`) and logs `Frame generation
requested on '<FG GPU>', application renders on '<game GPU>'`. The
installed layer holds the patch's strings and loads on the host with the
entry's environment (`vulkaninfo`, 2026-12-07: version
`2.0.0.r16.g21fbd1b`, multiplier 2, performance mode).

Measured 2026-12-07 on a wrong setup, both on GPU 1 (the agent misread
the operator; since put right): the game's process used 90 % of the
render engine of GPU 1, a second device of the same process 8 %, and
GPU 0 nothing (`/proc/<pid>/fdinfo`, 10 s). No launch with the right
setup was measured.

The click on the icon builds and launches 1920x1080, framed. The window is
`SC2_WINDOW_WIDTH`, `SC2_WINDOW_HEIGHT` and `SC2_BORDERLESS` in the entry's
environment. `scripts/launch-scoba.sh` writes Wine's per-program
`Decorated` value (`HKCU\Software\Wine\AppDefaults\SC2_x64.exe\X11 Driver`)
on every launch: `N` for borderless, `Y` otherwise, so a framed launch
after a borderless one gets its frame back. Any other `SC2_BORDERLESS`
stops the launch. Whether Wine drops the frame under this Wayland session
is an operator check (AC-DLG-6).

## 4. Defects the tests found

| Defect | Test that failed | Fix |
| --- | --- | --- |
| `Retry` within 3 s of `Cancel` dropped the pending KILL: a command that ignores TERM ran on | `runner_test.js` `cancel, then detach` | A detach keeps the KILL timer; the exit is recorded after a detach |
| After `Stop` in the question the window stayed, greyed out (F4) | `window_test.js` `Stop stops it and closes the window` | The close is asked until the window took it |
| A question left open past the hand-over: its `Stop` sent TERM to the started game | `window_test.js` `a question left open` | The question is taken away at the hand-over; a late answer stops nothing |

## 5. Tests

```sh
make host-test ARGS="testkit.tests.test_launch_dialog testkit.tests.test_install_dock_icon testkit.tests.deps.test_deps"
```

- `test_launch_dialog` runs `tracker_test.js` (18), `runner_test.js` (10),
  `markers_test.js` (8) and `window_test.js` (8), and seven runs of the
  whole dialog through `--report`.
- Run of 2026-11-26: 50 tests, OK. No test process was left.
- `make host-tests` was not run: it rebuilds the map first, and the build
  stops in the HD texture step (two Barracks bakes).

## 6. Not done

- The entries on this machine were reinstalled on 2026-11-26 16:11. All
  five Exec lines start `launch-dialog.sh`. No click on them was tested.
- No real build and no real launch ran through the dialog.
- Operator checks: AC-DLG-1, AC-DLG-3, AC-DLG-4, AC-DLG-5.
