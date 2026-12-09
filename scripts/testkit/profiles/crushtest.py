"""Crush test: Goliaths and Queens remove the grass they walk into; Marines do not.

Group `crush`. Targets are tall grass plants on open land, read from the
built map's crush table (scripts/app/data/flora_crush.galaxy), so indices
match the game. The sink is checked by the doodad's height samples and the
doodad actor lookup after the fade. How the fade, sink, rock and debris look
are operator checks: a script cannot read an actor's pose.

Group `foot` (scripts/footfall/fx.py). Every footfall unit walks dry ground:
each of its feet shows the dust actor of its size, foot 1 its sound, no
splash, and nothing of another size. The dust of every foot stands beside
the walked path, with feet on both sides (an effect that misses its attach
point plays at the unit origin, on the path). A Marine shows none. How the
dust and the sounds look and sound are operator checks. Its walkers and
checks: crushtest_foot.py; its strip: crushtest_strip.py; the walk pace:
crushtest_pace.py.
"""

from __future__ import annotations

import itertools
import math
import os
import re
from pathlib import Path

import workpaths
from flora import terrain as terrain_mod
from flora.crush import DATA_FILE
from mapbuild.terrain import built_ground_offset
from project_root import project_root
from testkit.bank import BankData
from testkit.checks import Checks
from testkit.map_builder import TestMapSpec
from testkit.runner import TestContext, TestRunSpec

from .crushtest_foot import POSE_RE, built_path, built_walkers, check_foot, check_pace
from .crushtest_strip import (
    EDGE,
    FOOT_BACK,
    FOOT_BLOCKED_MAX,
    FOOT_HALF,
    FOOT_STRIP,
    FOOT_WALK,
    check_strip,
    foot_strips,
)
from .crushtest_sway import check_hero_ring, check_rings, check_solids
from .registry import PROFILE_BANKS, profile_output

ROOT = project_root()
GROUPS = ("crush", "foot")


type Target = tuple[int, float, float]  # crush table index, x, y
type Group = tuple[tuple[float, float], list[Target]]  # walker spawn, targets in walk order


class TooFewGroups(ValueError):
    def __init__(self, found: int) -> None:
        super().__init__(f"crush test: only {found} target groups on open land")


class UnknownGroup(SystemExit):
    """SC2_TEST_GROUP names no crushtest group."""

    def __init__(self, group: str) -> None:
        super().__init__(f"unknown crushtest group: {group}; choose all or one of {', '.join(GROUPS)}")


def selected_group() -> str:
    group = os.environ.get("SC2_TEST_GROUP", "all")
    if group != "all" and group not in GROUPS:
        raise UnknownGroup(group)
    return group


def runs(group: str) -> bool:
    return selected_group() in ("all", group)


def targets_galaxy_path() -> Path:
    return workpaths.path("SC2_TESTKIT") / "crushtest" / "crushtest_targets.galaxy"


# The hero: a Marine made player 0's hero (gv_tPSUNIT[HERO_SLOT]): its small
# ring leans the plants and crushes none (operator 2026-12-09). Right after the
# Marine, while the running count of removals is still 0.
WALKERS = (("marine", "Marine"), ("hero", "Marine"), ("goliath", "Goliath"), ("queen", "Queen"))
NON_CRUSHERS = ("marine", "hero")
HERO_SLOT = 0
HERO_KIND = "ZerusTallGrassCluster"  # operator 2026-12-09: the hero must bend the tall grass
# The hero (a Marine, radius 0.375) stops HERO_GAP outside a plant's edge, west of
# it (it comes from the west). Plant radius: 1.5 x effect size (sway.galaxy
# c_SWAY_PLANT_RADIUS). Full lean reaches 0.5 x 0.375 = 0.19 past the edge and
# fades to 0 at 0.375 (operator 2026-12-09: reach 0.5). The last target is the
# negative: the hero stops HERO_GAP_FAR out, where the ring must not reach.
PLANT_RADIUS = 1.5
HERO_GAP = 0.1
HERO_GAP_FAR = 0.9
PER_WALKER = 3
CHAIN_MAX = 12.0  # next target within this of the previous one
GROUP_GAP = 30.0  # walker groups this far apart
SPAWN_BACK = 4.0


def crush_table() -> list[Target]:
    text = (built_path() / DATA_FILE).read_text(encoding="utf-8")
    return [
        (int(i), float(x), float(y))
        for i, x, y in re.findall(r"gv_crushX\[(\d+)\] = ([\d.]+); gv_crushY\[\d+\] = ([\d.]+); gv_crushZ", text)
    ]


def kinds() -> dict[int, str]:
    """Crush table row -> its doodad type."""
    text = (built_path() / DATA_FILE).read_text(encoding="utf-8")
    names = dict(re.findall(r'gv_crushKindName\[(\d+)\] = "(\w+)";', text))
    return {int(i): names[k] for i, k in re.findall(r"gv_crushKind\[(\d+)\] = (\d+);", text)}


def sizes() -> dict[int, float]:
    """Crush table row -> its effect size (gv_crushS; the hero ring reads its edge from it)."""
    text = (built_path() / DATA_FILE).read_text(encoding="utf-8")
    return {int(i): float(s) for i, s in re.findall(r"gv_crushS\[(\d+)\] = ([\d.]+);", text)}


def _chain(start: Target, land: list[Target], used: set[int]) -> list[Target]:
    chain = [start]
    while len(chain) < PER_WALKER:
        last = chain[-1]
        near = [
            r
            for r in land
            if r[0] not in used and r not in chain and math.hypot(r[1] - last[1], r[2] - last[2]) <= CHAIN_MAX
        ]
        if not near:
            break
        chain.append(min(near, key=lambda r: math.hypot(r[1] - last[1], r[2] - last[2])))
    return chain


def groups() -> list[Group]:
    """One chain of plants per walker, far apart; the hero's of HERO_KIND only."""
    t = terrain_mod.load(built_path(), built_ground_offset())
    kind = kinds()

    def open_land(x: float, y: float) -> bool:
        cx, cy = math.floor(x), math.floor(y)
        return (
            EDGE <= cx < 256 - EDGE and EDGE <= cy < 256 - EDGE and bool(t.pathable[cy, cx]) and not bool(t.wet[cy, cx])
        )

    land = [r for r in crush_table() if open_land(r[1], r[2]) and open_land(r[1] - SPAWN_BACK, r[2])]
    out: list[Group] = []
    used: set[int] = set()
    for section, _kind in WALKERS:
        pool = [r for r in land if kind.get(r[0]) == HERO_KIND] if section == "hero" else land
        for start in pool:
            near = any(math.hypot(start[1] - g[1][0][1], start[2] - g[1][0][2]) < GROUP_GAP for g in out)
            if start[0] in used or near:
                continue
            chain = _chain(start, pool, used)
            if len(chain) == PER_WALKER:
                used.update(r[0] for r in chain)
                out.append(((start[1] - SPAWN_BACK, start[2]), chain))
                break
    if len(out) < len(WALKERS):
        raise TooFewGroups(len(out))
    return out


# Raw (no check): after a section, the plants still posed and the heroes in
# gv_tPSUNIT, to find what holds a slot once the walker is gone.
LIVE_RAW = """// Generated by scripts/testkit/profiles/crushtest.py.
void gf_CtLiveRaw (string lp_section) {
    int lv_s;
    int lv_i;
    int lv_h;
    int lv_free = 0;
    bool lv_held;
    fixed lv_r;
    string lv_live = "";
    string lv_heroes = "";
    point lv_p;

    for (lv_s = 0; lv_s < c_SWAY_SLOTS; lv_s += 1) {
        lv_i = gv_swayIndex[lv_s];
        if (lv_i < 0) {
            continue;
        }
        lv_live = lv_live + IntToString(lv_i) + ":" + FixedToString(gv_crushX[lv_i], 1);
        lv_live = lv_live + "," + FixedToString(gv_crushY[lv_i], 1) + ";";
        // Held by a live hero's ring (the map's own heroes walk: ToshSCOBA,
        // run 20261209-185206): ring + plant radius + 1.0 for its walk since.
        lv_held = false;
        for (lv_h = 0; lv_h < c_SWAY_HEROES; lv_h += 1) {
            if (gf_SwayHeroLeans(gv_tPSUNIT[lv_h]) && !gv_swaySolid[lv_s]) {
                lv_r = c_SWAY_HERO_REACH * c_SWAY_TILT_REACH;
                lv_r = lv_r * UnitGetPropertyFixed(gv_tPSUNIT[lv_h], c_unitPropRadius, c_unitPropCurrent);
                lv_r = lv_r + c_SWAY_PLANT_RADIUS * gv_crushS[lv_i] + 1.0;
                lv_p = Point(gv_crushX[lv_i], gv_crushY[lv_i]);
                lv_held = lv_held || (DistanceBetweenPoints(lv_p, UnitGetPosition(gv_tPSUNIT[lv_h])) < lv_r);
            }
        }
        if (!lv_held) {
            lv_free += 1;
        }
    }
    BankValueSetFromInt(gv_dbgBank, lp_section, "swayLiveFree", lv_free);
    for (lv_s = 0; lv_s < c_SWAY_HEROES; lv_s += 1) {
        if ((gv_tPSUNIT[lv_s] != null) && UnitIsAlive(gv_tPSUNIT[lv_s])) {
            lv_p = UnitGetPosition(gv_tPSUNIT[lv_s]);
            lv_heroes = lv_heroes + IntToString(lv_s) + ":" + UnitGetType(gv_tPSUNIT[lv_s]) + "@";
            lv_heroes = lv_heroes + FixedToString(PointGetX(lv_p), 1) + "," + FixedToString(PointGetY(lv_p), 1) + ";";
        }
    }
    BankValueSetFromString(gv_dbgBank, lp_section, "liveAfterAt", lv_live);
    BankValueSetFromString(gv_dbgBank, lp_section, "heroesAfter", lv_heroes);
}
"""


def targets_galaxy() -> tuple[str, list[Group]]:
    lines = [
        *LIVE_RAW.splitlines(),
        "void gf_CrushTestTargets () {",
        "    unit lv_u;",
        f"    unit lv_was = gv_tPSUNIT[{HERO_SLOT}];",
        "    int lv_rings0;",
        "    int lv_shakes0;",
    ]
    picked: list[Group] = []
    if runs("crush"):
        picked = groups()
        size = sizes()

        for (section, kind), (spawn, chain) in zip(WALKERS, picked, strict=True):
            lines.append(f'    lv_u = gf_CtSpawn("{kind}", {spawn[0]:.3f}, {spawn[1]:.3f});')
            if section == "hero":
                lines.append(f"    gv_tPSUNIT[{HERO_SLOT}] = lv_u;")
                lines.append("    lv_rings0 = gv_swayHeroRings;")
                lines.append("    lv_shakes0 = gv_swayHeroShakes;")
                lines.append("    gv_swayHeroPeak = 0.0;")
            for k, (i, _x, _y) in enumerate(chain):
                gap = HERO_GAP_FAR if k == PER_WALKER - 1 else HERO_GAP
                back = PLANT_RADIUS * size[i] + gap if section == "hero" else 0.0
                lines.append(f'    gf_CtWalk("{section}", "t{k}", lv_u, {i}, {back:.3f});')
            if section == "hero":
                lines.append('    BankValueSetFromInt(gv_dbgBank, "hero", "heroRings", gv_swayHeroRings - lv_rings0);')
                shakes = "gv_swayHeroShakes - lv_shakes0"
                lines.append(f'    BankValueSetFromInt(gv_dbgBank, "hero", "heroShakes", {shakes});')
                lines.append('    BankValueSetFromFixed(gv_dbgBank, "hero", "heroShakePeak", gv_swayHeroPeak);')
            lines.append(f'    gf_CtEnd("{section}", lv_u);')
            lines.append(f'    gf_CtLiveRaw("{section}");')
            if section == "hero":
                lines.append(f"    gv_tPSUNIT[{HERO_SLOT}] = lv_was;")
    if runs("foot"):
        # One strip for every walker: gf_CtFoot ends with its walker removed
        # before the next one starts. The engine picks the strip.
        spawns = foot_strips(built_path())
        print(f"foot strip candidates: {spawns}")
        box = f"{FOOT_BACK}, {FOOT_STRIP}, {FOOT_HALF}"
        for i, (x, y) in enumerate(spawns):
            lines.append(f"    gf_CtStripTry({i}, {x:.3f}, {y:.3f}, {box}, {FOOT_BLOCKED_MAX});")
        lines.append(f"    gf_CtStripDone({len(spawns)}, {box});")
        lines.append("    if (gv_ctStripFound) {")
        # Before the game starts: a pace that cannot be read stops the build here.
        walkers, found = built_walkers()
        print(f"foot paces: {found}")
        print(f"foot ticks at most: {[(w.kind, w.ticks) for w in walkers]}")
        for w in walkers:
            names = f'"{w.section}", "{w.kind}", "{w.own}", "{w.other}"'
            place = f"gv_ctStripX, gv_ctStripY, {FOOT_WALK:.1f}, {w.ticks}"
            lines.append(f"        gf_CtFoot({names}, {w.feet}, {place});")
        lines.append("    }")
    lines.append("}")
    return "\n".join(lines) + "\n", picked


def map_spec() -> TestMapSpec:
    text, picked = targets_galaxy()
    print(f"crush group: {selected_group()}; targets: {[[r[0] for r in chain] for _s, chain in picked]}")
    targets_galaxy_path().parent.mkdir(parents=True, exist_ok=True)
    targets_galaxy_path().write_text(text, encoding="utf-8")
    galaxy = ROOT / "scripts" / "testkit" / "galaxy"
    return TestMapSpec(
        profile="crushtest",
        source=built_path(),
        output=profile_output("crushtest"),
        bank_names=PROFILE_BANKS["crushtest"],
        galaxy_files=(galaxy / "common.galaxy", galaxy / "crushtest.galaxy", targets_galaxy_path()),
        galaxy_includes=(
            "scripts/test/crushtest/common",
            "scripts/test/crushtest/crushtest",
            "scripts/test/crushtest/crushtest_targets",
        ),
        init_calls=("gt_CrushTest_Init();",),
    )


def on_ready(ctx: TestContext, data: BankData) -> None:
    return


def check(ctx: TestContext, data: BankData, checks: Checks) -> None:
    checks.eq("meta", "", "done", 1)
    checks.gt("meta", "", "count", 0)
    check_solids(checks)
    if runs("crush"):
        check_crush(data, checks)
        for section, _kind in WALKERS:
            if section == "hero":
                check_hero_ring(checks, section, PER_WALKER)
            else:
                check_rings(checks, section, section not in NON_CRUSHERS)
    if runs("foot"):
        spawn = check_strip(checks)
        walkers, found = built_walkers()
        for walker in walkers:
            check_foot(checks, walker, spawn)
            if walker.plays:
                check_pace(checks, walker, found[walker.actor])


def check_crush(data: BankData, checks: Checks) -> None:
    for section, _kind in WALKERS:
        print(f"{section} raw: {data.get(section, {})}")
        for k in range(PER_WALKER):
            checks.true(section, "", f"t{k}Arrived")
            if section in NON_CRUSHERS:
                checks.false(section, "", f"t{k}Gone")  # negative case
            else:
                checks.true(section, "", f"t{k}Gone")
            if section == "marine":
                checks.eq(section, "", f"t{k}Pose", -1)  # negative: a plain Marine leans nothing
    # Negative case: the Marine and the hero walks remove nothing at all.
    checks.eq("marine", "", "removed", 0)
    checks.eq("hero", "", "removed", 0)
    checks.gt("goliath", "", "removed", PER_WALKER - 1)
    checks.gt("queen", "", "removed", 2 * PER_WALKER - 1)
    # Crushed doodads fade through their own actor: every removal is a fade
    # (negative case: none fell back to the instant removal).
    for section, _kind in WALKERS:
        checks.eq(section, "", "faded", checks.value(section, "", "removed"))
        # Each fade sinks and rocks, and its doodad actor is destroyed after
        # the fade (REQ-FLORA-CRUSH 8-10).
        checks.eq(section, "", "sunk", checks.value(section, "", "removed"))
        checks.eq(section, "", "destroyed", checks.value(section, "", "removed"))
    for section, _kind in WALKERS:
        for k in range(PER_WALKER):
            _check_sink(checks, section, f"t{k}")
            if section not in NON_CRUSHERS:
                check_pose(checks, data, section, f"t{k}")


def _has_text(checks: Checks, section: str, key: str, want: str | None) -> None:
    """Actor text (ActorGetText): empty without the actor. want None = must be
    empty; "" = must be non-empty; else must name want."""
    value = checks.value(section, "", key)
    if not isinstance(value, str):
        checks.report(section, key, False, f"not recorded as text: {value!r}")
        return
    got = value
    if want is None:
        ok, need = got == "", "empty"
    elif want == "":
        ok, need = got != "", "an actor"
    else:
        ok, need = want in got, want
    checks.report(section, key, ok, f"got={got[:120]!r} want={need}")


FADE_S = 5.0  # c_CRUSH_FADE
MIN_SAMPLES = 6
DRIFT_MAX = 0.05  # x and y stay put: the doodad only goes down
SINK_SHARE = 0.5  # at least half the expected drop between two samples (wide window)


type Pose = tuple[float, float, float]


def _poses(data: BankData, slot: int, kind: str) -> list[tuple[float, Pose, str]]:
    """(seconds since the sink began, x y z, raw text) per sample of one slot."""
    sink = data.get("sink", {})
    out: list[tuple[float, Pose, str]] = []
    for n in range(16):
        text, t = sink.get(f"s{slot}{kind}{n}"), sink.get(f"s{slot}t{n}")
        if not isinstance(text, str) or not isinstance(t, int | float):
            break
        m = POSE_RE.search(text)
        if m:
            out.append((float(t), (float(m.group(1)), float(m.group(2)), float(m.group(3))), text))
    return out


def check_pose(checks: Checks, data: BankData, section: str, key: str) -> None:
    """REQ-FLORA-CRUSH 8: the doodad actor goes down over the fade, in place."""
    slot = checks.whole(section, "", f"{key}Slot")
    sink = data.get("sink", {})
    z0, depth = sink.get(f"s{slot}z0"), sink.get(f"s{slot}depth")
    poses = _poses(data, slot if slot is not None else -1, "d")
    print(f"{section} {key} sink raw: z0={z0} depth={depth} doodad={[(round(t, 3), p) for t, p, _ in poses]}")
    print(f"{section} {key} doodad text raw: {[text[:160] for _t, _p, text in poses[:3]]}")
    name = f"{key} doodad sinks in place"
    if len(poses) < MIN_SAMPLES or not isinstance(z0, int | float) or not isinstance(depth, int | float):
        checks.report(section, name, False, f"samples={len(poses)} z0={z0} depth={depth}")
        return
    (t_a, (xa, ya, za), _), (t_b, (_xb, _yb, zb), _) = poses[0], poses[-1]
    zs = [p[2] for _t, p, _ in poses]
    falls = all(b <= a + 0.01 for a, b in itertools.pairwise(zs))  # negative: never rises
    drift = max(max(abs(p[0] - xa), abs(p[1] - ya)) for _t, p, _ in poses)  # negative: no sideways slide
    want_drop = SINK_SHARE * depth * (min(t_b, FADE_S) - t_a) / FADE_S
    floor_ok = min(zs) >= z0 - depth - 0.05  # negative: no deeper than the target
    ok = falls and drift <= DRIFT_MAX and za - zb >= want_drop and floor_ok
    detail = (
        f"z {za:.3f}->{zb:.3f} over {t_a:.2f}-{t_b:.2f}s want drop>={want_drop:.3f}"
        f" falls={falls} drift={drift:.3f} min={min(zs):.3f} floor={z0 - depth:.3f}"
    )
    checks.report(section, name, ok, detail)


def _check_sink(checks: Checks, section: str, key: str) -> None:
    """REQ-FLORA-CRUSH 8-10: the sink runs, the doodad actor is gone after the fade."""
    if section in NON_CRUSHERS:
        checks.eq(section, "", f"{key}Slot", -1)  # negative: nothing sinks
        _has_text(checks, section, f"{key}DoodadLate", "")  # negative: nothing destroyed
        return
    checks.at_least(section, "", f"{key}Slot", 0)
    _has_text(checks, section, f"{key}DoodadEarly", "")  # negative: not gone before the fade ends
    checks.true(section, "", f"{key}LiveEarly")
    checks.false(section, "", f"{key}LiveLate")
    _has_text(checks, section, f"{key}DoodadLate", None)
    _has_text(checks, section, f"{key}HandleLate", None)


def run_spec(launch_timeout_s: float, case_timeout_s: float, run_root: Path) -> TestRunSpec:
    return TestRunSpec(
        profile="crushtest",
        map_name="SCOBA.SC2Map",
        map_source=profile_output("crushtest"),
        map_cache_name="SCOBA.SC2Map",
        bank_names=PROFILE_BANKS["crushtest"],
        ready_section="meta",
        ready_key="ready",
        launch_timeout_s=launch_timeout_s,
        case_timeout_s=case_timeout_s,
        run_root=run_root,
        on_ready=on_ready,
        check=check,
    )
