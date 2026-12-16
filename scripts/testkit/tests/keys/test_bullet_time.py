"""Host tests for bullet time (REQ-BULLET-TIME): the ` toggle, the 1.5 s
ramp to Slower and back to Normal, and the vinyl swoosh pair. The in-game
proof is the bullettime profile; how the sound reads is an operator check."""

from __future__ import annotations

import itertools
import math
import struct
import subprocess
import tempfile
import unittest
import wave
import xml.etree.ElementTree as ET
from pathlib import Path

from mapbuild import audio
from project_root import project_root
from testkit.profiles import profile_modules
from testkit.profiles.bullettime import spec as bullettime_spec
from testkit.profiles.registry import PROFILE_BANKS, PROFILE_MAPS, PROFILE_TIMEOUTS

ROOT = project_root()
MAP = ROOT / "src" / "SCOBA.SC2Map"
MODULE = MAP / "scripts" / "app" / "systems" / "time" / "bullet_time.galaxy"
SOUNDS = MAP / "Base.SC2Data" / "GameData" / "SoundData.xml"
WAV = ROOT / "res" / "audio" / "ScobaBulletTime.wav"


class BulletTimeCase(unittest.TestCase):
    def sound(self, name: str) -> ET.Element:
        for s in ET.parse(SOUNDS).getroot().iter("CSound"):
            if s.get("id") == name:
                return s
        self.fail(f"no sound {name}")

    def asset(self, name: str) -> str:
        asset = self.sound(name).find("AssetArray")
        if asset is None:
            self.fail(f"sound {name} has no asset")
        return asset.get("File", "")


class SourceTest(BulletTimeCase):
    def test_the_wav_is_in_the_repo_and_gets_a_reversed_copy(self) -> None:
        self.assertTrue(WAV.is_file())
        self.assertIn(WAV.stem, audio.REVERSED)
        vinyl = ROOT / "res" / "audio" / "ScobaBulletTimeVinyl.wav"
        self.assertTrue(vinyl.is_file())
        self.assertIn(vinyl.stem, audio.REVERSED)

    def test_both_sounds_point_at_the_encoded_assets(self) -> None:
        self.assertEqual(self.asset("ScobaBulletTime"), "Assets\\Sounds\\ScobaBulletTime.ogg")
        self.assertEqual(self.asset("ScobaBulletTimeRev"), "Assets\\Sounds\\ScobaBulletTimeRev.ogg")
        self.assertEqual(self.asset("ScobaBulletTimeVinyl"), "Assets\\Sounds\\ScobaBulletTimeVinyl.ogg")
        self.assertEqual(self.asset("ScobaBulletTimeVinylRev"), "Assets\\Sounds\\ScobaBulletTimeVinylRev.ogg")

    def test_the_reversed_assets_use_the_names_sound_data_reads(self) -> None:
        for stem in ("ScobaBulletTime", "ScobaBulletTimeVinyl"):
            self.assertEqual(audio.rev_name(stem), f"{stem}Rev.ogg")
            self.assertEqual(self.asset(f"{stem}Rev"), f"Assets\\Sounds\\{audio.rev_name(stem)}")

    def test_the_toggle_is_the_grave_key(self) -> None:
        text = MODULE.read_text(encoding="utf-8")
        self.assertIn("c_keyGrave", text)

    def test_the_ramp_is_1_5_s_between_slower_and_normal(self) -> None:
        text = MODULE.read_text(encoding="utf-8")
        self.assertIn("const fixed c_BT_RAMP = 1.5;", text)
        self.assertIn("c_BT_SPEED_ON = c_gameSpeedSlower;", text)
        self.assertIn("c_BT_SPEED_OFF = c_gameSpeedNormal;", text)
        self.assertIn("c_timeReal", text)

    def test_the_vinyl_is_twice_as_loud(self) -> None:
        self.assertEqual(audio.GAIN["ScobaBulletTimeVinyl"], 2.0)

    def test_the_profile_is_registered(self) -> None:
        self.assertIn("bullettime", PROFILE_MAPS)
        self.assertEqual(PROFILE_BANKS["bullettime"], ("SCOBABULLETTIME",))
        self.assertIn("bullettime", PROFILE_TIMEOUTS)
        self.assertIs(profile_modules.profile_module("bullettime"), profile_modules.PROFILE_MODULES["bullettime"])


class PitchedEncodeTest(unittest.TestCase):
    """R-BT-6: the slowed copies play the wav at the game speed's factor, so
    a tone drops to that share of its pitch and its length grows by 1 / it."""

    TONE = 1000.0
    RATE = 22050  # the CS 1.6 foley's rate

    def tone_wav(self, path: Path) -> None:
        wave_at = [round(12000 * math.sin(2 * math.pi * self.TONE * i / self.RATE)) for i in range(self.RATE)]
        frames = b"".join(struct.pack("<h", v) for v in wave_at)
        with wave.open(str(path), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(self.RATE)
            out.writeframes(frames)

    def measure(self, ogg: Path, tmp: Path) -> tuple[float, float]:
        """(Hz, seconds) of the decoded ogg: zero crossings over the length."""
        back = tmp / "back.wav"
        decode = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(ogg), "-ac", "1", "-c:a", "pcm_s16le", str(back)]
        subprocess.run(decode, check=True)
        with wave.open(str(back), "rb") as source:
            rate = source.getframerate()
            count = source.getnframes()
            data = source.readframes(count)
        samples = [s for (s,) in struct.iter_unpack("<h", data)]
        rises = sum(1 for a, b in itertools.pairwise(samples) if a < 0 <= b)
        seconds = count / rate
        return rises / seconds, seconds

    def encoded(self, slow: float) -> tuple[float, float]:
        with tempfile.TemporaryDirectory() as name:
            tmp = Path(name)
            wav = tmp / "tone.wav"
            self.tone_wav(wav)
            ogg = tmp / "tone.ogg"
            audio.encode_ogg(wav, ogg, slow=slow)
            return self.measure(ogg, tmp)

    def test_each_speed_drops_the_pitch_and_stretches_by_its_factor(self) -> None:
        for percent, slow in audio.PITCHES.items():
            hz, seconds = self.encoded(slow)
            self.assertAlmostEqual(hz, self.TONE * slow, delta=15, msg=f"P{percent}")
            self.assertAlmostEqual(seconds, 1.0 / slow, delta=0.05, msg=f"P{percent}")

    def test_no_slow_keeps_the_pitch(self) -> None:
        # Negative: the stock copy is not pitched.
        hz, seconds = self.encoded(1.0)
        self.assertAlmostEqual(hz, self.TONE, delta=15)
        self.assertAlmostEqual(seconds, 1.0, delta=0.05)

    def test_the_factors_are_the_bullet_time_game_speeds(self) -> None:
        # Operator 2026-12-16: the pitch drops exactly as the game speed
        # (Slower 60 %, Slow 80 %); the name carries the percent.
        for percent, slow in audio.PITCHES.items():
            self.assertAlmostEqual(slow * 100, percent)


class PitchedDataTest(BulletTimeCase):
    def test_every_slowed_copy_has_its_sound(self) -> None:
        # Drift: each built copy is named by a SoundData entry the script picks.
        for percent in audio.PITCHES:
            reload_file = f"Assets\\Sounds\\{audio.pitch_name('ScobaReload', percent)}"
            self.assertEqual(self.asset(f"ScobaReloadP{percent}"), reload_file)
            files = [a.get("File") for a in self.sound(f"ScobaToshShotP{percent}").findall("AssetArray")]
            want = [f"Assets\\Sounds\\{audio.pitch_name(f'ScobaToshShot{n}', percent)}" for n in (1, 2)]
            self.assertEqual(files, want)
        for stem in ("ScobaReload", "ScobaToshShot1", "ScobaToshShot2"):
            self.assertIn(stem, audio.PITCHED)

    def test_the_script_picks_the_names_the_data_has(self) -> None:
        text = MODULE.read_text(encoding="utf-8")
        for percent in audio.PITCHES:
            self.assertIn(f'"P{percent}"', text)


class OpacityReadTest(unittest.TestCase):
    """The bullet time copy's opacity read from its actor text (R-BT-5)."""

    LIVE = "CActorModel[ScobaDashGhost]  B[P 193.07 177.81 10.90 R.F  0.00  1.00  0.00]  Blend Dflt[0]"

    def test_a_written_opacity_is_read(self) -> None:
        self.assertEqual(bullettime_spec.opacity_of(self.LIVE + "  Opacity[ 0.37]  Scale[User 0.68]"), 0.37)

    def test_a_live_copy_with_no_field_is_full(self) -> None:
        # Run 20261216-130157: the engine left the field out at the peak.
        self.assertEqual(bullettime_spec.opacity_of(self.LIVE + "  Scale[User 0.68]"), 1.0)

    def test_a_gone_copy_is_none(self) -> None:
        # Negative: an empty text is a destroyed copy, not a full one.
        self.assertIsNone(bullettime_spec.opacity_of(""))


if __name__ == "__main__":
    unittest.main()
