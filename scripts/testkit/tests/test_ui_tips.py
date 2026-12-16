"""Host tests for the skill hover text checks of the ui profile (R-UI-6)."""

from __future__ import annotations

import unittest

from testkit.bank import BankData, BankSection
from testkit.checks import Checks
from testkit.profiles import ui


def tips(count: int = ui.SKILLS) -> BankData:
    """The tips section as the harness banks it: every skill costs 50 energy."""
    section: BankSection = {
        "count": count,
        "heroEnergyMax": 100,
        "noneFace": "",
        "emptyFace": "",
        "costNone": "",
        "costEnergy": "Energy: 50",
        "costCooldown": "Cooldown: 10.5 s",
        "costBoth": "Energy: 75   Cooldown: 10.0 s",
    }
    for i in range(count):
        k = f"a{i}"
        section.update(
            {
                f"{k}Abil": f"Skill{i}",
                f"{k}AbilValid": True,
                f"{k}Scope": "CAbilEffectTarget",
                f"{k}Face": f"Skill{i}",
                f"{k}FaceValid": True,
                f"{k}Link": f"Button/Tooltip/Skill{i}",
                f"{k}Energy": 50,
                f"{k}Cooldown10": 0,
                f"{k}Cost": "Energy: 50",
            }
        )
    return {"tips": section}


def failures(data: BankData) -> int:
    checks = Checks(data)
    ui.check_tips(checks)
    return checks.failures


class CostLineTests(unittest.TestCase):
    def test_forms(self) -> None:
        self.assertEqual(ui.cost_line(0, 0), "")
        self.assertEqual(ui.cost_line(50, 0), "Energy: 50")
        self.assertEqual(ui.cost_line(0, 105), "Cooldown: 10.5 s")
        self.assertEqual(ui.cost_line(75, 100), "Energy: 75   Cooldown: 10.0 s")


class TipCheckTests(unittest.TestCase):
    def test_good_run_passes(self) -> None:
        self.assertEqual(failures(tips()), 0)

    def test_a_dear_skill_is_raw_not_a_failure(self) -> None:
        data = tips()
        data["tips"].update({"a3Energy": 150, "a3Cost": "Energy: 150"})
        self.assertEqual(failures(data), 0)

    def test_a_missing_skill_fails(self) -> None:
        self.assertGreater(failures(tips(ui.SKILLS - 1)), 0)

    def test_a_name_only_tooltip_fails(self) -> None:
        data = tips()
        data["tips"].update({"a5Face": "", "a5FaceValid": False, "a5Link": ""})
        self.assertGreater(failures(data), 0)

    def test_a_button_the_engine_does_not_know_fails(self) -> None:
        data = tips()
        data["tips"]["a5FaceValid"] = False
        self.assertGreater(failures(data), 0)

    def test_a_bare_text_key_fails(self) -> None:
        data = tips()
        data["tips"]["a5Link"] = "Button/Tooltip/"
        self.assertGreater(failures(data), 0)

    def test_a_wrong_cost_line_fails(self) -> None:
        data = tips()
        data["tips"]["a7Cost"] = ""
        self.assertGreater(failures(data), 0)

    def test_all_free_skills_fail(self) -> None:
        data = tips()
        for i in range(ui.SKILLS):
            data["tips"].update({f"a{i}Energy": 0, f"a{i}Cost": ""})
        self.assertGreater(failures(data), 0)

    def test_a_button_for_no_ability_fails(self) -> None:
        data = tips()
        data["tips"]["noneFace"] = "Stop"
        self.assertGreater(failures(data), 0)


if __name__ == "__main__":
    unittest.main()
