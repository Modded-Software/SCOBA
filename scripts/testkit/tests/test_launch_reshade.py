"""scripts/launch-scoba.sh with DRY_RUN=1: the ReShade staging (SPEC-RESHADE-CRT).

A SCOBA_RESHADE=1 launch stages the pinned ReShade d3d9 proxy and the native
HLSL compiler beside SC2_x64.exe and names the base path and the DLL
overrides in its log. Every other launch removes exactly the files that
match the pins. The game install, the prefix and the ReShade install are
scratch folders; uv and proton are stubs.
"""

from __future__ import annotations

import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from project_root import project_root
from testkit.tests.procs import Exited, Run, exited

SCRIPT = project_root() / "scripts" / "launch-scoba.sh"
DLL_BYTES = b"the reshade dll of the test\n"
D3DC_BYTES = b"the native compiler of the test\n"


def pins_text() -> str:
    return (
        f"ReShade64.dll {hashlib.sha256(DLL_BYTES).hexdigest()}\n"
        f"d3dcompiler_47.dll {hashlib.sha256(D3DC_BYTES).hexdigest()}\n"
    )


class LaunchReshadeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.work = root / "work"
        self.install = root / "sc2"
        self.exe_dir = self.install / "Versions" / "Base123"
        self.prefix = root / "prefix"
        self.steam = root / "steam"
        self.bin = root / "bin"
        self.state = root / "state"
        for folder in (
            self.exe_dir,
            self.install / "Support64",
            self.prefix / "pfx" / "dosdevices",
            self.steam / "compatibilitytools.d" / "GE-Proton-test",
            self.bin,
            self.state,
        ):
            folder.mkdir(parents=True)
        (self.install / "StarCraft II.exe").touch()
        (self.exe_dir / "SC2_x64.exe").touch()
        (self.prefix / "pfx" / "dosdevices" / "z:").symlink_to("/")
        proton = self.steam / "compatibilitytools.d" / "GE-Proton-test" / "proton"
        proton.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        proton.chmod(0o755)
        self.map = self.work / "built.SC2Map"
        self.map.parent.mkdir(parents=True)
        self.map.write_bytes(b"the built map of the test\n")
        # uv: kill-sc2 does nothing; stage-map copies the map as the real one does.
        (self.bin / "uv").write_text(
            "#!/bin/sh\n"
            'case "$*" in\n'
            "  *stage-map.py*)\n"
            "    prev=; last=\n"
            '    for a in "$@"; do prev=$last; last=$a; done\n'
            '    cp "$prev" "$last" ;;\n'
            "esac\n"
            "exit 0\n",
            encoding="utf-8",
        )
        (self.bin / "uv").chmod(0o755)
        self.reshade = self.work / "build" / "reshade"
        self.log = self.state / "scoba" / "launcher.log"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def install_reshade(self) -> None:
        (self.reshade / "game").mkdir(parents=True)
        (self.reshade / "ReShade64.dll").write_bytes(DLL_BYTES)
        (self.reshade / "d3dcompiler_47.dll").write_bytes(D3DC_BYTES)
        (self.reshade / "pins.txt").write_text(pins_text(), encoding="utf-8")
        (self.reshade / "game" / "ReShadePreset.ini").write_text(
            "Techniques=CRT_Royale@crt-royale.fx\n", encoding="utf-8"
        )

    def run_launcher(self, **overrides: str) -> Exited:
        env = dict(
            os.environ,
            HOME=str(self.work / "home"),
            PATH=f"{self.bin}:{os.environ['PATH']}",
            SC2_PROJECT_ROOT=str(project_root()),
            SC2_PLAYTEST_ACTIVE="1",
            SC2_WORK=str(self.work),
            SC2_BUILD=str(self.work / "build"),
            SC2RES=str(self.work / "sc2res"),
            BNET_PREFIX=str(self.prefix),
            SC2_WINE_DRIVE="pfx/disk-c",
            SC2_INSTALL=str(self.install),
            SC2_BUILT_MAP=str(self.map),
            STEAM_ROOT=str(self.steam),
            XDG_STATE_HOME=str(self.state),
            UV_BIN=str(self.bin / "uv"),
            DRY_RUN="1",
        )
        for name in ("SCOBA_RESHADE", "SCOBA_RESHADE_HOME", "WINEDLLOVERRIDES", "DRI_PRIME", "LSFGVK_ENV"):
            env.pop(name, None)
        env.update(overrides)
        return exited(["bash", str(SCRIPT)], Run(env=env))

    def launcher_log(self) -> str:
        return self.log.read_text(encoding="utf-8")

    def test_a_crt_launch_stages_the_pinned_dlls_and_names_the_base_path(self) -> None:
        self.install_reshade()
        result = self.run_launcher(SCOBA_RESHADE="1")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.exe_dir / "d3d9.dll").read_bytes(), DLL_BYTES)
        self.assertEqual((self.exe_dir / "d3dcompiler_47.dll").read_bytes(), D3DC_BYTES)
        win_base = "Z:" + str(self.reshade).replace("/", "\\") + "\\game"
        self.assertIn(f"reshade: CRT_Royale preset, base {win_base} (d3d9=n,b;d3dcompiler_47=n,b)", self.launcher_log())

    def test_a_plain_launch_removes_the_staged_dlls(self) -> None:
        self.install_reshade()
        self.assertEqual(self.run_launcher(SCOBA_RESHADE="1").returncode, 0)
        result = self.run_launcher()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.exe_dir / "d3d9.dll").exists())
        self.assertFalse((self.exe_dir / "d3dcompiler_47.dll").exists())
        self.assertIn("reshade: removed staged d3d9.dll", self.launcher_log())
        self.assertIn("reshade: removed staged d3dcompiler_47.dll", self.launcher_log())

    def test_a_plain_launch_keeps_a_dll_that_is_not_the_pinned_one(self) -> None:
        self.install_reshade()
        (self.exe_dir / "d3d9.dll").write_bytes(b"someone else's d3d9\n")
        (self.exe_dir / "d3dcompiler_47.dll").write_bytes(b"someone else's compiler\n")
        result = self.run_launcher()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((self.exe_dir / "d3d9.dll").read_bytes(), b"someone else's d3d9\n")
        self.assertEqual((self.exe_dir / "d3dcompiler_47.dll").read_bytes(), b"someone else's compiler\n")
        self.assertNotIn("reshade: removed", self.launcher_log())

    def test_a_crt_launch_without_the_install_fails_with_the_command(self) -> None:
        result = self.run_launcher(SCOBA_RESHADE="1")
        self.assertNotEqual(result.returncode, 0)
        # The launcher writes its errors to its log, not to the pipe.
        self.assertIn("reshade install not found", self.launcher_log())
        self.assertIn("make install-reshade", self.launcher_log())
        self.assertFalse((self.exe_dir / "d3d9.dll").exists())

    def test_a_plain_launch_without_the_install_still_runs(self) -> None:
        result = self.run_launcher()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.exe_dir / "d3d9.dll").exists())

    def test_any_other_reshade_value_stops_the_launch(self) -> None:
        self.install_reshade()
        result = self.run_launcher(SCOBA_RESHADE="2")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SCOBA_RESHADE must be 0 or 1, not 2", self.launcher_log())
        self.assertFalse((self.exe_dir / "d3d9.dll").exists())

    def test_the_reshade_home_override_is_honoured(self) -> None:
        self.install_reshade()
        elsewhere = self.work / "elsewhere"
        elsewhere.mkdir()
        (elsewhere / "ReShade64.dll").write_bytes(DLL_BYTES)
        (elsewhere / "d3dcompiler_47.dll").write_bytes(D3DC_BYTES)
        (elsewhere / "pins.txt").write_text(pins_text(), encoding="utf-8")
        (elsewhere / "game").mkdir()
        (elsewhere / "game" / "ReShadePreset.ini").write_text("preset\n", encoding="utf-8")
        result = self.run_launcher(SCOBA_RESHADE="1", SCOBA_RESHADE_HOME=str(elsewhere))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        win_base = "Z:" + str(elsewhere).replace("/", "\\") + "\\game"
        self.assertIn(f"base {win_base} ", self.launcher_log())


if __name__ == "__main__":
    unittest.main()
