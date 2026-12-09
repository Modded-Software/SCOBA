"""Host tests of the camera heights generator (R-TPS-90)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

from hitvolumes import camera_heights as C
from hitvolumes import galaxy
from hitvolumes.records import Axes, Box, Capsule, HitVolumes, Sphere, UnitRecord
from project_root import project_root
from testkit.bank import BankData, BankSection
from testkit.checks import Checks
from testkit.profiles import camheight

BOX_AXES: Axes = ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0))
LINE_LIMIT = 512


def sphere_unit(z: float, r: float = 0.5) -> UnitRecord:
    return UnitRecord(source="fuzzy", shapes=[Sphere(c=(0, 0, z), r=r)])


class TopTests(unittest.TestCase):
    def test_sphere(self) -> None:
        self.assertAlmostEqual(C.top(Sphere(c=(0, 0, 1.0), r=0.5)), 1.5)

    def test_capsule_takes_higher_end(self) -> None:
        self.assertAlmostEqual(C.top(Capsule(a=(0, 0, 0.2), b=(0, 0, 1.0), r=0.3)), 1.3)

    def test_box_uses_vertical_extent(self) -> None:
        # The second axis is vertical, half size 0.4.
        shape = Box(c=(0, 0, 1.0), u=BOX_AXES, h=(2.0, 0.4, 3.0))
        self.assertAlmostEqual(C.top(shape), 1.4)

    def test_unknown_kind_is_not_read(self) -> None:
        with self.assertRaises(ValidationError):
            HitVolumes.model_validate({"units": {"X": {"source": "fuzzy", "shapes": [{"k": "cone"}]}}})


class HeightsTests(unittest.TestCase):
    def data(self) -> HitVolumes:
        return HitVolumes(
            units={
                "ToshSCOBA": sphere_unit(0.5),
                "Big": sphere_unit(1.5),
                "Empty": UnitRecord(source="fuzzy"),
                "Below": sphere_unit(-2.0),
            }
        )

    def test_max_top_per_type(self) -> None:
        # Tosh's camera height is pinned (operator 2026-11-21), not measured.
        self.assertEqual(C.heights(self.data()), {"Big": 2.0, "ToshSCOBA": C.CAMERA_HEIGHT["ToshSCOBA"]})

    def test_render_reference_and_calls(self) -> None:
        text = C.render(self.data())
        self.assertIn("const fixed c_CAM_HEIGHT_REFERENCE = 0.9305;", text)
        self.assertIn('gf_CamHeightType("Big", 2.0000);', text)
        # Negative: types without shapes or below ground get no entry.
        self.assertNotIn('"Empty"', text)
        self.assertNotIn('"Below"', text)

    def test_missing_reference_fails(self) -> None:
        with self.assertRaises(ValueError):
            C.render(HitVolumes(units={"Big": self.data().units["Big"]}))

    def test_stale_detects_difference(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            self.assertTrue(C.stale(out, {C.FILE: "x"}))
            (out / C.FILE).write_text("x", encoding="utf-8")
            self.assertEqual(C.stale(out, {C.FILE: "x"}), [])
            self.assertTrue(C.stale(out, {C.FILE: "y"}))
            # Negative: a chunk the generator no longer writes is reported.
            (out / C.CHUNK.format(9)).write_text("", encoding="utf-8")
            self.assertIn("not generated", "\n".join(C.stale(out, {C.FILE: "x"})))

    def test_chunks_stay_under_the_line_limit(self) -> None:
        units = {f"U{i:04d}": sphere_unit(1, 1.0) for i in range(1200)}
        units["ToshSCOBA"] = self.data().units["ToshSCOBA"]
        files = C.render_files(HitVolumes(units=units))
        self.assertGreater(len(files), 2)
        for name, text in files.items():
            self.assertLess(text.count("\n"), LINE_LIMIT, name)
        self.assertEqual(sum(t.count("gf_CamHeightType(") for t in files.values()), 1201)
        for i in range(1, len(files)):
            self.assertIn(f"gf_CamHeightLoad{i}();", files[C.FILE])


class ScaleTests(unittest.TestCase):
    DATA = HitVolumes(units={"Big": UnitRecord(source="fuzzy", actor="BigActor", actor_scale=(1.0, 1.0, 1.0))})

    def test_stale_scale_fails(self) -> None:
        problems = C.scale_problems(self.DATA, {"BigActor": (3.0, 3.0, 3.0)})
        self.assertEqual(len(problems), 1)
        self.assertIn("Big", problems[0])
        self.assertIn("measured at actor scale [1.0, 1.0, 1.0], map has [3.0, 3.0, 3.0]", problems[0])

    def test_matching_or_unknown_scale_passes(self) -> None:
        self.assertEqual(C.scale_problems(self.DATA, {"BigActor": (1.0, 1.0, 1.0)}), [])
        self.assertEqual(C.scale_problems(self.DATA, {}), [])

    def test_missing_body_fails(self) -> None:
        self.assertEqual(len(C.missing_bodies(HitVolumes(units={}))), len(C.BODIES))


class CommittedTests(unittest.TestCase):
    def test_committed_file_matches_json(self) -> None:
        self.assertEqual(C.check_map(project_root() / "src" / "SCOBA.SC2Map"), [])

    def test_hero_heights(self) -> None:
        table = C.heights(galaxy.load_json())
        self.assertIn("ToshSCOBA", table)
        self.assertIn("KerriganSCOBA", table)
        self.assertGreater(table["KerriganSCOBA"], table["ToshSCOBA"])
        # The landed stock Viking (the map's actor Scale 2.5) stands far above Tosh.
        self.assertGreater(table["VikingAssault"], 3.0 * table["ToshSCOBA"])
        # Negative: the custom Alt+4 Viking is gone (operator 2026-12-07).
        self.assertNotIn("SCOBAVikingHero", table)
        self.assertNotIn("SCOBAVikingHeroAssault", table)
        self.assertEqual(C.missing_bodies(galaxy.load_json()), [])

    def test_tosh_camera_kept_after_the_shrink(self) -> None:
        """Operator 2026-11-21: Tosh shrunk 10 %, his camera height is the old one."""
        tosh = galaxy.load_json().units["ToshSCOBA"]
        measured = max(C.top(s) for s in tosh.shapes)
        self.assertIsNotNone(tosh.actor_scale)
        assert tosh.actor_scale is not None
        self.assertAlmostEqual(tosh.actor_scale[0], 0.675)
        self.assertAlmostEqual(measured, 0.9305 * 0.9, places=3)
        self.assertEqual(C.heights(galaxy.load_json())["ToshSCOBA"], 0.9305)


# Run combat/20261123-144957, clamp_tps_sweep: the bounce once the pitch held.
BOUNCE = [5992] * 27 + [
    5156,
    5253,
    5433,
    3750,
    2812,
    3277,
    3250,
    2906,
    2250,
    2324,
    2503,
    2640,
    2250,
    2328,
    2484,
    2625,
    2250,
    2328,
    2488,
    2625,
    2250,
]
BOUNCE_CLEAR = [500] * 27 + [
    -73,
    -241,
    -430,
    -316,
    51,
    -276,
    -261,
    -80,
    252,
    228,
    133,
    61,
    252,
    226,
    141,
    69,
    252,
    226,
    141,
    69,
    252,
]
SWEEP_SAFE = [6000] * 28 + [3750, 3468, 3281, 3093] + [2906] * 16


def clamp_rows(**change: dict[str, list[int]]) -> BankData:
    """Every clamp case settled; `change` maps a section to replaced series."""
    data: BankData = {}
    for section in camheight.CLAMP_CASES:
        sweep = section.endswith("sweep")
        safe = SWEEP_SAFE if sweep else [6000] * 48
        dist = [6000] * 28 + [3750, 3468, 3281, 3093] + [2906] * 16 if sweep else [5992] * 48
        series = {"dist": dist, "safe": safe, "clear": [350] * 48, "pitches": [0] * 48}
        series.update(change.get(section, {}))
        row: BankSection = {k: " ".join(str(v) for v in val) for k, val in series.items()}
        row["desired1000"] = 6000
        data[section] = row
    return data


class ClampTests(unittest.TestCase):
    def test_settled_passes(self) -> None:
        checks = Checks(clamp_rows())
        camheight.check_camclamp(checks)
        self.assertEqual(checks.failures, 0)

    def test_the_bounce_fails(self) -> None:
        checks = Checks(clamp_rows(clamp_tps_sweep={"dist": BOUNCE, "clear": BOUNCE_CLEAR}))
        camheight.check_camclamp(checks)
        # Eye under the ground, reversals, not at the clamp.
        self.assertEqual(checks.failures, 3)

    def test_no_clamp_in_a_sweep_fails(self) -> None:
        checks = Checks(clamp_rows(clamp_pnc_sweep={"safe": [6000] * 48, "dist": [5992] * 48}))
        camheight.check_camclamp(checks)
        self.assertEqual(checks.failures, 1)

    def test_reversals_ignore_noise(self) -> None:
        self.assertEqual(camheight.reversals([100, 105, 100, 105]), 0)
        self.assertEqual(camheight.reversals([100, 200, 100, 200]), 2)


if __name__ == "__main__":
    unittest.main()
