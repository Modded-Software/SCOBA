"""sc2-configure-window.py sets Variables.txt on every launch: shadowmapsize=8192, and a window spot on a monitor."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

from project_root import project_root
from testkit.tests.procs import Exited, Run, exited

SCRIPT = project_root() / "scripts" / "sc2-configure-window.py"
# The layout of 2026-12-05: a portrait primary and a small second screen.
SCREENS = "Monitors: 2\n 0: +*DP-1 1080/480x1920/270+0+0  DP-1\n 1: +DP-3 1280/1190x720/340+1080+367  DP-3\n"


def run(docs: Path, screens: str = SCREENS) -> Exited:
    env = dict(
        os.environ,
        SC2_DOCUMENTS=str(docs),
        SC2_WINDOW_WIDTH="1920",
        SC2_WINDOW_HEIGHT="1080",
        SC2_MONITORS=screens,
    )
    result = exited([sys.executable, str(SCRIPT)], Run(env=env))
    # The script's output goes to the test log, where a failure shows why.
    sys.stderr.write(result.stdout + result.stderr)
    return result


class ConfigureTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.docs = Path(self.tmp.name)
        self.vars = self.docs / "Variables.txt"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def lines(self) -> list[str]:
        return self.vars.read_text(encoding="utf-8").splitlines()

    def test_replaces_the_old_value(self) -> None:
        self.vars.write_text("shadows=true\nshadowmapsize=4096\nsoftshadows=true\n", encoding="utf-8")
        self.assertEqual(run(self.docs).returncode, 0)
        lines = self.lines()
        self.assertEqual(lines.count("shadowmapsize=8192"), 1)
        self.assertNotIn("shadowmapsize=4096", lines)  # negative: the old value is gone
        self.assertIn("shadows=true", lines)  # other settings kept
        self.assertIn("softshadows=true", lines)

    def test_terrain_texture_size(self) -> None:
        self.vars.write_text("TerrainTextureLowResCacheSize=50\nTerrainTextureSize=768\n", encoding="utf-8")
        self.assertEqual(run(self.docs).returncode, 0)
        lines = self.lines()
        sizes = [line for line in lines if line.startswith("TerrainTextureSize=")]
        self.assertEqual(sizes, ["TerrainTextureSize=2048"])
        self.assertIn("TerrainTextureLowResCacheSize=50", lines)  # negative: the similar key is untouched

    def test_adds_a_missing_value(self) -> None:
        self.vars.write_text("shadows=true\n", encoding="utf-8")
        self.assertEqual(run(self.docs).returncode, 0)
        self.assertEqual(self.lines().count("shadowmapsize=8192"), 1)

    def test_every_launch(self) -> None:
        self.vars.write_text("shadowmapsize=8192\n", encoding="utf-8")
        self.assertEqual(run(self.docs).returncode, 0)
        # The game's graphics menu writes it back; the next launch sets it again.
        self.vars.write_text(self.vars.read_text(encoding="utf-8").replace("=8192", "=2048"), encoding="utf-8")
        self.assertEqual(run(self.docs).returncode, 0)
        self.assertEqual([line for line in self.lines() if line.startswith("shadowmapsize=")], ["shadowmapsize=8192"])

    def test_missing_file_fails(self) -> None:
        self.assertNotEqual(run(self.docs).returncode, 0)

    def test_off_screen_window_moves(self) -> None:
        """Operator 2026-12-05: windowx 2360 lay past the last screen; no window showed."""
        self.vars.write_text("windowx=2360\nwindowy=551\n", encoding="utf-8")
        self.assertEqual(run(self.docs).returncode, 0)
        lines = self.lines()
        self.assertIn("windowx=0", lines)  # the primary monitor's top left
        self.assertIn("windowy=0", lines)
        self.assertNotIn("windowx=2360", lines)

    def test_on_screen_window_stays(self) -> None:
        self.vars.write_text("windowx=1200\nwindowy=400\n", encoding="utf-8")
        self.assertEqual(run(self.docs).returncode, 0)
        lines = self.lines()
        self.assertIn("windowx=1200", lines)  # negative: a spot on DP-3 is not moved
        self.assertIn("windowy=400", lines)

    def test_no_saved_spot_gets_one(self) -> None:
        self.vars.write_text("shadows=true\n", encoding="utf-8")
        self.assertEqual(run(self.docs).returncode, 0)
        self.assertIn("windowx=0", self.lines())

    def test_no_monitor_fails(self) -> None:
        self.vars.write_text("windowx=0\n", encoding="utf-8")
        self.assertNotEqual(run(self.docs, screens="Monitors: 0\n").returncode, 0)
        self.assertEqual(self.lines(), ["windowx=0"])  # negative: the file is not written

    def test_launch_stops_on_failure(self) -> None:
        launch = (project_root() / "scripts" / "launch-scoba.sh").read_text(encoding="utf-8")
        self.assertIn('fail "could not configure Variables.txt', launch)

    def test_launch_sets_the_frame_on_every_launch(self) -> None:
        """SC2_BORDERLESS 1: Wine draws no frame (Decorated=N); 0: the frame (Y). Any other value stops."""
        launch = (project_root() / "scripts" / "launch-scoba.sh").read_text(encoding="utf-8")
        self.assertIn('1) SC2_DECORATED="N" ;;', launch)
        self.assertIn('0) SC2_DECORATED="Y" ;;', launch)
        self.assertIn('*) fail "SC2_BORDERLESS must be 0 or 1', launch)
        self.assertIn(r"HKCU\Software\Wine\AppDefaults\SC2_x64.exe\X11 Driver", launch)
        self.assertIn('proton" run reg add "$SC2_DECORATED_KEY" /v Decorated /t REG_SZ /d "$SC2_DECORATED" /f', launch)
        # The key is written after the window size and before the game starts.
        self.assertLess(launch.index("sc2-configure-window.py"), launch.index("run reg add"))
        self.assertLess(launch.index("run reg add"), launch.index('exec "$GE_PROTON_DIR/proton" run "$SC2_SWITCHER"'))


if __name__ == "__main__":
    unittest.main()
