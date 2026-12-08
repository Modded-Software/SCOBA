"""Host tests for the progression profile: the `balance` group's checks, its table and the data."""

from __future__ import annotations

import re
import unittest

from project_root import project_root
from testkit.bank import BankData, BankSection, BankValue
from testkit.checks import Checks
from testkit.profiles.progress import balance_table as table
from testkit.profiles.progress import progress_balance as bal
from testkit.profiles.progress import spec as progress
from testkit.tests.textmatch import must_search

MAP = project_root() / "src" / "SCOBA.SC2Map"
ABIL_DATA = MAP / "Base.SC2Data" / "GameData" / "AbilData.xml"
SKILLS = MAP / "scripts" / "app" / "systems" / "progress" / "skills.galaxy"
HARNESS = project_root() / "scripts" / "testkit" / "galaxy" / "progress" / "progress_balance.galaxy"


def sheet() -> BankSection:
    out: BankSection = {
        "count": len(table.SKILLS),
        "toshRegen": "1",
        "kerriganRegen": "1",
        "heroRegen1000": 1000,
        "toshSight": "32",
        "kerriganSight": "32",
    }
    for i, (abil, cost, cd, rng) in enumerate(table.SKILLS):
        out.update({f"s{i}Abil": abil, f"s{i}Cost": f"{cost:g}", f"s{i}Cd": f"{cd:g}"})
        if rng is not None:
            out[f"s{i}Range"] = f"{rng:g}"
    for p, values in (("e", table.EFFECTS), ("b", table.BEHAVIORS)):
        out[f"{p}Count"] = len(values)
        for i, (name, value) in enumerate(values.items(), start=1):
            out.update({f"{p}{i}Name": name, f"{p}{i}Value": f"{value:g}"})
    return out


def index_of(p: str, name: str) -> int:
    values = table.EFFECTS if p == "e" else table.BEHAVIORS
    return list(values).index(name) + 1


def card() -> BankSection:
    out: BankSection = {
        "tUlt": " SummonCompanion,Execute BansheeCloak,On BansheeCloak,Off HeroNuclearStrike,Execute",
        "kUlt": " SummonCompanion,Execute ZHybridPsionicShockwave,Execute",
    }
    for i in range(len(table.SKILLS)):
        at = bal.ULT_SLOT if i >= bal.ULT_FIRST else f"2,{i // 4}"
        out.update(
            {
                f"ts{i}": at,
                f"ks{i}": at,
                f"tAbil{i}": True,
                f"key{i}": bal.ULT_KEY if i >= bal.ULT_FIRST else bal.ROW_KEYS[i // 4],
            }
        )
    return out


def good() -> BankData:
    return {
        bal.S_CARD: card(),
        bal.S_SHEET: sheet(),
        bal.S_COOLDOWN: {
            "made": 3,
            "c1Energy1000": 66000,
            "c1Cd1000": 13000,
            "c1Life1000": 220000,
            "c2Energy1000": 100000,
            "c2Life1000": 220000,
            "c3Energy1000": 66000,
            "c3Life1000": 140000,
        },
        bal.S_SPECTRE: {
            "made": 3,
            "enemyBuff": 0,
            "enemyEnergy1000": 100000,
            "allyEnergy1000": 66000,
            "allyBuff": 1,
            "twinBuff": 0,
            "left1000": 8000,
            "hitLife1000": 260000,
            "twinHitLife1000": 220000,
            "midBuff": 1,
            "endBuff": 0,
            "endHitLife1000": 220000,
        },
        bal.S_NANO: {
            "made": 4,
            "castEnergy1000": 56000,
            "m1Life1000": 140000,
            "m2Life1000": 140000,
            "m3Life1000": 50000,
            "eLife1000": 50000,
        },
    }


def run(section: str, **changes: BankValue) -> int:
    data = good()
    data[section].update(changes)
    checks = Checks(data)
    bal.check_balance(checks)
    return checks.failures


class BalanceChecks(unittest.TestCase):
    def test_pass(self) -> None:
        self.assertEqual(run(bal.S_SHEET), 0)

    def test_missing_fails(self) -> None:
        checks = Checks({})
        bal.check_balance(checks)
        self.assertGreater(checks.failures, 0)

    def test_wrong_cost_fails(self) -> None:
        self.assertEqual(run(bal.S_SHEET, s10Cost="50"), 1)

    def test_wrong_cooldown_fails(self) -> None:
        self.assertEqual(run(bal.S_SHEET, s0Cd="0"), 1)

    def test_wrong_range_fails(self) -> None:
        self.assertEqual(run(bal.S_SHEET, s0Range="7"), 1)

    def test_old_regen_fails(self) -> None:
        self.assertEqual(run(bal.S_SHEET, toshRegen="0.5625"), 1)
        self.assertEqual(run(bal.S_SHEET, heroRegen1000=562), 1)

    def test_cast_in_cooldown_fails(self) -> None:
        self.assertEqual(run(bal.S_COOLDOWN, c2Energy1000=66000), 1)
        self.assertEqual(run(bal.S_COOLDOWN, c2Life1000=140000), 1)

    def test_no_cooldown_fails(self) -> None:
        self.assertEqual(run(bal.S_COOLDOWN, c1Cd1000=0), 1)

    def test_no_recast_fails(self) -> None:
        self.assertEqual(run(bal.S_COOLDOWN, c3Energy1000=100000, c3Life1000=220000), 2)

    def test_shield_on_enemy_fails(self) -> None:
        self.assertEqual(run(bal.S_SPECTRE, enemyBuff=1), 1)

    def test_shield_no_half_fails(self) -> None:
        self.assertEqual(run(bal.S_SPECTRE, hitLife1000=220000), 1)

    def test_shield_on_twin_fails(self) -> None:
        self.assertEqual(run(bal.S_SPECTRE, twinBuff=1, twinHitLife1000=260000), 2)

    def test_endless_shield_fails(self) -> None:
        self.assertEqual(run(bal.S_SPECTRE, endBuff=1, endHitLife1000=260000), 2)

    def test_no_heal_fails(self) -> None:
        self.assertEqual(run(bal.S_NANO, m2Life1000=50000), 1)

    def test_heal_outside_fails(self) -> None:
        self.assertEqual(run(bal.S_NANO, m3Life1000=140000), 1)

    def test_heal_enemy_fails(self) -> None:
        self.assertEqual(run(bal.S_NANO, eLife1000=140000), 1)

    def test_old_nano_time_fails(self) -> None:
        self.assertEqual(run(bal.S_NANO, m1Life1000=110000), 1)

    def test_old_shield_time_fails(self) -> None:
        self.assertEqual(run(bal.S_SPECTRE, midBuff=0), 1)
        self.assertEqual(run(bal.S_SPECTRE, left1000=5000), 1)

    def test_old_radius_fails(self) -> None:
        i = index_of("e", "KarassPsiStormSearch/AreaArray[0].Radius")
        self.assertEqual(run(bal.S_SHEET, **{f"e{i}Value": "4"}), 1)

    def test_old_duration_fails(self) -> None:
        i = index_of("b", "Frenzy/Duration")
        self.assertEqual(run(bal.S_SHEET, **{f"b{i}Value": "10"}), 1)

    def test_long_hold_fails(self) -> None:
        i = index_of("b", "StunningBlast/Duration")
        # The table value and the cap both fail.
        self.assertEqual(run(bal.S_SHEET, **{f"b{i}Value": "4.5"}), 2)

    def test_missing_value_fails(self) -> None:
        self.assertEqual(run(bal.S_SHEET, eCount=len(table.EFFECTS) - 1), 2)

    def test_old_sight_fails(self) -> None:
        self.assertEqual(run(bal.S_SHEET, toshSight="11"), 1)

    def test_other_command_in_ult_slot_fails(self) -> None:
        self.assertEqual(run(bal.S_CARD, kUlt=" SummonCompanion,Execute Apocalypse,Execute"), 1)

    def test_row_skill_in_ult_slot_fails(self) -> None:
        self.assertEqual(run(bal.S_CARD, ks5="1,4"), 1)

    def test_missing_skill_fails(self) -> None:
        data = good()
        del data[bal.S_CARD]["ks12"]
        checks = Checks(data)
        bal.check_balance(checks)
        self.assertEqual(checks.failures, 1)

    def test_wrong_key_fails(self) -> None:
        # The ultimates' old key C (operator 2026-12-07: now T).
        self.assertEqual(run(bal.S_CARD, key20="C"), 1)
        self.assertEqual(run(bal.S_CARD, key9="Q"), 1)


class BalanceData(unittest.TestCase):
    """The table, the map's skill list and AbilData agree."""

    def test_group_registered(self) -> None:
        self.assertIn("balance", progress.GROUPS)
        self.assertIn(HARNESS, progress.HARNESS_FILES)

    def test_skill_order(self) -> None:
        listed = re.findall(r'gf_AddAbilitiesButton\("([A-Za-z0-9_]+)"', SKILLS.read_text(encoding="utf-8"))
        self.assertEqual(tuple(listed), tuple(abil for abil, _c, _d, _r in table.SKILLS))

    def test_abil_data(self) -> None:
        text = ABIL_DATA.read_text(encoding="utf-8")
        for abil, cost, cd, rng in table.SKILLS:
            block = must_search(rf'<CAbil\w+ id="{abil}">(.*?)</CAbil', text, re.DOTALL)
            body = block.group(1)
            self.assertIn(f'<Vital index="Energy" value="{cost:g}"/>', body, abil)
            self.assertIn(f'TimeUse="{cd:g}"', body, abil)
            if rng is not None:
                self.assertIn(f'<Range index="0" value="{rng:g}"/>', body, abil)

    def test_targeted_list_matches(self) -> None:
        text = HARNESS.read_text(encoding="utf-8")
        listed = must_search(r'c_PGB_TARGETED = "([^"]*)"', text).group(1).split()
        self.assertEqual(sorted(listed), sorted(abil for abil, _c, _d, rng in table.SKILLS if rng is not None))

    def test_value_lists_match(self) -> None:
        text = HARNESS.read_text(encoding="utf-8")
        for const, values in (("c_PGB_EFFECTS", table.EFFECTS), ("c_PGB_BEHAVIORS", table.BEHAVIORS)):
            listed = must_search(rf'{const} = "([^"]*)"', text).group(1).split()
            self.assertEqual(listed, list(values), const)

    def test_data_values(self) -> None:
        """EffectData and BehaviorData hold the table's values."""
        data = MAP / "Base.SC2Data" / "GameData"
        for path, values in ((data / "EffectData.xml", table.EFFECTS), (data / "BehaviorData.xml", table.BEHAVIORS)):
            text = path.read_text(encoding="utf-8")
            for name, value in values.items():
                ident, field = name.split("/")
                body = must_search(rf'<C\w+ id="{ident}">(.*?)</C\w+>', text, re.DOTALL).group(1)
                index = re.fullmatch(r"AreaArray\[(\d)\]\.Radius", field)
                if index:
                    want = rf'<AreaArray (?:index="{index.group(1)}" )?Radius="{value:g}"'
                else:
                    want = rf'<{field} value="{value:g}"/>'
                self.assertRegex(body, want, name)

    def test_panel_labels_show_the_keys(self) -> None:
        """The skill panel names the row keys and the ultimate key (operator
        2026-12-07: the panel still showed R and C after the key move)."""
        dialog = (MAP / "scripts" / "app" / "ui" / "abilities_dialog.galaxy").read_text(encoding="utf-8")
        strings = (MAP / "enUS.SC2Data" / "LocalizedData" / "GameStrings.txt").read_text(encoding="utf-8-sig")
        ids = dict(re.findall(r'lv_buttonText\[(\d)\] = StringExternal\("([^"]+)"\)', dialog))
        label = r"^{}=.*\((\w)\)\r?$"
        got = [must_search(label.format(re.escape(ids[str(i)])), strings, re.MULTILINE).group(1) for i in range(1, 7)]
        self.assertEqual(got, [*bal.ROW_KEYS, bal.ULT_KEY])
        # Negative: the unbound R is on no label.
        self.assertNotIn("R", got)


if __name__ == "__main__":
    unittest.main()
