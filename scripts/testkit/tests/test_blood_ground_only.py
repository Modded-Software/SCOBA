"""Host pin on REQ-BLOOD-FX after the operator's withdrawal of 2026-12-06:
the ground splats stay, nothing gushes at the unit. The splat model is the
flat stock decal, not the bleeding-building geyser. What the screen shows is
the operator's look (O-BLOOD-1); the `hurt` run proves damage still lands."""

from __future__ import annotations

import unittest

from project_root import project_root
from testkit import galaxy_source

BLOOD = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "systems" / "blood.galaxy"
MAIN = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "main.galaxy"
SPURT = "BloodTargetImpact"
GEYSER = "ZergBuildingBloodHeavy"


def blood() -> str:
    return galaxy_source.read(BLOOD)


class GroundOnlyTest(unittest.TestCase):
    def test_no_spurt_model_or_height_is_left(self) -> None:
        text = blood()
        for gone in (SPURT, "c_BLOOD_SPURT", "gv_bloodSpurts", "SetHeight"):
            self.assertNotIn(gone, text, gone)

    def test_the_splat_is_the_flat_ground_decal(self) -> None:
        text = blood()
        self.assertIn('const string c_BLOOD_SPLAT = "BloodSplats";', text)
        # Negative: the geyser model and its birth anim are the fountain.
        self.assertNotIn(GEYSER, text)
        self.assertNotIn("AnimPlay", text)

    def test_the_bleed_places_splats_only(self) -> None:
        body = galaxy_source.body(blood(), "void gf_BloodBleed (unit lp_u, fixed lp_damage) {")
        self.assertEqual(body.count("gf_BloodFx("), 1)
        self.assertIn("c_BLOOD_SPLAT", body)
        self.assertIn("gv_bloodSplats += lv_n;", body)

    def test_the_splat_rules_stay(self) -> None:
        text = blood()
        for kept in ("c_BLOOD_SPLATS_MAX", "c_BLOOD_SPLAT_REACH", "c_BLOOD_COOLDOWN", "c_unitAttributeBiological"):
            self.assertIn(kept, text, kept)
        self.assertIn("gt_Blood_Init();", galaxy_source.read(MAIN))

    def test_no_other_script_names_the_spurt_or_the_geyser(self) -> None:
        app = project_root() / "src" / "SCOBA.SC2Map" / "scripts"
        for path in sorted(app.rglob("*.galaxy")):
            text = galaxy_source.read(path)
            self.assertNotIn(SPURT, text, path.name)
            self.assertNotIn(GEYSER, text, path.name)


if __name__ == "__main__":
    unittest.main()
