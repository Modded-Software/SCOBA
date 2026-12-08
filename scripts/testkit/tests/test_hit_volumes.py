"""Host tests of the TPS pick hit volumes (R-TPS-84): reference ray tests,
model frame, Galaxy generator, committed files, and the in-game aim points."""

from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path

from hitvolumes import galaxy, ray
from hitvolumes.records import Axes, Box, Capsule, HitVolumes, Shape, Sphere, UnitRecord, Vec3
from hitvolumes.resolve import vec3
from hitvolumes.units import CREATE_RE

AXES: Axes = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
EAST = (1.0, 0.0, 0.0)
ORIGIN = (0.0, 0.0, 0.0)
UNIT = (1.0, 1.0, 1.0)
# The pick range of the in-game cases.
PICK_RANGE = 20.0


class Missed(AssertionError):
    def __init__(self) -> None:
        super().__init__("the ray missed")


def entry(t: float | None) -> float:
    """The entry distance of a ray that must hit."""
    if t is None:
        raise Missed
    return t


class SphereTests(unittest.TestCase):
    def test_entry_distance(self) -> None:
        self.assertAlmostEqual(entry(ray.sphere(ORIGIN, EAST, (5, 0, 0), 1.0)), 4.0)

    def test_grazing_offset(self) -> None:
        t = entry(ray.sphere(ORIGIN, EAST, (5, 0.6, 0), 1.0))
        self.assertAlmostEqual(t, 5.0 - 0.8)

    def test_inside_is_zero(self) -> None:
        self.assertEqual(ray.sphere((5, 0, 0), EAST, (5, 0, 0), 1.0), 0.0)

    def test_misses(self) -> None:
        # Negative cases: beside, and behind the origin.
        self.assertIsNone(ray.sphere(ORIGIN, EAST, (5, 1.01, 0), 1.0))
        self.assertIsNone(ray.sphere(ORIGIN, EAST, (-5, 0, 0), 1.0))


class CapsuleTests(unittest.TestCase):
    CAP = Capsule(a=(5.0, 0.0, -1.0), b=(5.0, 0.0, 1.0), r=0.5)

    def test_side_entry(self) -> None:
        self.assertAlmostEqual(entry(ray.capsule((0, 0, 0.5), EAST, self.CAP)), 4.5)

    def test_cap_entry_above_segment(self) -> None:
        # Past the top end: the end sphere at B decides.
        t = entry(ray.capsule((0, 0, 1.3), EAST, self.CAP))
        self.assertAlmostEqual(t, 5.0 - math.sqrt(0.25 - 0.09))

    def test_along_axis(self) -> None:
        down = (0.0, 0.0, -1.0)
        self.assertAlmostEqual(entry(ray.capsule((5, 0, 4), down, self.CAP)), 2.5)

    def test_inside_is_zero(self) -> None:
        self.assertEqual(ray.capsule((5, 0.2, 0), EAST, self.CAP), 0.0)

    def test_misses(self) -> None:
        self.assertIsNone(ray.capsule((0, 0, 1.6), EAST, self.CAP))
        self.assertIsNone(ray.capsule((0, 0.6, 0), EAST, self.CAP))
        self.assertIsNone(ray.capsule((10, 0, 0), EAST, self.CAP))


class BoxTests(unittest.TestCase):
    CUBE = Box(c=(5, 0, 0), u=AXES, h=UNIT)

    def test_entry_distance(self) -> None:
        self.assertAlmostEqual(entry(ray.box(ORIGIN, EAST, self.CUBE)), 4.0)

    def test_turned_box(self) -> None:
        s = math.sqrt(0.5)
        turned = Box(c=(5, 0, 0), u=((s, s, 0.0), (-s, s, 0.0), (0.0, 0.0, 1.0)), h=UNIT)
        # A cube turned 45 degrees: its corner points at the origin.
        self.assertAlmostEqual(entry(ray.box(ORIGIN, EAST, turned)), 5.0 - math.sqrt(2.0))

    def test_inside_is_zero(self) -> None:
        self.assertEqual(ray.box((5, 0, 0), EAST, self.CUBE), 0.0)

    def test_misses(self) -> None:
        self.assertIsNone(ray.box((0, 1.5, 0), EAST, self.CUBE))
        self.assertIsNone(ray.box(ORIGIN, (-1.0, 0.0, 0.0), self.CUBE))


class FrameTests(unittest.TestCase):
    def test_model_minus_y_is_facing(self) -> None:
        for facing in (0.0, 90.0, 200.0):
            w = ray.to_world((0.0, -1.0, 0.0), facing)
            self.assertAlmostEqual(w[0], math.cos(math.radians(facing)))
            self.assertAlmostEqual(w[1], math.sin(math.radians(facing)))

    def test_round_trip(self) -> None:
        v = (1.5, -2.0, 0.7)
        back = ray.to_model(ray.to_world(v, 37.0), 37.0)
        for a, b in zip(v, back, strict=True):
            self.assertAlmostEqual(a, b)

    def test_built_shapes_write_their_kind(self) -> None:
        """measure builds shapes without k; the written file must still carry it."""
        axes: Axes = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
        shapes: list[Shape] = [
            Sphere(c=(0, 0, 1), r=0.5),
            Capsule(a=(0, 0, 0), b=(0, 0, 1), r=0.5),
            Box(c=(0, 0, 1), u=axes, h=(1, 1, 1)),
        ]
        text = HitVolumes(units={"T": UnitRecord(source="fuzzy", shapes=shapes)}).text()
        for kind in ("sphere", "capsule", "box"):
            self.assertIn(f'"k": "{kind}"', text)
        back = HitVolumes.model_validate_json(text)
        self.assertEqual(back.units["T"].shapes, shapes)
        self.assertEqual(back.text(), text)

    def test_unit_hit_turns_with_facing(self) -> None:
        shapes: list[Shape] = [Sphere(c=(0.0, -3.0, 0.0), r=0.5)]
        # Facing east, the sphere is 3 east of the unit.
        self.assertIsNotNone(ray.unit_hit(shapes, (10, 0, 0), 0.0, ORIGIN, EAST))
        # Facing north, it is 3 north: the eastward ray misses it.
        self.assertIsNone(ray.unit_hit(shapes, (10, 0, 0), 90.0, ORIGIN, EAST))


class ScaleTests(unittest.TestCase):
    def test_vec3(self) -> None:
        self.assertEqual(vec3(None), (1.0, 1.0, 1.0))
        self.assertEqual(vec3("3"), (3.0, 3.0, 3.0))
        self.assertEqual(vec3("1,2,3"), (1.0, 2.0, 3.0))
        with self.assertRaises(ValueError):
            vec3("1,2")

    def test_committed_scale_is_actor_times_model(self) -> None:
        # Actor x model scale: Ultralisk 2.0 x 0.85 = 1.7, Hive 3 x 3 = 9 (from the data; not measured in game).
        units = galaxy.load_json().units
        for name in ("Ultralisk", "Hive", "Marine"):
            rec = units[name]
            self.assertIsNotNone(rec.scale, name)
            self.assertIsNotNone(rec.actor_scale, name)
            self.assertIsNotNone(rec.model_scale, name)
            assert rec.scale is not None
            assert rec.actor_scale is not None
            assert rec.model_scale is not None
            for s, a, m in zip(rec.scale, rec.actor_scale, rec.model_scale, strict=True):
                self.assertAlmostEqual(s, a * m, places=4)
        hive = units["Hive"].scale
        assert hive is not None
        self.assertAlmostEqual(hive[0], 9.0)


class UnitsTests(unittest.TestCase):
    def test_create_calls(self) -> None:
        self.assertEqual(CREATE_RE.findall('gf_DbgTpsPick("s", "Marine", 5.0, 1.4, 5.0);'), ["Marine"])
        # Negative case: a tag argument is not a unit type.
        self.assertEqual(CREATE_RE.findall('gf_DbgTpsPickAt(lp_section, "tbase", lv_unit, 0.0);'), [])


def fake(units: int, shapes: int) -> HitVolumes:
    sphere = Sphere(c=(0.0, 0.0, 1.0), r=0.5)
    return HitVolumes(
        units={f"U{i:03d}": UnitRecord(source="fuzzy", reach=0.5 + i, shapes=[sphere] * shapes) for i in range(units)}
    )


class GalaxyTests(unittest.TestCase):
    def test_num(self) -> None:
        self.assertEqual(galaxy.num(-0.00001), "0.0000")
        self.assertEqual(galaxy.num(1.23456), "1.2346")
        self.assertEqual(galaxy.num(-2.0), "-2.0000")

    def test_capsule_record(self) -> None:
        line = galaxy.shape_call(Capsule(a=(0, 0, 0), b=(0, 0, 2), r=0.5))
        self.assertEqual(line, "    gf_HvCapsule(0.0000, 0.0000, 0.0000, 0.0000, 0.0000, 1.0000, 2.0000, 0.5000);")
        # A capsule without length is its end sphere.
        self.assertIn("gf_HvSphere(", galaxy.shape_call(Capsule(a=(1, 0, 0), b=(1, 0, 0), r=0.5)))

    def test_chunks_stay_under_the_line_cap(self) -> None:
        files = galaxy.render(fake(60, 12), far=20.0, f=1.0)
        chunks = [n for n in files if n not in (galaxy.SIZE, galaxy.LOAD)]
        self.assertGreater(len(chunks), 1)
        for name in chunks:
            self.assertLess(files[name].count("\n"), 512)
        self.assertEqual(sum(files[n].count("gf_HvSphere(") for n in chunks), 60 * 12)
        for i in range(1, len(chunks) + 1):
            self.assertIn(f"gf_HvLoad{i}();", files[galaxy.LOAD])

    def test_far_types(self) -> None:
        files = galaxy.render(fake(30, 1), far=20.0, f=1.0)
        text = "".join(files.values())
        # Reach 0.5 + i: U020 .. U029 are past 20.
        self.assertIn('gf_HvType("U020", 1.5000, true);', text)
        self.assertIn('gf_HvType("U019", 1.5000, false);', text)
        self.assertIn("const int c_HV_FAR_TYPES = 10;", files[galaxy.SIZE])
        self.assertIn("const fixed c_HV_NEAR_REACH = 19.5000;", files[galaxy.SIZE])

    def test_stale_and_extra_files(self) -> None:
        files = galaxy.render(fake(3, 1), far=20.0, f=1.0)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            galaxy.write(out, files)
            self.assertEqual(galaxy.stale(out, files), [])
            (out / galaxy.SIZE).write_text("changed", encoding="utf-8")
            (out / "hit_volumes_9.galaxy").write_text("", encoding="utf-8")
            problems = galaxy.stale(out, files)
            self.assertTrue(any("differs" in p for p in problems), problems)
            self.assertTrue(any("not generated" in p for p in problems), problems)

    def test_inflate_about_origin(self) -> None:
        self.assertEqual(galaxy.HV_INFLATE, 1.15)
        box = Box(c=(0, 0, 2), u=AXES, h=(1, 2, 4))
        got = galaxy.inflate(box, 1.25)
        self.assertIsInstance(got, Box)
        assert isinstance(got, Box)
        self.assertEqual(got.c, (0, 0, 2.5))
        self.assertEqual(got.h, (1.25, 2.5, 5.0))
        self.assertEqual(got.u, AXES)
        cap = galaxy.inflate(Capsule(a=(0, 0, 0), b=(0, 0, 2), r=0.4), 1.25)
        assert isinstance(cap, Capsule)
        self.assertEqual(cap.b, (0, 0, 2.5))
        self.assertAlmostEqual(cap.r, 0.5)
        # The measured shape is not changed.
        self.assertEqual(box.h, (1, 2, 4))

    def test_render_applies_the_factor(self) -> None:
        text = "".join(galaxy.render(fake(30, 1), far=20.0).values())
        # Sphere c z 1.0, r 0.5 -> 1.15, 0.575; bound 1.5 -> 1.725.
        self.assertIn("gf_HvSphere(0.0000, 0.0000, 1.1500, 0.5750);", text)
        # Reach 17.5 x 1.15 = 20.1: past 20, a far type now; 16.5 x 1.15 is not.
        self.assertIn('gf_HvType("U017", 1.7250, true);', text)
        self.assertIn('gf_HvType("U016", 1.7250, false);', text)

    def test_inflated_ray_hits_and_misses(self) -> None:
        sphere: list[Shape] = [Sphere(c=(0.0, 0.0, 1.0), r=0.5)]
        big = [galaxy.inflate(s, galaxy.HV_INFLATE) for s in sphere]
        # z 1.6: above the measured sphere (top 1.5), inside the pick one (top 1.725).
        self.assertIsNone(ray.unit_hit(sphere, (5, 0, 0), 0.0, (0, 0, 1.6), EAST))
        self.assertIsNotNone(ray.unit_hit(big, (5, 0, 0), 0.0, (0, 0, 1.6), EAST))
        # Negative: z 1.8 misses the pick volume too.
        self.assertIsNone(ray.unit_hit(big, (5, 0, 0), 0.0, (0, 0, 1.8), EAST))

    def test_unpickable_types_have_no_volume(self) -> None:
        text = "".join(galaxy.render(galaxy.load_json(), galaxy.crosshair_range()).values())
        for name in ("Hive", "PsiDecimator", "TerranDropPod"):
            self.assertNotIn(f'gf_HvType("{name}"', text)
        # Negative: other types keep theirs.
        self.assertIn('gf_HvType("Marine"', text)

    def test_committed_files_match_the_json(self) -> None:
        files = galaxy.render(galaxy.load_json(), galaxy.crosshair_range())
        self.assertEqual(galaxy.stale(galaxy.OUT_DIR, files), [])


class MidZTests(unittest.TestCase):
    """The z middle of a volume: where a damage number starts (R-PROG-41)."""

    def test_sphere_and_capsule_extent(self) -> None:
        self.assertEqual(galaxy.z_extent(Sphere(c=(3, 4, 1.0), r=0.5)), (0.5, 1.5))
        # A leaning capsule: the lower end less the radius, the upper end plus it.
        cap = Capsule(a=(0, 0, 2.0), b=(5, 0, 0.5), r=0.25)
        self.assertEqual(galaxy.z_extent(cap), (0.25, 2.25))

    def test_box_extent_is_exact(self) -> None:
        upright = Box(c=(0, 0, 2), u=AXES, h=(1, 2, 4))
        self.assertEqual(galaxy.z_extent(upright), (-2, 6))
        # Turned 90 degrees about x: the half size 2 now stands in z.
        turned = Box(c=(0, 0, 2), u=((1, 0, 0), (0, 0, 1), (0, -1, 0)), h=(1, 2, 4))
        self.assertEqual(galaxy.z_extent(turned), (0, 4))
        # Tilted 45 degrees about x: both of the last two half sizes count.
        d = math.sqrt(0.5)
        tilted = Box(c=(0, 0, 0), u=((1, 0, 0), (0, d, d), (0, -d, d)), h=(1, 2, 4))
        lo, hi = galaxy.z_extent(tilted)
        self.assertAlmostEqual(hi, 6 * d)
        self.assertAlmostEqual(lo, -6 * d)

    def test_middle_spans_all_shapes(self) -> None:
        shapes: list[Shape] = [Sphere(c=(0, 0, 0.5), r=0.5), Capsule(a=(0, 0, 1), b=(0, 0, 3), r=1.0)]
        # Lowest 0, highest 4.
        self.assertAlmostEqual(galaxy.mid_z(shapes), 2.0)
        # Negative: it is not the mean of the shape centres (0.5 and 2 give 1.25).
        self.assertNotAlmostEqual(galaxy.mid_z(shapes), 1.25)

    def test_the_map_divides_the_pick_factor_out(self) -> None:
        # The map holds the enlarged shapes: their middle, divided by the
        # factor, is the measured middle.
        shapes: list[Shape] = [Sphere(c=(0, 0, 0.5), r=0.5), Box(c=(0, 0, 2), u=AXES, h=(1, 2, 1))]
        big = [galaxy.inflate(s, galaxy.HV_INFLATE) for s in shapes]
        self.assertAlmostEqual(galaxy.mid_z(big) / galaxy.HV_INFLATE, galaxy.mid_z(shapes))
        source = galaxy.ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "systems" / "hit_volumes.galaxy"
        self.assertIn(f"const fixed c_HV_INFLATE = {galaxy.HV_INFLATE};", source.read_text(encoding="utf-8"))

    def test_middle_matches_the_measured_z_range(self) -> None:
        # Spheres and capsules only: the JSON z range is exact for them.
        units = galaxy.load_json().units
        for name in ("Marine", "Zergling", "Thor", "ToshSCOBA"):
            rec = units[name]
            self.assertTrue(all(not isinstance(s, Box) for s in rec.shapes), name)
            assert rec.zmin is not None
            assert rec.zmax is not None
            self.assertAlmostEqual(galaxy.mid_z(rec.shapes), (rec.zmin + rec.zmax) / 2.0, places=3, msg=name)
        # The old fixed 1.6 fits neither: above a Marine's middle, below a Thor's.
        self.assertLess(galaxy.mid_z(units["Marine"].shapes), 1.6 - 0.5)
        self.assertGreater(galaxy.mid_z(units["Thor"].shapes), 1.6 + 0.5)


# The tpspick.galaxy cases: (type, dx, facing, model point, picks the unit).
IN_GAME: dict[tuple[str, str], tuple[str, float, float, Vec3, bool]] = {
    ("tps_pick_medic", "thead"): ("Medic", 6.0, 0.0, (0.0, 0.0, 0.85), True),
    ("tps_pick_medic", "tabove"): ("Medic", 6.0, 0.0, (0.0, 0.0, 1.35), False),
    ("tps_pick_marine", "tthigh"): ("Marine", 6.0, 0.0, (0.0, 0.0, 0.35), True),
    ("tps_pick_marine", "tmid"): ("Marine", 6.0, 0.0, (0.0, 0.0, 0.6), True),
    ("tps_pick_marine", "tside"): ("Marine", 6.0, 0.0, (1.3, 0.0, 0.6), False),
    ("tps_pick_marine", "tside2"): ("Marine", 6.0, 0.0, (-1.1, 0.0, 0.6), False),
    # A big unit the map shows at stock size: the Ultralisk is 6x since the
    # unit scale tool (REQ-UNIT-SCALE R-USC-41), reach 16.8, so a camera 12
    # away sat inside it. The Brakk reaches 6.5; tback is past that.
    ("tps_pick_brakk", "tfront"): ("Brakk", 12.0, 90.0, (1.4, -4.0, 2.1), True),
    ("tps_pick_brakk", "tback"): ("Brakk", 12.0, 90.0, (1.4, 7.5, 2.1), False),
    ("tps_pick_far", "tbody"): ("Zergling", 18.5, 0.0, (0.0, 0.0, 0.4), True),
    ("tps_pick_far", "tside"): ("Zergling", 18.5, 0.0, (0.7, 0.0, 0.4), False),
    ("tps_pick_scv", "tbody"): ("SCV", 6.0, 0.0, (0.0, -0.29, 0.9), True),
    ("tps_pick_scv", "tside"): ("SCV", 6.0, 0.0, (2.4, 0.0, 0.9), False),
    ("tps_pick_drone", "tbody"): ("Drone", 6.0, 0.0, (0.0, 0.09, 0.36), True),
    ("tps_pick_drone", "tabove"): ("Drone", 6.0, 0.0, (0.0, 0.0, 1.5), False),
    ("tps_pick_dehaka", "tbody"): ("Dehaka", 8.0, 0.0, (0.0, 0.0, 1.56), True),
    ("tps_pick_dehaka", "tside"): ("Dehaka", 8.0, 0.0, (3.4, 0.0, 1.5), False),
}
# The ray origin is the camera focus (hero, or hero and shoulder proxy centre)
# at the camera height offset; it sits within this of the hero, sideways.
EYE = 0.9
ORIGIN_SPREAD = (-0.8, 0.0, 0.8)


class InGameCaseTests(unittest.TestCase):
    """The in-game aim points hit or miss with margin, from any origin the
    camera focus can take."""

    def setUp(self) -> None:
        self.units = galaxy.pick_units()

    def hit(self, kind: str, dx: float, facing: float, point: Vec3, oy: float) -> float | None:
        at = (dx, 0.0, 0.0)
        w = ray.to_world(point, facing)
        o = (0.0, oy, EYE)
        return ray.unit_hit(self.units[kind].shapes, at, facing, o, ray.aim(o, ray.add_scaled(at, w, 1.0)))

    def test_cases(self) -> None:
        for key, (kind, dx, facing, point, want) in IN_GAME.items():
            for oy in ORIGIN_SPREAD:
                t = self.hit(kind, dx, facing, point, oy)
                self.assertEqual(t is not None and t <= PICK_RANGE, want, (key, oy, t))

    def test_flyer_body_and_under(self) -> None:
        # tps_pick_flyer: the Overseer's height is read in game; these hold
        # for any height in the range a flyer takes.
        shapes = self.units["Overseer"].shapes
        # 7.0: measured, tps 20261115-213703.
        for height in (2.5, 3.0, 3.75, 4.5, 7.0):
            at = (8.0, 0.0, height)
            for oy in ORIGIN_SPREAD:
                o = (0.0, oy, EYE)
                body = ray.unit_hit(shapes, at, 0.0, o, ray.aim(o, at))
                under = ray.unit_hit(shapes, at, 0.0, o, ray.aim(o, (8.0, 0.0, height - 2.0)))
                self.assertIsNotNone(body, (height, oy))
                self.assertIsNone(under, (height, oy))

    def test_marine_not_hit_over_its_head(self) -> None:
        self.assertIsNotNone(self.hit("Marine", 3.0, 0.0, (0.0, 0.0, 0.6), 0.0))
        o = (0.0, 0.0, EYE)
        self.assertIsNone(
            ray.unit_hit(self.units["Marine"].shapes, (3.0, 0.0, 0.0), 0.0, o, ray.aim(o, (30.0, 0.0, 28.0)))
        )


# Engine screen-centre pitch bands on a ground Zergling (facing 180) east of
# the hero, yaw 0, hero hidden, Tosh, rest camera (pncprobe 20261115-224549).
ENGINE_BANDS = {3.0: (6.9, 19.0), 5.0: (6.0, 9.8), 8.0: (3.9, 6.0), 12.0: (3.0, 3.9)}
# The band middle may be this far (degrees) from the engine's.
BAND_SLACK = 2.0


class EngineRayTests(unittest.TestCase):
    """The pick ray origin (hero at EYE, no side offset) gives the engine's
    bands; the old origin (shoulder 0.5 aside, 1.5 high) does not."""

    def band(self, dist: float, o: Vec3) -> tuple[float, float] | None:
        # The engine hovers the measured model shape, not the inflated pick volume.
        shapes = galaxy.load_json().units["Zergling"].shapes
        hits = []
        for i in range(-300, 301):
            p = i / 10
            a = math.radians(p)
            d = (math.cos(a), 0.0, -math.sin(a))
            if ray.unit_hit(shapes, (dist, 0.0, 0.0), 180.0, o, d) is not None:
                hits.append(p)
        return (min(hits), max(hits)) if hits else None

    def test_new_origin_matches_the_engine(self) -> None:
        for dist, (lo, hi) in ENGINE_BANDS.items():
            got = self.band(dist, (0.0, 0.0, EYE))
            self.assertIsNotNone(got, dist)
            assert got is not None
            self.assertLessEqual(abs((got[0] + got[1]) / 2 - (lo + hi) / 2), BAND_SLACK, (dist, got))

    def test_old_origin_misses(self) -> None:
        for dist in ENGINE_BANDS:
            self.assertIsNone(self.band(dist, (0.0, -0.5, 1.5)), dist)


if __name__ == "__main__":
    unittest.main()
