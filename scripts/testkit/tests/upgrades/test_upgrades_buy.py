"""Host tests for the upgrades profile, group `buy`: its checks pass on the
rows a correct game banks and fail on each fault (R-UPG-4 to 7, 10 to 12)."""

from __future__ import annotations

import re
import unittest
from collections.abc import Callable
from pathlib import Path

from records import replaced
from testkit import galaxy_source
from testkit.bank import BankData, BankSection
from testkit.checks import Checks
from testkit.profiles.upgrades import upgrades_buy as buy
from testkit.profiles.upgrades.upgrades_base import (
    ALL_HERO_COST,
    CARD_COLS,
    CARD_ROWS,
    HERO_ROWS,
    LEVEL,
    MAX,
    NO_PLAYER,
    NO_ROW,
    POOR,
    ROW_AMMO,
    ROW_ARMOR,
    ROW_DASH,
    SLOTS,
    WHY_COLOR,
    WHY_LEVEL,
    WHY_MAX,
    WHY_POOR,
    hero_cost,
)
from testkit.tests.upgrades.checkrun import SectionCase, State, failed, run, tagged, text_of

ROOMY, RICH = buy.ROOMY, buy.RICH
# Ammunition (operator 2026-12-09), written out here so the curve is checked
# against numbers, not against itself.
AMMO_RANKS = 21
AMMO_COSTS = [100, 125, 156, 195, 244, 305, 381, 477, 596, 745, 931]
AMMO_COSTS += [1164, 1455, 1819, 2274, 2842, 3553, 4441, 5551, 6939, 8674]
AMMO_TOTAL = 42967
AMMO_COST_RE = re.compile(r"gf_UpgRowCost\(lp_row, (\d+), (\d+)\);")
ROOMY_STATE = State(minerals=ROOMY, vespene=ROOMY)


def cost_rows() -> BankSection:
    rows: BankSection = {"rows": len(HERO_ROWS) + 40, "rowsLost": 0, "rank0Cost": 0, "rankPastCost": 0, "noRowCost": 0}
    for row, (name, ranks, level, tech) in enumerate(HERO_ROWS):
        costs = "".join(f"{hero_cost(row, rank)} " for rank in range(1, ranks + 1))
        rows.update(
            {
                f"name{row}": name,
                f"tab{row}": 0,
                f"ranks{row}": ranks,
                f"level{row}": level,
                f"tech{row}": tech,
                f"minerals{row}": costs,
                f"vespene{row}": costs,
            }
        )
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


def effect(have: int, count: int) -> str:
    """The hero hover's effect text: what the rank does, its current value,
    and the next rank's value below the last rank."""
    text = f"What rank {min(have + 1, count)} does<n/>Current: {'None' if have == 0 else f'{have} up'}"
    if have < count:
        text += f"<n/>Next rank: {have + 1} up"
    return text


def slots(ranks: dict[int, int], why: Callable[[int], str]) -> BankSection:
    """The fifteen cells of the Hero tab's card as gf_UgbSlots banks them."""
    out: BankSection = {"SlotsLost": 0}
    for slot in range(SLOTS):
        if slot >= len(HERO_ROWS):
            out.update(
                {
                    f"Row{slot}": -1,
                    f"Text{slot}": "",
                    f"Tip{slot}": "",
                    f"Shown{slot}": 0,
                    f"IconShown{slot}": 0,
                    f"NumShown{slot}": 0,
                }
            )
            continue
        count = HERO_ROWS[slot][1]
        have = ranks.get(slot, 0)
        cost = "" if have >= count else cost_line(hero_cost(slot, have + 1))
        reason = WHY_MAX if have >= count else why(slot)
        icon = f"Assets\\Textures\\btn-upgrade-{slot}.dds"
        out.update(
            {
                f"Row{slot}": slot,
                f"Text{slot}": f"{have}/{count}|{cost}|{reason}",
                f"Tip{slot}": hover(have, count, cost, reason),
                f"Shown{slot}": 1,
                f"IconShown{slot}": 1,
                f"NumShown{slot}": 1,
                f"Gray{slot}": 1 if reason else 0,
                f"Icon{slot}": icon.lower(),
                f"IconWant{slot}": icon,
                f"Effect{slot}": effect(have, count),
            }
        )
    return out


def panel_rows() -> BankSection:
    return tagged(
        {
            "low": slots({}, lambda row: WHY_LEVEL + str(HERO_ROWS[row][2])),
            "poor": slots({}, lambda row: WHY_POOR),
            "open": slots({}, lambda row: ""),
            "bought": slots({ROW_ARMOR: 1, ROW_DASH: HERO_ROWS[ROW_DASH][1]}, lambda row: ""),
        },
        p2Refreshes0=3,
        p2Refreshes=3,
        p2Panel=0,
        slots=SLOTS,
        cols=CARD_COLS,
        cardRows=CARD_ROWS,
    )


def ok_rows() -> BankSection:
    cost = hero_cost(ROW_ARMOR, 1)
    return tagged(
        {
            "t0": State(minerals=ROOMY, vespene=ROOMY, level=5).row(),
            "after": State(ranks={ROW_ARMOR: 1}, minerals=ROOMY - cost, vespene=ROOMY - cost, level=5, buys=1).row(),
            "p2": State().row(),
        },
        bought=True,
    )


def refuse_rows() -> BankSection:
    cost = hero_cost(ROW_ARMOR, 1)
    top = HERO_ROWS[ROW_ARMOR][1]

    def no(code: int, have: State = ROOMY_STATE) -> BankSection:
        return {"Bought": False, "Check": code, **replaced(have, last=code).row()}

    return tagged(
        {
            "level": no(LEVEL),
            "minerals": no(POOR, State(minerals=cost - 1, vespene=ROOMY)),
            "vespene": no(POOR, State(minerals=ROOMY, vespene=cost - 1)),
            "noRow": no(NO_ROW),
            "noRowLow": no(NO_ROW),
            "noSeat": no(NO_PLAYER),
            "noSeatHigh": no(NO_PLAYER),
            "rank2": State(ranks={ROW_ARMOR: 2}, minerals=ROOMY - 2 * cost, vespene=ROOMY - 2 * cost).row(),
            "max": no(MAX, State(ranks={ROW_ARMOR: top}, minerals=RICH, vespene=RICH)),
        },
        cost=cost,
        rank2Bought=True,
    )


def order_rows() -> BankSection:
    top = HERO_ROWS[ROW_AMMO][1]
    rows: BankData = {"b0": State(minerals=RICH, vespene=RICH, level=5).row()}
    spent = 0
    for rank in range(1, top + 1):
        spent += hero_cost(ROW_AMMO, rank)
        rows[f"b{rank}"] = {
            "Bought": True,
            **State(ranks={ROW_AMMO: rank}, minerals=RICH - spent, vespene=RICH - spent, level=5, buys=rank).row(),
        }
    last = State(ranks={ROW_AMMO: top}, minerals=RICH - spent, vespene=RICH - spent, level=5, last=MAX, buys=top)
    rows[f"b{top + 1}"] = {"Bought": False, **last.row()}
    return tagged(rows)


class CostTableTests(SectionCase):
    section = "cost_table"

    def check(self, checks: Checks) -> None:
        buy.check_cost_table(checks)

    def rows(self) -> BankSection:
        return cost_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(50)

    def test_the_operators_total(self) -> None:
        total = sum(hero_cost(row, rank) for row, entry in enumerate(HERO_ROWS) for rank in range(1, entry[1] + 1))
        self.assertEqual(total, ALL_HERO_COST)

    def test_ammunition_has_21_ranks_on_its_own_curve(self) -> None:
        # Operator 2026-12-09: 21 ranks, round(100 x 1.25^(r - 1)).
        self.assertEqual(HERO_ROWS[ROW_AMMO][1], AMMO_RANKS)
        self.assertEqual([hero_cost(ROW_AMMO, rank) for rank in range(1, AMMO_RANKS + 1)], AMMO_COSTS)
        self.assertEqual(sum(AMMO_COSTS), AMMO_TOTAL)
        # Negative: the other rows at the same open level keep the formula.
        self.assertEqual(hero_cost(ROW_ARMOR, 1), 500)
        # Negative: the old 7 ranks of 300 to 32000 fail.
        self.assertIn("minerals4", self.fails(minerals4="300 1000 2000 4000 8000 16000 32000 "))
        self.assertIn("ranks4", self.fails(ranks4=7))

    def test_the_map_has_the_same_ammunition_costs(self) -> None:
        app = Path(__file__).resolve().parents[4] / "src" / "SCOBA.SC2Map" / "scripts" / "app"
        table = galaxy_source.read(app / "systems" / "upgrades" / "table.galaxy")
        body = table.split("void gf_UpgAmmoCosts (int lp_row) {", 1)[1].split("\n}\n", 1)[0]
        got = [(int(rank), int(cost)) for rank, cost in AMMO_COST_RE.findall(body)]
        self.assertEqual(got, list(enumerate(AMMO_COSTS, start=1)))
        self.assertIn("gv_upgRowCostKind[lp_row] = c_UPG_COST_DATA;", body)
        self.assertIn('gf_UpgHeroRow("Ammunition", ', table)
        self.assertIn(f'.dds", {AMMO_RANKS}, 5), c_UPG_TECH_AMMO);\n    gf_UpgAmmoCosts(c_UPG_AMMUNITION);', table)
        # Negative: the old rank 1 exception is gone.
        core = galaxy_source.read(app / "core" / "upgrades.galaxy")
        buy_text = galaxy_source.read(app / "systems" / "upgrades" / "buy.galaxy")
        self.assertNotIn("c_UPG_AMMO_FIRST_COST", core + buy_text)
        self.assertGreaterEqual(int(galaxy_source.constant(core, "int", "c_UPG_RANKS")), AMMO_RANKS + 1)

    def test_a_cost_that_does_not_double_fails(self) -> None:
        got = self.fails(minerals2="500 1000 1500 2000 2500 3000 3500 ")
        self.assertIn("minerals2", got)
        self.assertIn("every hero rank together", got)

    def test_gas_that_differs_from_minerals_fails(self) -> None:
        self.assertEqual(self.fails(vespene0="0 0 0 "), ["vespene0"])

    def test_a_wrong_open_level_fails(self) -> None:
        self.assertIn("level8", self.fails(level8=20))

    def test_a_row_with_another_upgrade_fails(self) -> None:
        self.assertIn("tech0", self.fails(tech0="SCOBAUpgArmor"))

    def test_a_cost_for_no_rank_fails(self) -> None:
        self.assertEqual(self.fails(rank0Cost=150), ["rank0Cost"])
        self.assertEqual(self.fails(noRowCost=100), ["noRowCost"])


class PanelRowsTests(SectionCase):
    section = "panel_rows"

    def check(self, checks: Checks) -> None:
        buy.check_panel_rows(checks)

    def rows(self) -> BankSection:
        return panel_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(400)

    def test_the_card_is_a_command_card(self) -> None:
        self.assertEqual((CARD_COLS, CARD_ROWS, SLOTS), (5, 3, 15))
        self.assertEqual(self.fails(cols=1), ["cols"])
        self.assertEqual(self.fails(slots=10), ["slots"])

    def test_no_reason_below_the_level_fails(self) -> None:
        text = text_of(panel_rows(), "lowText0").rsplit("|", 1)[0] + "|"
        got = self.fails(lowText0=text)
        self.assertIn("low cell 0 reason", got)

    def test_one_cost_number_fails(self) -> None:
        self.assertEqual(self.fails(openText2="0/7|<img/> 500|"), ["open cell 2 cost"])

    def test_a_cost_at_the_last_rank_fails(self) -> None:
        text = f"3/3|{cost_line(1)}|{WHY_MAX}"
        self.assertIn("bought cell 1 no cost at the last rank", self.fails(boughtText1=text))

    def test_a_rank_number_that_does_not_follow_fails(self) -> None:
        self.assertIn("bought cell 2 rank number", self.fails(boughtText2=panel_rows()["openText2"]))

    def test_the_old_rank_text_fails(self) -> None:
        # The text row of before: "0 / 7".
        text = text_of(panel_rows(), "openText2").replace("0/7", "0 / 7")
        self.assertEqual(self.fails(openText2=text), ["open cell 2 rank number"])

    def test_a_cell_shown_past_the_upgrades_fails(self) -> None:
        # Negative: the tenth cell has no upgrade.
        self.assertEqual(self.fails(lowShown9=1), ["lowShown9"])
        self.assertEqual(self.fails(lowIconShown14=1), ["lowIconShown14"])
        self.assertEqual(self.fails(lowNumShown9=1), ["lowNumShown9"])

    def test_a_hidden_upgrade_fails(self) -> None:
        self.assertEqual(self.fails(openShown8=0), ["openShown8"])

    def test_a_button_with_no_icon_fails(self) -> None:
        self.assertEqual(self.fails(openIconShown3=0), ["openIconShown3"])
        self.assertEqual(self.fails(openIcon3=""), ["open cell 3 draws its upgrade's icon"])

    def test_a_cell_with_another_upgrades_icon_fails(self) -> None:
        other = panel_rows()["openIcon4"]
        self.assertEqual(self.fails(openIcon3=other), ["open cell 3 draws its upgrade's icon"])

    def test_no_rank_number_fails(self) -> None:
        self.assertEqual(self.fails(openNumShown0=0), ["openNumShown0"])

    def test_a_closed_upgrade_in_colour_fails(self) -> None:
        # Below the level, too poor, every rank bought: gray.
        self.assertEqual(self.fails(lowGray0=0), ["lowGray0"])
        self.assertEqual(self.fails(poorGray5=0), ["poorGray5"])
        self.assertEqual(self.fails(boughtGray1=0), ["boughtGray1"])

    def test_an_open_upgrade_in_gray_fails(self) -> None:
        self.assertEqual(self.fails(openGray0=1), ["openGray0"])
        self.assertEqual(self.fails(boughtGray2=1), ["boughtGray2"])

    def test_a_hover_without_the_ranks_fails(self) -> None:
        tip = text_of(panel_rows(), "boughtTip2").replace("Rank 1 of 7", "Rank 0 of 7")
        self.assertEqual(self.fails(boughtTip2=tip), ["bought cell 2 hover ranks"])

    def test_a_hover_without_the_cost_fails(self) -> None:
        self.assertEqual(self.fails(openTip2="Rank 0 of 7"), ["open cell 2 hover cost"])

    def test_a_hover_with_a_cost_at_the_last_rank_fails(self) -> None:
        tip = hover(3, 3, cost_line(1), WHY_MAX)
        self.assertEqual(self.fails(boughtTip1=tip), ["bought cell 1 hover cost"])

    def test_a_hover_without_the_reason_fails(self) -> None:
        self.assertEqual(self.fails(lowTip0=hover(0, 3, cost_line(hero_cost(0, 1)), "")), ["low cell 0 hover reason"])

    def test_a_hover_with_a_reason_on_an_open_upgrade_fails(self) -> None:
        tip = hover(0, 3, cost_line(hero_cost(0, 1)), WHY_POOR)
        self.assertEqual(self.fails(openTip0=tip), ["open cell 0 hover reason"])

    def test_a_hover_that_does_not_say_what_the_rank_does_fails(self) -> None:
        self.assertIn("open cell 6 hover says what the rank does", self.fails(openEffect6=""))

    def test_a_hover_without_the_current_value_fails(self) -> None:
        tip = "What rank 1 does<n/>Next rank: 1 up"
        self.assertEqual(self.fails(openEffect0=tip), ["open cell 0 hover current value"])

    def test_a_hover_with_a_current_value_at_rank_0_fails(self) -> None:
        tip = "What rank 1 does<n/>Current: 1 up<n/>Next rank: 1 up"
        self.assertEqual(self.fails(openEffect0=tip), ["open cell 0 hover current value"])

    def test_a_hover_without_the_next_value_fails(self) -> None:
        self.assertEqual(
            self.fails(openEffect0="What rank 1 does<n/>Current: None"),
            ["open cell 0 hover next value only below the last rank"],
        )

    def test_the_other_players_panel_refreshed_fails(self) -> None:
        self.assertEqual(self.fails(p2Refreshes=4), ["p2Refreshes"])


class BuyOkTests(SectionCase):
    section = "buy_ok"

    def check(self, checks: Checks) -> None:
        buy.check_buy_ok(checks)

    def rows(self) -> BankSection:
        return ok_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(15)

    def test_a_buy_the_engine_does_not_have_fails(self) -> None:
        self.assertEqual(self.fails(afterTechArmor=0), ["afterTechArmor"])

    def test_a_buy_for_free_fails(self) -> None:
        self.assertEqual(self.fails(afterMinerals=ROOMY), ["afterMinerals"])

    def test_another_upgrade_given_fails(self) -> None:
        self.assertEqual(self.fails(afterTechAmmo=1), ["afterTechAmmo"])

    def test_the_other_player_changed_fails(self) -> None:
        self.assertEqual(self.fails(p2TechArmor=1), ["p2TechArmor"])
        self.assertEqual(self.fails(p2Minerals=0), ["p2Minerals"])


class BuyRefuseTests(SectionCase):
    section = "buy_refuse"

    def check(self, checks: Checks) -> None:
        buy.check_buy_refuse(checks)

    def rows(self) -> BankSection:
        return refuse_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(50)

    def test_a_buy_below_the_level_fails(self) -> None:
        self.assertIn("levelBought", self.fails(levelBought=True))

    def test_a_buy_one_mineral_short_fails(self) -> None:
        self.assertIn("mineralsRanks", self.fails(mineralsRanks=refuse_rows()["rank2Ranks"]))

    def test_a_refused_buy_that_takes_gas_fails(self) -> None:
        self.assertEqual(self.fails(vespeneVespene=0), ["vespeneVespene"])

    def test_no_seat_given_the_level_reason_fails(self) -> None:
        self.assertEqual(self.fails(noSeatCheck=LEVEL), ["noSeatCheck"])

    def test_rank_two_needing_the_level_fails(self) -> None:
        self.assertIn("rank2Bought", self.fails(rank2Bought=False))

    def test_a_buy_past_the_last_rank_fails(self) -> None:
        self.assertEqual(self.fails(maxMinerals=RICH - 1), ["maxMinerals"])


class BuyOrderTests(SectionCase):
    section = "buy_order"

    def check(self, checks: Checks) -> None:
        buy.check_buy_order(checks)

    def rows(self) -> BankSection:
        return order_rows()

    def test_correct_rows_pass(self) -> None:
        self.passes(45)

    def test_a_cost_taken_twice_fails(self) -> None:
        self.assertIn("b3Minerals", self.fails(b3Minerals=0))

    def test_an_engine_level_behind_the_rank_fails(self) -> None:
        self.assertEqual(self.fails(b7TechAmmo=6), ["b7TechAmmo"])

    def test_a_buy_past_the_last_rank_fails(self) -> None:
        past = HERO_ROWS[ROW_AMMO][1] + 1
        self.assertEqual(self.fails(**{f"b{past}Bought": True}), [f"b{past}Bought"])
        self.assertEqual(self.fails(**{f"b{past}TechAmmo": past}), [f"b{past}TechAmmo"])

    def test_a_two_digit_rank_read_as_digits_fails(self) -> None:
        # The rank list is "." separated: rank 12 must not read as 1 and 2.
        wrong = "".join(str(r) for r in (0, 0, 0, 0, 12, 0, 0, 0, 0))
        self.assertEqual(self.fails(b12Ranks=wrong), ["b12Ranks"])


class BuyGroupTests(unittest.TestCase):
    def test_group_runs_every_scenario(self) -> None:
        data = {
            "cost_table": cost_rows(),
            "panel_rows": panel_rows(),
            "buy_ok": ok_rows(),
            "buy_refuse": refuse_rows(),
            "buy_order": order_rows(),
        }
        checks = run(buy.check_buy, data)
        self.assertEqual(failed(checks), [])
        self.assertEqual({row.section for row in checks.results}, set(data))


if __name__ == "__main__":
    unittest.main()
