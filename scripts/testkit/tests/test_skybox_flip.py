from __future__ import annotations

import math
import unittest

import workpaths
from mapgen.skybox_flip import (
    AXIS,
    FLIPS,
    SD3V_KIND,
    SD4Q_KIND,
    NoRootBone,
    WrongBlockKind,
    flip_model,
    half_turn_quat,
    half_turn_vec,
)
from testkit.tests import m3make
from testkit.tests.built_map import BuiltMapCase
from vendor.m3addon import m3

ROOT_ROT_ID = 0x10
ROOT_LOC_ID = 0x11
CHILD_ROT_ID = 0x20
CHILD_LOC_ID = 0x21
STOCK_DOME_TILT = 0.10765177756547928  # x of the stock dome bone's rotation

type Triple = tuple[float, float, float]
type Quad = tuple[float, float, float, float]


def quat(x: float, y: float, z: float, w: float) -> m3.QUAT:
    made = m3make.new("QUAT")
    made.x, made.y, made.z, made.w = x, y, z, w
    return made


def vec(x: float, y: float, z: float) -> m3.VEC3:
    made = m3make.new("VEC3")
    made.x, made.y, made.z = x, y, z
    return made


def of_quat(q: m3.QUAT) -> Quad:
    return (q.x, q.y, q.z, q.w)


def of_vec(v: m3.VEC3) -> Triple:
    return (v.x, v.y, v.z)


def bone(parent: int, rot: Quad, loc: Triple, ids: tuple[int, int]) -> m3.BONE:
    made = m3make.new("BONE")
    made.parent = parent
    made.rotation.initValue = quat(*rot)
    made.rotation.nullValue = quat(*rot)
    made.location.initValue = vec(*loc)
    made.location.nullValue = vec(*loc)
    made.rotation.header.animId, made.location.header.animId = ids
    return made


def rotate(q: Quad, v: Triple) -> Triple:
    """Vector v turned by unit quaternion q (x, y, z, w)."""
    x, y, z, w = q
    tx = 2 * (y * v[2] - z * v[1])
    ty = 2 * (z * v[0] - x * v[2])
    tz = 2 * (x * v[1] - y * v[0])
    return (
        v[0] + w * tx + (y * tz - z * ty),
        v[1] + w * ty + (z * tx - x * tz),
        v[2] + w * tz + (x * ty - y * tx),
    )


def fake_model(*, root_keys: bool) -> m3.MODL:
    stc = m3make.new("STC_")
    if root_keys:
        rotations = m3make.new("SD4Q")
        rotations.keys = [quat(0.0, 0.0, 0.0, 1.0), quat(0.1, 0.0, 0.0, 0.995)]
        locations = m3make.new("SD3V")
        locations.keys = [vec(1.0, 2.0, 3.0)]
        stc.sd4q = [rotations]
        stc.sd3v = [locations]
        stc.animIds = [ROOT_ROT_ID, ROOT_LOC_ID]
        stc.animRefs = [(SD4Q_KIND << 16) | 0, (SD3V_KIND << 16) | 0]
    model = m3make.new("MODL")
    model.bones = [
        bone(-1, (0.0, 0.0, 0.0, 1.0), (0.5, 0.25, -13.0), (ROOT_ROT_ID, ROOT_LOC_ID)),
        bone(0, (0.1, 0.0, 0.0, 0.995), (0.0, 0.0, 0.0), (CHILD_ROT_ID, CHILD_LOC_ID)),
    ]
    model.sequenceTransformationCollections = [stc]
    return model


def assert_close(case: unittest.TestCase, got: tuple[float, ...], want: tuple[float, ...]) -> None:
    for a, b in zip(got, want, strict=True):
        case.assertAlmostEqual(a, b)


class FlipTest(unittest.TestCase):
    def test_axis_is_y(self) -> None:
        self.assertEqual(AXIS, (0.0, 1.0, 0.0))

    def test_half_turn_about_y(self) -> None:
        q = half_turn_quat(0.0, 0.0, 0.0, 1.0)
        assert_close(self, rotate(q, (0.0, 1.0, 0.0)), (0.0, 1.0, 0.0))  # the axis stays
        assert_close(self, rotate(q, (1.0, 0.0, 0.0)), (-1.0, 0.0, 0.0))
        assert_close(self, rotate(q, (0.0, 0.0, 1.0)), (0.0, 0.0, -1.0))

    def test_vector_and_quaternion_turns_agree(self) -> None:
        q = half_turn_quat(0.0, 0.0, 0.0, 1.0)
        v = (0.3, 0.7, -0.2)
        assert_close(self, rotate(q, v), half_turn_vec(*v))

    def test_old_z_turn_still_computes(self) -> None:
        # The generic formula with the z axis gives the earlier z result.
        self.assertEqual(half_turn_quat(0.0, 0.0, 0.0, 1.0, (0.0, 0.0, 1.0)), (0.0, 0.0, 1.0, -0.0))

    def test_half_turn_is_applied_after_the_old_rotation(self) -> None:
        tilt = (math.sin(0.2), 0.0, 0.0, math.cos(0.2))
        turned = half_turn_quat(*tilt)
        v = (0.3, 0.7, 0.2)
        assert_close(self, rotate(turned, v), rotate(half_turn_quat(0.0, 0.0, 0.0, 1.0), rotate(tilt, v)))

    def test_root_turns_child_stays(self) -> None:
        model = fake_model(root_keys=True)
        counts = flip_model(model)
        self.assertEqual(counts, {"roots": 1, "rotation_keys": 2, "location_keys": 1})
        root, child = model.bones
        self.assertEqual(of_quat(root.rotation.initValue), (0.0, 1.0, 0.0, -0.0))
        self.assertEqual(of_vec(root.location.initValue), (-0.5, 0.25, 13.0))
        self.assertEqual(of_vec(root.location.nullValue), (-0.5, 0.25, 13.0))
        # Negative case: the child bone is not touched.
        self.assertEqual(of_quat(child.rotation.initValue), (0.1, 0.0, 0.0, 0.995))
        self.assertEqual(of_vec(child.location.initValue), (0.0, 0.0, 0.0))
        stc = model.sequenceTransformationCollections[0]
        self.assertEqual(of_vec(stc.sd3v[0].keys[0]), (-1.0, 2.0, -3.0))

    def test_two_flips_restore_the_model(self) -> None:
        model = fake_model(root_keys=True)
        flip_model(model)
        flip_model(model)
        root = model.bones[0]
        # A quaternion and its negation are the same rotation.
        self.assertAlmostEqual(abs(root.rotation.initValue.w), 1.0)
        self.assertEqual(of_vec(root.location.initValue), (0.5, 0.25, -13.0))

    def test_unkeyed_root_turns(self) -> None:
        counts = flip_model(fake_model(root_keys=False))
        self.assertEqual(counts, {"roots": 1, "rotation_keys": 0, "location_keys": 0})

    def test_wrong_block_kind_fails(self) -> None:
        model = fake_model(root_keys=True)
        model.sequenceTransformationCollections[0].animRefs[0] = (SD3V_KIND << 16) | 0
        with self.assertRaises(WrongBlockKind):
            flip_model(model)

    def test_no_root_fails(self) -> None:
        model = fake_model(root_keys=True)
        model.bones[0].parent = 1
        with self.assertRaises(NoRootBone):
            flip_model(model)


class BuiltSkyTest(BuiltMapCase):
    BUILT = tuple(target.parts for _entry, target in FLIPS)

    def test_built_sky_root_is_half_turned(self) -> None:
        for _entry, target in FLIPS:
            model = m3.loadModel(str(workpaths.path("SC2_BUILT_MAP") / target))
            roots = [b for b in model.bones if b.parent == -1]
            self.assertEqual(len(roots), 1)
            q = roots[0].rotation.initValue
            self.assertAlmostEqual(abs(float(q.y)), 1.0, places=5)
            self.assertAlmostEqual(float(q.z), 0.0, places=5)
            self.assertAlmostEqual(float(q.w), 0.0, places=5)
            # Negative case: the dome bone keeps its stock tilt about x.
            child = next(b for b in model.bones if b.parent == 0).rotation.initValue
            self.assertAlmostEqual(float(child.x), STOCK_DOME_TILT, places=6)
            self.assertAlmostEqual(float(child.z), 0.0, places=6)


if __name__ == "__main__":
    unittest.main()
