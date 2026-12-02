"""Host tests for the grenade pose and throw bake and its build check
(heroanim.throw, heroanim.validate; REQ-UPGRADES R-UPG-32)."""

from __future__ import annotations

import unittest
from pathlib import Path
from types import SimpleNamespace as Part

from character_anim_assets import AIM_PITCH_STEPS
from character_anim_m3 import axis_quaternion, quat_multiply
from heroanim import throw
from heroanim.rig import HEROES
from heroanim.validate import check_throw, check_throw_script
from jumpanim.kin import conj, rotate

ROOT = Path(__file__).resolve().parents[4]
GRENADE = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "systems" / "upgrades" / "grenade.galaxy"
ANIM_CORE = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "core" / "animation.galaxy"
PITCH_ID = 7  # the anim id of the fake pitch bone's rotation
ARM_ID = 20


class Failed(Exception):
    pass


def fail(message: str) -> None:
    raise Failed(message)


def key(x: float) -> Part:
    return Part(x=x, y=0.0, z=0.0, w=1.0)


def clip(priority: int, anim_ids: list[int], moves: bool = False) -> Part:
    """One clip with one rotation track: still, or one that moves."""
    keys = [key(0.0), key(0.5), key(0.0)] if moves else [key(0.0), key(0.0)]
    return Part(priority=priority, animIds=anim_ids, sd3v=[], sd4q=[Part(keys=keys)])


def bone(name: str, first_id: int) -> Part:
    return Part(name=name, location=Part(header=Part(animId=first_id - 1)), rotation=Part(header=Part(animId=first_id)), scale=Part(header=Part(animId=first_id + 1)))


def model(steps: int = AIM_PITCH_STEPS, throw_priority: int = throw.THROW_PRIORITY, pose_priority: int = throw.POSE_PRIORITY, throw_ids: tuple[int, ...] = (ARM_ID,), moving_step: int = 0, with_throw: bool = True) -> Part:
    """A model with the grenade clips as the bake makes them."""
    names = ([throw.THROW_CLIP] if with_throw else []) + [throw.pose_clip(step) for step in range(1, steps + 1)]
    clips = []
    for name in names:
        if name == throw.THROW_CLIP:
            clips.append(clip(throw_priority, list(throw_ids), moves=True))
        else:
            clips.append(clip(pose_priority, [PITCH_ID, ARM_ID], moves=name == throw.pose_clip(moving_step)))
    return Part(
        sequenceTransformationGroups=[Part(name=name, stcIndices=[index]) for index, name in enumerate(names)],
        sequences=[Part(name=name, animStartInMS=0, animEndInMS=1000, flags=0) for name in names],
        sequenceTransformationCollections=clips,
        bones=[bone("Spine", PITCH_ID), bone("Arm", ARM_ID)],
    )


def rig(throw_source: str = "Spell A") -> Part:
    return Part(throw_source=throw_source, pitch_bones=("Spine",), model_id="Fake")


class ThrowNamesTest(unittest.TestCase):
    def test_pose_clip_names(self) -> None:
        self.assertEqual(throw.pose_clip(1), "Ready Throw 01")
        self.assertEqual(throw.pose_clip(99), "Ready Throw 99")

    def test_the_layers_lie_above_the_weapon_clips(self) -> None:
        # Aim pose 11, aim shot 12 (character_anim_assets.make_clip), head 14.
        self.assertGreater(throw.POSE_PRIORITY, 12)
        self.assertGreater(throw.THROW_PRIORITY, 14)

    def test_only_tosh_throws(self) -> None:
        self.assertEqual(HEROES["tosh"].throw_source, "Spell A")
        self.assertEqual(HEROES["kerrigan"].throw_source, "")

    def test_one_pose_clip_per_aim_pitch_step(self) -> None:
        # The script picks the pose clip with the weapon aim's pitch step.
        text = ANIM_CORE.read_text(encoding="utf-8")
        self.assertIn(f"const int c_ANIM_AIM_PITCH_STEPS = {AIM_PITCH_STEPS};", text)


class ThrowBakeTest(unittest.TestCase):
    def test_a_rig_with_no_source_gets_no_clips(self) -> None:
        made = Part(sequences=[], sequenceTransformationGroups=[])
        self.assertEqual(throw.make_throw_groups(made, {}, {}, None, rig(""), set(), set(), "x", 1.0, [0.0], 33), "throw: none")
        self.assertEqual(made.sequenceTransformationGroups, [])

    def test_a_missing_source_clip_stops_the_bake(self) -> None:
        with self.assertRaises(KeyError) as caught:
            throw.make_throw_groups(Part(sequences=[]), {}, {}, None, rig(), set(), set(), "x", 1.0, [0.0], 33)
        self.assertIn("Spell A", str(caught.exception))

    def test_a_pose_frame_outside_the_source_stops_the_bake(self) -> None:
        short = Part(sequences=[Part(name="Spell A", animStartInMS=0, animEndInMS=throw.POSE_MS)])
        with self.assertRaises(ValueError):
            throw.make_throw_groups(short, {"Spell A": None}, {"Spell A": 0}, None, rig(), set(), set(), "x", 1.0, [0.0], 33)

    def test_source_length(self) -> None:
        made = Part(sequences=[Part(name="Stand", animStartInMS=0, animEndInMS=10), Part(name="Spell A", animStartInMS=100, animEndInMS=1600)])
        self.assertEqual(throw.source_length_ms(made, "Spell A"), 1500)
        with self.assertRaises(KeyError):
            throw.source_length_ms(made, "Spell B")


class ThrowCheckTest(unittest.TestCase):
    def test_baked_clips_pass(self) -> None:
        self.assertIn(f"{AIM_PITCH_STEPS} pose steps", check_throw(model(), "tosh", rig(), fail))

    def test_a_rig_with_no_source_and_no_clips_passes(self) -> None:
        self.assertIn("no grenade throw", check_throw(model(steps=0, with_throw=False), "kerrigan", rig(""), fail))

    def test_clips_on_a_rig_with_no_source_fail(self) -> None:
        with self.assertRaises(Failed):
            check_throw(model(), "kerrigan", rig(""), fail)

    def test_a_missing_throw_clip_fails(self) -> None:
        with self.assertRaises(Failed):
            check_throw(model(with_throw=False), "tosh", rig(), fail)

    def test_a_missing_pose_step_fails(self) -> None:
        with self.assertRaises(Failed):
            check_throw(model(steps=AIM_PITCH_STEPS - 1), "tosh", rig(), fail)

    def test_too_many_pose_steps_fail(self) -> None:
        with self.assertRaises(Failed):
            check_throw(model(steps=AIM_PITCH_STEPS + 1), "tosh", rig(), fail)

    def test_a_throw_below_the_head_look_fails(self) -> None:
        with self.assertRaises(Failed):
            check_throw(model(throw_priority=12), "tosh", rig(), fail)

    def test_a_pose_below_the_aim_shot_fails(self) -> None:
        with self.assertRaises(Failed):
            check_throw(model(pose_priority=11), "tosh", rig(), fail)

    def test_a_throw_that_keys_the_torso_fails(self) -> None:
        with self.assertRaises(Failed) as caught:
            check_throw(model(throw_ids=(ARM_ID, PITCH_ID)), "tosh", rig(), fail)
        self.assertIn("pitch", str(caught.exception))

    def test_a_pose_that_moves_fails(self) -> None:
        with self.assertRaises(Failed) as caught:
            check_throw(model(moving_step=40), "tosh", rig(), fail)
        self.assertIn("Ready Throw 40", str(caught.exception))


class ThrowScriptTest(unittest.TestCase):
    def setUp(self) -> None:
        self.text = GRENADE.read_text(encoding="utf-8")

    def refused(self, old: str, new: str) -> None:
        self.assertEqual(self.text.count(old), 1, old)
        with self.assertRaises(Failed):
            check_throw_script(self.text.replace(old, new), fail)

    def test_the_script_asks_for_the_baked_clips(self) -> None:
        check_throw_script(self.text, fail)

    def test_another_throw_start_is_refused(self) -> None:
        self.refused("c_GRENADE_THROW_FROM = 0.3;", "c_GRENADE_THROW_FROM = 0.5;")

    def test_another_pose_name_is_refused(self) -> None:
        self.refused('c_GRENADE_POSE_CLIP = "Ready,Throw,";', 'c_GRENADE_POSE_CLIP = "Ready,Cover,";')

    def test_another_throw_name_is_refused(self) -> None:
        self.refused('c_GRENADE_THROW_CLIP = "Spell,Throw";', 'c_GRENADE_THROW_CLIP = "Spell,A";')

    def test_no_script_constant_is_refused(self) -> None:
        with self.assertRaises(Failed):
            check_throw_script("", fail)

    def test_the_throw_plays_four_times_as_fast(self) -> None:
        # Operator 2026-12-02: the throw was too slow, 4x.
        self.assertIn("const fixed c_GRENADE_THROW_SPEED = 4.0;", self.text)
        self.assertIn("c_GRENADE_BLEND, c_GRENADE_BLEND, c_GRENADE_THROW_SPEED, c_animTimeVariantAsTimeScale));", self.text)
        self.assertNotIn("c_GRENADE_BLEND, c_GRENADE_BLEND, 1.0, c_animTimeVariantAsTimeScale", self.text)


if __name__ == "__main__":
    unittest.main()


class ModelNodTest(unittest.TestCase):
    """The grenade pose turns about the model's side axis (operator
    2026-12-02: the torso leaned left to right). A source frame that leans
    the spine tilts the bone's own axis; a turn about that axis swings the
    head sideways inside the pitch range, and the two end steps hide it."""

    IDENTITY = (0.0, 0.0, 0.0, 1.0)
    # The spine's key leans it 30 degrees about the model's forward axis.
    LEANED = axis_quaternion("Y", 30.0)
    ANGLES = [-95.0 + 145.0 * step / 20 for step in range(21)]

    def head_x(self, rotations) -> list[float]:
        return [rotate(rotation, (0.0, 0.0, 1.0))[0] for rotation in rotations]

    def test_a_turn_about_the_leaned_bone_axis_swings_sideways(self):
        # The old bake: the turn after the key, about the bone's own X.
        xs = self.head_x(quat_multiply(self.LEANED, axis_quaternion("X", -angle)) for angle in self.ANGLES)
        self.assertGreater(max(xs) - min(xs), 0.3)

    def test_the_model_nod_keeps_the_head_on_one_side_line(self):
        turn = throw.model_nod({"spine": self.IDENTITY})
        xs = self.head_x(turn("spine", self.LEANED, angle) for angle in self.ANGLES)
        self.assertLess(max(xs) - min(xs), 1e-9)

    def test_the_model_nod_lifts_the_front(self):
        turn = throw.model_nod({"spine": self.IDENTITY})
        front = rotate(turn("spine", self.IDENTITY, 30.0), (0.0, -1.0, 0.0))
        self.assertGreater(front[2], 0.49)

    def test_the_axis_is_carried_through_a_turned_parent(self):
        # The parent faces 90 degrees about up: the nod is still about model X.
        parent = axis_quaternion("Z", 90.0)
        turn = throw.model_nod({"spine": parent})
        local = turn("spine", self.IDENTITY, 30.0)
        front = rotate(quat_multiply(parent, local), rotate(conj(parent), (0.0, -1.0, 0.0)))
        self.assertAlmostEqual(front[0], 0.0, places=9)
        self.assertGreater(front[2], 0.49)

    def test_the_bake_hands_the_model_nod_to_the_pitch_group(self):
        source = Path(throw.__file__).read_text(encoding="utf-8")
        self.assertIn("turn = model_nod(parent_rotations(model, rig.pitch_bones, AIM_LEGS))", source)
        self.assertIn("POSE_PRIORITY, turn)", source)
