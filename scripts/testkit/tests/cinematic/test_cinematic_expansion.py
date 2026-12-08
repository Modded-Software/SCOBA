"""Host tests on the cinematic expansion set (scripts/mapgen/cinematic_expansion.py).

The jungle grass plan, its apply/remove on a map folder, and the build
check. The full build stays the canonical path; these run on a small copy
of the built map's terrain and objects, with its reports beside the copy.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar
from unittest import mock

import workpaths
from flora.build import cine_grass_rows
from flora.plant import Doodad, doodad_xml
from flora.scene import load as scene_load
from mapbuild import reports
from mapbuild.terrain import built_ground_offset
from mapgen import cinematic_expansion
from mapgen.cinematic_expansion import (
    GRASS,
    JITTER,
    JUNGLES,
    PATCH_MAX,
    PATCH_R,
    REPORT,
    SPACING,
    apply,
    check,
    grass_plan,
    jungle_halls,
    patch_counts,
    remove,
)
from mapgen.resources import config as resources_config
from mapgen.resources.build import Placed, placed_of, read_placed
from testkit.tests.built_map import BuiltMapCase

COPIED = (
    "Objects",
    "Regions",
    "t3HeightMap",
    "t3CellFlags",
    "t3Water",
    "t3Terrain.xml",
    "Base.SC2Data/GameData/FootprintData.xml",
    "Base.SC2Data/GameData/ActorData.xml",
)
# The reports the set reads beside the map: the halls, and its own grass.
COPIED_REPORTS = (resources_config.REPORT, REPORT)
DENSE_PLAN = 215  # clusters of the dense plan before 2026-11-30
PLAN_MIN = 12  # the sparse plan still places grass
HALL_MIN = 3  # clusters per jungle hall, at least
REPORT_GRASS_FIELDS = 7  # grass <id> <x> <y> <z> <scale> <hall>
MAP_NAME = "m.SC2Map"  # a subfolder: its reports go beside it, inside the temp folder


def built_path() -> Path:
    return workpaths.path("SC2_BUILT_MAP")


def placed(ident: int, kind: str, at: tuple[float, float, float]) -> str:
    """One doodad as the build writes it: no turn, scale 1, variation 0."""
    x, y, z = at
    return doodad_xml(ident, Doodad(kind=kind, variation=0, x=x, y=y, z=z, rotation=0.0, scale=1.0))


class ExpansionTest(BuiltMapCase):
    BUILT = (("Objects",),)
    tmp: ClassVar[tempfile.TemporaryDirectory[str]]
    map: ClassVar[Path]
    offset: ClassVar[float]
    halls: ClassVar[Placed]

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.offset = built_ground_offset()
        cls.halls = read_placed(built_path())
        cls.tmp = tempfile.TemporaryDirectory()
        cls.map = Path(cls.tmp.name) / MAP_NAME
        for name in COPIED:
            src = built_path() / name
            if src.exists():
                dst = cls.map / name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        for name in COPIED_REPORTS:
            src = reports.path(built_path(), name)
            if src.exists():
                reports.write(cls.map, name, src.read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_plan_is_sparse_and_in_the_jungles(self) -> None:
        plan = grass_plan(self.map, self.offset, self.halls)
        hall_names = {hall.name for hall in jungle_halls(self.halls.halls)}
        per_hall = {name: sum(1 for c in plan if c.hall == name) for name in hall_names}
        print(f"jungle grass plan: {len(plan)} clusters, per hall {per_hall}")
        # Operator 2026-11-30: severely reduced. The dense plan was 215,
        # 43 to 70 per patch. Negative: not that; and not gone either.
        self.assertLess(len(plan), DENSE_PLAN // 3)
        self.assertGreater(len(plan), PLAN_MIN)
        self.assertEqual({c.hall for c in plan}, hall_names)
        for name, count in per_hall.items():
            self.assertGreaterEqual(count, HALL_MIN, name)
            self.assertLessEqual(count, PATCH_MAX, name)
        scene = scene_load(self.map, self.halls.hall_points())
        regions = [r for r in scene.regions.values() if r.name in JUNGLES]
        for c in plan:
            self.assertTrue(any((c.x - r.x) ** 2 + (c.y - r.y) ** 2 <= r.radius**2 for r in regions))

    def test_plan_is_deterministic(self) -> None:
        self.assertEqual(grass_plan(self.map, self.offset, self.halls), grass_plan(self.map, self.offset, self.halls))

    def test_check_passes_on_the_built_map(self) -> None:
        self.assertEqual(check(built_path(), self.offset, self.halls, cine_grass_rows(built_path())), [])

    def test_patch_counts_on_the_built_map(self) -> None:
        rows = cine_grass_rows(built_path())
        counts = patch_counts(built_path(), self.halls, rows)
        print(f"jungle patches (set grass, other tall grass): {counts}")
        self.assertEqual(set(counts), {hall.name for hall in jungle_halls(self.halls.halls)})
        # Two patches overlap: a cluster in both counts in both.
        self.assertGreaterEqual(sum(own for own, _other in counts.values()), len(rows))
        for name, (own, other) in counts.items():
            self.assertLessEqual(own + other, PATCH_MAX, name)
            self.assertGreater(own, 0, name)

    def test_spacing_between_the_set_s_clusters(self) -> None:
        # No two clusters of one hall closer than the grid less both shakes.
        least = SPACING * (1.0 - 2.0 * JITTER)
        plan = grass_plan(self.map, self.offset, self.halls)
        for i, a in enumerate(plan):
            for b in plan[i + 1 :]:
                if b.hall == a.hall:
                    self.assertGreaterEqual(max(abs(a.x - b.x), abs(a.y - b.y)), least - 1e-9, (a, b))

    def test_a_patch_over_its_cap_fails_the_check(self) -> None:
        with mock.patch.object(cinematic_expansion, "PATCH_MAX", 0):
            problems = check(built_path(), self.offset, self.halls, cine_grass_rows(built_path()))
        self.assertTrue(any("tall grass" in p and "at most 0" in p for p in problems), problems)

    def test_no_rows_means_the_set_is_off(self) -> None:
        # Negative: the set off places nothing, so nothing is checked.
        self.assertEqual(check(built_path(), self.offset, self.halls, ()), [])

    def test_remove_and_apply_round_trip(self) -> None:
        remove(self.map)
        apply(self.map, self.offset, self.halls)
        before = (self.map / "Objects").read_text(encoding="utf-8")
        trees = before.count('Type="ZerusTree"')
        grass = before.count(f'Type="{GRASS}"')
        n = remove(self.map)
        self.assertGreater(n, PLAN_MIN)
        text = (self.map / "Objects").read_text(encoding="utf-8")
        # Only the set's own grass goes; the flora plan's grass stays.
        self.assertEqual(text.count(f'Type="{GRASS}"'), grass - n)
        self.assertEqual(text.count('Type="ZerusTree"'), trees)
        self.assertFalse(reports.path(self.map, REPORT).exists())
        rows = apply(self.map, self.offset, self.halls)
        self.assertEqual(rows, cine_grass_rows(self.map))
        self.assertEqual(check(self.map, self.offset, self.halls, rows), [])
        # Negative: the set writes no file into the map folder.
        self.assertFalse((self.map / REPORT).exists())
        self.assertFalse((self.map / ".cinematic_expansion").exists())

    def test_remove_drops_exactly_the_reported_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            m = Path(tmp) / MAP_NAME
            m.mkdir()
            (m / "Objects").write_text(
                "<PlacedObjects>\n"
                + placed(7, GRASS, (1.0, 2.0, 3.0))
                + placed(8, "ZerusTree", (4.0, 5.0, 6.0))
                + "</PlacedObjects>\n",
                encoding="utf-8",
            )
            reports.write(m, REPORT, "grass 1\ngrass 7 1 2 3 1 HallA\n")
            self.assertEqual(remove(m), 1)
            text = (m / "Objects").read_text(encoding="utf-8")
            self.assertNotIn('Id="7"', text)
            self.assertIn('Id="8"', text)

    def test_patch_counts_split_the_set_from_other_grass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            m = Path(tmp) / MAP_NAME
            m.mkdir()
            halls = placed_of(["line TerranJungleLeftA hall 50,50", "line main9 hall 150,150"])
            (m / "Objects").write_text(
                "<PlacedObjects>\n"
                + placed(7, GRASS, (51.0, 50.0, 3.0))  # the set's
                + placed(8, GRASS, (55.0, 52.0, 3.0))  # the flora plan's
                + placed(9, GRASS, (50.0, 50.0 + PATCH_R + 0.5, 3.0))  # outside the patch
                + placed(10, GRASS, (150.0, 150.0, 3.0))  # at a hall that is no jungle hall
                + placed(11, "ZerusPlant", (50.0, 51.0, 3.0))  # no tall grass
                + "</PlacedObjects>\n",
                encoding="utf-8",
            )
            rows = ((7, 51.0, 50.0, 3.0, 1.0),)
            self.assertEqual(patch_counts(m, halls, rows), {"TerranJungleLeftA": (1, 1)})

    def test_missing_doodad_is_reported(self) -> None:
        remove(self.map)
        apply(self.map, self.offset, self.halls)
        objects = self.map / "Objects"
        text = objects.read_text(encoding="utf-8")
        rows = [
            line.split()
            for line in reports.read(self.map, REPORT).splitlines()
            if line.startswith("grass ") and len(line.split()) == REPORT_GRASS_FIELDS
        ]
        ident = rows[0][1]
        broken = re.sub(rf'    <ObjectDoodad Id="{ident}".*?</ObjectDoodad>\n', "", text, flags=re.DOTALL)
        objects.write_text(broken, encoding="utf-8")
        problems = check(self.map, self.offset, self.halls, cine_grass_rows(self.map))
        self.assertTrue(any("not placed" in p for p in problems))
        remove(self.map)
        apply(self.map, self.offset, self.halls)


if __name__ == "__main__":
    unittest.main()
