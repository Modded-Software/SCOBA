"""Ring and solid checks of the crushtest profile (testkit/profiles/crushtest_sway.py)."""

from __future__ import annotations

import unittest

from testkit.bank import BankData, BankValue
from testkit.checks import Checks
from testkit.profiles import crushtest_sway as sway


def ring_bank(**over: int) -> BankData:
    section: dict[str, BankValue] = {"stepFalls": 6, "swayKicks": 6, "swayPosed": 40, "swayFull": 0}
    section.update({"swayLiveWalking": 3, "swayLiveAfter": 1, "swayLiveFree": 0})  # 1: held by a map hero
    section.update(over)
    return {"goliath": section}


def ring_failed(data: BankData, crushes: bool = True) -> list[str]:
    checks = Checks(data)
    sway.check_rings(checks, "goliath", crushes)
    return [r.key for r in checks.results if r.status == "FAIL"]


def solid_text(fx: float, fy: float) -> str:
    return f"[1] CActorDoodad[ZerusTree]  B[P 10.00 20.00 9.50 R.F {fx:.3f} {fy:.3f} 0.000]"


def solid_failed(texts: list[str], yaw: float = 90.0, plant: str | None = None) -> list[str]:
    """Six solids with `texts`; the two plant controls right unless `plant` names their text."""
    section: dict[str, BankValue] = {"count": 6}
    keys = [f"s{k}" for k in range(6)] + ["p0", "p1"]
    good = solid_text(1.0, 0.0)
    for key, text in zip(keys, [*texts, plant or good, plant or good], strict=True):
        section[f"{key}Text"], section[f"{key}Yaw"], section[f"{key}Found"] = text, yaw, True
    checks = Checks({"solid": section})
    sway.check_solids(checks)
    return [r.key for r in checks.results if r.status == "FAIL"]


class RingTest(unittest.TestCase):
    def test_a_crusher_with_kicks_and_poses_passes(self) -> None:
        self.assertEqual(ring_failed(ring_bank()), [])

    def test_a_leaned_doodad_after_the_walker_fails(self) -> None:
        self.assertEqual(ring_failed(ring_bank(swayLiveFree=2)), ["swayLiveFree"])

    def test_full_slots_fail(self) -> None:
        self.assertEqual(ring_failed(ring_bank(swayFull=1)), ["swayFull"])

    def test_a_kick_missing_for_a_footfall_fails(self) -> None:
        self.assertEqual(ring_failed(ring_bank(swayKicks=5)), ["swayKicks"])

    def test_a_crusher_without_footfalls_fails(self) -> None:
        self.assertIn("stepFalls", ring_failed(ring_bank(stepFalls=0, swayKicks=0)))

    def test_a_marine_that_posed_fails(self) -> None:
        quiet = ring_bank(stepFalls=0, swayKicks=0, swayPosed=0)
        self.assertEqual(ring_failed(quiet, crushes=False), [])
        self.assertEqual(ring_failed(ring_bank(stepFalls=0, swayKicks=0), crushes=False), ["swayPosed"])


def hero_failed(**over: BankValue) -> list[str]:
    section: dict[str, BankValue] = {"heroRings": 90, "stepFalls": 0, "swayKicks": 0, "swayPosed": 30}
    section.update({"swayFull": 0, "swayLiveAfter": 0, "swayLiveFree": 0, "heroShakes": 5, "heroShakePeak": 0.75})
    for k in range(2):
        section[f"t{k}Pose"], section[f"t{k}Lean"] = k, 4.0
    section["t2Pose"] = -1  # the far target: out of reach
    section.update(over)
    checks = Checks({"hero": section})
    sway.check_hero_ring(checks, "hero", 3)
    return [r.key for r in checks.results if r.status == "FAIL"]


class HeroRingTest(unittest.TestCase):
    def test_plants_leaning_under_the_hero_pass(self) -> None:
        self.assertEqual(hero_failed(), [])

    def test_negative_cases(self) -> None:
        self.assertEqual(hero_failed(heroRings=0), ["heroRings"])  # the ring never ran
        self.assertEqual(hero_failed(t1Pose=-1), ["t1Pose"])  # a plant not posed
        self.assertEqual(hero_failed(t1Lean=3.0), ["t1 leans away from the hero"])  # the old, too small bend
        self.assertEqual(hero_failed(t0Lean=6.0), ["t0 leans away from the hero"])  # the old, too strong bend
        self.assertEqual(hero_failed(t2Pose=4), ["t2Pose"])  # the ring reached too far
        self.assertEqual(hero_failed(heroShakes=1), ["heroShakes"])  # a plant reached did not shake
        self.assertEqual(hero_failed(heroShakePeak=0.0), ["plants shake briefly"])  # no shake
        self.assertEqual(hero_failed(heroShakePeak=1.5), ["plants shake briefly"])  # the old, too hard shake
        self.assertEqual(hero_failed(swayKicks=2), ["swayKicks"])  # the hero stomped
        self.assertEqual(hero_failed(swayLiveFree=1), ["swayLiveFree"])  # no spring-back


class SolidTest(unittest.TestCase):
    def test_forward_at_rotation_minus_90_passes(self) -> None:
        self.assertEqual(solid_failed([solid_text(1.0, 0.0)] * 6, yaw=90.0), [])

    def test_forward_at_the_rotation_fails(self) -> None:
        self.assertEqual(len(solid_failed([solid_text(0.0, 1.0)] * 6, yaw=90.0)), 6)

    def test_a_text_without_forward_fails(self) -> None:
        self.assertEqual(len(solid_failed(["[1] CActorDoodad[ZerusTree]  B[P 10.00 20.00 9.50]"] * 6)), 6)

    def test_a_wrong_plant_control_fails(self) -> None:
        self.assertEqual(len(solid_failed([solid_text(1.0, 0.0)] * 6, plant=solid_text(0.0, 1.0))), 2)

    def test_angle_gap_wraps(self) -> None:
        self.assertAlmostEqual(sway.angle_gap(359.0, 1.0), 2.0)
        self.assertAlmostEqual(sway.angle_gap(-90.0, 270.0), 0.0)


if __name__ == "__main__":
    unittest.main()
