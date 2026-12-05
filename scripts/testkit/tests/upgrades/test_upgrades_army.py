"""Host tests for the upgrades profile, group `army`: its checks pass on the
rows a correct game banks and fail on each fault (R-UPG-70 to 75)."""

from __future__ import annotations

import re
import unittest

from testkit import galaxy_source
from testkit.bank import BankData, BankSection, BankValue
from testkit.checks import Checks
from testkit.profiles.upgrades import spec as upgrades
from testkit.profiles.upgrades import upgrades_army as army
from testkit.profiles.upgrades.upgrades_base import HERO_ROWS, MAX, OK, POOR, TAB_ARMY
from testkit.tests.upgrades.checkrun import SectionCase, failed, run, tagged, text_of

MAP_ARMY = upgrades.ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "systems" / "upgrades" / "army.galaxy"
PER_GROUP = 3  # rows a made group has
FIRST = len(HERO_ROWS)
BASE_HIT = 6000  # a Marine's shot at rank 0, x 1000
TOP = len(army.KNOWN_COSTS)


def group_rows(index: int) -> list[int]:
    return [FIRST + index * PER_GROUP + n for n in range(PER_GROUP)]


def table_rows() -> BankSection:
    groups: BankData = {}
    for index, (name, race) in enumerate(army.GROUPS):
        groups[f"g{index}"] = {
            "Name": name,
            "Race": race,
            "Count": PER_GROUP,
            "Icon": f"Assets\\Textures\\btn-building-{index}.dds",
            "Rows": "".join(f"Row{row}:{1 + row % 3} " for row in group_rows(index)),
        }
    costs = "".join(f"{cost} " for cost in army.KNOWN_COSTS)
    return tagged(
        groups,
        groups=len(army.GROUPS),
        groupsLost=0,
        groupsMissing=0,
        rows=FIRST + PER_GROUP * len(army.GROUPS),
        rowsLost=0,
        badTech=0,
        holes=0,
        groupsNoIcon=0,
        rowsNoIcon=0,
        terranRows=PER_GROUP * len(army.SHOWN),
        zergRows=PER_GROUP * (len(army.GROUPS) - len(army.SHOWN)),
        shownRace=army.TERRAN,
        knownRow=FIRST,
        knownRanks=TOP,
        knownLevel=0,
        knownTab=TAB_ARMY,
        knownGroup=army.KNOWN_GROUP,
        knownIcon="Assets\\Textures\\btn-upgrade-terran-infantryweaponslevel1.dds",
        knownMinerals=costs,
        knownVespene=costs,
        knownTechs="".join(f"{army.KNOWN}Level{rank} " for rank in range(1, TOP + 1)),
    )


def step(bought: bool, code: int, rank: int, cost: int) -> BankSection:
    return {
        "Bought": bought,
        "Check": code,
        "Rank": rank,
        "PaidMinerals": cost,
        "PaidVespene": cost,
        "Techs": "1" * rank + "0" * (TOP - rank),
        "Techs2": "0" * TOP,
        "Hit": BASE_HIT + army.RANK_HIT * rank,
        "HitOther": BASE_HIT,
    }


def buy_rows() -> BankSection:
    rows: BankData = {"poor": step(False, POOR, 0, 0)}
    for rank, cost in enumerate(army.KNOWN_COSTS, start=1):
        rows[f"b{rank}"] = step(True, OK, rank, cost)
    rows[f"b{TOP + 1}"] = step(False, MAX, TOP, 0)
    return tagged(
        rows,
        row=FIRST,
        level=1,
        ranks=TOP,
        techMissing=0,
        hiredHit=BASE_HIT + army.RANK_HIT * TOP,
        leftHit=BASE_HIT,
        hiredOwner=1,
        leftOwner=2,
    )


def panel_rows() -> BankSection:
    groups: BankData = {}
    last = "".join(f"{row} " for row in group_rows(army.SHOWN[-1]))
    for index, (_, race) in enumerate(army.GROUPS):
        shown = race == army.TERRAN
        groups[f"g{index}"] = {
            "Sel": index if shown else army.SHOWN[-1],
            "Slots": "".join(f"{row} " for row in group_rows(index)) if shown else last,
            "Wrong": 0,
            "Lost": 0,
            "Button": int(shown),
            "Icon": int(shown),
            "Slot0": 1,
        }
    return tagged(
        groups,
        firstSel=army.SHOWN[0],
        noneSelKept=1,
        heroSlots="".join(f"{row} " for row in range(FIRST)),
        heroGroupButton=0,
        heroGroupIcon=0,
    )


def run_panel(panel: BankSection, table: BankSection | None = None) -> Checks:
    """The panel check reads the row count of each group from the table section."""
    return run(army.check_panel, {"army_panel": panel, "army_table": table_rows() if table is None else table})


class ArmyTableTests(SectionCase):
    section = "army_table"

    def check(self, checks: Checks) -> None:
        army.check_table(checks)

    def rows(self) -> BankSection:
        return table_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(80)

    def test_the_groups_are_the_maps(self) -> None:
        body = galaxy_source.body(galaxy_source.read(MAP_ARMY), "void gf_UpgArmyGroups (")
        made = re.findall(r'gf_UpgArmyGroupAdd\(c_UPG_RACE_(\w+), "\w+", "([^"]+)", "\w+"\);', body)
        races = {"TERRAN": army.TERRAN, "ZERG": army.ZERG}
        self.assertEqual(tuple((name, races[race]) for race, name in made), army.GROUPS)

    def test_each_group_names_a_building_button_of_the_game_data(self) -> None:
        # The strip shows the building's icon: its button id, not a name text.
        body = galaxy_source.body(galaxy_source.read(MAP_ARMY), "void gf_UpgArmyGroups (")
        faces = re.findall(r'gf_UpgArmyGroupAdd\(c_UPG_RACE_\w+, "\w+", "[^"]+", "(\w+)"\);', body)
        self.assertEqual(len(faces), len(army.GROUPS))
        self.assertTrue(all(faces))

    def test_a_group_with_no_icon_fails(self) -> None:
        self.assertEqual(self.fails(groupsNoIcon=1), ["groupsNoIcon"])
        self.assertEqual(self.fails(g2Icon=""), ["g2 has its building's icon"])

    def test_an_army_row_with_no_icon_fails(self) -> None:
        self.assertEqual(self.fails(rowsNoIcon=3), ["rowsNoIcon"])

    def test_a_research_list_the_data_lacks_fails(self) -> None:
        self.assertEqual(self.fails(groupsMissing=1), ["groupsMissing"])

    def test_an_upgrade_the_data_lacks_fails(self) -> None:
        self.assertEqual(self.fails(badTech=2), ["badTech"])

    def test_a_rank_with_no_upgrade_fails(self) -> None:
        self.assertEqual(self.fails(holes=1), ["holes"])

    def test_no_zerg_row_in_the_data_fails(self) -> None:
        # R-UPG-71: both races are data.
        self.assertIn("zergRows", self.fails(zergRows=0))

    def test_an_empty_group_fails(self) -> None:
        got = self.fails(g3Count=0, g3Rows="")
        self.assertIn("g3Count", got)
        self.assertIn("every army row is in one group", got)

    def test_a_row_with_no_rank_fails(self) -> None:
        rows = text_of(table_rows(), "g0Rows").replace(":1 ", ":0 ", 1)
        self.assertEqual(self.fails(g0Rows=rows), ["g0 every row has 1 to 7 ranks"])

    def test_costs_that_are_not_the_game_datas_fail(self) -> None:
        self.assertEqual(self.fails(knownMinerals="100 200 400 "), ["knownMinerals are the game data's"])
        self.assertEqual(self.fails(knownVespene="0 0 0 "), ["knownVespene are the game data's"])

    def test_an_open_level_on_an_army_row_fails(self) -> None:
        self.assertEqual(self.fails(knownLevel=5), ["knownLevel"])

    def test_three_rows_for_three_ranks_fail(self) -> None:
        self.assertEqual(
            self.fails(knownRanks=1, knownTechs=f"{army.KNOWN}Level1 "), ["knownRanks", "one upgrade a rank"]
        )


class ArmyBuyTests(SectionCase):
    section = "army_buy"

    def check(self, checks: Checks) -> None:
        army.check_buy(checks)

    def rows(self) -> BankSection:
        return buy_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(50)

    def test_a_buy_with_an_empty_wallet_fails(self) -> None:
        got = self.fails(**{"poor" + key: value for key, value in step(True, OK, 1, 0).items()})
        self.assertIn("poorBought", got)
        self.assertIn("poorTechs", got)

    def test_a_cost_that_is_not_the_datas_fails(self) -> None:
        self.assertEqual(self.fails(b2PaidMinerals=100), ["b2PaidMinerals"])
        self.assertEqual(self.fails(b2PaidVespene=0), ["b2PaidVespene"])

    def test_a_rank_the_engine_does_not_have_fails(self) -> None:
        self.assertEqual(self.fails(b2Techs="100"), ["b2Techs"])

    def test_a_rank_with_no_effect_fails(self) -> None:
        self.assertEqual(self.fails(b3Hit=BASE_HIT), ["b3 own Marine's hit"])

    def test_a_rank_given_to_the_other_player_fails(self) -> None:
        self.assertEqual(self.fails(b1Techs2="100", b1HitOther=BASE_HIT + 1000), ["b1Techs2", "b1HitOther"])

    def test_a_fourth_rank_fails(self) -> None:
        got = self.fails(**{f"b{TOP + 1}" + key: value for key, value in step(True, OK, TOP + 1, 300).items()})
        self.assertIn(f"b{TOP + 1}Bought", got)
        self.assertIn(f"b{TOP + 1}PaidMinerals", got)

    def test_a_buy_that_needs_a_level_fails(self) -> None:
        self.assertEqual(self.fails(level=5), ["level"])

    def test_a_hired_unit_without_the_ranks_fails(self) -> None:
        # R-UPG-75.
        self.assertEqual(self.fails(hiredHit=BASE_HIT), ["hiredHit"])

    def test_a_unit_that_keeps_the_ranks_of_its_old_player_fails(self) -> None:
        self.assertEqual(self.fails(leftHit=BASE_HIT + army.RANK_HIT * TOP), ["leftHit"])

    def test_no_owner_change_proves_nothing(self) -> None:
        self.assertEqual(self.fails(hiredOwner=2), ["hiredOwner"])


class ArmyPanelTests(unittest.TestCase):
    def fails(self, **edits: BankValue) -> list[str]:
        rows = panel_rows()
        rows.update(edits)
        return failed(run_panel(rows))

    def test_correct_rows_pass(self) -> None:
        checks = run_panel(panel_rows())
        self.assertEqual(failed(checks), [])
        self.assertGreater(len(checks.results), 80)
        self.assertGreater(run_panel({}).failures, 40)

    def test_a_group_that_shows_another_groups_row_fails(self) -> None:
        self.assertEqual(self.fails(g1Wrong=1), ["g1Wrong"])

    def test_a_group_that_shows_nothing_fails(self) -> None:
        self.assertEqual(self.fails(g2Slots="", g2Slot0=0), ["g2Slot0", "g2 shows its rows"])

    def test_a_row_past_the_slots_fails(self) -> None:
        self.assertEqual(self.fails(g0Lost=2), ["g0Lost"])

    def test_a_hero_row_on_the_army_tab_fails(self) -> None:
        self.assertEqual(self.fails(g0Slots="0 1 2 "), ["g0 shows its rows"])

    def test_a_zerg_group_with_a_button_fails(self) -> None:
        # Negative (R-UPG-71).
        zerg = len(army.SHOWN)
        self.assertEqual(self.fails(**{f"g{zerg}Button": 1}), [f"g{zerg}Button"])

    def test_a_zerg_group_that_can_be_shown_fails(self) -> None:
        zerg = len(army.SHOWN)
        rows = "".join(f"{row} " for row in group_rows(zerg))
        edits: BankSection = {f"g{zerg}Sel": zerg, f"g{zerg}Slots": rows}
        self.assertEqual(self.fails(**edits), [f"g{zerg}Sel", f"g{zerg}Slots"])

    def test_a_group_that_is_none_fails(self) -> None:
        self.assertEqual(self.fails(noneSelKept=0), ["noneSelKept"])

    def test_an_army_row_on_the_hero_tab_fails(self) -> None:
        self.assertEqual(self.fails(heroSlots=f"0 1 2 3 4 5 6 7 8 {FIRST} "), ["the Hero tab shows the hero rows"])

    def test_a_group_button_on_the_hero_tab_fails(self) -> None:
        self.assertEqual(self.fails(heroGroupButton=1), ["heroGroupButton"])
        self.assertEqual(self.fails(heroGroupIcon=1), ["heroGroupIcon"])

    def test_a_group_button_with_no_icon_shown_fails(self) -> None:
        self.assertEqual(self.fails(g1Icon=0), ["g1Icon"])

    def test_a_zerg_group_with_an_icon_shown_fails(self) -> None:
        zerg = len(army.SHOWN)
        self.assertEqual(self.fails(**{f"g{zerg}Icon": 1}), [f"g{zerg}Icon"])


class ArmyGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self) -> None:
        data = {"army_table": table_rows(), "army_buy": buy_rows(), "army_panel": panel_rows()}
        checks = run(army.check_army, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row.section for row in checks.results}, set(data))

    def test_rank_of_an_id_converts_no_letter(self) -> None:
        # Run upgrades/20261202-104020: StringToInt of an id's last letter
        # was a trigger error at map init.
        text = galaxy_source.read(MAP_ARMY)
        for head in ("int gf_UpgArmyRankOf (string lp_tech)", "string gf_UpgArmyBaseOf (string lp_tech)"):
            self.assertNotIn("StringToInt(", galaxy_source.body(text, head), head)


if __name__ == "__main__":
    unittest.main()
