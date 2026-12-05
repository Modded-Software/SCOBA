"""Jump gait checks (R-JUMP-18): the tracked walk phase, the takeoff stride,
and the clip time messages. Split from jump.py for the file length limit."""

from __future__ import annotations

import re

from testkit.checks import Checks

from .bank_checks import _report
from .jump_rates import JUMP_CORE, STRAFE_RATE

# Gait (R-JUMP-18): walk cycle; tracker vs harness walk start, in walk ms at
# rate 1: free walk one game loop and a margin; aim walk adds the anim tick
# (the clip starts on intent, before the harness sees movement).
CYCLE_MS = 667
KERRIGAN_CYCLE_MS = 1000  # c_JUMP_GAIT_CYCLE_KERRIGAN
GAIT_WINDOW_MS = 80
GAIT_WINDOW_AIM_MS = 140
# The walk resume is sent on the anim tick after the release; the tracker
# runs on until then.
RESUME_WINDOW_MS = 150


RATE_TOL100 = 2  # gait and clip rate, x100
CLIPS = 3  # Start, Air, End
WRAP_SLACK_MS = 5  # a resume just before the stop, across the cycle end


class MissingGaitConst(SystemExit):
    """The map script does not define a c_JUMP_GAIT_* constant."""

    def __init__(self, name: str) -> None:
        super().__init__(f"c_JUMP_GAIT_{name} not in {JUMP_CORE}")


def gait_const(name: str) -> float:
    """A c_JUMP_GAIT_* value from the map script."""
    match = re.search(rf"const (?:fixed|int) c_JUMP_GAIT_{name} = ([0-9.]+);", JUMP_CORE.read_text(encoding="utf-8"))
    if match is None:
        raise MissingGaitConst(name)
    return float(match.group(1))


def strides_for(gait_ms: int, cycle_ms: int = CYCLE_MS) -> set[int]:
    """The stride whose Start clip begins nearest a forward walk phase.

    Mirror of gf_JumpGaitStride. The bank holds whole ms: within 3 ms of a
    stride boundary both strides are accepted."""
    count = int(gait_const("STRIDES"))
    out: set[int] = set()
    for ms in (gait_ms - 3, gait_ms, gait_ms + 3):
        x = (ms / cycle_ms + gait_const("PUSH") - gait_const("FLIGHT") + 1.0) * count
        out.add(int(x + 0.5) % count)
    return out


def check_gait(checks: Checks, section: str, aim: bool, cycle_ms: int = CYCLE_MS) -> None:
    """R-JUMP-18: tracked walk phase, takeoff stride, and clip time messages."""
    checks.raw(section, "", ("pressGaitMs", "pressRate100", "walkMs", "pressStride", "setTimeLog"))
    rate = checks.need_num(section, "", "pressRate100")
    stride = checks.whole(section, "", "pressStride")
    _gait_phase(checks, section, aim, cycle_ms)
    _gait_rate(checks, section, aim, rate)
    _gait_stride(checks, section, stride, cycle_ms)
    log = checks.need_text(section, "", "setTimeLog")
    # Negative: the held air pose gets no clip time.
    air = None if log is None else log.count("A:")
    _report(checks, f"{section} no clip time set in the air", air == 0, f"A={air}")
    resume = [] if log is None else [int(item.split(":")[1]) for item in log.split(";") if item.startswith("R:")]
    _report(
        checks,
        f"{section} walk resume {'sent' if aim else 'absent (stock walk)'}",
        log is not None and len(resume) == (1 if aim else 0),
        f"R={resume}",
    )
    if aim and len(resume) == 1 and stride is not None and rate is not None:
        # The walk restarts where the End clip stops: flight frame + LAND.
        stop = ((gait_const("FLIGHT") + stride / gait_const("STRIDES") + gait_const("LAND")) % 1.0) * cycle_ms
        late = (resume[0] - stop) % cycle_ms
        window = RESUME_WINDOW_MS * rate / 100.0
        _report(
            checks,
            f"{section} walk resumes where the landing stops",
            late <= window or cycle_ms - late <= WRAP_SLACK_MS,
            f"resume={resume[0]} stop={stop:.0f} late={late:.0f} window={window:.0f}",
        )
    checks.false(section, "", "resumePending")
    checks.eq(section, "", "endStride", -1)


def _gait_phase(checks: Checks, section: str, aim: bool, cycle_ms: int) -> None:
    """The tracked phase matches the walk time the harness measured (engine
    position), within one game loop and one anim tick of clip start."""
    got = checks.nums(section, [("", "pressGaitMs"), ("", "pressRate100"), ("", "walkMs")])
    if got is None or got[2] < 0:
        _report(checks, f"{section} gait phase tracks the walk", False, f"gait,rate,walk={got}")
        return
    gait, rate, walk = got
    expected = (walk * rate / 100.0) % cycle_ms
    diff = abs(gait - expected)
    diff = min(diff, cycle_ms - diff)
    window = (GAIT_WINDOW_AIM_MS if aim else GAIT_WINDOW_MS) * rate / 100.0
    detail = f"gait={gait} expected={expected:.0f} diff={diff:.0f} window={window:.0f}"
    _report(checks, f"{section} gait phase tracks the walk", diff <= window, detail)


def _gait_rate(checks: Checks, section: str, aim: bool, rate: float | None) -> None:
    """The tracker runs at the rate of the clip that plays: an aim or strafe
    walk clip is STRAFE_RATE faster than the stock walk; the free walk is
    the stock walk (negative: no speed-up there)."""
    stock, scale = checks.num(section, "", "pressStock100"), checks.num(section, "", "pressScale100")
    want_rate = None if stock is None else stock * (STRAFE_RATE if aim else 1.0)
    ok = rate is not None and want_rate is not None and abs(rate - want_rate) <= RATE_TOL100
    _report(
        checks,
        f"{section} gait rate is the {'strafe' if aim else 'stock'} walk rate",
        ok,
        f"rate100={rate} stock100={stock} want={want_rate}",
    )
    if aim:
        ok = scale is not None and want_rate is not None and abs(scale - want_rate) <= RATE_TOL100
        _report(
            checks,
            f"{section} strafe walk clip plays {STRAFE_RATE}x the stock rate",
            ok,
            f"scale100={scale} stock100={stock} want={want_rate}",
        )


def _gait_stride(checks: Checks, section: str, stride: int | None, cycle_ms: int) -> None:
    """The takeoff stride is the nearest; one stride from takeoff to landing:
    the legs never swap in the air."""
    gait = checks.whole(section, "", "pressGaitMs")
    want = set() if gait is None else strides_for(gait, cycle_ms)
    _report(checks, f"{section} takeoff stride is the nearest", stride in want, f"stride={stride} want={sorted(want)}")
    log = checks.need_text(section, "", "clipLog")
    clips = [] if log is None else [clip for clip in log.split(";") if clip]
    suffix = None if stride is None else f",{stride + 1:02d},Leg"
    same = suffix is not None and len(clips) >= CLIPS and all(clip.endswith(suffix) for clip in clips[:CLIPS])
    _report(checks, f"{section} Start, Air, End use the takeoff stride", same, f"clips={clips[:CLIPS]}")


def check_no_gait(checks: Checks, section: str) -> None:
    """Negative: an idle jump sets no clip time and uses no stride."""
    checks.eq(section, "", "setTimes", 0)
    checks.eq(section, "", "pressStride", -1)
