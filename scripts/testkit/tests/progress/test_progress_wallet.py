"""Host tests for the progression profile: the `wallet` group's checks and the map code they stand on."""

from __future__ import annotations

import unittest
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from testkit.bank import BankSection, BankValue
from testkit.checks import Checks
from testkit.galaxy_source import body as _body
from testkit.galaxy_source import constant as galaxy_constant
from testkit.galaxy_source import read as _read
from testkit.profiles.progress import progress_wallet as wallet
from testkit.profiles.progress import spec as progress

ROOT = Path(__file__).resolve().parents[4]
APP = ROOT / "src" / "SCOBA.SC2Map" / "scripts" / "app"
HARNESS = ROOT / "scripts" / "testkit" / "galaxy" / "progress" / "progress_wallet.galaxy"
SAVE_HARNESS = ROOT / "scripts" / "testkit" / "galaxy" / "progress" / "progress_save.galaxy"


class WalletState(BaseModel):
    """The counters and flags of one gf_PgwRow. there/keys: None for "as the file holds a wallet"."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    writes: int = 0
    loads: int = 0
    from_save: bool = False
    changed: bool = False
    there: bool | None = None
    keys: bool | None = None


def row(t: str, money: tuple[int, int], file: tuple[int, int] | None = None, **state: int | bool) -> BankSection:
    """One gf_PgwRow. file: what the save bank holds; None for no wallet in it. `state`: WalletState fields."""
    got = WalletState.model_validate(state)
    has = file is not None
    held = (0, 0) if file is None else file
    values: BankSection = {
        "Minerals": money[0],
        "Vespene": money[1],
        "FromSave": got.from_save,
        "Changed": got.changed,
        "Writes": got.writes,
        "Loads": got.loads,
        "FileThere": has if got.there is None else got.there,
        "FileHasKeys": has if got.keys is None else got.keys,
        "FileMinerals": held[0],
        "FileVespene": held[1],
    }
    return {f"{t}{key}": value for key, value in values.items()}


def build(*parts: BankSection, **changes: BankValue) -> BankSection:
    section: BankSection = {}
    for part in parts:
        section.update(part)
    section.update(changes)
    return section


def write_section(**changes: BankValue) -> BankSection:
    """The wallet_write scenario of a good run (gf_PgwWrite)."""
    return build(
        {"wrote": True},
        row("t0", wallet.START),
        row("changed", wallet.SAVED, changed=True),
        row("written", wallet.SAVED, wallet.SAVED, writes=1),
        row("idle", wallet.SAVED, wallet.SAVED, writes=1),
        row("spent", wallet.SPENT, wallet.SAVED, writes=1, changed=True),
        row("flushed", wallet.SPENT, wallet.SPENT, writes=2),
        **changes,
    )


def load_section(**changes: BankValue) -> BankSection:
    """The wallet_load scenario of a good run (gf_PgwLoad)."""
    return build(
        {"earlyWrote": False, "loaded": True, "keptStarted": False},
        row("saved", wallet.SAVED, wallet.SAVED, writes=1),
        row("early", wallet.OTHER, wallet.SAVED, writes=1, changed=True),
        row("back", wallet.SAVED, wallet.SAVED, writes=1, loads=1, from_save=True),
        row("kept", wallet.SAVED, wallet.SAVED, writes=1, loads=1, from_save=True),
        **changes,
    )


def old_section(**changes: BankValue) -> BankSection:
    """The wallet_old scenario of a good run (gf_PgwOld)."""
    return build(
        {
            "oldLoaded": True,
            "oldLevel": 4,
            "oldStarted": True,
            "belowLoaded": True,
            "noneLoaded": False,
            "noneStarted": True,
            "seat3Played": False,
            "seat3Before": 0,
            "seat3Started": False,
            "seat3After": 0,
        },
        row("old", wallet.OTHER, writes=1, changed=True, there=True),
        row("oldBack", wallet.OTHER, writes=1, loads=1, changed=True, there=True),
        row("oldStart", wallet.START, writes=1, loads=1, there=True),
        row("oldIdle", wallet.START, writes=1, loads=1, there=True),
        row("below", wallet.OTHER, wallet.BELOW, writes=1, loads=1, changed=True),
        row("belowBack", (0, 0), wallet.BELOW, writes=1, loads=2, from_save=True),
        row("none", wallet.OTHER, writes=1, loads=2, changed=True),
        row("noneStart", wallet.START, writes=1, loads=2),
        **changes,
    )


class Scenario(unittest.TestCase):
    section = ""

    def check(self, checks: Checks) -> None:
        raise NotImplementedError

    def failures(self, data: BankSection) -> int:
        checks = Checks({self.section: data})
        self.check(checks)
        return checks.failures


class WalletWriteCheckTests(Scenario):
    section = "wallet_write"
    check = staticmethod(wallet.check_wallet_write)

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(write_section()), 0)

    def test_write_without_the_wallet_fails(self) -> None:
        # The save of before R-PROG-54: written, and no wallet keys in it.
        section = write_section(**row("written", wallet.SAVED, writes=1, there=True))
        self.assertGreater(self.failures(section), 0)

    def test_write_with_the_start_wallet_fails(self) -> None:
        section = write_section(**row("written", wallet.SAVED, wallet.START, writes=1))
        self.assertGreater(self.failures(section), 0)

    def test_wallet_change_written_at_once_fails(self) -> None:
        section = write_section(**row("changed", wallet.SAVED, wallet.SAVED, writes=1))
        self.assertGreater(self.failures(section), 0)

    def test_write_that_did_not_happen_fails(self) -> None:
        self.assertGreater(self.failures(write_section(wrote=False)), 0)

    def test_idle_periodic_write_that_writes_fails(self) -> None:
        section = write_section(**row("idle", wallet.SAVED, wallet.SAVED, writes=2))
        self.assertGreater(self.failures(section), 0)

    def test_changed_wallet_the_periodic_write_leaves_fails(self) -> None:
        section = write_section(**row("flushed", wallet.SPENT, wallet.SAVED, writes=1, changed=True))
        self.assertGreater(self.failures(section), 0)

    def test_wallet_still_marked_changed_after_its_write_fails(self) -> None:
        self.assertGreater(self.failures(write_section(writtenChanged=True)), 0)

    def test_change_the_save_does_not_see_fails(self) -> None:
        self.assertGreater(self.failures(write_section(spentChanged=False)), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


class WalletLoadCheckTests(Scenario):
    section = "wallet_load"
    check = staticmethod(wallet.check_wallet_load)

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(load_section()), 0)

    def test_load_that_leaves_the_wallet_fails(self) -> None:
        section = load_section(
            **row("back", wallet.OTHER, wallet.SAVED, writes=1, loads=1, changed=True),
            **row("kept", wallet.OTHER, wallet.SAVED, writes=1, loads=1),
        )
        self.assertGreater(self.failures(section), 0)

    def test_new_games_wallet_written_over_the_save_fails(self) -> None:
        section = load_section(earlyWrote=True, **row("early", wallet.OTHER, wallet.OTHER, writes=2))
        self.assertGreater(self.failures(section), 0)

    def test_start_values_over_the_loaded_wallet_fail(self) -> None:
        section = load_section(keptStarted=True, **row("kept", wallet.START, wallet.SAVED, writes=1, loads=1))
        self.assertGreater(self.failures(section), 0)

    def test_loaded_wallet_not_marked_as_from_the_save_fails(self) -> None:
        self.assertGreater(self.failures(load_section(backFromSave=False)), 0)

    def test_loaded_wallet_that_counts_as_new_progress_fails(self) -> None:
        self.assertGreater(self.failures(load_section(backChanged=True)), 0)

    def test_no_load_fails(self) -> None:
        self.assertGreater(self.failures(load_section(loaded=False)), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


class WalletOldCheckTests(Scenario):
    section = "wallet_old"
    check = staticmethod(wallet.check_wallet_old)

    def test_good_run_passes(self) -> None:
        self.assertEqual(self.failures(old_section()), 0)

    def test_unplayed_seat_with_any_minerals_passes(self) -> None:
        self.assertEqual(self.failures(old_section(seat3Before=50, seat3After=50)), 0)

    def test_legacy_save_that_empties_the_wallet_fails(self) -> None:
        # A missing key read as 0: the wallet of a legacy save would be 0/0.
        section = old_section(**row("oldBack", (0, 0), writes=1, loads=1, from_save=True, there=True))
        self.assertGreater(self.failures(section), 0)

    def test_legacy_save_without_the_start_wallet_fails(self) -> None:
        section = old_section(oldStarted=False, **row("oldStart", wallet.OTHER, writes=1, loads=1, there=True))
        self.assertGreater(self.failures(section), 0)

    def test_legacy_save_whose_rest_does_not_load_fails(self) -> None:
        self.assertGreater(self.failures(old_section(oldLoaded=False, oldLevel=1)), 0)

    def test_scenario_whose_legacy_save_has_a_wallet_fails(self) -> None:
        self.assertGreater(self.failures(old_section(oldFileHasKeys=True)), 0)

    def test_start_wallet_that_causes_a_write_fails(self) -> None:
        section = old_section(**row("oldIdle", wallet.START, wallet.START, writes=2, loads=1))
        self.assertGreater(self.failures(section), 0)

    def test_wallet_below_zero_fails(self) -> None:
        section = old_section(**row("belowBack", wallet.BELOW, wallet.BELOW, writes=1, loads=2, from_save=True))
        self.assertGreater(self.failures(section), 0)

    def test_edit_that_did_not_take_fails(self) -> None:
        section = old_section(**row("below", wallet.OTHER, (0, 0), writes=1, loads=1, changed=True))
        self.assertGreater(self.failures(section), 0)

    def test_no_save_that_loads_fails(self) -> None:
        self.assertGreater(self.failures(old_section(noneLoaded=True)), 0)

    def test_no_save_without_the_start_wallet_fails(self) -> None:
        section = old_section(noneStarted=False, **row("noneStart", wallet.OTHER, writes=1, loads=2))
        self.assertGreater(self.failures(section), 0)

    def test_wallet_for_an_unplayed_seat_fails(self) -> None:
        self.assertGreater(self.failures(old_section(seat3Started=True, seat3After=100)), 0)

    def test_scenario_whose_seat_is_played_fails(self) -> None:
        self.assertGreater(self.failures(old_section(seat3Played=True)), 0)

    def test_missing_rows_fail(self) -> None:
        self.assertGreater(self.failures({}), 0)


class WalletGroupTests(unittest.TestCase):
    def test_group_is_registered(self) -> None:
        self.assertIn("wallet", progress.GROUPS)
        self.assertIs(progress.CHECKS["wallet"], wallet.check_wallet)
        self.assertIn(HARNESS, progress.HARNESS_FILES)
        # It uses the save group's bank and switch: that file is included first.
        self.assertLess(progress.HARNESS_FILES.index(SAVE_HARNESS), progress.HARNESS_FILES.index(HARNESS))

    def test_group_runs_all_three_scenarios(self) -> None:
        data = {"wallet_write": write_section(), "wallet_load": load_section(), "wallet_old": old_section()}
        checks = Checks(data)
        wallet.check_wallet(checks)
        self.assertEqual(checks.failures, 0)
        for name in data:
            broken = Checks({key: value for key, value in data.items() if key != name})
            wallet.check_wallet(broken)
            self.assertGreater(broken.failures, 0, name)


def _constant(text: str, name: str) -> int:
    return int(galaxy_constant(text, "int", name))


class WalletSourceTests(unittest.TestCase):
    """The values the checks hold are the map's and the harness's, and the map code has the steps they measure."""

    def test_start_wallet_is_the_maps(self) -> None:
        text = _read(APP / "systems" / "progress" / "wallet.galaxy")
        self.assertEqual(
            (_constant(text, "c_WALLET_START_MINERALS"), _constant(text, "c_WALLET_START_VESPENE")), wallet.START
        )

    def test_harness_values_match_the_checks(self) -> None:
        text = _read(HARNESS)
        saved = (_constant(text, "c_PGW_SAVED_MINERALS"), _constant(text, "c_PGW_SAVED_VESPENE"))
        self.assertEqual(saved, wallet.SAVED)
        self.assertEqual((_constant(text, "c_PGW_SPENT_MINERALS"), saved[1]), wallet.SPENT)
        self.assertEqual((_constant(text, "c_PGW_OTHER"),) * 2, wallet.OTHER)
        self.assertIn(f'"minerals", {wallet.BELOW[0]});', text)
        self.assertIn(f'"vespene", {wallet.BELOW[1]});', text)
        # The wallets differ, so each row says which one it is.
        self.assertEqual(len({wallet.START, wallet.SAVED, wallet.SPENT, wallet.OTHER, (0, 0)}), 5)

    def test_harness_never_names_the_played_save_and_ends_with_the_save_off(self) -> None:
        text = _read(HARNESS)
        self.assertNotIn('"SCOBAHERO"', text)
        tail = _body(text, "void gf_PgWallet ()")
        self.assertLess(tail.index("gf_PgwOld();"), tail.index("gf_PgsOn(false);"))
        self.assertIn("gf_PgsOn(true);", _body(text, "void gf_PgwStart ("))

    def test_harness_does_not_wait(self) -> None:
        # The idle row is exact only if no XP arrives between the write and the flush.
        self.assertNotIn("Wait(", _read(HARNESS))

    def test_write_and_load_hold_the_wallet(self) -> None:
        text = _read(APP / "systems" / "progress" / "hero_save.galaxy")
        write = _body(text, "bool gf_HeroSaveWrite (")
        for key, prop in (("minerals", "c_playerPropMinerals"), ("vespene", "c_playerPropVespene")):
            self.assertIn(f'"{key}", PlayerGetPropertyInt(lp_player, {prop}));', write)
        self.assertIn("gf_HeroSaveWalletKnown(lp_player);", write)
        read = _body(text, "bool gf_HeroSaveReadState (")
        self.assertIn(
            'if (BankKeyExists(lv_bank, c_HERO_SAVE_SECTION, "minerals") && '
            'BankKeyExists(lv_bank, c_HERO_SAVE_SECTION, "vespene")) {',
            read,
        )
        for key in ("minerals", "vespene"):
            self.assertIn(f'MaxI(BankValueGetAsInt(lv_bank, c_HERO_SAVE_SECTION, "{key}"), 0));', read)
        self.assertIn("gv_heroSaveWallet[lp_player] = true;", read)

    def test_periodic_write_sees_a_wallet_change(self) -> None:
        text = _read(APP / "systems" / "progress" / "hero_save.galaxy")
        self.assertIn(
            "else if (gv_heroSaveDirty[lv_p] || gf_HeroSaveWalletChanged(lv_p)) {",
            _body(text, "void gf_HeroSaveFlush ()"),
        )
        self.assertIn("gf_HeroSaveFlush();", _body(text, "bool gt_HeroSave_Func ("))

    def test_start_wallet_leaves_a_loaded_one(self) -> None:
        text = _read(APP / "systems" / "progress" / "wallet.galaxy")
        start = _body(text, "bool gf_WalletStart (")
        self.assertLess(start.index("if (gv_heroSaveWallet[lp_player]) {"), start.index("PlayerModifyPropertyInt("))
        self.assertIn("gf_HeroSaveWalletKnown(lp_player);", start)
        init = _body(text, "void gf_WalletInit ()")
        self.assertIn("gf_WalletStart(lv_p);", init)
        # Negative: the init writes no wallet of its own past gf_WalletStart.
        self.assertNotIn("PlayerModifyPropertyInt(", init)

    def test_map_init_loads_the_save_before_the_wallet_start(self) -> None:
        text = _read(APP / "app" / "init.galaxy")
        self.assertLess(text.index("gf_HeroSaveLoad(lv_localPlayer);"), text.index("gf_WalletInit();"))


if __name__ == "__main__":
    unittest.main()
