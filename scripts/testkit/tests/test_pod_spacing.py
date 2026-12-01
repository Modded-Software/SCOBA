"""Pod landing spots keep a pod's scaled radius clear (REQ-HERO-DROP
R-DROP-14, operator 2026-11-30). The radius is the DropPodFalling rest
mesh's ground half extent times the SCOBADropPodArt actor Scale."""

from __future__ import annotations

import json
import math
import re
import sys
import unittest

from hitvolumes import pod_birth
from project_root import project_root

SPAWNS = "src/SCOBA.SC2Map/scripts/app/systems/spawns.galaxy"
HALL_ACTOR_SCALE = 3.6  # CActorUnit CommandCenter Scale x


def mesh_radius() -> float:
    sys.path.insert(0, str(project_root() / "scripts" / "vendor" / "m3addon"))
    import m3

    model = m3.loadModel(str(pod_birth.MODEL))
    fmt = m3.structures["VertexFormat" + hex(model.vFlags)].getVersion(0)
    verts = fmt.createInstances(buffer=model.vertices, count=len(model.vertices) // fmt.size)
    return max((float(v.position.x) ** 2 + float(v.position.y) ** 2) ** 0.5 for v in verts)


def constant(name: str) -> float:
    text = (project_root() / SPAWNS).read_text(encoding="utf-8")
    m = re.search(rf"const fixed {name} = ([0-9.]+);", text)
    if m is None:
        raise AssertionError(f"no {name} in {SPAWNS}")
    return float(m.group(1))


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
        data = json.loads((project_root() / "scripts/data/footprint_slices.json").read_text(encoding="utf-8"))
        model = data["model_scale"]["CommandCenter"][0]
        reach = 0.0
        for leg in data["models"]["CommandCenter"].values():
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


if __name__ == "__main__":
    unittest.main()
