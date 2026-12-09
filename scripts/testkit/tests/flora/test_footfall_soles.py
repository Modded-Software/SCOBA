"""The landing rule of the footfall events (footfall/soles.py, operator
2026-12-08: the stomps sync to the real footfall): a foot lands when its
sole is planted, sliding back at the walk's pace, after a swing. Heights do
not decide. A row whose feet do not walk as one fails the build."""

from __future__ import annotations

import unittest

import numpy as np

from footfall import fx, soles
from footfall.soles import Sole

PACE = 4.0  # model units per second: 0.04 per 10 ms sample


def foot(stance_z: float = 0.0, swing_z: float = 1.0, shift: int = 0) -> np.ndarray:
    """One vertex through a 1 s clip, a place every 10 ms.

    Samples 40 to 89: on the ground, back from -1 to 1 along y at PACE.
    Samples 90 to 39: the swing, forward from 1 to -1, to swing_z and down.
    `shift` moves the whole walk later by that many samples.
    """
    spots = np.zeros((100, 1, 3))
    for s in range(50):
        spots[(40 + s + shift) % 100, 0] = (0.5, -1.0 + 0.04 * s, stance_z)
        spots[(90 + s + shift) % 100, 0] = (0.5, 1.0 - 0.04 * s, stance_z + swing_z * (1.0 - abs(s - 25) / 25))
    return spots


def sole(bone: str, lands: tuple[int, ...], stance: float = PACE) -> Sole:
    count = len(lands)
    return Sole(
        bone=bone,
        vertices=1,
        pace=PACE,
        low=0.0,
        swing=1.0,
        stance=stance,
        lands=lands,
        lifts=lands,
        heights=(0.0,) * count,
        places=((0.5, -1.0),) * count,
    )


class LandingTest(unittest.TestCase):
    def test_a_foot_lands_when_it_is_planted(self) -> None:
        found = soles.measure("Foot", foot(), PACE)
        # The sample after the turn at 400 ms: the speed there is half swing, half stance.
        self.assertEqual(found.lands, (410,))
        self.assertEqual(found.lifts, (900,))  # the first sample of the swing
        self.assertAlmostEqual(found.stance, PACE)
        self.assertAlmostEqual(found.places[0][0], 0.5)
        self.assertAlmostEqual(found.places[0][1], -0.96)

    def test_the_time_follows_the_walk(self) -> None:
        self.assertEqual(soles.measure("Foot", foot(shift=30), PACE).lands, (710,))
        self.assertEqual(soles.measure("Foot", foot(shift=70), PACE).lands, (110,))  # through the loop

    def test_heights_do_not_decide(self) -> None:
        # The Ultralisk's rear foot: in the swing a spur goes under the level it stands on.
        self.assertEqual(soles.measure("Foot", foot(stance_z=0.25, swing_z=-0.25), PACE).lands, (410,))

    def test_a_foot_that_never_slides_back_at_the_pace_never_lands(self) -> None:
        # Negative: it dips to the ground and swings at twice the pace.
        self.assertEqual(soles.measure("Foot", foot(), PACE / 2).lands, ())
        # Negative: a bone that does not move.
        self.assertEqual(soles.measure("Still", np.zeros((100, 1, 3)), PACE).lands, ())

    def test_a_foot_that_rises_on_the_ground_is_not_planted(self) -> None:
        # Negative: it moves back at the pace and climbs at it too (a joint over a planted tip).
        spots = foot()
        for s in range(50):
            spots[40 + s, 0, 2] = 0.04 * s
        self.assertEqual(soles.measure("Joint", spots, PACE).lands, ())

    def test_the_lowest_vertex_is_the_sole(self) -> None:
        low, high = foot(), foot()
        high[:, :, 2] += 2.0
        found = soles.measure("Foot", np.concatenate([high, low], axis=1), PACE)
        self.assertEqual((found.vertices, found.low, found.lands), (2, 0.0, (410,)))


class FeetCheckTest(unittest.TestCase):
    def test_feet_that_walk_as_one_pass(self) -> None:
        fx.check_feet("Walker", [sole("Left", (410,)), sole("Right", (910,), stance=PACE * 1.4)])

    def test_a_foot_that_never_lands_fails_with_the_numbers(self) -> None:
        with self.assertRaisesRegex(fx.FeetDisagree, r"Walker: a foot never lands[\s\S]*Right +n=1") as caught:
            fx.check_feet("Walker", [sole("Left", (410,)), sole("Right", ())])
        self.assertIn("--unit Walker --soles", str(caught.exception))

    def test_feet_that_land_a_different_number_of_times_fail(self) -> None:
        with self.assertRaisesRegex(fx.FeetDisagree, "a different number of times"):
            fx.check_feet("Walker", [sole("Left", (410,)), sole("Right", (110, 910))])

    def test_a_foot_off_the_pace_fails(self) -> None:
        with self.assertRaisesRegex(fx.FeetDisagree, r"\['Right'\] do not slide back at the clip's pace 4.00/s"):
            fx.check_feet("Walker", [sole("Left", (410,)), sole("Right", (910,), stance=PACE * 1.6)])


class PoseTest(unittest.TestCase):
    def test_a_bone_matrix_moves_turns_and_scales(self) -> None:
        half = 0.5**0.5  # a quarter turn about z
        matrix = soles.local((1.0, 2.0, 3.0), (0.0, 0.0, half, half), (2.0, 1.0, 1.0))
        np.testing.assert_allclose(matrix @ np.array([1.0, 0.0, 0.0, 1.0]), [1.0, 4.0, 3.0, 1.0], atol=1e-9)
        np.testing.assert_allclose(matrix @ np.array([0.0, 1.0, 0.0, 1.0]), [0.0, 2.0, 3.0, 1.0], atol=1e-9)


if __name__ == "__main__":
    unittest.main()
