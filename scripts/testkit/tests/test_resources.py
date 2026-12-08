"""Host tests for scripts/mapgen/resources (REQ-BASE-AI R-BASE-3, 8, 26, 31, 32)."""

from __future__ import annotations

import itertools
import math
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

import workpaths
from flora.terrain import Terrain
from mapbuild.terrain import built_ground_offset
from mapgen.resources import config, fit, sites
from mapgen.resources.build import PILE, galaxy
from mapgen.unitscale import config as unitscale_config
from mapgen.unitscale.entries import Plan
from project_root import project_root
from testkit.profiles.baseai import baseai_scan
from testkit.tests.built_map import BuiltMapCase
from testkit.tests.textmatch import must_search

ROOT = project_root()
APP = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app"


def built_path() -> Path:
    return workpaths.path("SC2_BUILT_MAP")


class NoLine(AssertionError):
    def __init__(self, name: str) -> None:
        super().__init__(f"no line at the hall spot of {name}")


class NotOneEntry(AssertionError):
    def __init__(self, name: str, tag: str, ident: str, count: int) -> None:
        super().__init__(f"{name}: {count} {tag} entries of {ident}")


def _placed(line: sites.Line | None, name: str) -> sites.Line:
    """The line the test expects placed; a None fails the test."""
    if line is None:
        raise NoLine(name)
    return line


# The files sites.plan reads (terrain.load, Regions, Objects).
INPUTS = (
    "Objects",
    "Regions",
    "t3HeightMap",
    "t3Terrain.xml",
    "t3CellFlags",
    "t3Water",
    "Base.SC2Data/GameData/WaterData.xml",
)


def _stage(src: Path, work: Path) -> None:
    """The built map's plan inputs, without its placed piles."""
    for name in INPUTS:
        if (src / name).exists():
            (work / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src / name, work / name)
    (work / "Objects").write_text(PILE.sub("", (src / "Objects").read_text(encoding="utf-8")), encoding="utf-8")


def _flat() -> Terrain:
    """Dry flat ground at height 0; fit reads only the height."""
    flat = np.zeros((256, 256))
    return Terrain(
        height=flat,
        slope=flat,
        downhill=flat,
        relief=flat,
        pathable=np.ones((256, 256), dtype=bool),
        depth=np.full((256, 256), -np.inf),
        water_level=0.0,
    )


def _room(mask: np.ndarray, *others: sites.Line) -> sites.Room:
    return sites.Room(mask=mask, others=others)


class ShapeTest(unittest.TestCase):
    def test_same_name_same_shape(self) -> None:
        self.assertEqual(sites.shape("main9", (177, 174)), sites.shape("main9", (177, 174)))

    def test_shape_is_organic(self) -> None:
        # R-BASE-32: radii and angle steps vary; two lines differ.
        a = sites.shape("main9", (177, 174))
        fields = [(ang, r) for kind, ang, r in a if kind == "field"]
        self.assertEqual(len(fields), config.FIELDS)
        self.assertEqual(sum(1 for kind, *_ in a if kind == "geyser"), config.GEYSERS)
        radii = [r for _a, r in fields]
        steps = [q[0] - p[0] for p, q in itertools.pairwise(fields)]
        self.assertGreater(max(radii) - min(radii), 0.5)
        self.assertGreater(max(steps) - min(steps), 1.0)
        self.assertNotEqual(a, sites.shape("main10", (177, 174)))

    def test_line_keeps_hall_gap_and_no_overlap(self) -> None:
        free = np.ones((256, 256), dtype=bool)
        taken: set[tuple[int, int]] = set()
        line = _placed(sites.line_at(_room(free), "TerranJungleLeftA", (120, 60), taken), "TerranJungleLeftA")
        near = set(sites.hall_cells(line.hall, sites.HALL_GAP))
        used = set(sites.hall_cells(line.hall))
        for size, ps in ((config.FIELD_SIZE, line.fields), (config.GEYSER_SIZE, line.geysers)):
            for p in ps:
                x, y = p
                cs = set(sites.cells(x, y, size))
                self.assertFalse(cs & near, p)
                self.assertFalse(cs & used, p)
                used |= cs

    def test_blocked_spot_fails(self) -> None:
        # Negative: no line on blocked ground.
        free = np.zeros((256, 256), dtype=bool)
        self.assertIsNone(sites.line_at(_room(free), "x", (120, 60), set()))


class AnchorTest(unittest.TestCase):
    LURKERS = "".join(
        f'<ObjectUnit Id="{i}" Position="{x},{y},0" Scale="1,1,1" UnitType="LurkerMPBurrowed" Player="8"/>\n'
        for i, (x, y) in enumerate(((10, 10), (12, 10), (11, 12), (100, 100), (102, 100), (101, 102)), 1)
    )

    def test_two_groups(self) -> None:
        got = sorted(sites.lurker_anchors(self.LURKERS))
        self.assertAlmostEqual(got[0][0], 11.0, places=3)
        self.assertAlmostEqual(got[1][0], 101.0, places=3)

    def test_moved_lurker_moves_anchor(self) -> None:
        # R-BASE-3: the anchor follows the source.
        moved = self.LURKERS.replace('Position="100,100,0"', 'Position="106,100,0"')
        self.assertNotEqual(sorted(sites.lurker_anchors(self.LURKERS)), sorted(sites.lurker_anchors(moved)))

    def test_too_few_lurkers_fails(self) -> None:
        with self.assertRaises(ValueError):
            sites.lurker_anchors(self.LURKERS.splitlines()[0])


class FitTest(unittest.TestCase):
    def _objects(self) -> str:
        return (
            "<PlacedObjects>\n"
            '<ObjectDoodad Id="1" Position="50,50,3" Scale="2,2,2" Type="ZerusTree"/>\n'
            '<ObjectDoodad Id="2" Position="200,200,3" Scale="2,2,2" Type="ZerusTree"/>\n'
            '<ObjectUnit Id="3" Position="52,50,0" Scale="1,1,1" UnitType="Zergling" Player="15"/>\n'
            '<ObjectUnit Id="4" Position="150,150,0" Scale="1,1,1" UnitType="Zergling" Player="15"/>\n'
            "</PlacedObjects>\n"
        )

    def test_moves_only_what_is_inside(self) -> None:
        keep = np.zeros((256, 256), dtype=bool)
        keep[45:56, 45:56] = True
        text, moved, problems = fit.fit(self._objects(), keep, np.ones((256, 256), dtype=bool), _flat())
        self.assertEqual(problems, [])
        self.assertEqual(sorted((m.kind, m.ident) for m in moved), [("tree", "1"), ("unit", "3")])
        self.assertIn('Position="200,200,3"', text)
        self.assertIn('Position="150,150,0"', text)
        self.assertEqual(fit.inside(text, keep), [])
        # Negative: the unfitted text has both inside.
        self.assertEqual(len(fit.inside(self._objects(), keep)), 2)


class PlanTest(BuiltMapCase):
    BUILT = (("Objects",),)

    def setUp(self) -> None:
        self.work = Path(tempfile.mkdtemp())
        _stage(built_path(), self.work)

    def tearDown(self) -> None:
        shutil.rmtree(self.work)

    def test_plan_is_stable_and_complete(self) -> None:
        # R-BASE-8: the same map gives the same lines.
        offset = built_ground_offset()
        a, b = sites.plan(self.work, offset), sites.plan(self.work, offset)
        self.assertEqual(a.problems, [])
        self.assertEqual(a.lines(), b.lines())
        self.assertEqual(len(a.mains), config.MAIN_COUNT)
        self.assertEqual(len(a.sites), config.SITE_COUNT)
        names = [ln.name for ln in a.sites]
        for camp in ("Brakk", "InfestedTank"):
            self.assertIn(camp + "Front", names)
            self.assertIn(camp + "Back", names)

    def test_camp_sites_either_side_of_camp(self) -> None:
        p = sites.plan(self.work, built_ground_offset())
        objects = (self.work / "Objects").read_text(encoding="utf-8")
        halls = {ln.name: ln.hall for ln in p.sites}
        for name, kind in config.GUARDS:
            camp = sites.units_of(objects, kind)[0]
            cen = config.CENTRE
            front, back = math.dist(halls[name + "Front"], cen), math.dist(halls[name + "Back"], cen)
            self.assertLess(front, math.dist(camp, cen))
            self.assertGreater(back, math.dist(camp, cen))


class ScriptTest(unittest.TestCase):
    def test_no_script_makes_a_resource(self) -> None:
        # R-BASE-26.
        text = "\n".join(p.read_text(encoding="utf-8") for p in sorted(APP.rglob("*.galaxy")))
        self.assertIsNone(re.search(r'UnitCreate\([^;]*"(?:MineralField|VespeneGeyser)"', text))
        self.assertIn("gf_BaseSitesLoad();", text)

    def test_src_holds_the_empty_table(self) -> None:
        # The build writes the real table; src/ holds what `make src-empty-tables` writes.
        have = (ROOT / "src" / "SCOBA.SC2Map" / config.DATA_FILE).read_text(encoding="utf-8")
        self.assertEqual(have, galaxy([]))


GAME = ROOT / "src" / "SCOBA.SC2Map" / "Base.SC2Data" / "GameData"
GAS_BUILDINGS = ("Refinery", "AutomatedRefinery", "Extractor", "AutomatedExtractor")
# Refineries are drawn at 3x stock; their footprints stay 6x6 (operator 2026-12-07).
# The unit scale tool writes their Scale (R-USC-36); src has none.
REFINERIES = ("Refinery", "AutomatedRefinery")
REFINERY_SCALE = "3.000000,3.000000,3.000000"


def _planned(cls: str, ident: str, tag: str) -> list[str]:
    """The values the unit scale plan writes for one field of one entry."""
    plan = Plan.model_validate_json(unitscale_config.PLAN.read_text(encoding="utf-8"))
    fields = [f for e in plan.entries if (e.cls, e.id) == (cls, ident) for f in e.fields if f.tag == tag]
    return [f.attr("value") or "" for f in fields]


def _entry(name: str, tag: str, ident: str) -> str:
    text = (GAME / name).read_text(encoding="utf-8")
    found = re.findall(rf'<{tag} id="{ident}">(.*?)</{tag}>', text, re.DOTALL)
    if len(found) != 1:
        raise NotOneEntry(name, tag, ident, len(found))
    entry: str = found[0]
    return entry


def _solid(footprint: str, layer: str) -> list[str]:
    """The rows of one layer of a footprint, cut to their solid ("x") cells."""
    body = must_search(
        rf'<Layers index="{layer}"[^>]*>(.*?)</Layers>', _entry("FootprintData.xml", "CFootprint", footprint), re.DOTALL
    ).group(1)
    rows = re.findall(r'<Rows value="([^"]+)"/>', body)
    return [row.strip(".o") for row in rows if "x" in row]


class GasSizeTest(unittest.TestCase):
    """R-BASE-35: the geyser and the gas buildings are 6x6, twice stock, in every place that says a size."""

    def test_the_site_generator_places_6x6_geysers_on_cell_corners(self) -> None:
        self.assertEqual(config.GEYSER_SIZE, (6, 6))
        line = _placed(
            sites.line_at(_room(np.ones((256, 256), dtype=bool)), "TerranJungleLeftA", (120, 60), set()),
            "TerranJungleLeftA",
        )
        for x, y in line.geysers:
            self.assertEqual((x, y), (round(x), round(y)))
            self.assertEqual(len(set(sites.cells(x, y, config.GEYSER_SIZE))), 36)
        # Negative: a field keeps its 2x1 snap (half y).
        self.assertTrue(all(y != round(y) for _x, y in line.fields))

    def test_a_sibling_site_keeps_its_piles_to_itself(self) -> None:
        # Two halls 20 apart, as a double site: 6x6 geysers reach across.
        free = np.ones((256, 256), dtype=bool)
        taken: set[tuple[int, int]] = set()
        first = _placed(sites.line_at(_room(free), "TerranJungleLeftA", (185, 132), taken), "TerranJungleLeftA")
        second = _placed(
            sites.search(_room(free, first), "TerranJungleLeftB", (185.0, 112.0), taken), "TerranJungleLeftB"
        )
        for mine, other in ((first, second), (second, first)):
            gap = set(sites.hall_cells(other.hall, sites.HALL_GAP))
            self.assertFalse(gap & sites.pile_cells(mine), mine.name)
            for pile in mine.fields + mine.geysers:
                self.assertLess(math.dist(pile, mine.hall), math.dist(pile, other.hall), (mine.name, pile))
        # Negative: a hall on top of the first line's piles is refused.
        x, y = first.geysers[0]
        self.assertIsNone(sites.line_at(_room(free, first), "x", (int(x), int(y) + 8), set()))

    def test_every_footprint_blocks_a_6x6_square(self) -> None:
        for footprint in ("FootprintScobaGeyser6x6", "FootprintScobaGeyser6x6Built", "FootprintScoba6x6CappedGeyser"):
            for layer in ("Check", "Place"):
                self.assertEqual(_solid(footprint, layer), ["xxxxxx"] * 6, (footprint, layer))

    def test_every_shape_blocks_the_whole_6x6_square(self) -> None:
        # The pathing Shape is the square the gas building checks: no walkable strip inside it.
        for footprint in ("FootprintScobaGeyser6x6", "FootprintScobaGeyser6x6Built", "FootprintScoba6x6CappedGeyser"):
            body = _entry("FootprintData.xml", "CFootprint", footprint)
            self.assertIn('<Offsets value="-3,-3;-3,3;3,3;3,-3"/>', body, footprint)
            self.assertIn('<Borders value="3,0,2;0,1,2;1,2,2;2,3,2"/>', body, footprint)
            # Negative: none of the stock rounded shapes x2 (they block a 4x4 only).
            self.assertNotIn("2.5,1.5", body, footprint)
            self.assertNotIn("-1.5,-3;1.5,-3", body, footprint)

    def test_the_no_hall_ring_keeps_its_stock_width(self) -> None:
        # Negative: the ring is not doubled. 3 cells each side of the 6.
        body = _entry("FootprintData.xml", "CFootprint", "FootprintScobaGeyser6x6")
        self.assertEqual(body.count('<Rows value="oooxxxxxxooo"/>'), 12)
        self.assertEqual(body.count('Area="-6,-6,6,6"'), 2)

    def test_the_units_name_the_footprints_and_twice_the_stock_radius(self) -> None:
        geyser = _entry("UnitData.xml", "CUnit", "VespeneGeyser")
        self.assertIn('<Footprint value="FootprintScobaGeyser6x6"/>', geyser)
        self.assertNotIn("PlacementFootprint", geyser)
        for unit in GAS_BUILDINGS:
            body = _entry("UnitData.xml", "CUnit", unit)
            self.assertIn('<Footprint value="FootprintScobaGeyser6x6Built"/>', body, unit)
            self.assertIn('<PlacementFootprint value="FootprintScoba6x6CappedGeyser"/>', body, unit)
        for unit in ("VespeneGeyser", *GAS_BUILDINGS):
            body = _entry("UnitData.xml", "CUnit", unit)
            for field in ("Radius", "SeparationRadius", "MinimapRadius"):
                self.assertIn(f'<{field} value="3"/>', body, (unit, field))

    def test_the_models_are_drawn_at_their_scale(self) -> None:
        for actor in GAS_BUILDINGS:
            if actor in REFINERIES:
                self.assertEqual(_planned("CActorUnit", actor, "Scale"), [REFINERY_SCALE], actor)
                # Negative: no hand Scale in src for the tool to stack on (R-USC-10).
                text = (GAME / "ActorData.xml").read_text(encoding="utf-8")
                own = re.findall(rf'<CActorUnit id="{actor}"[^>]*>(.*?)</CActorUnit>', text, re.DOTALL)
                self.assertFalse(any("<Scale " in body for body in own), actor)
            else:
                self.assertIn('<Scale value="2.000000"/>', _entry("ActorData.xml", "CActorUnit", actor), actor)
                self.assertEqual(_planned("CActorUnit", actor, "Scale"), [], actor)
        self.assertIn('<Scale value="2.000000"/>', _entry("ActorData.xml", "CActorUnit", "VespeneGeyser"))
        self.assertIn('<Scale value="2.000000"/>', _entry("ActorData.xml", "CActorSplat", "VespeneGeyserSplat"))


class GasScanTest(unittest.TestCase):
    """The radius scan patch of the baseai probe map (SC2_BA_GAS_SCAN), on the map's own data."""

    def test_an_octagon_has_the_asked_radius(self) -> None:
        shape = baseai_scan.octagon_shape(2.5)
        self.assertIn('<Radius value="2.5000"/>', shape)
        points = [
            tuple(float(v) for v in pair.split(","))
            for pair in must_search(r'<Offsets value="([^"]+)"/>', shape).group(1).split(";")
        ]
        self.assertEqual(len(points), 8)
        for x, y in points:
            self.assertAlmostEqual(math.hypot(x, y), 2.5, places=3)

    def test_a_cut_square_keeps_every_sub_cell_centre_and_loses_radius(self) -> None:
        shape = baseai_scan.cut_square_shape(0.45)
        points = [
            tuple(float(v) for v in pair.split(","))
            for pair in must_search(r'<Offsets value="([^"]+)"/>', shape).group(1).split(";")
        ]
        self.assertEqual(len(points), 8)
        self.assertIn(f'<Radius value="{math.hypot(3, 2.55):.4f}"/>', shape)
        self.assertLess(max(math.hypot(x, y) for x, y in points), 4.0)
        self.assertEqual(max(max(abs(x), abs(y)) for x, y in points), 3.0)
        # The cut line is |x| + |y| = 6 - cut: the corner sub-cell centre (2.75, 2.75) is inside.
        self.assertLess(2.75 + 2.75, 6 - 0.45)
        # Negative: no cut, no shape; a wrong spec is refused.
        for bad in ("sq0", "sq3", "sqx", "round"):
            with self.assertRaises(SystemExit):
                baseai_scan.scan_shape(bad)
        self.assertIsNone(baseai_scan.scan_shape("map"))

    def test_the_scan_adds_four_footprints_and_keeps_the_map_ones(self) -> None:
        text = (GAME / "FootprintData.xml").read_text(encoding="utf-8")
        out = baseai_scan.scan_footprints(text, ("3.3541", "map", "2.2", "sq0.45"))
        for name in ("BgBuiltFootT", "BgBuiltFootZ", "BgGeyserFootA", "BgGeyserFootB"):
            self.assertEqual(out.count(f'<CFootprint id="{name}">'), 1, name)
        body = must_search(r'<CFootprint id="BgBuiltFootT">.*?</CFootprint>', out, re.DOTALL).group(0)
        self.assertIn('<Radius value="3.3541"/>', body)
        self.assertEqual(body.count('<Rows value="oooxxxxxxooo"/>'), 12)
        # "map": the Shape stays the map's square.
        kept = must_search(r'<CFootprint id="BgBuiltFootZ">.*?</CFootprint>', out, re.DOTALL).group(0)
        self.assertIn('<Offsets value="-3,-3;-3,3;3,3;3,-3"/>', kept)
        # Negative: the map's own footprints are untouched.
        for name in ("FootprintScobaGeyser6x6", "FootprintScobaGeyser6x6Built"):
            self.assertIn(must_search(rf'<CFootprint id="{name}">.*?</CFootprint>', text, re.DOTALL).group(0), out)

    def test_none_removes_the_shape_and_keeps_the_layers(self) -> None:
        text = (GAME / "FootprintData.xml").read_text(encoding="utf-8")
        out = baseai_scan.scan_footprints(text, ("3.3541", "3.3541", "none", "map"))
        bare = must_search(r'<CFootprint id="BgGeyserFootA">.*?</CFootprint>', out, re.DOTALL).group(0)
        self.assertNotIn("<Shape>", bare)
        self.assertNotIn("<Offsets", bare)
        self.assertEqual(bare.count('<Rows value="oooxxxxxxooo"/>'), 12)
        self.assertEqual(bare.count("<Layers "), 2)
        # Negative: the other probe geyser keeps its Shape.
        kept = must_search(r'<CFootprint id="BgGeyserFootB">.*?</CFootprint>', out, re.DOTALL).group(0)
        self.assertEqual(kept.count("<Shape>"), 1)

    def test_a_unit_radius_suffix_sets_the_radius_field_of_that_unit_only(self) -> None:
        self.assertEqual(baseai_scan.split_spec("map@4.5"), ("map", 4.5))
        self.assertEqual(baseai_scan.split_spec("sq1.5"), ("sq1.5", None))
        for bad in ("map@", "map@x", "map@0", "map@-1"):
            with self.assertRaises(SystemExit):
                baseai_scan.split_spec(bad)
        text = (GAME / "UnitData.xml").read_text(encoding="utf-8")
        out = baseai_scan.scan_units(text, ("3.3541", "map@4.5", "map@4.75", "sq1.5"))
        self.assertIn('<CUnit id="BgGeyserA" parent="VespeneGeyser">\n        <Radius value="4.75"/>', out)
        extractor = must_search(r'<CUnit id="Extractor">.*?</CUnit>', out, re.DOTALL).group(0)
        self.assertIn('<Radius value="4.5"/>', extractor)
        self.assertIn('<SeparationRadius value="3"/>', extractor)
        # Negative: no suffix, the map's Radius stays.
        self.assertIn('<CUnit id="BgGeyserB" parent="VespeneGeyser">\n        <Footprint', out)
        refinery = must_search(r'<CUnit id="Refinery">.*?</CUnit>', out, re.DOTALL).group(0)
        self.assertIn('<Radius value="3"/>', refinery)
        # The shape of a suffixed spec is that of its shape part.
        feet = baseai_scan.scan_footprints(
            (GAME / "FootprintData.xml").read_text(encoding="utf-8"), ("3.3541", "map@4.5", "map@4.75", "sq1.5")
        )
        probe = must_search(r'<CFootprint id="BgGeyserFootA">.*?</CFootprint>', feet, re.DOTALL).group(0)
        self.assertIn('<Offsets value="-3,-3;-3,3;3,3;3,-3"/>', probe)

    def test_the_scan_units_build_on_the_probe_geysers(self) -> None:
        text = (GAME / "UnitData.xml").read_text(encoding="utf-8")
        out = baseai_scan.scan_units(text)
        for unit, foot in (("Refinery", "BgBuiltFootT"), ("Extractor", "BgBuiltFootZ")):
            body = must_search(rf'<CUnit id="{unit}">.*?</CUnit>', out, re.DOTALL).group(0)
            self.assertIn(f'<Footprint value="{foot}"/>', body)
            self.assertIn('<BuiltOn index="3" value="BgGeyserA"/>', body)
            self.assertIn('<BuiltOn index="4" value="BgGeyserB"/>', body)
        self.assertIn('<CUnit id="BgGeyserA" parent="VespeneGeyser">', out)
        self.assertIn('<CUnit id="BgGeyserB" parent="VespeneGeyser">', out)
        # Negative: the automated gas buildings and the geyser keep the map's entries.
        for unit in ("VespeneGeyser", "AutomatedRefinery", "AutomatedExtractor"):
            entry = must_search(rf'<CUnit id="{unit}">.*?</CUnit>', text, re.DOTALL).group(0)
            self.assertIn(entry, out, unit)


if __name__ == "__main__":
    unittest.main()
