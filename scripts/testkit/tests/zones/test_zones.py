"""Host tests for the zone table (REQ-ZONES R-ZONE-1, 2; SPEC-ZONES 3.1)."""

from __future__ import annotations

import re
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

import workpaths
from mapgen import zone_flag
from mapgen.resources import config, zones
from project_root import project_root
from testkit.tests.built_map import BuiltMapCase

ROOT = project_root()
APP = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app"
MINIMAP_PRIORITY = 512  # the minimap panel's own render priority

REGIONS = """<Regions>
<Region id="12" name="TerranJungleLeft"><Shape type="circle" center="10,20" radius="5"/></Region>
<Region id="13" name="TerranJungleRight"><Shape type="circle" center="40,50" radius="5"/></Region>
</Regions>"""


def _objects(brakk: int = 1) -> str:
    rows = [
        f'<ObjectUnit Id="{i}" Position="{x},{y},0" Scale="1,1,1" UnitType="LurkerMPBurrowed" Player="8"/>'
        for i, (x, y) in enumerate(((10, 10), (12, 10), (100, 100), (102, 100)), 1)
    ]
    rows += [
        f'<ObjectUnit Id="{50 + i}" Position="30,{200 + i},0" Scale="1,1,1" UnitType="Brakk" Player="15"/>'
        for i in range(brakk)
    ]
    rows.append(
        '<ObjectUnit Id="60" Position="220,30,0" Scale="1,1,1" UnitType="InfestedSiegeBreakerSieged" Player="15"/>'
    )
    return "\n".join(rows)


class ZoneTableTest(unittest.TestCase):
    def setUp(self) -> None:
        self.centres = {12: (20.0, 40.0), 13: (80.0, 100.0)}
        patcher = mock.patch.object(zones, "region_centres", return_value=self.centres)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_six_zones_in_order(self) -> None:
        got = zones.anchors(_objects(), REGIONS)
        self.assertEqual([n for n, _a in got], list(config.ZONE_LABELS))
        self.assertEqual(got[0][1], (20.0, 40.0))
        self.assertEqual(got[4][1], (30.0, 200.0))
        self.assertEqual(sorted(got[2][1] + got[3][1]), sorted((11.0, 10.0, 101.0, 100.0)))

    def test_table_round_trips_through_the_report(self) -> None:
        got = zones.anchors(_objects(), REGIONS)
        table = zones.galaxy(got)
        back = zones.from_report(zones.report_rows(got))
        self.assertEqual(zones.check(back, table), [])
        self.assertEqual(table.count("gv_zoneGenAt["), config.ZONE_COUNT)
        self.assertIn('"Brakk Camp"', table)

    def test_a_changed_table_fails(self) -> None:
        # Negative: an edited table, a missing zone.
        got = zones.anchors(_objects(), REGIONS)
        table = zones.galaxy(got).replace("30.00", "31.00", 1)
        self.assertTrue(zones.check(got, table))
        self.assertTrue(zones.check(got[:-1], zones.galaxy(got[:-1])))

    def test_two_camps_fail(self) -> None:
        # Negative: the camp must be one unit.
        with self.assertRaises(ValueError):
            zones.anchors(_objects(brakk=2), REGIONS)


class SourceTableTest(unittest.TestCase):
    def test_src_holds_the_empty_table(self) -> None:
        have = (APP / "data" / "zones.galaxy").read_text(encoding="utf-8")
        self.assertEqual(have, zones.galaxy([]))

    def test_main_includes_and_starts_the_systems(self) -> None:
        main = (APP / "main.galaxy").read_text(encoding="utf-8")
        for inc in ("data/zones", "systems/zones/zones", "ui/zones_minimap", "systems/zones/hunter_killers"):
            self.assertIn(f'include "scripts/app/{inc}"', main)
        self.assertIn("gt_ZoneTick_Init();", main)
        self.assertIn("gt_HunterKillers_Init();", main)
        # The data table comes before the system that reads it.
        self.assertLess(main.index("app/data/zones"), main.index("app/systems/zones/zones"))

    def test_minimap_flags_only(self) -> None:
        # Operator 2026-12-02: static flags on the minimap, nothing in the
        # world, no panel, no pings. Income only in the flag tooltip.
        ui = APP / "ui" / "zones_minimap.galaxy"
        code = re.sub(r"//.*", "", ui.read_text(encoding="utf-8"))
        self.assertIn(f'"{zone_flag.ASSET}"'.replace("\\", "\\\\"), code)
        self.assertIn('"UIContainer/ConsoleUIContainer/MinimapPanel"', code)
        self.assertIn('"/ScobaZoneFlag" + IntToString(lp_zone) + lv_team', code)
        self.assertIn("DialogControlHookupStandard(c_triggerControlTypeImage, gf_ZoneFlagFrame(", code)
        # Negative: no image made by script inside the panel (it did not draw).
        self.assertNotIn("DialogControlCreateInPanel(", code)
        for prop in ("Color", "Alpha", "Tooltip"):
            self.assertIn(f"c_triggerControlProperty{prop},", code)
        # Negative: no ping, no world text, no own dialog, anywhere in the zone code.
        for path in (
            ui,
            APP / "systems" / "zones" / "zones.galaxy",
            APP / "systems" / "zones" / "hunter_killers.galaxy",
        ):
            text = path.read_text(encoding="utf-8")
            for banned in ("Ping", "TextTagCreate(", "DialogCreate(", 'UnitCreate(1, "Beacon'):
                self.assertNotIn(banned, text, path.name)
        for old in ("zones_panel.galaxy", "zones_icons.galaxy"):
            self.assertFalse((APP / "ui" / old).exists(), old)
        self.assertIn("gf_SceneActive(", code)

    def frame(self, tree: ET.Element, name: str) -> ET.Element:
        found = tree.find(f"Frame[@name='{name}']")
        if found is None:
            self.fail(f"the layout has no frame {name}")
        return found

    def val(self, frame: ET.Element, field: str) -> str:
        """The `val` of a field of a frame; the test expects it set."""
        found = frame.find(field)
        value = None if found is None else found.get("val")
        if value is None:
            self.fail(f"the frame {frame.get('name')} has no {field} val")
        return value

    def test_layout_has_the_flag_frames(self) -> None:
        layout = ROOT / "src" / "SCOBA.SC2Map" / "Base.SC2Data" / "UI" / "Layout" / "Custom" / "ScobaMinimap.SC2Layout"
        tree = ET.parse(layout).getroot()
        template = self.frame(tree, "ZoneFlagTemplate")
        self.assertEqual(self.val(template, "Texture"), zone_flag.ASSET)
        self.assertEqual(self.val(template, "Visible"), "false")
        # Above the panel's own render priority.
        self.assertGreater(int(self.val(template, "RenderPriority")), MINIMAP_PRIORITY)
        panel = self.frame(tree, "GameUI/UIContainer/ConsoleUIContainer/MinimapPanel")
        names = [f.get("name") for f in panel.findall("Frame") if f.get("template") == "ScobaMinimap/ZoneFlagTemplate"]
        want = [f"ScobaZoneFlag{z}{t}" for z in range(9) for t in "TZ"]  # c_ZONE_MAX
        self.assertEqual(names, want)
        scene = (APP / "systems" / "scene.galaxy").read_text(encoding="utf-8")
        self.assertNotIn("gv_zonePanelDialog", scene)


class BuiltTableTest(BuiltMapCase):
    BUILT = (("base_sites_report.txt",),)

    def test_built_table_matches_its_report(self) -> None:
        m = workpaths.path("SC2_BUILT_MAP")
        rows = (m / config.REPORT).read_text(encoding="utf-8").splitlines()
        table = (m / config.ZONE_FILE).read_text(encoding="utf-8")
        self.assertEqual(zones.check(zones.from_report(rows), table), [])


if __name__ == "__main__":
    unittest.main()
