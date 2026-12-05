"""Host tests for the creep costs (REQ-PROGRESSION R-PROG-24): the map's
UnitData.xml gives every creep type the cost of the progress profile's
table, 3 x its regular unit. The kill bounty pays 10 % of it; that is the
in-game test (progress group `bounty`)."""

from __future__ import annotations

import unittest
import xml.etree.ElementTree as ET

from project_root import project_root
from testkit.profiles.progress.progress_bounty import CREEP_COST, bounty_share

UNIT_DATA = project_root() / "src" / "SCOBA.SC2Map" / "Base.SC2Data" / "GameData" / "UnitData.xml"
REGULAR = {
    "Hydralisk": (100, 50),
    "Lurker": (150, 150),
    "Marine": (50, 0),
    "Medic": (100, 25),
    "SiegeTank": (150, 125),
    "Medivac": (100, 100),
    "Ultralisk": (275, 200),
}
COUNTERPART = {
    "HunterKiller": "Hydralisk",
    "HunterKillerBurrowed": "Hydralisk",
    "LurkerMP": "Lurker",
    "LurkerMPBurrowed": "Lurker",
    "Brakk": "Ultralisk",
    "InfestedAbomination": "Ultralisk",
    "InfestedTerran": "Marine",
    "InfestedTerranCampaign": "Marine",
    "InfestedTerranCampaignBurrowed": "Marine",
    "InfestedCivilian": "Marine",
    "InfestedMedic": "Medic",
    "InfestedSiegeBreaker": "SiegeTank",
    "InfestedSiegeBreakerSieged": "SiegeTank",
    "InfestedColonistShip": "Medivac",
}


def _costs() -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for unit in ET.parse(UNIT_DATA).getroot().iter("CUnit"):
        for cost in unit.findall("CostResource"):
            out.setdefault(unit.attrib["id"], {})[cost.attrib["index"]] = int(cost.attrib["value"])
    return out


class CreepCostTest(unittest.TestCase):
    def test_table_is_three_times_the_regular_unit(self) -> None:
        self.assertEqual(set(CREEP_COST), set(COUNTERPART))
        for name, regular in COUNTERPART.items():
            m, g = REGULAR[regular]
            self.assertEqual(CREEP_COST[name], (3 * m, 3 * g), name)

    def test_unit_data_holds_the_table(self) -> None:
        costs = _costs()
        for name, (m, g) in CREEP_COST.items():
            self.assertEqual(costs.get(name), {"Minerals": m, "Vespene": g}, name)

    def test_each_creep_pays_a_bounty(self) -> None:
        # Negative: no creep type whose 10 % rounds to nothing.
        for name, (m, _g) in CREEP_COST.items():
            self.assertGreater(bounty_share(m), 0, name)

    def test_hunter_killer_bounty(self) -> None:
        self.assertEqual((bounty_share(300), bounty_share(150)), (30, 15))


if __name__ == "__main__":
    unittest.main()
