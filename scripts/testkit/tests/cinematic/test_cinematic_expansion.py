"""Host tests on the cinematic expansion set (scripts/cinematic_expansion.py).

The jungle grass plan, its apply/remove on a map folder, and the build
check. The full build stays the canonical path; these run on a small copy
of the built map's terrain and objects.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar
from unittest import mock

import cinematic_expansion
import workpaths
from cinematic_expansion import (
    GRASS,
    JITTER,
    JUNGLES,
    PATCH_MAX,
    PATCH_R,
    SPACING,
    apply,
    check,
    grass_plan,
    jungle_halls,
    patch_counts,
    remove,
)
from flora.build import cine_grass_rows
from flora.plant import Doodad, doodad_xml
from flora.scene import load as scene_load
from testkit.tests.built_map import BuiltMapCase

COPIED = (
    "Objects",
    "Regions",
    "t3HeightMap",
    "t3CellFlags",
    "t3Water",
    "t3Terrain.xml",
    "base_sites_report.txt",
    ".doodads_lifted",
    ".trees_sunk",
    ".cinematic_expansion",
    "cinematic_expansion_report.txt",
    "Base.SC2Data/GameData/FootprintData.xml",
    "Base.SC2Data/GameData/ActorData.xml",
)
DENSE_PLAN = 215  # clusters of the dense plan before 2026-11-30
PLAN_MIN = 12  # the sparse plan still places grass
HALL_MIN = 3  # clusters per jungle hall, at least
REPORT_GRASS_FIELDS = 7  # grass <id> <x> <y> <z> <scale> <hall>


def built_path() -> Path:
    return workpaths.path("SC2_BUILT_MAP")


def placed(ident: int, kind: str, at: tuple[float, float, float]) -> str:
    """One doodad as the build writes it: no turn, scale 1, variation 0."""
    x, y, z = at
    return doodad_xml(ident, Doodad(kind=kind, variation=0, x=x, y=y, z=z, rotation=0.0, scale=1.0))


class ExpansionTest(BuiltMapCase):
    BUILT = (("base_sites_report.txt",),)
    tmp: ClassVar[tempfile.TemporaryDirectory[str]]
    map: ClassVar[Path]

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.map = Path(cls.tmp.name)
        for name in COPIED:
            src = built_path() / name
            if src.exists():
                dst = cls.map / name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_plan_is_sparse_and_in_the_jungles(self) -> None:
        plan = grass_plan(self.map)
        hall_names = {hall.name for hall in jungle_halls(self.map)}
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
        scene = scene_load(self.map)
        regions = [r for r in scene.regions.values() if r.name in JUNGLES]
        for c in plan:
            self.assertTrue(any((c.x - r.x) ** 2 + (c.y - r.y) ** 2 <= r.radius**2 for r in regions))

    def test_plan_is_deterministic(self) -> None:
        self.assertEqual(grass_plan(self.map), grass_plan(self.map))

    def test_check_passes_on_the_built_map(self) -> None:
        self.assertEqual(check(built_path()), [])

    def test_patch_counts_on_the_built_map(self) -> None:
        counts = patch_counts(built_path())
        print(f"jungle patches (set grass, other tall grass): {counts}")
        self.assertEqual(set(counts), {hall.name for hall in jungle_halls(built_path())})
        # Two patches overlap: a cluster in both counts in both.
        self.assertGreaterEqual(sum(own for own, _other in counts.values()), len(cine_grass_rows(built_path())))
        for name, (own, other) in counts.items():
            self.assertLessEqual(own + other, PATCH_MAX, name)
            self.assertGreater(own, 0, name)

    def test_spacing_between_the_set_s_clusters(self) -> None:
        # No two clusters of one hall closer than the grid less both shakes.
        least = SPACING * (1.0 - 2.0 * JITTER)
        plan = grass_plan(self.map)
        for i, a in enumerate(plan):
            for b in plan[i + 1 :]:
                if b.hall == a.hall:
                    self.assertGreaterEqual(max(abs(a.x - b.x), abs(a.y - b.y)), least - 1e-9, (a, b))

    def test_a_patch_over_its_cap_fails_the_check(self) -> None:
        with mock.patch.object(cinematic_expansion, "PATCH_MAX", 0):
            problems = check(built_path())
        self.assertTrue(any("tall grass" in p and "at most 0" in p for p in problems), problems)

    def test_remove_and_apply_round_trip(self) -> None:
        remove(self.map)
        apply(self.map)
        before = (self.map / "Objects").read_text(encoding="utf-8")
        trees = before.count('Type="ZerusTree"')
        grass = before.count(f'Type="{GRASS}"')
        n = remove(self.map)
        self.assertGreater(n, PLAN_MIN)
        text = (self.map / "Objects").read_text(encoding="utf-8")
        # Only the set's own grass goes; the flora plan's grass stays.
        self.assertEqual(text.count(f'Type="{GRASS}"'), grass - n)
        self.assertEqual(text.count('Type="ZerusTree"'), trees)
        self.assertFalse((self.map / ".cinematic_expansion").exists())
        self.assertTrue(apply(self.map))
        self.assertEqual(check(self.map), [])
        self.assertFalse(apply(self.map))  # marker: a second apply is a no-op

    def test_remove_drops_exactly_the_reported_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            m = Path(tmp)
            (m / "Objects").write_text(
                "<PlacedObjects>\n"
                + placed(7, GRASS, (1.0, 2.0, 3.0))
                + placed(8, "ZerusTree", (4.0, 5.0, 6.0))
                + "</PlacedObjects>\n",
                encoding="utf-8",
            )
            (m / "cinematic_expansion_report.txt").write_text("grass 1\ngrass 7 1 2 3 1 HallA\n", encoding="utf-8")
            (m / ".cinematic_expansion").write_text("grass=1\n", encoding="utf-8")
            self.assertEqual(remove(m), 1)
            text = (m / "Objects").read_text(encoding="utf-8")
            self.assertNotIn('Id="7"', text)
            self.assertIn('Id="8"', text)

    def test_patch_counts_split_the_set_from_other_grass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            m = Path(tmp)
            (m / "base_sites_report.txt").write_text(
                "line TerranJungleLeftA hall 50,50\nline main9 hall 150,150\n", encoding="utf-8"
            )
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
            (m / "cinematic_expansion_report.txt").write_text(
                "grass 1\ngrass 7 51 50 3 1 TerranJungleLeftA\n", encoding="utf-8"
            )
            self.assertEqual(patch_counts(m), {"TerranJungleLeftA": (1, 1)})

    def test_missing_doodad_is_reported(self) -> None:
        remove(self.map)
        apply(self.map)
        objects = self.map / "Objects"
        text = objects.read_text(encoding="utf-8")
        rows = [
            line.split()
            for line in (self.map / "cinematic_expansion_report.txt").read_text().splitlines()
            if line.startswith("grass ") and len(line.split()) == REPORT_GRASS_FIELDS
        ]
        ident = rows[0][1]
        broken = re.sub(rf'    <ObjectDoodad Id="{ident}".*?</ObjectDoodad>\n', "", text, flags=re.DOTALL)
        objects.write_text(broken, encoding="utf-8")
        problems = check(self.map)
        self.assertTrue(any("not placed" in p for p in problems))
        remove(self.map)
        apply(self.map)


if __name__ == "__main__":
    unittest.main()
