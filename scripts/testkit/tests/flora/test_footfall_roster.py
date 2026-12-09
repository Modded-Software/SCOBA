"""Footfalls for every ground unit above 2 supply or scaled above 2x stock
(operator 2026-12-08): the roster, the size rule, the generated stomp rows,
the contact rule and the bone survey."""

from __future__ import annotations

import re
import unittest
import xml.etree.ElementTree as ET

from footfall import bones, m3_footfalls, roster, stomp
from footfall.bones import BoneWalk
from footfall.fx import FOOTFALL_UNITS, LARGE, MEDIUM, SMALL, FootfallUnit
from footfall.roster import Walker
from mapgen.unitscale import config
from mapgen.unitscale.entries import Plan
from project_root import project_root
from skillsheet.stack import Stack

APP = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app"
ROSTER_UNITS = 28  # 19 of the ladder, 9 added by scale patches (operator 2026-12-09)
STOMP_ROWS = 13


def unit(name: str) -> FootfallUnit:
    return next(spec for spec in FOOTFALL_UNITS if spec.unit == name)


def without(name: str) -> tuple[FootfallUnit, ...]:
    return tuple(spec for spec in FOOTFALL_UNITS if spec.unit != name)


def actors(*entries: str) -> Stack:
    return Stack([ET.fromstring("<Catalog>" + "".join(entries) + "</Catalog>")], "CActor")


def actor(name: str, scale: str | None = None) -> str:
    inner = "" if scale is None else f'<Scale value="{scale}"/>'
    return f'<CActorUnit id="{name}">{inner}</CActorUnit>'


class SizeRuleTest(unittest.TestCase):
    def test_three_to_five_medium_six_and_up_large(self) -> None:
        self.assertIs(roster.size_for(3), MEDIUM)
        self.assertIs(roster.size_for(5), MEDIUM)
        self.assertIs(roster.size_for(6), LARGE)
        self.assertIs(roster.size_for(8), LARGE)

    def test_two_and_below_get_none(self) -> None:
        # "More than 2": a 2 supply unit is outside the supply clause.
        for supply in (0, 0.5, 1, 2):
            self.assertIsNone(roster.size_for(supply))

    def test_a_unit_in_by_its_scale_alone_is_small(self) -> None:
        for supply, scale in ((2, 2.5), (2, 3), (0, 8)):
            walker = Walker(supply=supply, scale=scale)
            self.assertTrue(walker.in_rule)
            self.assertIs(roster.size_of(walker), SMALL)

    def test_the_supply_gives_the_size_whatever_the_scale(self) -> None:
        self.assertIs(roster.size_of(Walker(supply=3, scale=1)), MEDIUM)
        self.assertIs(roster.size_of(Walker(supply=3, scale=3)), MEDIUM)
        self.assertIs(roster.size_of(Walker(supply=6, scale=6)), LARGE)

    def test_neither_clause_gives_none(self) -> None:
        # Negative: "> 2" on both; exactly 2 supply at exactly x2 is outside (the Roach).
        for supply, scale in ((2, 2), (2, 1), (0, 1), (0.5, 1.25)):
            walker = Walker(supply=supply, scale=scale)
            self.assertFalse(walker.in_rule)
            self.assertIsNone(roster.size_of(walker))

    def test_the_goliath_is_in_by_its_patch_the_queen_by_scale(self) -> None:
        # The Goliath was kept by name; since its scale patch (operator 2026-12-09) the rule takes it.
        self.assertEqual(roster.KEPT, {})
        self.assertEqual(roster.read()["Goliath"], Walker(supply=3.0, scale=2.15))
        self.assertEqual(roster.read()["Queen"], Walker(supply=2.0, scale=2.5))


class ScaleTest(unittest.TestCase):
    def test_the_plans_scale_over_the_stock_one(self) -> None:
        stock = actors(actor("Viking"), actor("Wide", "0.85,0.85,0.85"))
        self.assertEqual(roster.scale_of("Viking", stock, stock, {"Viking": 3.0}), 3.0)
        self.assertEqual(roster.scale_of("Wide", stock, stock, {"Wide": 1.7}), 2.0)  # not above 2 by rounding

    def test_an_actor_the_plan_leaves_alone_reads_the_map_source(self) -> None:
        stock = actors(actor("Hand"), actor("Stock", "1.5"))
        source = actors(actor("Hand", "2.5,2.5,2.5"), actor("Stock", "1.5"))
        self.assertEqual(roster.scale_of("Hand", stock, source, {}), 2.5)
        self.assertEqual(roster.scale_of("Stock", stock, source, {}), 1.0)  # negative: not scaled

    def test_a_unit_without_an_actor_is_not_scaled(self) -> None:
        self.assertEqual(roster.scale_of(None, actors(), actors(), {"Viking": 3.0}), 1.0)

    def test_the_committed_plan(self) -> None:
        planned = roster.plan_scales(Plan.model_validate_json(config.PLAN.read_text(encoding="utf-8")))
        self.assertEqual(planned["VikingAssault"], 3.0)  # its patched look (unit_patches.toml)
        self.assertEqual(planned["Queen"], 2.5)
        for stock in ("Broodling", "LocustMP", "LocustMPFlying"):  # negative: back at stock (operator 2026-12-08)
            self.assertNotIn(stock, planned)


class RosterTest(unittest.TestCase):
    def test_the_committed_roster(self) -> None:
        units = roster.read()
        self.assertEqual(len(units), ROSTER_UNITS)
        self.assertEqual(units["Thor"], Walker(supply=6.0, scale=6.0))
        self.assertEqual(units["Ravager"].supply, 3.0)
        self.assertEqual(units["VikingAssault"], Walker(supply=2.0, scale=3.0))  # look x3, its patch
        self.assertEqual(units["HERC"], Walker(supply=3.0, scale=1.0))  # in by supply alone
        self.assertTrue(all(walker.in_rule for walker in units.values()))
        for small in ("Marine", "Roach", "Hydralisk", "Zergling"):  # negative: neither clause
            self.assertNotIn(small, units)
        for stock in ("Broodling", "LocustMP"):  # negative: no supply, not scaled
            self.assertNotIn(stock, units)
        for air in ("Battlecruiser", "BroodLord", "VikingFighter"):  # negative: air units, whatever their scale
            self.assertNotIn(air, units)
        # The walkers a scale patch adds (operator 2026-12-09), with their morph forms.
        self.assertEqual(units["Predator"], Walker(supply=3.0, scale=0.8))  # in by supply
        self.assertEqual(units["Mitosaurus"], Walker(supply=0.0, scale=2.5))  # in by scale
        self.assertEqual(units["InfestedSiegeBreakerSieged"].supply, 3.0)
        for patched_small in ("Marine", "Marauder", "Kraith", "RoachCorpser"):  # negative: x2 or less, 2 supply or less
            self.assertNotIn(patched_small, units)

    def test_every_unit_has_a_row_or_an_exclusion(self) -> None:
        self.assertEqual(roster.problems(roster.read()), [])

    def test_wanted_sizes(self) -> None:
        want = roster.wanted(roster.read())
        self.assertEqual({u for u, size in want.items() if size is LARGE}, {"Thor", "ThorAP", "Ultralisk"})
        # The Viking by its footfall patch. Not the Predator: excluded (no stomp, operator 2026-12-09).
        medium = {"Goliath", "Ravager", "LurkerMP", "SwarmHostMP", "VikingAssault"}
        self.assertEqual({u for u, size in want.items() if size is MEDIUM}, medium)
        small = {"Queen", "Mitosaurus", "MitosaurusB", "MitosaurusC", "Brakk"}
        self.assertEqual({u for u, size in want.items() if size is SMALL}, small)

    def test_the_patched_walkers_without_a_row_say_why(self) -> None:
        self.assertEqual(roster.EXCLUDED["InfestedSiegeBreaker"], roster.NO_FEET)
        self.assertEqual(roster.EXCLUDED["InfestedSiegeBreakerSieged"], roster.NO_WALK)
        self.assertNotIn("Brakk", roster.EXCLUDED)  # its .m3a walk clip is read (FootfallUnit.anims)
        for unit in ("HybridUltraliskShackled", "InfestedSiegeBreaker", "Predator"):
            self.assertNotIn(unit, roster.played(FOOTFALL_UNITS))
        # Negative: the Predator is in by its 3 supply but has no stomp (operator 2026-12-09).
        self.assertIn("no stomp", roster.EXCLUDED["Predator"])

    def test_units_without_feet_are_excluded_with_a_reason(self) -> None:
        for tracked in ("SiegeTank", "Cyclone"):
            self.assertEqual(roster.EXCLUDED[tracked], roster.NO_FEET)
        self.assertNotIn("SiegeTank", roster.played(FOOTFALL_UNITS))  # negative: no row
        self.assertTrue(all(roster.EXCLUDED.values()))

    def test_forms_that_do_not_walk_are_excluded(self) -> None:
        for still in ("QueenBurrowed", "LurkerMPEgg", "RavagerCocoon"):  # in by scale alone
            self.assertEqual(roster.EXCLUDED[still], roster.NO_WALK)
            self.assertNotIn(still, roster.played(FOOTFALL_UNITS))

    def test_a_new_unit_above_the_rule_is_a_problem(self) -> None:
        units = {**roster.read(), "Stomper": Walker(supply=4.0, scale=1.0)}
        self.assertEqual(roster.problems(units), ["Stomper: no footfall row and no exclusion (wants Medium)"])
        scaled = {**roster.read(), "Strider": Walker(supply=2.0, scale=3.0)}
        self.assertEqual(roster.problems(scaled), ["Strider: no footfall row and no exclusion (wants Small)"])

    def test_a_missing_row_is_a_problem(self) -> None:
        self.assertEqual(
            roster.problems(roster.read(), without("Ultralisk")),
            ["Ultralisk: no footfall row and no exclusion (wants Large)"],
        )
        # The Thor row answers both of its unit types.
        missing = roster.problems(roster.read(), without("Thor"))
        self.assertEqual([line.split(":")[0] for line in missing], ["Thor", "ThorAP"])

    def test_a_row_of_the_wrong_size_is_a_problem(self) -> None:
        rows = (*without("Thor"), unit("Thor").model_copy(update={"size": MEDIUM}))
        got = roster.problems(roster.read(), rows)
        want = [f"{kind}: row size Medium, the rule says Large" for kind in ("Thor", "ThorAP")]
        self.assertEqual(got, want)
        # A unit in by its scale takes the small set, not the size of its scale.
        rows = (*without("Queen"), unit("Queen").model_copy(update={"size": MEDIUM}))
        self.assertEqual(roster.problems(roster.read(), rows), ["Queen: row size Medium, the rule says Small"])
        # Its patch wins: a Viking row back at the rule's small size is a problem.
        rows = (*without("VikingAssault"), unit("VikingAssault").model_copy(update={"size": SMALL}))
        self.assertEqual(roster.problems(roster.read(), rows), ["VikingAssault: row size Small, the rule says Medium"])

    def test_a_row_outside_the_rule_is_a_problem(self) -> None:
        rows = (*FOOTFALL_UNITS, unit("Goliath").model_copy(update={"unit": "Marine"}))
        self.assertEqual(roster.problems(roster.read(), rows), ["Marine: a footfall row, but the rule gives it none"])

    def test_an_excluded_unit_with_a_row_is_a_problem(self) -> None:
        rows = (*FOOTFALL_UNITS, unit("Goliath").model_copy(update={"unit": "SiegeTank"}))
        got = roster.problems(roster.read(), rows)
        self.assertIn("SiegeTank: excluded and has a row", got)

    def test_a_stale_exclusion_is_a_problem(self) -> None:
        units = {u: s for u, s in roster.read().items() if u != "Cyclone"}
        self.assertEqual(roster.problems(units), ["Cyclone: excluded, but not in the roster"])


class StompRowsTest(unittest.TestCase):
    def test_one_row_per_unit_type_with_effects_crush_and_shake(self) -> None:
        rows = stomp.rows()
        self.assertEqual(len(rows), STOMP_ROWS)
        names = [re.match(r'gf_StompConfig\("(\w+)", true, [\d.]+, [\d.]+, true\);', row) for row in rows]
        self.assertTrue(all(names))
        got = {m.group(1) for m in names if m}
        self.assertEqual(got, set(roster.wanted(roster.read())))

    def test_the_committed_file_is_the_tables(self) -> None:
        self.assertTrue(stomp.fresh())
        self.assertEqual(stomp.ROWS.read_text(encoding="utf-8"), stomp.text())

    def test_goliath_and_queen_keep_their_values_large_reaches_further(self) -> None:
        rows = stomp.rows()
        self.assertIn('gf_StompConfig("Goliath", true, 2.5, 1.0, true);', rows)
        self.assertIn('gf_StompConfig("Queen", true, 2.5, 1.0, true);', rows)
        self.assertGreater(stomp.STOMPS[LARGE.name].crush_reach, stomp.STOMPS[MEDIUM.name].crush_reach)

    def test_the_rows_fit_the_script_table(self) -> None:
        source = (APP / "systems" / "stomp.galaxy").read_text(encoding="utf-8")
        self.assertIn(f"const int c_STOMP_TYPES = {stomp.STOMP_TYPES};", source)
        self.assertLessEqual(len(stomp.rows()), stomp.STOMP_TYPES)
        many = tuple(unit("Goliath").model_copy(update={"unit": f"U{i}"}) for i in range(stomp.STOMP_TYPES + 1))
        with self.assertRaises(stomp.TooManyRows):
            stomp.rows(many)

    def test_the_script_loads_the_generated_rows(self) -> None:
        source = (APP / "systems" / "stomp.galaxy").read_text(encoding="utf-8")
        self.assertIn("void gf_StompRows ();", source)
        self.assertRegex(source, r"void gf_StompDefaults \(\) \{\s+gf_StompRows\(\);\s+\}")
        main = (APP / "main.galaxy").read_text(encoding="utf-8")
        system, rows = 'include "scripts/app/systems/stomp"', 'include "scripts/app/data/stomp_rows"'
        self.assertLess(main.index(system), main.index(rows))
        self.assertIn("gf_StompDefaults();", main)

    def test_one_row_is_searched_per_tick(self) -> None:
        source = (APP / "systems" / "quake.galaxy").read_text(encoding="utf-8")
        self.assertEqual(source.count("gf_QuakeRegisterType(gv_quakeScanRow);"), 1)
        self.assertEqual(len(re.findall(r"gf_QuakeRegisterType ?\(", source)), 2)  # its definition and the one call


def heights(values: list[float]) -> list[tuple[int, float]]:
    return [(10 * k, value) for k, value in enumerate(values)]


class FallsTest(unittest.TestCase):
    def test_one_landing_per_swing(self) -> None:
        self.assertEqual(m3_footfalls.falls(heights([1.0, 0.6, 0.1, 0.0, 0.1, 0.6, 1.0, 1.0])), [2])

    def test_a_dip_near_the_ground_is_not_a_second_landing(self) -> None:
        # The Ravager's centre feet: down, a small lift, down again. One step.
        self.assertEqual(m3_footfalls.falls(heights([1.0, 0.1, 0.3, 0.1, 0.0, 0.6, 1.0])), [1])

    def test_two_swings_two_landings(self) -> None:
        self.assertEqual(m3_footfalls.falls(heights([1.0, 0.0, 1.0, 0.1, 0.9, 0.9])), [1, 3])

    def test_the_clip_loops(self) -> None:
        # The foot is up at the end of the clip and lands on its first sample.
        self.assertEqual(m3_footfalls.falls(heights([0.0, 0.1, 0.6, 1.0, 1.0])), [0])

    def test_a_bone_that_never_moves_never_lands(self) -> None:
        self.assertEqual(m3_footfalls.falls(heights([0.5, 0.5, 0.5])), [])


def walk(name: str, swing: float, low: float = 0.0, lands: int = 1, parent: str = "") -> BoneWalk:
    landed = tuple((100 * k, 0.5, 0.0) for k in range(lands))
    return BoneWalk(name=name, parent=parent, x=0.5, y=0.0, low=low, swing=swing, lands=landed)


class BoneSurveyTest(unittest.TestCase):
    def test_stepping_bones_land_and_swing_lowest_first(self) -> None:
        found = bones.stepping([walk("Head", 1.0, low=2.0), walk("Foot", 0.8, low=0.1), walk("Toe", 0.9, low=0.0)])
        self.assertEqual([b.name for b in found], ["Toe", "Foot", "Head"])

    def test_negative_cases(self) -> None:
        still = walk("Spine", 1.0, lands=0)  # never lands
        small = walk("Wobble", 0.1)  # swings less than a quarter of the widest
        point = walk("Ref_Hardpoint 19", 1.0)  # an attach point bone
        self.assertEqual([b.name for b in bones.stepping([still, small, point, walk("Foot", 1.0)])], ["Foot"])
        self.assertEqual(bones.stepping([]), [])

    def test_the_report_marks_the_rows_feet_and_names_a_missing_one(self) -> None:
        rows = bones.report([walk("Foot", 1.0), walk("Wobble", 0.1)], ("Wobble", "Gone"), every=False)
        self.assertEqual([row[:8].strip() for row in rows], ["Foot", "* Wobble", "! Gone:"])
        every = bones.report([walk("Foot", 1.0), walk("Wobble", 0.1)], (), every=True)
        self.assertEqual(len(every), 2)


def foot_spots() -> list[tuple[float, ...]]:
    """One foot through a 1 s clip, a place every 10 ms: 0.5 s in the air
    (samples 90 to 39: up to 1 and down, forward from -1 to 1), then 0.5 s on
    the ground (samples 40 to 89: back from 1 to -1)."""
    spots: list[tuple[float, ...]] = [(0.5, 0.0, 0.0)] * 100
    for s in range(50):
        spots[(90 + s) % 100] = (0.5, -1.0 + 0.04 * s, 1.0 - abs(s - 25) / 25)
        spots[40 + s] = (0.5, 1.0 - 0.04 * s, 0.0)
    return spots


class ContactTest(unittest.TestCase):
    """The three measures of a landing (make measure-foot-bones ARGS="--unit X --contacts")."""

    def test_the_band_time_is_before_the_foot_is_down(self) -> None:
        ((band, share, bottom, planted),) = bones.contact_times(foot_spots())
        # The event time now: 20 % of the swing above the ground, 50 ms early.
        self.assertEqual(band, 350)
        self.assertAlmostEqual(share, 0.2)
        self.assertEqual(bottom, 400)
        # Moving back at the stance speed one sample after it touches.
        self.assertEqual(planted, 410)

    def test_a_bone_that_never_moves_has_no_contact(self) -> None:
        # Negative.
        self.assertEqual(bones.contact_times([(0.5, 0.0, 0.3)] * 100), [])

    def test_the_difference_goes_through_the_loop(self) -> None:
        late = bones.Contact(bone="Foot", clip=800, band=780, share=0.16, bottom=0, planted=None)
        self.assertEqual(late.after(late.bottom), 20)
        self.assertIn("ground=0ms (+20)", bones.contact_line(late))
        self.assertIn("planted=never", bones.contact_line(late))


if __name__ == "__main__":
    unittest.main()
