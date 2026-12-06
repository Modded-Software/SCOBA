"""scripts/setup/reshade.sh through deps.sh: the ReShade CRT install (SPEC-RESHADE-CRT).

The download and extraction tools (curl, 7z, tar, sha256sum) are stubs that
log their calls and leave the files a real one leaves. What is tested is
the order of the steps, the pins record, what a failed download leaves,
and what the install folder holds.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import tempfile
import unittest
from pathlib import Path

from project_root import project_root
from testkit.tests.procs import Exited, Run, exited

SCRIPT = project_root() / "scripts" / "setup" / "deps.sh"
RESHADE_SH = SCRIPT.with_name("reshade.sh")
TEMPLATES = SCRIPT.with_name("reshade")
PATCHES = project_root() / "scripts" / "setup" / "patches" / "crt-royale"
# The region of shared-objects.fxh the DX9 patch rewrites, as the tarball
# holds it: the stub archive leaves it so the real patch applies.
MASKED_ORIGINAL = (
    "#define TEX_MASKEDSCANLINES_HEIGHT content_size.y\n"
    "#define TEX_MASKEDSCANLINES_SIZE int2(TEX_MASKEDSCANLINES_WIDTH, TEX_MASKEDSCANLINES_HEIGHT)\n"
    "\n"
    "#if _DX9_ACTIVE == 0\n"
    "\ttexture2D texMaskedScanlines < pooled = true; > {\n"
    "\t\tWidth = TEX_MASKEDSCANLINES_WIDTH;\n"
    "\t\tHeight = TEX_MASKEDSCANLINES_HEIGHT;\n"
    "\n"
    "\t\tFormat = RGBA16;\n"
    "\t};\n"
    "\tsampler2D samplerMaskedScanlines { Texture = texMaskedScanlines; };\n"
    "#else\n"
    "\t#define texMaskedScanlines texBeamConvergence\n"
    "\t#define samplerMaskedScanlines samplerBeamConvergence\n"
    "#endif\n"
    "\n"
    "\n"
    "// Pass 12 Buffer (brightpassPass)\n"
)
# The pins as reshade.sh names them: RESHADE_<name>="<value>".
PINS = dict(re.findall(r'^RESHADE_(\w+)="([^"$]*)"$', RESHADE_SH.read_text(encoding="utf-8"), re.MULTILINE))
# The system commands the script and the stubs may use.
SYSTEM_COMMANDS = (
    "bash",
    "dirname",
    "mkdir",
    "install",
    "cat",
    "chmod",
    "rm",
    "basename",
    "sha256sum",
    "cut",
    "cp",
    "env",
    "patch",
)


class ReshadeDepsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.root = root / "SC2"
        self.stubs = root / "stubs"
        self.system = root / "system"
        self.calls = root / "calls.log"
        self.work = root / "work"
        self.build = self.work / "build"
        self.home = self.build / "reshade"
        self.tmpdir = self.work / "tmp"
        for directory in (self.stubs, self.system, self.root / "scripts/setup"):
            directory.mkdir(parents=True)
        self.calls.touch()
        for name in SYSTEM_COMMANDS:
            found = shutil.which(name)
            if found is None:
                self.fail(f"the host has no {name}")
            (self.system / name).symlink_to(found)
        # deps.sh sources its ReShade steps from the repo root it is given.
        (self.root / "scripts/setup/photocraft.sh").symlink_to(SCRIPT.with_name("photocraft.sh"))
        (self.root / "scripts/setup/reshade.sh").symlink_to(RESHADE_SH)
        (self.root / "scripts/setup/reshade").symlink_to(TEMPLATES)
        (self.root / "scripts/setup/patches").symlink_to(PATCHES.parent)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def stub(self, path: Path, body: str = "exit 0\n") -> None:
        """A command that logs its name and arguments to calls.log, then runs `body`."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f'#!/bin/sh\necho "{path.name} $*" >> "{self.calls}"\n{body}', encoding="utf-8")
        path.chmod(0o755)

    def machine(self, *, dll_as_pinned: bool = True) -> None:
        """The download and extraction tools as stubs. Each leaves what the next step reads."""
        self.stub(
            self.stubs / "curl",
            'out=\nprev=\nfor a in "$@"; do\n'
            '  if [ "$prev" = "-o" ]; then out=$a; fi\n'
            "  prev=$a\n"
            "done\n"
            'echo "download of the test" > "$out"\n',
        )
        self.stub(
            self.stubs / "7z",
            'dir=\nfor a in "$@"; do\n'
            '  case "$a" in -o*) dir=${a#-o} ;; esac\n'
            "done\n"
            'for last in "$@"; do :; done\n'
            'mkdir -p "$dir"\n'
            'echo "extracted of the test" > "$dir/$(basename "$last")"\n',
        )
        crt = f"crt-royale-reshade-{PINS['CRT_TAG'].lstrip('v')}"
        self.stub(
            self.stubs / "tar",
            'dir=\nprev=\nfor a in "$@"; do\n'
            '  if [ "$prev" = "-C" ]; then dir=$a; fi\n'
            "  prev=$a\n"
            "done\n"
            f'crt="$dir/{crt}"\n'
            'mkdir -p "$crt/reshade-shaders/Shaders/crt-royale/lib"\n'
            'mkdir -p "$crt/reshade-shaders/Shaders/crt-royale/shaders"\n'
            'echo "crt of the test" > "$crt/reshade-shaders/Shaders/crt-royale.fx"\n'
            'echo "settings of the test" > "$crt/reshade-shaders/Shaders/crt-royale/lib/user-settings.fxh"\n'
            f"cat > \"$crt/reshade-shaders/Shaders/crt-royale/shaders/shared-objects.fxh\" <<'EOF'\n"
            f"{MASKED_ORIGINAL.replace(chr(10), chr(13) + chr(10))}EOF\n"
            'echo "GPL of the test" > "$crt/LICENSE.TXT"\n',
        )
        # The downloads of the test are not the real archives: their hashes
        # are answered as the pinned ones, by file name. Not logged.
        dll_pin = PINS["DLL_SHA256"] if dll_as_pinned else "0" * 64
        path = self.stubs / "sha256sum"
        path.write_text(
            "#!/bin/sh\n"
            'case "$(basename "$1")" in\n'
            f'  ReShade_Setup_*.exe) echo "{PINS["SETUP_SHA256"]}  $1" ;;\n'
            f'  ReShade64.dll) echo "{dll_pin}  $1" ;;\n'
            f'  firefox.exe) echo "{PINS["FF_SHA256"]}  $1" ;;\n'
            f'  d3dcompiler_47.dll) echo "{PINS["D3DC_SHA256"]}  $1" ;;\n'
            f'  crt.tar.gz) echo "{PINS["CRT_TARBALL_SHA256"]}  $1" ;;\n'
            f'  crt-royale.fx) echo "{PINS["CRT_FX_SHA256"]}  $1" ;;\n'
            f'  ReShade.fxh) echo "{PINS["FXH_SHA256"]}  $1" ;;\n'
            f'  *) exec "{self.system}/sha256sum" "$@" ;;\n'
            "esac\n",
            encoding="utf-8",
        )
        path.chmod(0o755)

    def pins(self) -> str:
        """The pins record deps.sh writes for the current pins."""
        text = (
            f"reshade {PINS['VERSION']} {PINS['SETUP_SHA256']}\n"
            f"ReShade64.dll {PINS['DLL_SHA256']}\n"
            f"firefox {PINS['FF_VERSION']} {PINS['FF_SHA256']}\n"
            f"d3dcompiler_47.dll {PINS['D3DC_SHA256']}\n"
            f"crt-royale {PINS['CRT_TAG']} {PINS['CRT_TARBALL_SHA256']}\n"
            f"crt-royale.fx {PINS['CRT_FX_SHA256']}\n"
            f"ReShade.fxh {PINS['FXH_SHA256']}\n"
            f"ReShade.ini {hashlib.sha256((TEMPLATES / 'ReShade.ini').read_bytes()).hexdigest()}\n"
            f"ReShadePreset.ini {hashlib.sha256((TEMPLATES / 'ReShadePreset.ini').read_bytes()).hexdigest()}\n"
        )
        for patch in sorted(PATCHES.glob("*.patch")):
            text += f"patch {patch.name} {hashlib.sha256(patch.read_bytes()).hexdigest()}\n"
        return text

    def installed(self, pins: str) -> None:
        """An install folder as an earlier run left it, with the given pins record."""
        shaders = self.home / "game/reshade-shaders/Shaders"
        (shaders / "crt-royale/lib").mkdir(parents=True)
        (self.home / "ReShade64.dll").write_text("old dll", encoding="utf-8")
        (self.home / "d3dcompiler_47.dll").write_text("old compiler", encoding="utf-8")
        (self.home / "game/ReShade.ini").write_text("old ini", encoding="utf-8")
        (self.home / "game/ReShadePreset.ini").write_text("old preset", encoding="utf-8")
        (shaders / "crt-royale.fx").write_text("old crt", encoding="utf-8")
        (shaders / "crt-royale/lib/user-settings.fxh").write_text("old settings", encoding="utf-8")
        (shaders / "ReShade.fxh").write_text("old header", encoding="utf-8")
        (self.home / "pins.txt").write_text(pins, encoding="utf-8")

    def run_deps(self, command: str, status: int) -> Exited:
        """Run deps.sh; it must end with `status`. Another status fails the test with all it printed."""
        env = {
            "HOME": str(self.root.parent / "home"),
            "PATH": f"{self.stubs}:{self.system}",
            "SC2_PROJECT_ROOT": str(self.root),
            "SC2_BUILD": str(self.build),
            "SC2_TMP": str(self.tmpdir),
            "WEBVIEWER_WORK": str(self.work / "webviewer"),
            "SC2_INSTALL": str(self.root.parent / "sc2"),
            "PHOTOCRAFT_HOME": str(self.build / "photocraft"),
        }
        result = exited([str(self.system / "bash"), str(SCRIPT), command], Run(env=env))
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        return result

    def calls_made(self) -> list[str]:
        return self.calls.read_text(encoding="utf-8").splitlines()

    # ------------------------------------------------------------ the pins

    def test_the_pins_are_read_from_reshade_sh(self) -> None:
        for name in (
            "VERSION",
            "SETUP_SHA256",
            "DLL_SHA256",
            "FF_SHA256",
            "D3DC_SHA256",
            "CRT_TAG",
            "CRT_FX_SHA256",
            "FXH_SHA256",
        ):
            self.assertTrue(PINS.get(name), name)
        for name in (
            "SETUP_SHA256",
            "DLL_SHA256",
            "FF_SHA256",
            "D3DC_SHA256",
            "CRT_TARBALL_SHA256",
            "CRT_FX_SHA256",
            "FXH_SHA256",
        ):
            self.assertRegex(PINS[name], r"^[0-9a-f]{64}$", name)

    # ------------------------------------------------------------ install

    def test_the_steps_install_the_dlls_the_shaders_the_preset_and_the_pins(self) -> None:
        self.machine()
        result = self.run_deps("reshade", 0)
        self.assertIn(
            f"installed reshade {PINS['VERSION']} with crt-royale {PINS['CRT_TAG']}: {self.home}", result.stdout
        )
        self.assertEqual((self.home / "ReShade64.dll").read_text(encoding="utf-8"), "extracted of the test\n")
        self.assertEqual((self.home / "d3dcompiler_47.dll").read_text(encoding="utf-8"), "extracted of the test\n")
        shaders = self.home / "game/reshade-shaders/Shaders"
        self.assertEqual((shaders / "crt-royale.fx").read_text(encoding="utf-8"), "crt of the test\n")
        self.assertTrue((shaders / "crt-royale/lib/user-settings.fxh").is_file())
        # The DX9 patch is applied: the masked buffer owns its texture.
        patched = (shaders / "crt-royale/shaders/shared-objects.fxh").read_text(encoding="utf-8")
        self.assertIn("Own texture.", patched)
        self.assertNotIn("#define texMaskedScanlines texBeamConvergence", patched)
        self.assertEqual((shaders / "ReShade.fxh").read_text(encoding="utf-8"), "download of the test\n")
        self.assertEqual((self.home / "game/LICENSE-crt-royale.TXT").read_text(encoding="utf-8"), "GPL of the test\n")
        # The config and the preset are the repo's, byte for byte.
        self.assertEqual((self.home / "game/ReShade.ini").read_bytes(), (TEMPLATES / "ReShade.ini").read_bytes())
        self.assertEqual(
            (self.home / "game/ReShadePreset.ini").read_bytes(), (TEMPLATES / "ReShadePreset.ini").read_bytes()
        )
        self.assertEqual((self.home / "pins.txt").read_text(encoding="utf-8"), self.pins())
        self.assertTrue((self.home / "game/reshade-shaders/Textures").is_dir())
        # The order: ReShade, the compiler, crt-royale, then the header.
        calls = self.calls_made()
        downloads = [call for call in calls if call.startswith("curl ")]
        self.assertEqual(len(downloads), 4, calls)
        self.assertIn(PINS["VERSION"], downloads[0])
        self.assertIn("firefox", downloads[1])
        self.assertIn("crt-royale-reshade", downloads[2])
        self.assertIn("ReShade.fxh", downloads[3])
        # Negative: the download folder is gone, and nothing lands in the repo.
        self.assertFalse((self.tmpdir / "reshade-install").exists())

    def test_a_present_install_at_the_pins_does_no_work(self) -> None:
        self.machine()
        self.installed(self.pins())
        result = self.run_deps("reshade", 0)
        self.assertIn(f"already installed: {self.home}", result.stdout)
        self.assertEqual(self.calls_made(), [])  # negative: no download, no extraction
        self.assertEqual((self.home / "ReShade64.dll").read_text(encoding="utf-8"), "old dll")

    def test_a_stale_install_is_made_again(self) -> None:
        self.machine()
        self.installed("reshade 0.0.1 0000\n")
        result = self.run_deps("reshade", 0)
        self.assertNotIn("already installed", result.stdout)
        self.assertEqual((self.home / "pins.txt").read_text(encoding="utf-8"), self.pins())
        self.assertEqual((self.home / "ReShade64.dll").read_text(encoding="utf-8"), "extracted of the test\n")

    # ------------------------------------------------------------ a failed step

    def test_a_dll_of_another_hash_stops_the_install(self) -> None:
        self.machine(dll_as_pinned=False)
        result = self.run_deps("reshade", 1)
        self.assertIn(f"ReShade64.dll sha256 is {'0' * 64}, not {PINS['DLL_SHA256']}", result.stderr)
        # Negative: no DLL is installed and no later download runs.
        self.assertFalse((self.home / "ReShade64.dll").exists())
        self.assertFalse((self.home / "pins.txt").exists())
        downloads = [call for call in self.calls_made() if call.startswith("curl ")]
        self.assertEqual(len(downloads), 1, downloads)

    def test_a_missing_tool_fails_before_any_download(self) -> None:
        self.machine()
        (self.stubs / "7z").unlink()
        result = self.run_deps("reshade", 1)
        self.assertIn("7z is not installed", result.stderr)
        self.assertEqual(self.calls_made(), [])

    def test_a_patch_that_does_not_fit_stops_the_install(self) -> None:
        self.machine()
        tar = self.stubs / "tar"
        body = tar.read_text(encoding="utf-8").replace("#if _DX9_ACTIVE == 0", "#if A_CHANGED_UPSTREAM 1")
        tar.write_text(body, encoding="utf-8")
        result = self.run_deps("reshade", 1)
        self.assertIn("does not apply to crt-royale", result.stderr)
        self.assertFalse((self.home / "pins.txt").exists())

    # ------------------------------------------------------------ check

    def test_check_names_no_install_as_optional_with_the_command(self) -> None:
        # The machine of the test lacks the required tools of the project: the check ends with 1.
        result = self.run_deps("check", 1)
        self.assertRegex(
            result.stdout,
            r"(?m)^OPTIONAL +reshade +not installed; only the SCOBA CRT entry needs it \(make install-reshade\)$",
        )
        self.assertNotRegex(result.stdout, r"(?m)^MISSING +reshade ")

    def test_check_names_a_pinned_install(self) -> None:
        self.installed(self.pins())
        # The machine of the test lacks the required tools of the project: the check ends with 1.
        result = self.run_deps("check", 1)
        self.assertRegex(
            result.stdout,
            rf"(?m)^OK +reshade +{re.escape(str(self.home))} "
            rf"\({re.escape(PINS['VERSION'])}, crt-royale {re.escape(PINS['CRT_TAG'])}\)$",
        )


if __name__ == "__main__":
    unittest.main()
