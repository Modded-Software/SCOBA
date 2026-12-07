"""The dock icon installers: the SCOBA entries with the right GPUs, and the editor entry.

Every entry starts through the launch dialog (REQ-LAUNCH-DIALOG).
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from project_root import project_root
from testkit.tests.procs import Exited, Run, exited

SCRIPT = project_root() / "scripts" / "install-dock-icon.sh"
EDITOR_SCRIPT = project_root() / "scripts" / "install-editor-dock-icon.sh"
GPU_ENV = project_root() / "env" / "gpu-env.sh"


class InstallDockIconTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.home = root / "home"
        self.bin = root / "bin"
        self.drm = root / "dri"
        self.apps = self.home / ".local" / "share" / "applications"
        self.favorites = root / "favorites.txt"
        self.home.mkdir()
        self.bin.mkdir()
        self.drm.mkdir()
        (self.drm / "pci-0000:09:00.0-render").touch()
        (self.drm / "pci-0000:03:00.0-render").touch()
        layer = self.home / ".local" / "share" / "vulkan" / "implicit_layer.d"
        layer.mkdir(parents=True)
        (layer / "VkLayer_LSFGVK_frame_generation.json").write_text("{}\n", encoding="utf-8")
        lib = self.home / ".local" / "lib"
        lib.mkdir(parents=True)
        (lib / "liblsfg-vk-layer.so").touch()
        # The ReShade install the SCOBA CRT entry needs (SPEC-RESHADE-CRT),
        # under the scratch SC2_WORK that paths.sh derives SC2_BUILD from.
        self.work = root / "work"
        reshade = self.work / "build" / "reshade"
        (reshade / "game").mkdir(parents=True)
        (reshade / "ReShade64.dll").write_bytes(b"reshade dll\n")
        (reshade / "d3dcompiler_47.dll").write_bytes(b"native compiler\n")
        (reshade / "pins.txt").write_text("ReShade64.dll pin\n", encoding="utf-8")
        (reshade / "game" / "ReShadePreset.ini").write_text("Techniques=CRT_Royale@crt-royale.fx\n", encoding="utf-8")
        self.reshade = reshade
        self.favorites.write_text("[]\n", encoding="utf-8")
        self.stub("uv", "exit 0\n")
        self.stub("desktop-file-validate", "exit 0\n")
        self.stub("update-desktop-database", "exit 0\n")
        self.stub("gtk-update-icon-cache", "exit 0\n")
        self.stub(
            "gsettings",
            "#!/bin/sh\n"
            f'case "$1" in\n'
            f'  get) cat "{self.favorites}" ;;\n'
            f'  set) printf "%s\\n" "$4" > "{self.favorites}" ;;\n'
            "  *) exit 1 ;;\n"
            "esac\n",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def stub(self, name: str, body: str) -> None:
        path = self.bin / name
        path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
        path.chmod(0o755)

    def run_installer(self, **overrides: str) -> Exited:
        env = dict(
            os.environ,
            HOME=str(self.home),
            PATH=f"{self.bin}:{os.environ['PATH']}",
            SCOBA_DRM_BY_PATH=str(self.drm),
            SC2_WORK=str(self.work),
            SC2_BUILD=str(self.work / "build"),
            SC2RES=str(self.work / "sc2res"),
            # Named, not found from $0: the path of a script is not its own in every shell.
            SC2_PROJECT_ROOT=str(project_root()),
        )
        env.pop("SCOBA_RESHADE_HOME", None)
        env.update(overrides)
        return exited(["bash", str(SCRIPT)], Run(env=env))

    def test_every_entry_is_provisioned(self) -> None:
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for name in ("scoba.desktop", "scoba-fg.desktop", "scoba-crt.desktop"):
            path = self.apps / name
            self.assertTrue(path.is_file(), name)
            self.assertTrue(path.stat().st_mode & 0o111, name)

    def test_default_entries_leave_gpu_choice_to_the_launcher(self) -> None:
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        fg = (self.apps / "scoba-fg.desktop").read_text(encoding="utf-8")
        self.assertNotIn("DRI_PRIME", fg)
        self.assertNotIn("LSFGVK_GPU", fg)
        self.assertNotIn("SCOBA_GAME_GPU", fg)
        self.assertNotIn("SCOBA_FG_GPU", fg)
        self.assertIn('LSFGVK_ENV="1"', fg)
        # The game on GPU 1, frame generation on GPU 0 (operator 2026-12-07).
        self.assertIn("game on GPU 0000:09:00.0", fg)
        self.assertIn("frame generation on GPU 0000:03:00.0", fg)
        self.assertNotIn("frame generation on GPU 0000:09:00.0", fg)  # negative: not on the game's GPU

    def test_install_time_gpu_override_is_written_to_every_entry(self) -> None:
        result = self.run_installer(SCOBA_GAME_GPU="0000:03:00.0", SCOBA_FG_GPU="0000:09:00.0")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        plain = (self.apps / "scoba.desktop").read_text(encoding="utf-8")
        fg = (self.apps / "scoba-fg.desktop").read_text(encoding="utf-8")
        crt = (self.apps / "scoba-crt.desktop").read_text(encoding="utf-8")
        self.assertEqual(plain.count('SCOBA_GAME_GPU="0000:03:00.0"'), 4)  # the entry and its three actions
        self.assertEqual(fg.count('SCOBA_GAME_GPU="0000:03:00.0"'), 6)  # the entry and its five actions
        self.assertEqual(crt.count('SCOBA_GAME_GPU="0000:03:00.0"'), 4)
        self.assertEqual(fg.count('SCOBA_FG_GPU="0000:09:00.0"'), 6)
        self.assertNotIn("pci-0000_03_00_0", plain)  # negative: provisioner does not pin DRI
        self.assertIn("game on GPU 0000:03:00.0", fg)
        self.assertIn("frame generation on GPU 0000:09:00.0", fg)

    def test_one_gpu_for_the_game_and_frame_generation_fails_before_writing_entries(self) -> None:
        result = self.run_installer(SCOBA_FG_GPU="0000:09:00.0")  # the game's default GPU
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "game GPU and frame-generation GPU are both 0000:09:00.0",
            result.stdout + result.stderr,
        )
        self.assertFalse((self.apps / "scoba.desktop").exists())
        self.assertFalse((self.apps / "scoba-fg.desktop").exists())

    def test_a_frame_generation_gpu_with_no_render_node_fails_before_writing_entries(self) -> None:
        result = self.run_installer(SCOBA_FG_GPU="0000:0a:00.0")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            f"frame-generation GPU render node not found: {self.drm}/pci-0000:0a:00.0-render",
            result.stdout + result.stderr,
        )
        self.assertFalse((self.apps / "scoba.desktop").exists())
        self.assertFalse((self.apps / "scoba-fg.desktop").exists())

    def test_plain_entry_has_no_frame_generation(self) -> None:
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        plain = (self.apps / "scoba.desktop").read_text(encoding="utf-8")
        self.assertNotIn("DRI_PRIME", plain)
        self.assertNotIn("LSFGVK", plain)
        # Negative: only the CRT entry wraps the game in ReShade.
        self.assertNotIn("SCOBA_RESHADE", plain)
        fg = (self.apps / "scoba-fg.desktop").read_text(encoding="utf-8")
        self.assertNotIn("SCOBA_RESHADE", fg)

    def test_crt_entry_wraps_the_game_in_reshade(self) -> None:
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        crt = (self.apps / "scoba-crt.desktop").read_text(encoding="utf-8")
        self.assertIn("Name=SCOBA CRT\n", crt)
        self.assertIn("CRT_Royale", crt)
        lines = [line for line in crt.splitlines() if line.startswith("Exec=")]
        self.assertEqual(len(lines), 4)  # the entry and its three actions
        for line in lines:
            self.assertIn('SCOBA_RESHADE="1"', line)
        self.assertNotIn("LSFGVK", crt)  # negative: the CRT entry is not the FG entry
        self.assertNotIn("SCOBA_RESHADE_HOME", crt)  # negative: the default install is not pinned

    def test_reshade_home_override_is_written_to_the_crt_entry(self) -> None:
        result = self.run_installer(SCOBA_RESHADE_HOME=str(self.reshade))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        crt = (self.apps / "scoba-crt.desktop").read_text(encoding="utf-8")
        self.assertEqual(crt.count(f'SCOBA_RESHADE_HOME="{self.reshade}"'), 4)

    BASE_MENU = "Actions=built;w1280;w1920;\n"
    BASE_NAMES = (
        "Right-click: Instant Launch (no build), Instant Launch 1280x800 Borderless, "
        "Instant Launch 1920x1200 Borderless\n"
    )
    FG_MENU = "Actions=built;p720;w1280;p1080;w1920;\n"
    FG_NAMES = (
        "Right-click: Instant Launch (no build), Instant Launch 720p (1280x720) Borderless, "
        "Instant Launch 1280x800 Borderless, Instant Launch 1080p (1920x1080) Borderless, "
        "Instant Launch 1200p (1920x1200) Borderless\n"
    )

    def test_the_actions_are_instant_launches_and_no_entry_picks_textures(self) -> None:
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for name, menu, names, count in (
            ("scoba.desktop", self.BASE_MENU, self.BASE_NAMES, 3),
            ("scoba-fg.desktop", self.FG_MENU, self.FG_NAMES, 5),
            ("scoba-crt.desktop", self.BASE_MENU, self.BASE_NAMES, 3),
        ):
            entry = (self.apps / name).read_text(encoding="utf-8")
            self.assertIn(menu, entry, name)
            self.assertEqual(entry.count("[Desktop Action "), count, name)
            self.assertEqual(entry.count('launch-dialog.sh" launch-built\n'), count, name)
            self.assertIn('launch-dialog.sh" launch\n', entry)
            self.assertIn(names, entry, name)
            self.assertNotIn("HD_TEXTURES", entry)  # negative: the build takes its textures from the store
            self.assertNotIn("Textures", entry)

    def action_exec(self, entry: str, action: str) -> str:
        block = entry.split(f"[Desktop Action {action}]\n", 1)[1]
        return next(line for line in block.splitlines() if line.startswith("Exec="))

    def action_name(self, entry: str, action: str) -> str:
        block = entry.split(f"[Desktop Action {action}]\n", 1)[1]
        return next(line for line in block.splitlines() if line.startswith("Name="))

    def test_the_fg_entry_offers_720p_1080p_and_1200p_with_frame_generation_on_gpu0(self) -> None:
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        fg = (self.apps / "scoba-fg.desktop").read_text(encoding="utf-8")
        for action, label, width, height in (
            ("p720", "720p (1280x720)", "1280", "720"),
            ("p1080", "1080p (1920x1080)", "1920", "1080"),
            ("w1920", "1200p (1920x1200)", "1920", "1200"),
        ):
            self.assertEqual(self.action_name(fg, action), f"Name=Instant Launch {label} Borderless")
            line = self.action_exec(fg, action)
            self.assertIn(f'SC2_WINDOW_WIDTH="{width}" SC2_WINDOW_HEIGHT="{height}" SC2_BORDERLESS="1"', line)
            self.assertIn('LSFGVK_ENV="1" LSFGVK_MULTIPLIER="2" LSFGVK_PERFORMANCE_MODE="1"', line)
            self.assertTrue(line.endswith(" launch-built"), line)
            # The launcher picks the GPUs: its defaults put the game on GPU 1 and frame generation on GPU 0.
            self.assertNotIn("SCOBA_GAME_GPU", line)
            self.assertNotIn("SCOBA_FG_GPU", line)
            self.assertNotIn("LSFGVK_GPU", line)
        # Negative: the plain and the CRT entry get neither the two new actions nor the new name.
        for name in ("scoba.desktop", "scoba-crt.desktop"):
            entry = (self.apps / name).read_text(encoding="utf-8")
            self.assertNotIn("[Desktop Action p720]", entry, name)
            self.assertNotIn("[Desktop Action p1080]", entry, name)
            self.assertNotIn("720p", entry, name)
            self.assertNotIn("1080p", entry, name)
            self.assertNotIn("1200p", entry, name)
            self.assertEqual(self.action_name(entry, "w1920"), "Name=Instant Launch 1920x1200 Borderless")

    def test_the_two_sizes_are_borderless_and_the_rest_is_not(self) -> None:
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for name in ("scoba.desktop", "scoba-fg.desktop", "scoba-crt.desktop"):
            entry = (self.apps / name).read_text(encoding="utf-8")
            for action, width, height in (("w1280", "1280", "800"), ("w1920", "1920", "1200")):
                line = self.action_exec(entry, action)
                self.assertIn(f'SC2_WINDOW_WIDTH="{width}" SC2_WINDOW_HEIGHT="{height}" SC2_BORDERLESS="1"', line)
                self.assertTrue(line.endswith(" launch-built"), line)
            # Negative: the click and the plain instant launch keep the framed 1920x1080 window.
            self.assertIn(
                'SC2_WINDOW_WIDTH="1920" SC2_WINDOW_HEIGHT="1080" SC2_BORDERLESS="0"', self.action_exec(entry, "built")
            )
            main = next(line for line in entry.splitlines() if line.startswith("Exec="))
            self.assertIn('SC2_WINDOW_WIDTH="1920" SC2_WINDOW_HEIGHT="1080" SC2_BORDERLESS="0"', main)

    def test_every_exec_line_goes_through_the_launch_dialog(self) -> None:
        result = self.run_installer(SCOBA_GAME_GPU="0000:03:00.0", SCOBA_FG_GPU="0000:09:00.0")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        root = project_root()
        for name, extra, actions in (
            ("scoba.desktop", "", 3),
            (
                "scoba-fg.desktop",
                'LSFGVK_ENV="1" LSFGVK_MULTIPLIER="2" LSFGVK_PERFORMANCE_MODE="1" SCOBA_FG_GPU="0000:09:00.0" ',
                5,
            ),
            ("scoba-crt.desktop", 'SCOBA_RESHADE="1" ', 3),
        ):
            lines = [
                line for line in (self.apps / name).read_text(encoding="utf-8").splitlines() if line.startswith("Exec=")
            ]
            self.assertEqual(len(lines), 1 + actions, name)  # the entry and its actions
            for line, action in zip(lines, ("launch", *("launch-built",) * actions), strict=True):
                self.assertTrue(line.endswith(f' bash "{root}/scripts/launch-dialog.sh" {action}'), line)
                # The dialog hands its environment to the build and the launch.
                for kept in (
                    f'UV_BIN="{self.bin}/uv"',
                    f'SC2_PROJECT_ROOT="{root}"',
                    'SC2_WINDOW_WIDTH="',
                    'SC2_WINDOW_HEIGHT="',
                    'SC2_BORDERLESS="',
                    'SCOBA_GAME_GPU="0000:03:00.0"',
                    extra,
                ):
                    self.assertIn(kept, line)
                self.assertNotIn("playtest.sh", line)  # negative: no entry starts a build with no dialog

    def test_a_dialog_that_cannot_load_fails_before_writing_entries(self) -> None:
        self.stub("gjs", 'echo "gjs: cannot load Gtk" >&2\nexit 1\n')
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("launch dialog cannot start: gjs: cannot load Gtk", result.stdout + result.stderr)
        self.assertFalse((self.apps / "scoba.desktop").exists())
        self.assertFalse((self.apps / "scoba-fg.desktop").exists())
        self.assertFalse((self.apps / "scoba-crt.desktop").exists())

    def test_every_entry_is_added_to_favorites(self) -> None:
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        favorites = self.favorites.read_text(encoding="utf-8").splitlines()[-1]
        self.assertIn("'scoba.desktop'", favorites)
        self.assertIn("'scoba-fg.desktop'", favorites)
        self.assertIn("'scoba-crt.desktop'", favorites)

    def test_missing_lsfg_layer_fails_before_writing_entries(self) -> None:
        (self.home / ".local/share/vulkan/implicit_layer.d/VkLayer_LSFGVK_frame_generation.json").unlink()
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("lsfg-vk layer not found", result.stdout + result.stderr)
        self.assertFalse((self.apps / "scoba-fg.desktop").exists())

    def test_missing_reshade_install_fails_before_writing_entries(self) -> None:
        (self.reshade / "ReShade64.dll").unlink()
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("reshade install not found", result.stdout + result.stderr)
        self.assertIn("make install-reshade", result.stdout + result.stderr)
        self.assertFalse((self.apps / "scoba.desktop").exists())
        self.assertFalse((self.apps / "scoba-crt.desktop").exists())


class InstallEditorDockIconTest(unittest.TestCase):
    """The editor entry, installed into a scratch home against a scratch StarCraft II."""

    OUT_ARG = 'while [ $# -gt 0 ]; do if [ "$1" = "-o" ]; then out="$2"; fi; shift; done\n'

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.home = root / "home"
        self.bin = root / "bin"
        self.apps = self.home / ".local" / "share" / "applications"
        self.favorites = root / "favorites.txt"
        self.install = root / "sc2"
        self.map = root / "map"
        self.prefix = root / "prefix"
        self.steam = root / "steam"
        proton = self.steam / "compatibilitytools.d" / "GE-Proton-test" / "proton"
        for folder in (
            self.home,
            self.bin,
            self.install / "Support64",
            self.map,
            self.prefix / "dosdevices",
            proton.parent,
        ):
            folder.mkdir(parents=True)
        (self.install / "StarCraft II Editor_x64.exe").touch()
        (self.install / "Support64" / "SC2Editor_x64.exe").touch()
        (self.map / "ComponentList.SC2Components").touch()
        (self.prefix / "dosdevices" / "z:").symlink_to("/")
        proton.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        proton.chmod(0o755)
        self.favorites.write_text("[]\n", encoding="utf-8")
        self.stub("wrestool", self.OUT_ARG + ': > "$out"\n')
        self.stub("icotool", self.OUT_ARG + ': > "$out/editor_1_256x256.png"\n')
        self.stub("desktop-file-validate", "exit 0\n")
        self.stub("update-desktop-database", "exit 0\n")
        self.stub("gtk-update-icon-cache", "exit 0\n")
        self.stub(
            "gsettings",
            f'case "$1" in\n  get) cat "{self.favorites}" ;;\n'
            f'  set) printf "%s\\n" "$4" > "{self.favorites}" ;;\n'
            "  *) exit 1 ;;\nesac\n",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def stub(self, name: str, body: str) -> None:
        path = self.bin / name
        path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
        path.chmod(0o755)

    def run_installer(self) -> Exited:
        env = dict(
            os.environ,
            HOME=str(self.home),
            PATH=f"{self.bin}:{os.environ['PATH']}",
            SC2_PROJECT_ROOT=str(project_root()),
            SC2_INSTALL=str(self.install),
            SC2_BUILT_MAP=str(self.map),
            BNET_PREFIX=str(self.prefix),
            # Any name: the installer takes the folder that holds it.
            SC2_WINE_DRIVE="disk-c",
            STEAM_ROOT=str(self.steam),
        )
        env.pop("SC2_EDITOR_MAP", None)
        return exited(["bash", str(EDITOR_SCRIPT)], Run(env=env))

    def test_the_entry_opens_the_editor_through_the_launch_dialog(self) -> None:
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        root = project_root()
        entry = (self.apps / "scoba-editor.desktop").read_text(encoding="utf-8")
        lines = [line for line in entry.splitlines() if line.startswith("Exec=")]
        self.assertEqual(lines, [f'Exec=env SC2_PROJECT_ROOT="{root}" bash "{root}/scripts/launch-dialog.sh" editor'])
        self.assertNotIn("launch-editor.sh", entry)  # negative: the editor does not start with no dialog
        self.assertTrue((self.home / ".local/share/icons/hicolor/256x256/apps/scoba-editor.png").is_file())
        self.assertIn("'scoba-editor.desktop'", self.favorites.read_text(encoding="utf-8"))

    def test_a_dialog_that_cannot_load_fails_before_writing_the_entry(self) -> None:
        self.stub("gjs", 'echo "gjs: cannot load Gtk" >&2\nexit 1\n')
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("launch dialog cannot start: gjs: cannot load Gtk", result.stdout + result.stderr)
        self.assertFalse((self.apps / "scoba-editor.desktop").exists())


class GpuEnvTest(unittest.TestCase):
    def run_env(self, **overrides: str) -> tuple[str, str]:
        env = dict(os.environ)
        for name in ("DRI_PRIME", "LSFGVK_ENV", "LSFGVK_GPU", "SCOBA_GAME_GPU", "SCOBA_FG_GPU"):
            env.pop(name, None)
        env.update(overrides)
        command = '. "$1"; sc2_apply_gpu_env; printf "%s\\n%s\\n" "${DRI_PRIME:-}" "${LSFGVK_GPU:-}"'
        result = exited(["bash", "-c", command, "bash", str(GPU_ENV)], Run(env=env))
        self.assertEqual(result.returncode, 0, result.stderr)
        game, frame_gen = result.stdout.splitlines()
        return (game, frame_gen)

    def test_game_default_is_gpu1(self) -> None:
        self.assertEqual(self.run_env(), ("pci-0000_09_00_0", ""))

    def test_game_gpu_env_overrides_the_default(self) -> None:
        self.assertEqual(self.run_env(SCOBA_GAME_GPU="0000:03:00.0")[0], "pci-0000_03_00_0")

    def test_explicit_dri_prime_is_kept(self) -> None:
        self.assertEqual(self.run_env(DRI_PRIME="1")[0], "1")

    def test_fg_default_is_gpu0_with_the_game_on_gpu1(self) -> None:
        # Operator 2026-12-07: the game on GPU 1, frame generation on GPU 0.
        self.assertEqual(self.run_env(LSFGVK_ENV="1"), ("pci-0000_09_00_0", "0000:03:00.0"))

    def test_fg_gpu_is_set_only_when_fg_is_on(self) -> None:
        self.assertEqual(self.run_env(), ("pci-0000_09_00_0", ""))  # negative: no FG, no FG GPU
        self.assertEqual(self.run_env(SCOBA_FG_GPU="0000:09:00.0"), ("pci-0000_09_00_0", ""))
        self.assertEqual(self.run_env(LSFGVK_ENV="1", SCOBA_FG_GPU="0000:09:00.0")[1], "0000:09:00.0")

    def test_explicit_lsfg_gpu_is_kept(self) -> None:
        self.assertEqual(
            self.run_env(LSFGVK_ENV="1", LSFGVK_GPU="0000:03:00.0", SCOBA_FG_GPU="0000:09:00.0")[1],
            "0000:03:00.0",
        )


if __name__ == "__main__":
    unittest.main()
