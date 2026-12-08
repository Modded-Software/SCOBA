"""Host tests for scripts/mapgen/wasd_hotkeys.py (operator 2026-12-07):
unit hotkeys off W, A, S and D onto Q, E, C, F, V; the hero keys
Q E C F V and T with R unbound."""

from __future__ import annotations

import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import workpaths
from mapbuild.layers import DATA as DATA_LAYER
from mapgen import wasd_hotkeys as wh
from project_root import project_root
from skillsheet.stack import Stack

ROOT = project_root()
SRC = ROOT / "src" / "SCOBA.SC2Map"
MAP_KEYS = SRC / wh.MAP_HOTKEYS


def map_keys() -> dict[str, str]:
    return wh.parse_hotkeys(MAP_KEYS.read_text(encoding="utf-8-sig"))


class ReadTest(unittest.TestCase):
    def test_parse_reads_names_through_bom_and_crlf(self) -> None:
        text = "\ufeffButton/Hotkey/A1=Q\r\nButton/Name/A1=x\r\nButton/Hotkey/B2=Shift+D\r\n"
        self.assertEqual(wh.parse_hotkeys(text), {"A1": "Q", "B2": "Shift+D"})

    def test_the_hotkey_field_wins_over_the_alias(self) -> None:
        root = ET.fromstring(
            "<Catalog>"
            '<CButton id="Apo"><Hotkey value="Button/Hotkey/Lev"/><HotkeyAlias value="Other"/></CButton>'
            '<CButton id="Dt"><HotkeyAlias value="DarkTemplar"/></CButton>'
            '<CButton id="Plain"/>'
            "</Catalog>"
        )
        self.assertEqual(wh.aliases_of(root), {"Apo": "Lev", "Dt": "DarkTemplar"})
        keys = {"Lev": "D", "Plain": "W"}
        aliases = wh.aliases_of(root)
        self.assertEqual(wh.holder("Apo", keys, aliases), "Lev")
        self.assertEqual(wh.holder("Plain", keys, aliases), "Plain")
        # Negative: a button with no hotkey name of its own has no key.
        self.assertIsNone(wh.holder("Dt", keys, aliases))
        self.assertIsNone(wh.holder("Nothing", keys, aliases))

    def test_cards_follow_inheritance(self) -> None:
        root = ET.fromstring(
            "<Catalog>"
            '<CUnit id="P"><CardLayouts><LayoutButtons Face="Stop"/><LayoutButtons Face="Old"/></CardLayouts>'
            '<CardLayouts><LayoutButtons Face="Sub"/></CardLayouts></CUnit>'
            '<CUnit id="C" parent="P"><CardLayouts index="0"><LayoutButtons index="1" removed="1"/>'
            '<LayoutButtons Face="New"/></CardLayouts></CUnit>'
            "</Catalog>"
        )
        cards = wh.unit_cards(Stack([root], "CUnit"), "C")
        self.assertEqual(cards, [frozenset({"Stop", "New"}), frozenset({"Sub"})])


class PlanTest(unittest.TestCase):
    def test_first_free_key_of_the_lineup_on_every_card(self) -> None:
        keys = {"Attack": "A", "Stop": "S", "Burrow": "D", "Shot": "Q", "Load": "W", "Bomb": "E"}
        cards: list[wh.Card] = [
            ("Tank", frozenset({"Attack", "Stop", "Burrow", "Shot"})),
            ("Ship", frozenset({"Load", "Bomb"})),
            ("Both", frozenset({"Load", "Shot"})),
        ]
        plan = wh.make_plan(keys, cards)
        # Burrow: Q is taken on Tank. Load: E on Ship, Q on Both.
        self.assertEqual(plan.hotkeys, {"Burrow": "E", "Load": "C"})
        self.assertEqual(plan.was, {"Burrow": "D", "Load": "W"})
        self.assertEqual(plan.clashes, {})
        # Negative: Attack and Stop keep their keys; no key leaves the line-up.
        self.assertNotIn("Attack", plan.hotkeys)
        self.assertNotIn("Stop", plan.hotkeys)
        self.assertEqual(wh.plan_problems(plan), [])

    def test_a_full_card_is_a_clash_on_the_least_used_key(self) -> None:
        keys = {"a": "Q", "b": "E", "c": "C", "d": "F", "e": "V", "Jump": "W"}
        cards: list[wh.Card] = [("Full", frozenset(keys))]
        plan = wh.make_plan(keys, cards)
        self.assertEqual(plan.hotkeys, {"Jump": "Q"})
        self.assertEqual(plan.clashes, {"Jump": ["Full"]})

    def test_a_key_outside_the_lineup_is_a_problem(self) -> None:
        plan = wh.make_plan({"x": "D"}, [("U", frozenset({"x"}))])
        bad = plan.model_copy(update={"hotkeys": {"x": "R"}})
        self.assertEqual(len(wh.plan_problems(bad)), 1)


class FileTest(unittest.TestCase):
    def test_set_keeps_bom_and_crlf_and_appends(self) -> None:
        text = "\ufeffButton/Hotkey/A1=D\r\nButton/Hotkey/B2=Q\r\n"
        out = wh.set_hotkeys(text, {"A1": "E", "C3": "F"})
        self.assertEqual(out, "\ufeffButton/Hotkey/A1=E\r\nButton/Hotkey/B2=Q\r\nButton/Hotkey/C3=F\r\n")
        self.assertEqual(wh.set_hotkeys(out, {"A1": "E", "C3": "F"}), out)

    def test_apply_then_check_on_a_map_copy(self) -> None:
        scratch = workpaths.path("SC2_TMP")
        scratch.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(dir=scratch))
        try:
            for locale in ("enUS", "enGB"):
                src = SRC / f"{locale}.SC2Data" / "LocalizedData" / "GameHotkeys.txt"
                dst = tmp / f"{locale}.SC2Data" / "LocalizedData" / "GameHotkeys.txt"
                dst.parent.mkdir(parents=True)
                shutil.copyfile(src, dst)
            plan = wh.read_plan()
            # Negative: the source map lacks the keys in both files.
            self.assertEqual(len(wh.check(tmp)), 2 * len(plan.hotkeys))
            self.assertEqual(wh.apply(tmp), 2)
            self.assertEqual(wh.check(tmp), [])
            self.assertEqual(wh.apply(tmp), 0)
            built = (tmp / wh.MAP_HOTKEYS).read_bytes()
            self.assertTrue(built.startswith("\ufeff".encode()))
            self.assertNotIn(b"\n", built.replace(b"\r\n", b""))
        finally:
            shutil.rmtree(tmp)

    def test_the_build_applies_and_checks_it(self) -> None:
        self.assertIn("wasd hotkeys", [step.name for step in DATA_LAYER.steps])
        validate = (ROOT / "scripts" / "mapbuild" / "validate.py").read_text(encoding="utf-8")
        self.assertIn("fail_all(check_wasd_hotkeys(map_dir))", validate)


class CommittedTest(unittest.TestCase):
    def test_the_plan_moves_only_wasd_keys_onto_the_lineup(self) -> None:
        plan = wh.read_plan()
        self.assertEqual(plan.lineup, ("Q", "E", "C", "F", "V"))
        self.assertGreater(len(plan.hotkeys), 50)
        self.assertEqual(wh.plan_problems(plan), [])
        self.assertTrue(set(plan.was.values()) <= wh.WASD)
        self.assertEqual(set(plan.was), set(plan.hotkeys))
        # Negative: R is never given, Attack and Stop never moved.
        self.assertNotIn("R", plan.hotkeys.values())
        self.assertFalse(set(plan.keep) & set(plan.hotkeys))
        # Hero cards have no shared key (Apocalypse took X, operator 2026-12-07).
        heroes = {u for units in plan.clashes.values() for u in units}
        self.assertFalse(heroes & {"Kerrigan", "KerriganSCOBA", "Tosh", "ToshSCOBA"})

    def test_the_hero_keys(self) -> None:
        keys = map_keys()
        # Row keys Q E C F V: R moved to C (operator 2026-12-07).
        for name in ("MindBlast", "TemporalField", "InvulnerabilityShield", "SCOBASpectreShield"):
            self.assertEqual(keys[name], "C", name)
        # The ultimates moved from C to T; Apocalypse (K5Leviathan) to X.
        for name in ("SCOBASummonCompanion", "CloakingField", "SpectreNukeCalldown", "PsionicShockwave"):
            self.assertEqual(keys[name], "T", name)
        self.assertEqual(keys["K5Leviathan"], "X")
        # Negative: no map hotkey on R or on W, A, S, D.
        self.assertFalse({k for k, v in keys.items() if v in wh.WASD | {"R"}})


if __name__ == "__main__":
    unittest.main()
