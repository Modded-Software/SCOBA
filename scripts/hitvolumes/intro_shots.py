"""Intro shot table (SPEC-INTRO 3.4). Single source for the map and the host tests.

Writes src/SCOBA.SC2Map/scripts/app/data/intro_shots.galaxy. The build
validator checks that the file equals this output.

Run from scripts/: uv run python -m hitvolumes.intro_shots [--check]
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

from project_root import project_root

from .intro_camera import (
    ARC_RAMP,
    BEAT,
    DOLLY_DIST,
    EASES,
    ROW_FIELDS,
    VAR_NONE,
    VAR_TARGET,
    VAR_YAW,
    Shot,
    dolly_dist,
    dolly_k,
    start_eye,
)

DATA_FILE = Path("scripts") / "app" / "data" / "intro_shots.galaxy"

WATER = 7.15
BOUNDS = 254.0
TICK = 0.0625

BC = (103.8, 153.2)
X = (125.3, 118.8)
HYBRID = (194.4, 193.1)
# S4 eye exactly at (193.5, 164.5), height 10.2 (operator 2026-11-18),
# looking at the Hybrid (ground + 3). Yaw, pitch and arm from the built
# terrain: Hybrid ground 8.76, so target height 11.76.
S4_EYE = (193.5, 164.5)
S4_EYE_Z = 10.2
S4_TZ = 3.0
S4_GROUND = 8.76
_S4_FLAT = math.hypot(HYBRID[0] - S4_EYE[0], HYBRID[1] - S4_EYE[1])
S4_YAW = round(math.degrees(math.atan2(HYBRID[1] - S4_EYE[1], HYBRID[0] - S4_EYE[0])), 2)
S4_PITCH = round(math.degrees(math.atan2(S4_EYE_Z - (S4_GROUND + S4_TZ), _S4_FLAT)), 2)
S4_DIST = round(math.hypot(_S4_FLAT, S4_EYE_Z - (S4_GROUND + S4_TZ)), 2)
HIVE = (21.0, 9.0)
NYDUS = (59.0, 59.0)
PSI = (240.0, 248.0)
# The placed Predator nearest the Tosh spawn (Terran Jungle Left, region
# 12). S8 roams the Right jungle's Predator pair instead (operator
# 2026-11-29).
PREDATOR = (177.84, 135.15)
# S8 roams (operator 2026-11-17: not attached to the Predator), looking along
# the path. Operator 2026-11-29: back to the Right jungle (region 13), the
# Predator pair at (117.7, 157.1) and (116.1, 166.5) passed on the east;
# start 2 cells north of the first one (was 150.0), 17.5 cells over 12 beats.
JUNGLE_START = (120.0, 152.0)
JUNGLE_END = (120.0, 169.5)
# Region centres in built (x2) cells, from src Regions 12 and 13.
JUNGLE_LEFT = (184.0594, 121.641)
JUNGLE_RIGHT = (124.3554, 178.794)
JUNGLE_R = 24.0
BRAMBLE = (194.85, 162.8)  # S4 eye: survey spot 3 cells back along the yaw (operator 2026-11-17)
# S1: the eye sits at the Brakk mob boss (Objects) and looks at the
# battlecruiser (operator 2026-11-17). Target = eye + arm along the yaw.
BRAKK = (14.9558, 113.3615)
BRAKK_YAW = round(math.degrees(math.atan2(BC[1] - BRAKK[1], BC[0] - BRAKK[0])), 2)
S1_D0, S1_D1 = 8.0, 14.0
S1_Z = 14.0  # target height: the eye looks up from below it and must clear the ridge
# S1 focus far out (operator 2026-11-18, option 2): the Zerus trees ahead are
# 26..58 from the eye, the BC about 97. Focus 60, near 2.0: full near blur
# closer than 37.5, fading out by 56; the BC beyond stays sharp.
S1_FOCUS = 60.0
# S1 eye to the left of the Brakk facing. Left = Brakk yaw + 90. 0.5
# (operator 2026-11-18), 1.0 (operator 2026-11-20: 0.5 more, keep
# targeting the BC): the yaw turns from the new eye onto the BC.
S1_LEFT = 1.0
S1_EYE = (
    BRAKK[0] + S1_LEFT * math.cos(math.radians(BRAKK_YAW + 90)),
    BRAKK[1] + S1_LEFT * math.sin(math.radians(BRAKK_YAW + 90)),
)
S1_YAW = round(math.degrees(math.atan2(BC[1] - S1_EYE[1], BC[0] - S1_EYE[0])), 2)


def _ahead(d: float, pitch: float) -> tuple[float, float]:
    h = d * math.cos(math.radians(pitch))
    return (
        round(S1_EYE[0] + h * math.cos(math.radians(S1_YAW)), 2),
        round(S1_EYE[1] + h * math.sin(math.radians(S1_YAW)), 2),
    )


# Pitched far up to show the battlecruiser overhead (operator 2026-11-17).
S1_P0, S1_P1 = -25.0, -45.0
S1_T0 = _ahead(S1_D0, S1_P0)
S1_T1 = _ahead(S1_D1, S1_P1)

# Survey ground (out/SCOBA256.SC2Map, scripts/flora/terrain.py) under the
# S1 and S2 targets, all under water.
S1_GROUND = (5.67, 5.59)
S2_GROUND = (4.16, 4.17)
# Absolute heights SPEC-INTRO 3.4 asks for: z start, z end.
ABSOLUTE = {"S2 Line": (WATER + 1.2, WATER + 1.2)}

# Lengths in whole beats of the 102 bpm theme (operator 2026-11-28):
# 20/20/17/10/7/10/12/12/14 = 122 beats, about 71.76 s (was 72 s of seconds).
SHOTS: tuple[Shot, ...] = (
    Shot(
        name="S1 Pride",
        beats=20,
        ease="E",
        x0=S1_T0[0],
        y0=S1_T0[1],
        x1=S1_T1[0],
        y1=S1_T1[1],
        z0=S1_Z,
        z1=S1_Z,
        yaw0=S1_YAW,
        yaw1=S1_YAW,
        pitch0=S1_P0,
        pitch1=S1_P1,
        dist0=S1_D0,
        dist1=S1_D1,
        fov0=50,
        fov1=40,
        dof=False,
        variant=VAR_NONE,
        near=2.0,  # more near DOF (operator 2026-11-18)
        far=0.0,
        focus=S1_FOCUS,
    ),
    Shot(
        name="S2 Line",
        beats=20,
        ease="L",
        x0=119.6,
        y0=113.1,
        x1=131.0,
        y1=124.5,
        z0=round(WATER + 1.2 - S2_GROUND[0], 2),
        z1=round(WATER + 1.2 - S2_GROUND[1], 2),
        yaw0=135,
        yaw1=135,
        pitch0=6,
        pitch1=6,
        dist0=16,
        dist1=16,
        fov0=50,
        fov1=50,
        dof=True,
        variant=VAR_TARGET,
    ),
    # S3 and S6: 1.5x the arm, FOV narrowed to keep the framing (operator
    # 2026-11-18: farther, tighter lens). S3 was 150 / 22, S6 66 / 55.
    Shot(
        name="S3 Map",
        beats=17,
        ease="E",
        x0=X[0],
        y0=X[1],
        x1=X[0],
        y1=X[1],
        z0=0,
        z1=0,
        yaw0=45,
        yaw1=75,
        pitch0=80,
        pitch1=80,
        dist0=225,
        dist1=225,
        fov0=14.8,
        fov1=14.8,
        dof=False,
        variant=VAR_NONE,
        near=1.3,
    ),
    Shot(
        name="S4 Brambles",
        beats=10,
        ease="E",
        x0=HYBRID[0],
        y0=HYBRID[1],
        x1=HYBRID[0],
        y1=HYBRID[1],
        z0=S4_TZ,
        z1=S4_TZ,
        yaw0=S4_YAW,
        yaw1=S4_YAW,
        pitch0=S4_PITCH,
        pitch1=S4_PITCH,
        dist0=S4_DIST,
        dist1=S4_DIST,
        fov0=70,
        fov1=45,
        dof=False,
        variant=VAR_NONE,
    ),
    Shot(
        name="S5 Shackled",
        beats=7,
        ease="E",
        x0=HYBRID[0],
        y0=HYBRID[1],
        x1=HYBRID[0],
        y1=HYBRID[1],
        z0=4,
        z1=4,
        yaw0=90.8,
        yaw1=90.8,
        pitch0=8,
        pitch1=8,
        dist0=18,
        dist1=12,
        fov0=48,
        fov1=44,
        dof=False,
        variant=VAR_NONE,
        near=0.3,
        far=0.15,
    ),
    # S6 orbit at half the rate (operator 2026-11-18): 20 degrees, was 40.
    Shot(
        name="S6 Overmind",
        beats=10,
        ease="A",
        x0=HIVE[0],
        y0=HIVE[1],
        x1=HIVE[0],
        y1=HIVE[1],
        z0=3,
        z1=3,
        yaw0=215,
        yaw1=235,
        pitch0=18,
        pitch1=18,
        dist0=99,
        dist1=99,
        fov0=38.3,
        fov1=38.3,
        dof=False,
        variant=VAR_YAW,
        near=1.5,  # near DOF: 4.0 was too much (operator 2026-11-18)
        far=0.3,
    ),
    # S7: smoothstep since 2026-11-28, so the cut at CUT_U lands mid-motion
    # (out-cubic was nearly stopped there). The pitch up, was 3 s then 7.
    Shot(
        name="S7 Worm",
        beats=12,
        ease="E",
        x0=NYDUS[0],
        y0=NYDUS[1],
        x1=NYDUS[0],
        y1=NYDUS[1],
        z0=6,
        z1=12,
        yaw0=225,
        yaw1=225,
        pitch0=-20,
        pitch1=-35,
        dist0=9,
        dist1=9,
        fov0=80,
        fov1=80,
        dof=False,
        variant=VAR_NONE,
        near=6.0,  # near DOF up (operator 2026-11-18: 2.0, 4.0, then 6.0)
    ),
    Shot(
        name="S8 Jungle",
        beats=12,
        ease="L",
        x0=JUNGLE_START[0],
        y0=JUNGLE_START[1],
        x1=JUNGLE_END[0],
        y1=JUNGLE_END[1],
        z0=2,
        z1=2,
        yaw0=90,
        yaw1=90,
        pitch0=12,
        pitch1=12,
        dist0=6,
        dist1=6,
        fov0=60,
        fov1=60,
        dof=False,
        variant=VAR_NONE,
        near=2.0,
        far=1.5,
    ),
    Shot(
        name="S9 Decimator",
        beats=14,
        ease="Z",
        x0=PSI[0],
        y0=PSI[1],
        x1=PSI[0],
        y1=PSI[1],
        z0=4,
        z1=4,
        yaw0=45,
        yaw1=45,
        pitch0=10,
        pitch1=10,
        dist0=DOLLY_DIST,
        dist1=round(dolly_dist(24), 1),
        fov0=70,
        fov1=24,
        dof=False,
        variant=VAR_NONE,
        near=2.0,
    ),
)
# The crash zoom after SPACE is the hero drop's (core/hero_drop.galaxy,
# SPEC-HERO-DROP 3a), not a row here.
LOOP_LENGTH = sum(s.length for s in SHOTS)


def _f(v: float) -> str:
    return f"{v:.4f}"


# S6 foreground pods (operator 2026-11-20): three empty Zerg drop pods in
# the near view of the first Overmind orbit. Ahead of the eye at the middle
# yaw of the orbit, along the view line, and to its left (+) or right (-).
# Closer (operator 2026-11-20; was 64, 70, 76): the eye is 33.6 above
# the ground, so ground nearer than about 54 is under the frame.
# Closer again and apart (operator 2026-11-20; was 54, 58, 62 and -3, 3,
# 0): the nearest lands at the lower edge of the frame.
S6_POD_AHEAD = (46.0, 52.0, 60.0)
S6_POD_SIDE = (-6.0, 6.0, 0.0)


def s6_row() -> int:
    return next(i for i, s in enumerate(SHOTS) if s.name.startswith("S6"))


def s7_row() -> int:
    return next(i for i, s in enumerate(SHOTS) if s.name.startswith("S7"))


def s7_eye() -> tuple[float, float]:
    ex, ey, _ = start_eye(SHOTS[s7_row()])
    return (round(ex, 2), round(ey, 2))


def s6_pods() -> tuple[tuple[float, float], ...]:
    s6 = SHOTS[s6_row()]
    yaw = (s6.yaw0 + s6.yaw1) / 2.0
    ex, ey, _ = start_eye(s6, yaw)
    a, left = math.radians(yaw), math.radians(yaw + 90.0)
    return tuple(
        (round(ex + d * math.cos(a) + side * math.cos(left), 2), round(ey + d * math.sin(a) + side * math.sin(left), 2))
        for d, side in zip(S6_POD_AHEAD, S6_POD_SIDE, strict=True)
    )


# A permanent Zerus tree just behind the S2 start eye (operator 2026-11-20):
# its leaves come into close view. The first-pass start (left to right,
# the southwest, Zerg side of the river); TREE_BACK cells behind the eye
# on the view line. Variation 4. Scale 75 % as an editor doodad: the map's
# ZerusTree actor scale (ActorData: random 4..6, mid 5, z x1.4) times 0.75.
TREE_BACK = 0.5  # operator 2026-11-21: closer to the camera path (was 1.0, 2.0, 3.0)
TREE_VARIATION = 4
TREE_DOODAD_SCALE = 0.75 * 0.85  # operator 2026-11-21: 15 % smaller (was 75 %, 100 %, 200 %, 275 %, 300 %)
TREE_ACTOR_SCALE = 5.0
TREE_ACTOR_Z = 1.4
# A second tree (operator 2026-11-20): TREE2_ALONG cells further down the
# camera's first-pass path, as far behind the eye as the first, 75 % of
# the first, turned.
TREE2_ALONG = 8.0  # operator 2026-11-21: 8 cells (2.0 was too close to the first)
TREE2_DOODAD_SCALE = TREE_DOODAD_SCALE * 0.75  # 75 % of the first tree (operator 2026-11-20: both, relative)
TREE2_VARIATION = 7  # operator 2026-11-21: not the first's (was TREE_VARIATION, 4)
TREE2_FACING = 135.0  # the first tree keeps the actor's own facing, 0
TREE2_BACK = 1.25  # operator 2026-11-21: further from the camera path than the first (was 1.0, TREE_BACK 0.5)


def s2_tree() -> tuple[float, float]:
    s2 = next(s for s in SHOTS if s.name.startswith("S2"))
    ex, ey, _ = start_eye(s2)
    back = math.radians(s2.yaw0 + 180.0)
    return (round(ex + TREE_BACK * math.cos(back), 2), round(ey + TREE_BACK * math.sin(back), 2))


def s2_tree2() -> tuple[float, float]:
    s2 = next(s for s in SHOTS if s.name.startswith("S2"))
    tx, ty = s2_tree()
    n = math.hypot(s2.x1 - s2.x0, s2.y1 - s2.y0)
    back = math.radians(s2.yaw0 + 180.0)
    extra = TREE2_BACK - TREE_BACK
    return (
        round(tx + TREE2_ALONG * (s2.x1 - s2.x0) / n + extra * math.cos(back), 2),
        round(ty + TREE2_ALONG * (s2.y1 - s2.y0) / n + extra * math.sin(back), 2),
    )


def galaxy() -> str:
    rows = list(SHOTS)
    n = len(rows)
    lines = [
        "// Generated by scripts/hitvolumes/intro_shots.py. Do not edit.",
        f"// Rows 0..{len(SHOTS) - 1}: shots S1..S{len(SHOTS)}.",
        f"const int c_INTRO_SHOTS = {len(SHOTS)};",
        f"const fixed c_INTRO_LOOP_LENGTH = {_f(LOOP_LENGTH)};",
        f"const fixed c_INTRO_BEAT = {_f(BEAT)};",
        f"const fixed c_INTRO_DOLLY_K = {_f(dolly_k())};",
        f"const fixed c_INTRO_ARC_RAMP = {_f(ARC_RAMP)};",
    ]
    for code, value in EASES.items():
        lines.append(f"const int c_INTRO_EASE_{code} = {value};")
    lines += [
        f"const int c_INTRO_VAR_NONE = {VAR_NONE};",
        f"const int c_INTRO_VAR_TARGET = {VAR_TARGET};",
        f"const int c_INTRO_VAR_YAW = {VAR_YAW};",
    ]
    tx, ty = s2_tree()
    xy = TREE_DOODAD_SCALE * TREE_ACTOR_SCALE
    t2x, t2y = s2_tree2()
    xy2 = TREE2_DOODAD_SCALE * TREE_ACTOR_SCALE
    lines += [
        "// The S2 Zerus tree (s2_tree).",
        f"const fixed c_INTRO_TREE_X = {_f(tx)};",
        f"const fixed c_INTRO_TREE_Y = {_f(ty)};",
        f"const int c_INTRO_TREE_VARIATION = {TREE_VARIATION};",
        f"const fixed c_INTRO_TREE_SCALE_XY = {_f(xy)};",
        f"const fixed c_INTRO_TREE_SCALE_Z = {_f(xy * TREE_ACTOR_Z)};",
        "// The second S2 tree (s2_tree2).",
        f"const fixed c_INTRO_TREE2_X = {_f(t2x)};",
        f"const fixed c_INTRO_TREE2_Y = {_f(t2y)};",
        f"const int c_INTRO_TREE2_VARIATION = {TREE2_VARIATION};",
        f"const fixed c_INTRO_TREE2_SCALE_XY = {_f(xy2)};",
        f"const fixed c_INTRO_TREE2_SCALE_Z = {_f(xy2 * TREE_ACTOR_Z)};",
        f"const fixed c_INTRO_TREE2_FACING = {_f(TREE2_FACING)};",
        "// The S6 foreground pods (s6_pods).",
        f"const int c_INTRO_S6_ROW = {s6_row()};",
        "// S7 looks up at the Overmind: the first Mutalisk wave (systems/air_creep).",
        f"const fixed c_INTRO_S7_START = {_f(sum(s.length for s in SHOTS[: s7_row()]))};",
        "// The S7 eye on the ground plane: one pod lands on it at the cut into S7 (systems/scenery).",
        f"const fixed c_INTRO_S7_EYE_X = {_f(s7_eye()[0])};",
        f"const fixed c_INTRO_S7_EYE_Y = {_f(s7_eye()[1])};",
        f"const int c_INTRO_S6_PODS = {len(s6_pods())};",
        f"fixed[{len(s6_pods())}] gv_introS6PodX;",
        f"fixed[{len(s6_pods())}] gv_introS6PodY;",
    ]
    for name in ("length", "move", "at", *ROW_FIELDS, "focus"):
        lines.append(f"fixed[{n}] gv_introRow_{name};")
    for name in ("ease", "variant"):
        lines.append(f"int[{n}] gv_introRow_{name};")
    lines.append(f"bool[{n}] gv_introRow_dof;")
    lines += ["", "void gf_IntroShotsLoad () {"]
    lv_at = 0.0
    for i, s in enumerate(rows):
        lines.append(f"    // {s.name}")
        lines.append(f"    gv_introRow_length[{i}] = {_f(s.length)};")
        lines.append(f"    gv_introRow_move[{i}] = {_f(s.move)};")
        lines.append(f"    gv_introRow_at[{i}] = {_f(lv_at)};")
        lv_at += s.length
        values = s.model_dump()
        lines += [f"    gv_introRow_{name}[{i}] = {_f(values[name])};" for name in ROW_FIELDS]
        lines.append(f"    gv_introRow_focus[{i}] = {_f(s.focus or s.dist0)};")
        lines.append(f"    gv_introRow_ease[{i}] = c_INTRO_EASE_{s.ease};")
        lines.append(f"    gv_introRow_variant[{i}] = {s.variant};")
        lines.append(f"    gv_introRow_dof[{i}] = {'true' if s.dof else 'false'};")
    for i, (px, py) in enumerate(s6_pods()):
        lines.append(f"    gv_introS6PodX[{i}] = {_f(px)};")
        lines.append(f"    gv_introS6PodY[{i}] = {_f(py)};")
    lines += ["}", ""]
    return "\n".join(lines)


def src_path() -> Path:
    return project_root() / "src" / "SCOBA.SC2Map" / DATA_FILE


def check(map_dir: Path) -> list[str]:
    path = map_dir / DATA_FILE
    have = path.read_text(encoding="utf-8").replace("\r\n", "\n") if path.exists() else ""
    return [] if have == galaxy() else [f"{DATA_FILE} does not match scripts/hitvolumes/intro_shots.py"]


def map_root() -> Path:
    return project_root() / "src" / "SCOBA.SC2Map"


def main(argv: list[str]) -> int:
    path = src_path()
    if "--check" in argv:
        bad = check(map_root())
        for line in bad:
            print(line)
        return 1 if bad else 0
    path.write_text(galaxy(), encoding="utf-8")
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
