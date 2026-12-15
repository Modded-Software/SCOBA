"""Host tests for the progression profile: the `wol` group's checks and the harness they read."""

from __future__ import annotations

import re
import unittest

from project_root import project_root
from testkit.bank import BankSection, BankValue
from testkit.checks import Checks
from testkit.profiles.progress import progress_wol as wol
from testkit.profiles.progress import spec as progress
from testkit.tests.textmatch import must_search

HARNESS = project_root() / "scripts" / "testkit" / "galaxy" / "progress" / "progress_wol.galaxy"
SKILLS = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "systems" / "progress" / "skills.galaxy"


def section(hero: str, **changes: BankValue) -> BankSection:
    """One hero case as the harness banks it when every skill works."""
    out: BankSection = {
        "weapons": 2,
        "single": 1,
        "made": wol.PICKS,
        "mindIssued": True,
        "implAllyIssued": False,
        "implIssued": True,
    }
    for t, on in (("before", False), ("after", True)):
        out[f"{t}Type"] = hero
        for a in wol.ABILS:
            out[f"{t}{a}Has"] = True
            out[f"{t}{a}On"] = on
        for o in wol.EXCLUDED:
            out[f"{t}{o}Has"] = False
    out.update(
        mind0Energy1000=100000,
        mind1Energy1000=66000,
        implAllyEnergy1000=100300,
        impl0Energy1000=100000,
        impl1Energy1000=45300,
    )
    full: BankSection = {"Alive": True, "Life1000": 200000, "Stun": 0}
    for t in ("mind0E1", "mind0Ally", "mind1Ally", "implAlly"):
        out.update({t + k: v for k, v in full.items()})
    for t in ("mind1E1", "mind1E2"):
        out.update({f"{t}Alive": True, f"{t}Life1000": 120200, f"{t}Stun": 1})
    out.update(implE3Alive=False, implE3Life1000=0, implE3Stun=0, worker1Energy1000=100300, workerAlive=True)
    out.update(changes)
    return out


def run(**changes: BankValue) -> int:
    data = {s: section(hero) for s, hero in wol.HEROES.items()}
    data["wol_kerrigan"].update(changes)
    checks = Checks(data)
    wol.check_wol(checks)
    return checks.failures


class WolChecks(unittest.TestCase):
    def test_pass(self) -> None:
        self.assertEqual(run(), 0)

    def test_missing_fails(self) -> None:
        checks = Checks({})
        wol.check_wol(checks)
        self.assertGreater(checks.failures, 0)

    def test_excluded_skill_fails(self) -> None:
        self.assertEqual(run(afterNovaHas=True), 1)
        self.assertEqual(run(beforeSiphonHas=True), 1)

    def test_skill_on_before_pick_fails(self) -> None:
        self.assertEqual(run(beforeMindOn=True), 1)

    def test_skill_off_after_pick_fails(self) -> None:
        self.assertEqual(run(afterImplOn=False), 1)

    def test_wrong_type_fails(self) -> None:
        self.assertGreater(run(afterType="ToshSCOBA"), 0)

    def test_no_cost_fails(self) -> None:
        self.assertEqual(run(mind1Energy1000=100000), 1)
        self.assertEqual(run(impl1Energy1000=99000), 1)

    def test_ally_hit_fails(self) -> None:
        self.assertEqual(run(mind1AllyLife1000=165000), 1)
        self.assertEqual(run(mind1AllyStun=1), 1)
        self.assertEqual(run(implAllyAlive=False), 1)

    def test_ally_cast_cost_fails(self) -> None:
        self.assertEqual(run(implAllyEnergy1000=25000), 1)

    def test_no_stun_fails(self) -> None:
        self.assertEqual(run(mind1E2Stun=0), 1)

    def test_wrong_damage_fails(self) -> None:
        self.assertEqual(run(mind1E1Life1000=200000), 1)
        self.assertEqual(run(mind1E1Life1000=100000), 1)

    def test_worker_imploded_fails(self) -> None:
        self.assertEqual(run(workerAlive=False), 1)
        self.assertEqual(run(worker1Energy1000=25000), 1)

    def test_hero_not_single_fails(self) -> None:
        self.assertEqual(run(single=0), 1)

    def test_implosion_survivor_fails(self) -> None:
        self.assertEqual(run(implE3Alive=True), 1)

    def test_too_few_picks_fails(self) -> None:
        self.assertEqual(run(made=2), 1)


class WolHarness(unittest.TestCase):
    def test_registered(self) -> None:
        self.assertIn("wol", progress.GROUPS)
        self.assertIs(progress.CHECKS["wol"], wol.check_wol)
        self.assertIn(HARNESS, progress.HARNESS_FILES)

    def test_slots_match_the_skill_table(self) -> None:
        harness = HARNESS.read_text(encoding="utf-8")
        table = SKILLS.read_text(encoding="utf-8")
        rows = re.findall(r'gf_AddAbilitiesButton\("(\w+)"', table)
        mind = int(must_search(r"c_PGW_MIND = (\d+);", harness).group(1))
        impl = int(must_search(r"c_PGW_IMPL = (\d+);", harness).group(1))
        self.assertEqual(rows[mind], "MindBlast")
        self.assertEqual(rows[impl], "Implosion")
        picks = [int(w) for w in must_search(r'c_PGW_PICKS = "([\d ]+)";', harness).group(1).split()]
        self.assertEqual(len(picks), wol.PICKS)
        self.assertIn(mind, picks)
        self.assertEqual(picks[-1], impl)

    def test_mark_life_matches(self) -> None:
        harness = HARNESS.read_text(encoding="utf-8")
        life = float(must_search(r"c_PGW_LIFE = ([\d.]+);", harness).group(1))
        self.assertEqual(life, wol.MARK_LIFE)


if __name__ == "__main__":
    unittest.main()
