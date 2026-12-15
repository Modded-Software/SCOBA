"""Host tests for the skill hover text checks of the ui profile (R-UI-6)."""

from __future__ import annotations

import unittest

from project_root import project_root
from testkit.bank import BankData, BankSection, BankValue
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


def look(**changes: BankValue) -> BankData:
    """The tip_look section: every hover in the ui/tooltips form."""
    texts = {key: ui.TIP_TITLE + key.title() + "</s>" for key in ui.TIP_KEYS}
    for key in ui.TIP_WITH_BODY:
        texts[key] += "<n/>" + ui.TIP_BODY + "text</s>"
    texts["skill"] += '<img path="Assets\\Textures\\icon-time-terran.dds"/> 30.0 (' + ui.TIP_KEY + "Q</c>)"
    texts["reset"] += '<img path="Assets\\Textures\\icon-mineral-terran.dds"/> 300'
    section: BankSection = {**texts, "skillKey": "Q", "upgIcon": ui.UPGRADES_ICON}
    section.update(changes)
    return {"tip_look": section}


def look_failures(data: BankData) -> int:
    checks = Checks(data)
    ui.check_tip_look(checks)
    return checks.failures


class TipLookTests(unittest.TestCase):
    def test_good_run_passes(self) -> None:
        self.assertEqual(look_failures(look()), 0)

    def test_plain_text_fails(self) -> None:
        # The first hovers: plain text, no title style, no body style.
        self.assertEqual(look_failures(look(stats="Stats", close="Close")), 4)

    def test_key_not_gold_fails(self) -> None:
        # The key, the gold key in the title, the cost icon.
        self.assertEqual(look_failures(look(skillKey="", skill=ui.TIP_TITLE + "Frenzy</s>" + ui.TIP_BODY)), 3)

    def test_wrong_upgrades_icon_fails(self) -> None:
        self.assertEqual(look_failures(look(upgIcon="Assets\\Textures\\btn-unit-terran-predator.dds")), 1)

    def test_missing_section_fails(self) -> None:
        self.assertGreater(look_failures({}), 0)


class TooltipModuleTests(unittest.TestCase):
    def test_constants_match_the_profile(self) -> None:
        app = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app"
        code = (app / "ui" / "tooltips.galaxy").read_text(encoding="utf-8")
        self.assertIn('c_TIP_STYLE_TITLE = "StandardTooltipHeader_White";', code)
        self.assertIn('c_TIP_STYLE_BODY = "StandardTooltip";', code)
        self.assertIn('c_TIP_KEY_COLOR = "ffd200";', code)
        hud = (app / "ui" / "hud_buttons.galaxy").read_text(encoding="utf-8")
        self.assertIn(f'c_HUD_ICON_UPGRADES = "{ui.UPGRADES_ICON.replace(chr(92), chr(92) * 2)}";', hud)
        self.assertNotIn("btn-unit-terran-predator", hud)
        main = (app / "main.galaxy").read_text(encoding="utf-8")
        self.assertLess(main.index('include "scripts/app/header"'), main.index('include "scripts/app/ui/tooltips"'))
        self.assertLess(
            main.index('include "scripts/app/ui/tooltips"'), main.index('include "scripts/app/systems/orders"')
        )


if __name__ == "__main__":
    unittest.main()
