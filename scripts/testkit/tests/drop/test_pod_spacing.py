"""Pod landing spots keep a pod's scaled radius clear (REQ-HERO-DROP
R-DROP-14, operator 2026-11-30). The radius is the DropPodFalling rest
mesh's ground half extent times the SCOBADropPodArt actor Scale."""

from __future__ import annotations

import math
import unittest

from hitvolumes import dump_m3_bounds, pod_birth
from mapgen.footprints.slices import load_slices
from project_root import project_root
from testkit.profiles.herodrop_parts import herodrop_scenery
from testkit.tests.textmatch import must_search
from vendor.m3addon import m3

SPAWNS = "src/SCOBA.SC2Map/scripts/app/systems/spawns.galaxy"
HALL_ACTOR_SCALE = 3.6  # CActorUnit CommandCenter Scale x


def mesh_radius() -> float:
    """The rest mesh's largest ground distance from the model's origin."""
    model = m3.loadModel(str(pod_birth.MODEL))
    return max(math.hypot(x, y) for x, y, _z in dump_m3_bounds.positions(model))


def constant(name: str) -> float:
    text = (project_root() / SPAWNS).read_text(encoding="utf-8")
    return float(must_search(rf"const fixed {name} = ([0-9.]+);", text).group(1))


class PodSpacingTest(unittest.TestCase):
    def test_radius_constant_matches_the_scaled_mesh(self) -> None:
        scale = pod_birth.actor_scale(pod_birth.src_dir())
        self.assertEqual(scale, pod_birth.ACTOR_SCALE)
        radius = mesh_radius() * scale
        print(f"pod mesh radius {mesh_radius():.3f} x scale {scale} = {radius:.3f}")
        self.assertAlmostEqual(constant("c_POD_RADIUS"), round(radius, 1), delta=0.1)

    def test_spacing_keeps_two_radii_and_a_buffer(self) -> None:
        radius = constant("c_POD_RADIUS")
        spacing = constant("c_POD_SPOT_SPACING")
        self.assertGreater(spacing, 2.0 * radius)
        # A spot keeps one radius clear of units too.
        self.assertGreaterEqual(constant("c_POD_SPOT_CLEAR"), radius)
        # The hero ring reaches past the spacing.
        self.assertGreater(constant("c_POD_SPOT_HERO_MAX"), spacing)

    def test_hall_radius_matches_the_drawn_legs(self) -> None:
        # The Command Center blocks only its leg cells; the ground under its
        # body is open, and pods landed in it (operator 2026-11-30). Its
        # drawn ground radius: the measured leg slices x model ScaleMax x
        # actor Scale (3.6, drawn 2.88, SPEC-SCALED-FOOTPRINTS).
        data = load_slices()
        model = data.model_scale["CommandCenter"][0]
        reach = 0.0
        for leg in data.models["CommandCenter"].values():
            for layer in leg:
                for seg in layer:
                    for x, y in ((seg[0], seg[1]), (seg[2], seg[3])):
                        reach = max(reach, math.hypot(x, y))
        drawn = reach * model * HALL_ACTOR_SCALE
        print(f"hall leg reach {reach:.3f} x {model} x {HALL_ACTOR_SCALE} = {drawn:.3f}")
        self.assertAlmostEqual(constant("c_POD_HALL_RADIUS"), round(drawn, 1), delta=0.1)

    def test_free_check_covers_the_radius(self) -> None:
        text = (project_root() / SPAWNS).read_text(encoding="utf-8")
        body = text.split("bool gf_DropPodSpotFree", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("c_POD_RADIUS", body)
        # Negative: not the old fixed 4x4 square.
        self.assertNotIn("lv_i < 4", body)

    def test_escort_lag_bounds_match_the_checks(self) -> None:
        # Operator 2026-12-05: the escort pods lag 0.5 to 1.5 s.
        self.assertEqual(constant("c_ESCORT_LAG_MIN") * 1000, herodrop_scenery.LAG_MIN_1000)
        self.assertEqual(constant("c_ESCORT_LAG_MAX") * 1000, herodrop_scenery.LAG_MAX_1000)
        text = (project_root() / SPAWNS).read_text(encoding="utf-8")
        body = text.split("bool gt_DropEscort_Func", 1)[1].split("\n}\n", 1)[0]
        wait = body.index("Wait(gv_escortLag[lv_seat], c_timeGame);")
        # The wait comes after the parameters are in locals and before any pod.
        self.assertLess(body.index("lv_facing = gv_escortFacing;"), wait)
        self.assertLess(wait, body.index("gf_TerranLaneWave("))
        self.assertLess(wait, body.index("gf_ZergLaneWave("))


if __name__ == "__main__":
    unittest.main()
