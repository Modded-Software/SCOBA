"""Host tests for the upgrades profile, group `buy`: its checks pass on the
rows a correct game banks and fail on each fault (R-UPG-4 to 7, 10 to 12)."""

from __future__ import annotations

import unittest

from testkit.profiles.upgrades import upgrades_buy as buy
from testkit.profiles.upgrades.upgrades_base import (ALL_HERO_COST, CARD_COLS, CARD_ROWS, HERO_ROWS, LEVEL, MAX,
                                                     NO_PLAYER, NO_ROW, POOR, ROW_AMMO, ROW_ARMOR, ROW_DASH, SLOTS,
                                                     WHY_COLOR, WHY_LEVEL, WHY_MAX, WHY_POOR, hero_cost)
from testkit.tests.upgrades.checkrun import SectionCase, failed, run, state, tagged

ROOMY, RICH = buy.ROOMY, buy.RICH


def cost_rows() -> dict:
    rows = {"rows": len(HERO_ROWS) + 40, "rowsLost": 0, "rank0Cost": 0, "rankPastCost": 0, "noRowCost": 0}
    for row, (name, ranks, level, tech) in enumerate(HERO_ROWS):
        costs = "".join(f"{hero_cost(row, rank)} " for rank in range(1, ranks + 1))
        rows.update({f"name{row}": name, f"tab{row}": 0, f"ranks{row}": ranks, f"level{row}": level,
                     f"tech{row}": tech, f"minerals{row}": costs, f"vespene{row}": costs})
    return rows


def cost_line(cost: int) -> str:
    """The cost as gf_WalletResourceText writes it: icon, value, icon, value."""
    return f'<img path="m.dds"/> {cost}     <img path="g.dds"/> {cost}'


def hover(have: int, count: int, cost: str, why: str) -> str:
    """The hover's lines below the name, as gf_UpgRowTipLines writes them."""
    lines = f"Rank {have} of {count}"
    if cost:
        lines += f"<n/>{cost}"
    if why:
        lines += f'<n/><c val="{WHY_COLOR}">{why}</c>'
    return lines


def slots(ranks: dict[int, int], why) -> dict:
    """The fifteen cells of the Hero tab's card as gf_UgbSlots banks them."""
    out = {"SlotsLost": 0}
    for slot in range(SLOTS):
        if slot >= len(HERO_ROWS):
            out.update({f"Row{slot}": -1, f"Text{slot}": "", f"Tip{slot}": "", f"Shown{slot}": 0,
                        f"IconShown{slot}": 0, f"NumShown{slot}": 0})
            continue
        count = HERO_ROWS[slot][1]
        have = ranks.get(slot, 0)
        cost = "" if have >= count else cost_line(hero_cost(slot, have + 1))
        reason = WHY_MAX if have >= count else why(slot)
        icon = f"Assets\\Textures\\btn-upgrade-{slot}.dds"
        out.update({
            f"Row{slot}": slot, f"Text{slot}": f"{have}/{count}|{cost}|{reason}",
            f"Tip{slot}": hover(have, count, cost, reason), f"Shown{slot}": 1, f"IconShown{slot}": 1,
            f"NumShown{slot}": 1, f"Gray{slot}": 1 if reason else 0, f"Icon{slot}": icon.lower(),
            f"IconWant{slot}": icon, f"Effect{slot}": f"What rank {min(have + 1, count)} does",
        })
    return out


def panel_rows() -> dict:
    return tagged(
        {
            "low": slots({}, lambda row: WHY_LEVEL + str(HERO_ROWS[row][2])),
            "poor": slots({}, lambda row: WHY_POOR),
            "open": slots({}, lambda row: ""),
            "bought": slots({ROW_ARMOR: 1, ROW_DASH: HERO_ROWS[ROW_DASH][1]}, lambda row: ""),
        },
        p2Refreshes0=3, p2Refreshes=3, p2Panel=0, slots=SLOTS, cols=CARD_COLS, cardRows=CARD_ROWS,
    )


def ok_rows() -> dict:
    cost = hero_cost(ROW_ARMOR, 1)
    return tagged(
        {
            "t0": state(minerals=ROOMY, vespene=ROOMY, level=5),
            "after": state({ROW_ARMOR: 1}, minerals=ROOMY - cost, vespene=ROOMY - cost, level=5, buys=1),
            "p2": state(),
        },
        bought=True,
    )


def refuse_rows() -> dict:
    cost = hero_cost(ROW_ARMOR, 1)
    top = HERO_ROWS[ROW_ARMOR][1]

    def no(code: int, minerals: int = ROOMY, vespene: int = ROOMY, ranks: dict | None = None) -> dict:
        return {"Bought": False, "Check": code, **state(ranks, minerals=minerals, vespene=vespene, last=code)}

    return tagged(
        {
            "level": no(LEVEL),
            "minerals": no(POOR, minerals=cost - 1),
            "vespene": no(POOR, vespene=cost - 1),
            "noRow": no(NO_ROW),
            "noRowLow": no(NO_ROW),
            "noSeat": no(NO_PLAYER),
            "noSeatHigh": no(NO_PLAYER),
            "rank2": state({ROW_ARMOR: 2}, minerals=ROOMY - 2 * cost, vespene=ROOMY - 2 * cost),
            "max": no(MAX, RICH, RICH, {ROW_ARMOR: top}),
        },
        cost=cost, rank2Bought=True,
    )


def order_rows() -> dict:
    top = HERO_ROWS[ROW_AMMO][1]
    rows = {"b0": state(minerals=RICH, vespene=RICH, level=5)}
    spent = 0
    for rank in range(1, top + 1):
        spent += hero_cost(ROW_AMMO, rank)
        rows[f"b{rank}"] = {"Bought": True, **state({ROW_AMMO: rank}, minerals=RICH - spent, vespene=RICH - spent,
                                                    level=5, buys=rank)}
    rows[f"b{top + 1}"] = {"Bought": False, **state({ROW_AMMO: top}, minerals=RICH - spent, vespene=RICH - spent,
                                                    level=5, last=MAX, buys=top)}
    return tagged(rows)


class CostTableTests(SectionCase):
    section = "cost_table"

    def check(self, checks):
        buy.check_cost_table(checks)

    def rows(self):
        return cost_rows()

    def test_correct_rows_pass(self):
        self.passes(50)

    def test_the_operators_total(self):
        total = sum(hero_cost(row, rank) for row, entry in enumerate(HERO_ROWS) for rank in range(1, entry[1] + 1))
        self.assertEqual(total, ALL_HERO_COST)

    def test_ammunition_rank_one_costs_300(self):
        self.assertEqual(hero_cost(ROW_AMMO, 1), 300)
        self.assertEqual(hero_cost(ROW_AMMO, 2), 1000)
        # Negative: the other rows at the same open level keep the formula.
        self.assertEqual(hero_cost(ROW_ARMOR, 1), 500)
        # Negative: the map still at the formula's 500 for rank 1 fails.
        self.assertIn("minerals4", self.fails(minerals4="500 1000 2000 4000 8000 16000 32000 "))

    def test_the_map_has_the_same_first_cost(self):
        from pathlib import Path

        from testkit import galaxy_source
        app = Path(__file__).resolve().parents[4] / "src" / "SCOBA.SC2Map" / "scripts" / "app"
        core = galaxy_source.read(app / "core" / "upgrades.galaxy")
        self.assertEqual(int(galaxy_source.constant(core, "int", "c_UPG_AMMO_FIRST_COST")), 300)
        buy = galaxy_source.read(app / "systems" / "upgrades" / "buy.galaxy")
        self.assertIn("if (lp_row == c_UPG_AMMUNITION && lp_rank == 1) {\n        return c_UPG_AMMO_FIRST_COST;", buy)

    def test_a_cost_that_does_not_double_fails(self):
        got = self.fails(minerals2="500 1000 1500 2000 2500 3000 3500 ")
        self.assertIn("minerals2", got)
        self.assertIn("every hero rank together", got)

    def test_gas_that_differs_from_minerals_fails(self):
        self.assertEqual(self.fails(vespene0="0 0 0 "), ["vespene0"])

    def test_a_wrong_open_level_fails(self):
        self.assertIn("level8", self.fails(level8=20))

    def test_a_row_with_another_upgrade_fails(self):
        self.assertIn("tech0", self.fails(tech0="SCOBAUpgArmor"))

    def test_a_cost_for_no_rank_fails(self):
        self.assertEqual(self.fails(rank0Cost=150), ["rank0Cost"])
        self.assertEqual(self.fails(noRowCost=100), ["noRowCost"])


class PanelRowsTests(SectionCase):
    section = "panel_rows"

    def check(self, checks):
        buy.check_panel_rows(checks)

    def rows(self):
        return panel_rows()

    def test_correct_rows_pass(self):
        self.passes(400)

    def test_the_card_is_a_command_card(self):
        self.assertEqual((CARD_COLS, CARD_ROWS, SLOTS), (5, 3, 15))
        self.assertEqual(self.fails(cols=1), ["cols"])
        self.assertEqual(self.fails(slots=10), ["slots"])

    def test_no_reason_below_the_level_fails(self):
        text = panel_rows()["lowText0"].rsplit("|", 1)[0] + "|"
        got = self.fails(lowText0=text)
        self.assertIn("low cell 0 reason", got)

    def test_one_cost_number_fails(self):
        self.assertEqual(self.fails(openText2="0/7|<img/> 500|"), ["open cell 2 cost"])

    def test_a_cost_at_the_last_rank_fails(self):
        text = f"3/3|{cost_line(1)}|{WHY_MAX}"
        self.assertIn("bought cell 1 no cost at the last rank", self.fails(boughtText1=text))

    def test_a_rank_number_that_does_not_follow_fails(self):
        self.assertIn("bought cell 2 rank number", self.fails(boughtText2=panel_rows()["openText2"]))

    def test_the_old_rank_text_fails(self):
        # The text row of before: "0 / 7".
        text = panel_rows()["openText2"].replace("0/7", "0 / 7")
        self.assertEqual(self.fails(openText2=text), ["open cell 2 rank number"])

    def test_a_cell_shown_past_the_upgrades_fails(self):
        # Negative: the tenth cell has no upgrade.
        self.assertEqual(self.fails(lowShown9=1), ["lowShown9"])
        self.assertEqual(self.fails(lowIconShown14=1), ["lowIconShown14"])
        self.assertEqual(self.fails(lowNumShown9=1), ["lowNumShown9"])

    def test_a_hidden_upgrade_fails(self):
        self.assertEqual(self.fails(openShown8=0), ["openShown8"])

    def test_a_button_with_no_icon_fails(self):
        self.assertEqual(self.fails(openIconShown3=0), ["openIconShown3"])
        self.assertEqual(self.fails(openIcon3=""), ["open cell 3 draws its upgrade's icon"])

    def test_a_cell_with_another_upgrades_icon_fails(self):
        other = panel_rows()["openIcon4"]
        self.assertEqual(self.fails(openIcon3=other), ["open cell 3 draws its upgrade's icon"])

    def test_no_rank_number_fails(self):
        self.assertEqual(self.fails(openNumShown0=0), ["openNumShown0"])

    def test_a_closed_upgrade_in_colour_fails(self):
        # Below the level, too poor, every rank bought: gray.
        self.assertEqual(self.fails(lowGray0=0), ["lowGray0"])
        self.assertEqual(self.fails(poorGray5=0), ["poorGray5"])
        self.assertEqual(self.fails(boughtGray1=0), ["boughtGray1"])

    def test_an_open_upgrade_in_gray_fails(self):
        self.assertEqual(self.fails(openGray0=1), ["openGray0"])
        self.assertEqual(self.fails(boughtGray2=1), ["boughtGray2"])

    def test_a_hover_without_the_ranks_fails(self):
        tip = panel_rows()["boughtTip2"].replace("Rank 1 of 7", "Rank 0 of 7")
        self.assertEqual(self.fails(boughtTip2=tip), ["bought cell 2 hover ranks"])

    def test_a_hover_without_the_cost_fails(self):
        self.assertEqual(self.fails(openTip2="Rank 0 of 7"), ["open cell 2 hover cost"])

    def test_a_hover_with_a_cost_at_the_last_rank_fails(self):
        tip = hover(3, 3, cost_line(1), WHY_MAX)
        self.assertEqual(self.fails(boughtTip1=tip), ["bought cell 1 hover cost"])

    def test_a_hover_without_the_reason_fails(self):
        self.assertEqual(self.fails(lowTip0=hover(0, 3, cost_line(hero_cost(0, 1)), "")), ["low cell 0 hover reason"])

    def test_a_hover_with_a_reason_on_an_open_upgrade_fails(self):
        tip = hover(0, 3, cost_line(hero_cost(0, 1)), WHY_POOR)
        self.assertEqual(self.fails(openTip0=tip), ["open cell 0 hover reason"])

    def test_a_hover_that_does_not_say_what_the_rank_does_fails(self):
        self.assertEqual(self.fails(openEffect6=""), ["open cell 6 hover says what the rank does"])

    def test_the_other_players_panel_refreshed_fails(self):
        self.assertEqual(self.fails(p2Refreshes=4), ["p2Refreshes"])


class BuyOkTests(SectionCase):
    section = "buy_ok"

    def check(self, checks):
        buy.check_buy_ok(checks)

    def rows(self):
        return ok_rows()

    def test_correct_rows_pass(self):
        self.passes(15)

    def test_a_buy_the_engine_does_not_have_fails(self):
        self.assertEqual(self.fails(afterTechArmor=0), ["afterTechArmor"])

    def test_a_buy_for_free_fails(self):
        self.assertEqual(self.fails(afterMinerals=ROOMY), ["afterMinerals"])

    def test_another_upgrade_given_fails(self):
        self.assertEqual(self.fails(afterTechAmmo=1), ["afterTechAmmo"])

    def test_the_other_player_changed_fails(self):
        self.assertEqual(self.fails(p2TechArmor=1), ["p2TechArmor"])
        self.assertEqual(self.fails(p2Minerals=0), ["p2Minerals"])


class BuyRefuseTests(SectionCase):
    section = "buy_refuse"

    def check(self, checks):
        buy.check_buy_refuse(checks)

    def rows(self):
        return refuse_rows()

    def test_correct_rows_pass(self):
        self.passes(50)

    def test_a_buy_below_the_level_fails(self):
        self.assertIn("levelBought", self.fails(levelBought=True))

    def test_a_buy_one_mineral_short_fails(self):
        self.assertIn("mineralsRanks", self.fails(mineralsRanks=refuse_rows()["rank2Ranks"]))

    def test_a_refused_buy_that_takes_gas_fails(self):
        self.assertEqual(self.fails(vespeneVespene=0), ["vespeneVespene"])

    def test_no_seat_given_the_level_reason_fails(self):
        self.assertEqual(self.fails(noSeatCheck=LEVEL), ["noSeatCheck"])

    def test_rank_two_needing_the_level_fails(self):
        self.assertIn("rank2Bought", self.fails(rank2Bought=False))

    def test_a_buy_past_the_last_rank_fails(self):
        self.assertEqual(self.fails(maxMinerals=RICH - 1), ["maxMinerals"])


class BuyOrderTests(SectionCase):
    section = "buy_order"

    def check(self, checks):
        buy.check_buy_order(checks)

    def rows(self):
        return order_rows()

    def test_correct_rows_pass(self):
        self.passes(45)

    def test_a_cost_taken_twice_fails(self):
        self.assertIn("b3Minerals", self.fails(b3Minerals=0))

    def test_an_engine_level_behind_the_rank_fails(self):
        self.assertEqual(self.fails(b7TechAmmo=6), ["b7TechAmmo"])

    def test_an_eighth_buy_fails(self):
        self.assertEqual(self.fails(b8Bought=True), ["b8Bought"])
        self.assertEqual(self.fails(b8TechAmmo=8), ["b8TechAmmo"])


class BuyGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self):
        data = {"cost_table": cost_rows(), "panel_rows": panel_rows(), "buy_ok": ok_rows(),
                "buy_refuse": refuse_rows(), "buy_order": order_rows()}
        checks = run(buy.check_buy, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row["section"] for row in checks.results}, set(data))


if __name__ == "__main__":
    unittest.main()
