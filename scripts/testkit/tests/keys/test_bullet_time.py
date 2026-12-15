"""Host tests for bullet time (REQ-BULLET-TIME): the ` toggle, the 1.5 s
ramp to Slower and back to Normal, and the vinyl swoosh pair. The in-game
proof is the bullettime profile; how the sound reads is an operator check."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from mapbuild import audio
from project_root import project_root
from testkit.profiles import profile_modules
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


if __name__ == "__main__":
    unittest.main()
