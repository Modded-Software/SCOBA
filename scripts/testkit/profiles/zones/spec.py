"""Zone control and hunter killer profile (REQ-ZONES, SPEC-ZONES 4).

Every check reads the test bank. Engine state: structures alive, owner and
under construction; player minerals and gas; hunter killer type, owner,
orders and order targets; the pack timer. Script state: zone states, paid
counters, announcement counters and texts, the flag tooltips. The minimap
flag tint, alpha, image, offset and per-player visibility are engine state
(DialogControlGetPropertyAs*, DialogControlIsVisible). How the chat lines,
flags and tooltips look, and whether a flag sits on its zone, is an
operator check.
"""

from __future__ import annotations

import os
from pathlib import Path

import workpaths
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.profiles.registry import PROFILE_BANKS, profile_output
from testkit.runner import TestContext, TestRunSpec

ROOT = project_root()
GROUPS = ("rule", "income", "chat", "hk")
HARNESS = ROOT / "scripts" / "testkit" / "galaxy"
HARNESS_FILES = (
    HARNESS / "common.galaxy",
    HARNESS / "zones" / "zones_base.galaxy",
    HARNESS / "zones" / "zones_rule.galaxy",
    HARNESS / "zones" / "zones_income.galaxy",
    HARNESS / "zones" / "zones_hk.galaxy",
    HARNESS / "zones" / "zones.galaxy",
)
NONE, TERRAN, ZERG, CONTESTED = 0, 1, 2, 3
TERRAN_OWNERS = (9, 11, 12)
ZERG_OWNERS = (10, 13, 14)
PLAYED_SEAT = 1  # the person of the test launch
UNPLAYED_SEATS = (2, 3, 4, 5, 6)
CORNER_PLAYERS = (7, 8)  # the corner computers: never paid
ZONES = 9  # gv_zoneCount; each zone has one minimap flag per team
HK_LEVEL_SEAT1 = 7  # the harness sets seat 1 to level 7
HK_MAX = 20
HK_PERIOD_MS = 30000
# Minimap flag looks: tint 0-100 RGB and image alpha 0-255 (ui/zones_minimap.galaxy).
NONE_L, CONTESTED_L, OWN_L, ENEMY_L = 0, 1, 2, 3
LOOK_RGB = {NONE_L: (50, 50, 50), CONTESTED_L: (100, 60, 12), OWN_L: (22, 88, 22), ENEMY_L: (94, 19, 19)}
LOOK_ALPHA = {NONE_L: 220, CONTESTED_L: 255, OWN_L: 255, ENEMY_L: 255}  # none: operator 2026-12-05 (was 90)
FLAG_IMAGE = "Ico\\ScobaZoneFlag.dds"
MINIMAP_PX, FLAG_PX = 270, 25  # c_ZONE_MINIMAP_SIZE / _FLAG_SIZE (90%, operator 2026-12-14)
MINIMAP_INSET = 15  # c_ZONE_MINIMAP_INSET


def rate(n: int) -> float:
    """R-ZONE-7: n held zones pay n x (1 + 0.25 x (n - 1)) per scan."""
    return 0.0 if n <= 0 else n * (1 + 0.25 * (n - 1))


def hk_size(levels: int) -> int:
    """R-HK-2: levels / 3 rounded half up (no half occurs), at most HK_MAX."""
    return min(int(levels / 3 + 0.5), HK_MAX)


class UnknownGroup(SystemExit):
    def __init__(self, group: str) -> None:
        super().__init__(f"unknown zones group: {group}; choose all or one of {', '.join(GROUPS)}")


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def check_rule(checks: Checks) -> None:
    s = "zt_rule_fn"
    for key, want in (
        ("r000", NONE),
        ("r100", TERRAN),
        ("r300", TERRAN),
        ("r020", ZERG),
        ("r110", CONTESTED),
        ("r101", CONTESTED),
        ("r011", CONTESTED),
        ("r001", CONTESTED),
    ):
        checks.eq(s, "", key, want)
    for n in range(10):
        checks.eq(s, "", f"rate{n}", round(rate(n) * 1000))
    checks.eq(s, "", "zones", 9)
    s = "zt_rule"
    # The map start: the corner structures (SensorTower 7, SunkenColony 8)
    # hold no zone; nothing else is built yet.
    for z in range(9):
        checks.eq("zt_map", f"z{z}", "State", NONE)
    for k in (
        "empty",
        "marine",
        "neutral",
        "corner7",
        "corner8",
        "terran",
        "both",
        "back",
        "killed",
        "constr",
        "constr2",
        "zerg",
        "jungleOut",
        "jungleIn",
    ):
        print(
            f"{s} raw {k}: "
            + " ".join(
                f"{key}={checks.value(s, k, key)}"
                for key in ("State", "BuiltT", "BuiltZ", "Building", "HeldT", "HeldZ")
            )
        )
    for k in ("terranU", "killedU", "constrU"):
        print(
            f"{s} raw {k}: "
            + " ".join(f"{key}={checks.value(s, k, key)}" for key in ("Alive", "Owner", "UnderCon", "InZone"))
        )
    checks.eq(s, "empty", "State", NONE)
    # Negative: a unit and a neutral structure hold nothing.
    checks.eq(s, "marine", "State", NONE)
    checks.eq(s, "neutral", "State", NONE)
    checks.eq(s, "neutral", "BuiltT", 0)
    checks.eq(s, "corner7", "State", NONE)
    checks.eq(s, "corner8", "State", TERRAN)
    checks.eq(s, "corner8", "BuiltZ", 0)
    # One allied structure, no enemy one: held.
    checks.true(s, "terranU", "Alive")
    checks.eq(s, "terranU", "Owner", 9)
    checks.true(s, "terranU", "InZone")
    checks.false(s, "terranU", "UnderCon")
    checks.eq(s, "terran", "BuiltT", 1)
    checks.eq(s, "terran", "State", TERRAN)
    checks.eq(s, "terran", "HeldT", 1)
    checks.eq(s, "", "terranTop", NONE)
    # Competing structures: contested; back to held; gone: nobody.
    checks.eq(s, "both", "State", CONTESTED)
    checks.eq(s, "both", "HeldT", 0)
    checks.eq(s, "back", "State", TERRAN)
    checks.false(s, "killedU", "Alive")
    checks.eq(s, "killed", "State", NONE)
    # Under construction: contested, also beside a finished one.
    checks.true(s, "constrU", "UnderCon")
    checks.eq(s, "constr", "Building", 1)
    checks.eq(s, "constr", "State", CONTESTED)
    checks.eq(s, "constr2", "State", CONTESTED)
    checks.eq(s, "zerg", "State", ZERG)
    checks.eq(s, "zerg", "HeldZ", 1)
    # A circle zone: outside its radius does not count (negative), inside does.
    checks.eq(s, "jungleOut", "State", NONE)
    checks.eq(s, "jungleIn", "State", TERRAN)


def _paid(checks: Checks, s: str, k: str, terran: int, zerg: int) -> None:
    """terran / zerg: the held count of each team for 4 scans."""
    want_t = (round(rate(terran) * 4), round(rate(terran) * 0.5 * 4))
    want_z = (round(rate(zerg) * 4), round(rate(zerg) * 0.5 * 4))
    print(
        f"{s} raw {k}: "
        + " ".join(f"p{p}={checks.value(s, k, f'PaidM{p}')}/{checks.value(s, k, f'PaidG{p}')}" for p in range(1, 15))
    )
    checks.eq(s, k, "HeldT", terran)
    checks.eq(s, k, "HeldZ", zerg)
    for p in (*TERRAN_OWNERS, PLAYED_SEAT):
        checks.eq(s, k, f"PaidM{p}", want_t[0])
        checks.eq(s, k, f"PaidG{p}", want_t[1])
    for p in ZERG_OWNERS:
        checks.eq(s, k, f"PaidM{p}", want_z[0])
        checks.eq(s, k, f"PaidG{p}", want_z[1])
    # Negative: unplayed seats and the corners get nothing.
    for p in (*UNPLAYED_SEATS, *CORNER_PLAYERS):
        checks.eq(s, k, f"PaidM{p}", 0)
        checks.eq(s, k, f"PaidG{p}", 0)
    # Engine: seat 1's wallet moved by what it was paid.
    checks.eq(s, k, "Seat1M", want_t[0])
    checks.eq(s, k, "Seat1G", want_t[1])


def check_income(checks: Checks) -> None:
    s = "zt_income"
    checks.true(s, "", "played1")
    _paid(checks, s, "n0", 0, 0)
    _paid(checks, s, "n1", 1, 0)
    _paid(checks, s, "n2", 2, 0)
    _paid(checks, s, "n3", 3, 0)
    _paid(checks, s, "con", 2, 0)
    _paid(checks, s, "zg", 0, 1)
    # The timed tick: 5 game s at 1 s, window of one period either side.
    print(f"{s} raw tick: ticks={checks.value(s, '', 'tickTicks')} seat1M={checks.value(s, '', 'tickSeat1M')}")
    checks.between(s, "", "tickTicks", 4, 6)
    checks.eq(s, "", "tickSeat1M", checks.value(s, "", "tickTicks"))


def check_flag_places(checks: Checks, s: str) -> None:
    """Every zone has a flag inside the minimap; the engine holds the
    script's offset; no two flags share a spot. Whether a flag sits on its
    zone on screen is an operator check (OC-ZONE-1)."""
    checks.eq(s, "", "hooked", 2 * ZONES)
    checks.eq(s, "", "flags", ZONES)
    spots: set[tuple[float | None, float | None]] = set()
    for z in range(ZONES):
        x, y = checks.num(s, "", f"x{z}"), checks.num(s, "", f"y{z}")
        print(
            f"{s} raw flag {z}: x={x} y={y} sx={checks.value(s, '', f'sx{z}')} sy={checks.value(s, '', f'sy{z}')} "
            f"w={checks.value(s, '', f'w{z}')}"
        )
        checks.eq(s, "", f"x{z}", checks.value(s, "", f"sx{z}"))
        checks.eq(s, "", f"y{z}", checks.value(s, "", f"sy{z}"))
        checks.eq(s, "", f"w{z}", FLAG_PX)
        checks.between(s, "", f"x{z}", MINIMAP_INSET - FLAG_PX // 2, MINIMAP_INSET + MINIMAP_PX - FLAG_PX // 2)
        checks.between(s, "", f"y{z}", MINIMAP_INSET - FLAG_PX // 2, MINIMAP_INSET + MINIMAP_PX - FLAG_PX // 2)
        spots.add((x, y))
    known = sorted((x, y) for x, y in spots if x is not None and y is not None)
    checks.report(s, "flagSpotsDistinct", len(known) == ZONES, str(known))


def check_chat(checks: Checks) -> None:
    s = "zt_chat"
    for k in ("i0", "i1", "i3", "i4", "i5"):
        for v in ("T", "Z", "TopT"):
            print(
                f"{s} raw {k}{v}: "
                + " ".join(
                    f"{key}={checks.value(s, k + v, key)!r}"
                    for key in ("R", "G", "B", "CA", "Alpha", "Image", "Look", "For1", "For4", "Viewers", "Tip")
                )
            )
    checks.eq(s, "", "c0", 0)
    checks.eq(s, "", "gainT", 1)
    checks.eq(s, "", "c1", 1)
    checks.eq(s, "", "last1", "Terran gained control of X Center.")
    checks.eq(s, "", "c2", 1)
    checks.eq(s, "", "lostT", 1)
    checks.eq(s, "", "gainZa", 0)
    checks.eq(s, "", "c3", 2)
    checks.eq(s, "", "last3", "Terran lost control of X Center.")
    checks.eq(s, "", "gainZ", 1)
    checks.eq(s, "", "c4", 3)
    checks.eq(s, "", "last4", "Zerg gained control of X Center.")
    check_flag_places(checks, s)
    # Minimap flags (R-ZONE-10): engine tint and alpha per viewing team.
    # Seat 1 (Terran) sees the Terran flags only, seat 4 (Zerg) the Zerg ones.
    for k, want_t, want_z in (
        ("i0", NONE_L, NONE_L),
        ("i1", OWN_L, ENEMY_L),
        ("i3", CONTESTED_L, CONTESTED_L),
        ("i4", ENEMY_L, OWN_L),
        ("i5", ENEMY_L, OWN_L),
    ):
        for v, look in (("T", want_t), ("Z", want_z)):
            checks.eq(s, k + v, "Look", look)
            for comp, want in zip("RGB", LOOK_RGB[look], strict=True):
                checks.eq(s, k + v, comp, want)
            checks.eq(s, k + v, "Alpha", LOOK_ALPHA[look])
            checks.eq(s, k + v, "Image", FLAG_IMAGE)
        checks.true(s, k + "T", "For1")
        checks.false(s, k + "T", "For4")
        checks.false(s, k + "Z", "For1")
        checks.true(s, k + "Z", "For4")
        # Each view is for its team's 3 lane seats (1-3 Terran, 4-6 Zerg).
        checks.eq(s, k + "T", "Viewers", 3)
        checks.eq(s, k + "Z", "Viewers", 3)
    # X Top: grey for Terran until i5, where Zerg holds it (enemy).
    for k in ("i0", "i1", "i3", "i4"):
        checks.eq(s, k + "TopT", "Look", NONE_L)
    checks.eq(s, "i5TopT", "Look", ENEMY_L)
    # Tooltips: name, holder word, this zone's income for the viewer.
    for k, v, word, m, g in (
        ("i0", "T", "Unclaimed", "0.00", "0.00"),
        ("i1", "T", "Your team", "1.00", "0.50"),
        ("i1", "Z", "Enemy", "0.00", "0.00"),
        ("i3", "T", "Contested", "0.00", "0.00"),
        ("i5", "Z", "Your team", "1.25", None),
    ):
        tip = checks.need_text(s, k + v, "Tip")
        if tip is None:
            continue
        checks.report(s, f"{k}{v}TipName", tip.startswith("X Center<n/>"), repr(tip[:40]))
        checks.report(s, f"{k}{v}TipWord", f">{word}</c>" in tip, word)
        checks.report(s, f"{k}{v}TipMinerals", f"+{m} /s" in tip, m)
        if g is not None:
            checks.report(s, f"{k}{v}TipGas", tip.endswith(f"+{g} /s"), g)
    # 2 held x 0.5 x 1.25 = 0.625 gas: the cut to 2 places is raw, either way.
    tip5 = checks.text(s, "i5Z", "Tip")
    gas_ok = tip5 is not None and tip5.endswith(("+0.62 /s", "+0.63 /s"))
    checks.report(s, "i5ZTipGas", gas_ok, repr(None if tip5 is None else tip5[-12:]))
    checks.false(s, "", "scene1")


def check_hk(checks: Checks) -> None:
    s = "zt_hk"
    for k in ("t05", "t20", "t40"):
        print(
            f"{s} raw {k}: "
            + " ".join(
                f"{key}={checks.value(s, k, key)!r}"
                for key in (
                    "N",
                    "Burrowed",
                    "Up",
                    "Owner8",
                    "Invuln",
                    "Attack",
                    "TargetOk",
                    "Nearest",
                    "Unburrows",
                    "Enemies",
                    "TargetRaw",
                    "OrderRaw",
                    "ScriptAttacks",
                )
            )
        )
    print(
        f"{s} raw points: bad={checks.value(s, '', 'ptBad')} none={checks.value(s, '', 'ptNone')} "
        f"tries={checks.value(s, '', 'ptTries')}"
    )
    n = hk_size(HK_LEVEL_SEAT1)
    checks.eq(s, "", "periodMs", HK_PERIOD_MS)
    # R-HK-2: one per 3 levels, rounded, at most 20.
    for levels in range(63):
        checks.eq(s, "", f"of{levels}", hk_size(levels))
    checks.eq(s, "", "size75", hk_size(HK_LEVEL_SEAT1 + 5))
    # Negative: an unplayed seat's and a Zerg seat's level do not count.
    checks.eq(s, "", "size7", n)
    checks.eq(s, "", "ptBad", 0)
    checks.eq(s, "", "ptNone", 0)
    checks.false(s, "", "okAtDepot")
    checks.eq(s, "", "packs", 1)
    checks.eq(s, "", "count", n)
    checks.true(s, "", "atOk")
    # Burrowed, player 8, vulnerable; no order before 1 s (negative).
    checks.eq(s, "t05", "N", n)
    checks.eq(s, "t05", "Burrowed", n)
    checks.eq(s, "t05", "Owner8", n)
    checks.eq(s, "t05", "Invuln", 0)
    checks.eq(s, "t05", "Unburrows", 0)
    checks.eq(s, "t05", "Attack", 0)
    checks.eq(s, "t20", "Unburrows", n)
    # Up, each attacking its nearest enemy structure.
    checks.gt(s, "t40", "Enemies", 0)
    checks.eq(s, "t40", "Up", n)
    checks.eq(s, "t40", "Attack", n)
    checks.eq(s, "t40", "TargetOk", n)
    checks.eq(s, "t40", "Nearest", n)
    checks.eq(s, "", "noSeatPacks", 0)


CHECKS = {"rule": check_rule, "income": check_income, "chat": check_chat, "hk": check_hk}


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="zones",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("zones"),
        bank_names=PROFILE_BANKS["zones"],
        galaxy_files=HARNESS_FILES,
        galaxy_includes=tuple(f"scripts/test/zones/{path.stem}" for path in HARNESS_FILES),
        init_calls=(f'gv_dbgGroup = "{selected_group()}";', "gt_ZonesTest_Init();"),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    for z in range(9):
        k = f"z{z}"
        print(
            f"zt_map raw {k}: name={checks.value('zt_map', k, 'Name')!r} state={checks.value('zt_map', k, 'State')} "
            f"structures={checks.value('zt_map', k, 'Structures')!r}"
        )
    group = selected_group()
    for name in GROUPS:
        if group in ("all", name):
            CHECKS[name](checks)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="zones",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("zones"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["zones"],
        ready_section="zones_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
