"""Intro checks, groups `shots` and `motion`: the camera table.

Each shot sampled against its row of the table (`hitvolumes.intro_shots`),
and the camera still moving at a cut.
Harness: testkit/galaxy/intro/intro_shots.galaxy.
"""

from __future__ import annotations

import math

from hitvolumes import intro_camera as cam
from hitvolumes import intro_shots as S
from testkit.checks import Checks

from .intro_base import ANGLE_TOL, DIST_TOL, LOOP_MS, STATE_LOOP
from .intro_base import angle as _angle
from .intro_base import report as _report

CUT_GAP_100 = 5  # x100: the cut lands at least this far before the row's end
U10S = (1, 5, 9)  # sampled on-screen shares of each shot, x10
GROUND_KEYS = (
    "groundHero100",
    "groundX100",
    "groundHybrid100",
    "heroZ100",
    "heightMapGround",
    "xAir100",
    "xGlide100",
    "xGroundFlat100",
    "marineZ100",
)


def check_motion(checks: Checks) -> None:
    """R-INTRO-21: the cut lands mid-motion, never on the row's final state."""
    s = "motion"
    checks.eq(s, "", "done", 1)
    for row, shot in enumerate(S.SHOTS):
        k = f"m{row}"
        gap = checks.num(s, "", k + "CutGap100")
        end = checks.num(s, "", k + "EndGap100")
        ok = gap is not None and gap > CUT_GAP_100
        _report(checks, f"{s} {shot.name} cut before the end", ok, f"gap100={gap}")
        _report(checks, f"{s} {shot.name} full move settles", end is not None and end <= 1, f"endGap100={end}")
        # Engine-visible motion where the row moves yaw, pitch or arm.
        span = max(abs(shot.yaw1 - shot.yaw0), abs(shot.pitch1 - shot.pitch0), abs(shot.dist1 - shot.dist0))
        if span > 0:
            move = checks.num(s, "", k + "EngMove100")
            _report(checks, f"{s} {shot.name} engine still moving", move is not None and move > 0, f"engMove100={move}")
    # R-INTRO-23 negative: the cine keys are refused inside the scene.
    checks.eq(s, "tbox", "Bars", 2)
    checks.gt(s, "tbox", "CineRefused", 1)
    checks.eq(s, "tbox", "State", STATE_LOOP)


def _shot_row(shot: cam.Shot, pass_: int, u: float) -> tuple[list[cam.Sample], float]:
    """Table samples over the window the script value can come from: the
    goto, two waited loops, one loop of event order, and the tick's one-loop
    lead (systems/intro.galaxy gf_IntroTickSeat: lv_t + c_INTRO_TICK).
    u is the on-screen share of the clip; the move runs to move > length,
    so the table's u is CUT_U times it (R-INTRO-21)."""
    span = 4 * (LOOP_MS / 1000.0) / shot.move
    base = u * cam.CUT_U
    return [cam.sample(shot, min(1.0, base + span * k / 6), odd=pass_ == 1) for k in range(7)], span


def _within(value: float, samples: list[float], tol: float) -> bool:
    return min(samples) - tol <= value <= max(samples) + tol


def check_shots(checks: Checks) -> None:
    section = checks.data.get("shots", {})
    _report(checks, "shots done", section.get("done") == 1, f"done={section.get('done')}")
    checks.raw("shots", "", GROUND_KEYS)
    count = 0
    for row, shot in enumerate(S.SHOTS):
        for pass_ in (0, 1) if shot.variant != cam.VAR_NONE else (0,):
            for u10 in U10S:
                key = f"s{row}p{pass_}u{u10}"
                raw = section.get(key)
                if raw is None:
                    _report(checks, f"shots {key}", False, "missing")
                    continue
                count += 1
                v = [int(x) for x in str(raw).split("/")]
                (
                    shot_i,
                    pass_i,
                    eyaw,
                    epitch,
                    edist,
                    syaw,
                    spitch,
                    sdist,
                    sfov,
                    sh,
                    sground,
                    dof,
                    tgt,
                    tx,
                    ty,
                    ex,
                    ey,
                    gap,
                    far,
                ) = v
                print(f"shots {key} raw {raw}")
                name = f"shots {shot.name} p{pass_} u{u10 / 10:.1f}"
                # Scene sound: Doodad channel down in S4 only; hum in S9 only
                # (operator 2026-11-18). Script flags; the loudness is an operator check.
                _report(
                    checks,
                    f"{name} quiet",
                    bool(section.get(key + "Quiet")) == shot.name.startswith("S4"),
                    f"quiet={section.get(key + 'Quiet')}",
                )
                _report(
                    checks,
                    f"{name} hum",
                    bool(section.get(key + "Hum")) == shot.name.startswith("S9"),
                    f"hum={section.get(key + 'Hum')}",
                )
                _report(checks, f"{name} row", shot_i == row and pass_i == pass_, f"shot={shot_i} pass={pass_i}")
                # R-INTRO-4: the engine follows the script values.
                _report(
                    checks,
                    f"{name} engine yaw",
                    _angle(eyaw / 100, syaw / 100) <= ANGLE_TOL,
                    f"engine={eyaw / 100} script={syaw / 100}",
                )
                # The engine reads pitch in 0..360: -5 reads 355.
                _report(
                    checks,
                    f"{name} engine pitch",
                    _angle(epitch / 100, spitch / 100) <= ANGLE_TOL,
                    f"engine={epitch / 100} script={spitch / 100}",
                )
                _report(
                    checks,
                    f"{name} engine distance",
                    abs(edist - sdist) <= DIST_TOL * sdist,
                    f"engine={edist / 100} script={sdist / 100}",
                )
                # CameraGetTarget reads (12, 8) here, also in the tick after
                # the pan (SPEC-INTRO F12, run 20261117-024416). Raw only; the
                # framed target is an operator check.
                print(f"{name} raw engine target=({ex / 100}, {ey / 100}) dist100={tgt} tickGap100={gap}")
                print(f"{name} raw script target=({tx / 100}, {ty / 100})")
                # The script values are the table's at this time.
                rows, _ = _shot_row(shot, pass_, u10 / 10)
                checks_ = (
                    ("yaw", syaw / 100, [r.yaw for r in rows], 0.05),
                    ("pitch", spitch / 100, [r.pitch for r in rows], 0.05),
                    ("distance", sdist / 100, [r.dist for r in rows], 0.05),
                    ("fov", sfov / 100, [r.fov for r in rows], 0.05),
                    ("target x", tx / 100, [r.x for r in rows], 0.05),
                    ("target y", ty / 100, [r.y for r in rows], 0.05),
                )
                for label, got, want, tol in checks_:
                    _report(
                        checks,
                        f"{name} table {label}",
                        _within(got, want, tol),
                        f"script={got:.2f} table={min(want):.2f}..{max(want):.2f}",
                    )
                z = sh / 100
                _report(
                    checks,
                    f"{name} table height",
                    _within(z, [r.z for r in rows], 0.05),
                    f"z={z:.2f} rawGround={sground / 100}",
                )
                # R-INTRO-6: far depth of field in S2 only; every intro
                # shot has the scene's near DOF (operator 2026-11-17).
                _report(checks, f"{name} dof", far == int(shot.dof), f"far={far}")
                _report(checks, f"{name} near dof", dof == 1, f"dof={dof}")
                if shot.ease == "Z":
                    # R-INTRO-7 on the engine distance.
                    k = edist / 100 * math.tan(math.radians(sfov / 200))
                    _report(
                        checks,
                        f"{name} dolly invariant",
                        abs(k - cam.dolly_k()) <= 0.03 * cam.dolly_k(),
                        f"k={k:.3f} want={cam.dolly_k():.3f}",
                    )
    _report(
        checks,
        "shots sampled",
        count == len(U10S) * sum(2 if s.variant != cam.VAR_NONE else 1 for s in S.SHOTS),
        f"samples={count}",
    )
    # S4/S5 idle poses (operator 2026-11-30): the shackled Hybrid is found;
    # each of the three S4 samples starts Stand 02, each S5 sample Stand 03.
    # The pose on screen is an operator check; these count the AnimPlay sends.
    _report(checks, "shots ultra found", bool(section.get("ultraFound")), f"found={section.get('ultraFound')}")
    _report(
        checks,
        "shots S4 Stand 02 per sample",
        section.get("ultraStand02") == len(U10S),
        f"stand02={section.get('ultraStand02')}",
    )
    _report(
        checks,
        "shots S5 Stand 03 per sample",
        section.get("ultraStand03") == len(U10S),
        f"stand03={section.get('ultraStand03')}",
    )
