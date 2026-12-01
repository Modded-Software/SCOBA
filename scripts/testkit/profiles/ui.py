"""UI panel profile (REQ-UI-PANELS).

XP and level-ups must not close the stats or abilities panel. A closed
panel stays closed. Another player's XP does not touch player 1's panels.
The last stat point keeps the stats panel open; a spend at 0 points does
nothing. Visibility is engine state (DialogIsVisible).
"""

from __future__ import annotations

from pathlib import Path

import workpaths
from project_root import project_root

from ..map_builder import TestMapSpec
from ..runner import TestRunSpec
from .registry import PROFILE_BANKS, profile_output

ROOT = project_root()


def map_spec() -> TestMapSpec:
    return TestMapSpec(
        profile="ui",
        source=workpaths.path("SC2_BUILT_MAP"),
        output=profile_output("ui"),
        bank_names=PROFILE_BANKS["ui"],
        galaxy_files=(
            ROOT / "scripts" / "testkit" / "galaxy" / "common.galaxy",
            ROOT / "scripts" / "testkit" / "galaxy" / "ui.galaxy",
        ),
        galaxy_includes=(
            "scripts/test/ui/common",
            "scripts/test/ui/ui",
        ),
        init_calls=("gt_UiTest_Init();",),
    )


def on_ready(ctx, data: dict) -> None:
    return


def _open(checks, section: str, tag: str, stats: int, abil: int) -> None:
    checks.eq(section, tag, "Stats", stats)
    checks.eq(section, tag, "Abil", abil)
    checks.eq(section, tag, "Col", abil)


def _derived(checks, key: str, got) -> None:
    """Computed values go to a 'derived' section so the summary lists them."""
    checks.data.setdefault("derived", {})[key] = got


def _level_up(checks, section: str, before: str, after: str) -> None:
    lb = checks.value(section, before, "Level")
    la = checks.value(section, after, "Level")
    got = None if lb is None or la is None else la - lb
    _derived(checks, f"{section}LevelGain", got)
    checks.eq("derived", "", f"{section}LevelGain", 1)


def check(ctx, data: dict, checks) -> None:
    for error in ctx.errors:
        print(f"{error} FAIL")
        checks.failures += 1
    checks.eq("meta", "", "done", 1)
    checks.eq("meta", "", "hero", 1)
    checks.eq("ui_end", "", "RealClicks", 0)

    # R-UI-1: stats open through XP without level-up.
    _open(checks, "xp_stats", "open", 1, 0)
    _open(checks, "xp_stats", "after", 1, 0)
    checks.eq("xp_stats", "after", "Xp", 10)

    # R-UI-1: stats open through a level-up, 3 points added.
    _open(checks, "lvl_stats", "after", 1, 0)
    _level_up(checks, "lvl_stats", "open", "after")
    checks.eq("lvl_stats", "after", "StatPts", 3)

    # R-UI-1: abilities panel and key column open through XP and a level-up.
    _open(checks, "abil", "open", 0, 1)
    _open(checks, "abil", "xp", 0, 1)
    _open(checks, "abil", "lvl", 0, 1)
    _level_up(checks, "abil", "xp", "lvl")

    # R-UI-2 (negative): closed panels stay closed; HUD buttons show.
    _open(checks, "closed", "before", 0, 0)
    _open(checks, "closed", "after", 0, 0)
    _level_up(checks, "closed", "before", "after")
    checks.eq("closed", "after", "StatsBtn", 1)
    checks.eq("closed", "after", "AbilBtn", 1)

    # R-UI-4 (negative): player 2 does not close player 1's panels.
    _open(checks, "other", "open", 1, 1)
    _open(checks, "other", "after", 1, 1)

    # R-UI-3: last point keeps the panel open; no spend at 0 points.
    checks.eq("spend", "", "first", 1)
    checks.eq("spend", "", "last", 1)
    checks.eq("spend", "last", "Stats", 1)
    checks.eq("spend", "last", "StatPts", 0)
    checks.eq("spend", "", "empty", 0)
    checks.eq("spend", "empty", "Stats", 1)
    checks.eq("spend", "empty", "StatPts", 0)

    # R-UI-4: toggles and the close button still work.
    _open(checks, "toggle", "statsOn", 1, 0)
    _open(checks, "toggle", "statsOff", 0, 0)
    _open(checks, "toggle", "abilOn", 0, 1)
    _open(checks, "toggle", "abilOff", 0, 0)
    _open(checks, "toggle", "abilClose", 0, 0)

    # R-UI-1 integration: a real kill awards XP; both panels stay open.
    checks.eq("kill", "", "enemyDead", 1)
    _open(checks, "kill", "open", 1, 1)
    _open(checks, "kill", "after", 1, 1)
    xp = checks.value("kill", "after", "Xp")
    lb = checks.value("kill", "open", "Level")
    la = checks.value("kill", "after", "Level")
    awarded = xp is not None and la is not None and lb is not None and (xp > 0 or la > lb)
    print(f"kill raw: xp={xp} level {lb}->{la}")
    _derived(checks, "killXpAwarded", awarded)
    checks.true("derived", "", "killXpAwarded")

    check_tips(checks)


SKILLS = 24                     # gf_InitializeAbilitiesButtons
TIP_LINK = "Button/Tooltip/"    # the stock text key of a command button


def cost_line(energy: int, cooldown10: int) -> str:
    """gf_AbilityCostLine: a part that is 0 is left out."""
    parts = []
    if energy > 0:
        parts.append(f"Energy: {energy}")
    if cooldown10 > 0:
        parts.append(f"Cooldown: {cooldown10 // 10}.{cooldown10 % 10} s")
    return "   ".join(parts)


def _tip_ok(checks, name: str, ok: bool, detail: str) -> None:
    status = "PASS" if ok else "FAIL"
    print(f"tips {name}: {detail} {status}")
    checks.results.append({"section": "tips", "tag": "", "key": name, "got": detail, "want": "", "status": status})
    if not ok:
        checks.failures += 1


def check_tips(checks) -> None:
    """R-UI-6: every skill's hover text has its button's description and its cost.

    The data the panel read is script state; the button is checked against
    the engine catalog in the harness. What the hover draws is an operator
    check.
    """
    s = "tips"

    def v(key: str):
        return checks.value(s, "", key)

    checks.eq(s, "", "count", SKILLS)
    hero_energy = v("heroEnergyMax")
    with_cost, too_dear = [], []
    for i in range(v("count") or 0):
        k = f"a{i}"
        abil, face, link = v(f"{k}Abil"), v(f"{k}Face") or "", v(f"{k}Link") or ""
        energy, cooldown, cost = v(f"{k}Energy"), v(f"{k}Cooldown10"), v(f"{k}Cost") or ""
        print(f"{s} raw {k}: abil={abil} valid={v(f'{k}AbilValid')} class={v(f'{k}Scope')} face={face!r} "
              f"faceValid={v(f'{k}FaceValid')} link={link!r} hasCost={v(f'{k}HasCost')} energy={energy} "
              f"cooldown10={cooldown} cost={cost!r}")
        _tip_ok(checks, f"{k} {abil} description", bool(face) and v(f"{k}FaceValid") is True
                and link.startswith(TIP_LINK) and len(link) > len(TIP_LINK), f"face={face!r} link={link!r}")
        want = cost_line(energy or 0, cooldown or 0)
        _tip_ok(checks, f"{k} {abil} cost line", energy is not None and cooldown is not None and cost == want,
                f"got={cost!r} want={want!r}")
        if cost:
            with_cost.append(abil)
        if energy is not None and hero_energy is not None and energy > hero_energy:
            too_dear.append(f"{abil}={energy}")
    # The cost line is in use: not every skill is free.
    _tip_ok(checks, "some skill has a cost", len(with_cost) > 0, f"with cost: {len(with_cost)} of {v('count')}")
    # Raw, no verdict: skills the hero cannot pay with a full bar (R-PROG-1).
    print(f"{s} raw: hero max energy={hero_energy}; skills above it: {too_dear}")
    # Negative: no ability, no button. No cost, no line.
    checks.eq(s, "", "noneFace", "")
    checks.eq(s, "", "emptyFace", "")
    checks.eq(s, "", "costNone", "")
    checks.eq(s, "", "costEnergy", "Energy: 50")
    checks.eq(s, "", "costCooldown", "Cooldown: 10.5 s")
    checks.eq(s, "", "costBoth", "Energy: 75   Cooldown: 10.0 s")


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="ui",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("ui"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["ui"],
        ready_section="ui_start",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
