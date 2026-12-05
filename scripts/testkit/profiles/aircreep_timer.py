"""aircreep group `timer`: when the air creep waves come and how many units each makes (REQ-AIR-CREEP)."""

from __future__ import annotations

from testkit.checks import Checks

from .bank_checks import _report

# Units per direction of one formation; the balance step moves them.
TERRAN_PER_DIR = 3
ZERG_MIN_PER_DIR = 4
ZERG_MAX_PER_DIR = 6
BALANCE_STEP = 1  # c_AIR_CREEP_BALANCE_STEP, units per formation
WAVE_TOL_MS = 2500  # wider than the 0.25 s poll and the 0.5 s harness start
PERIOD_MS = 20000
PHASE_MS = 10000
# First (Zerg) slot: 1 s into the first S7 of the intro, the shot that
# looks up at the Overmind (50..57 s; operator 2026-11-20: the Mutalisks
# are born in that shot).
S7_START_MS = 49412  # 84 beats of the 102 bpm theme (data/intro_shots)
S7_END_MS = 56471  # 96 beats
START_MS = 51000
EARLY_MS = 5000  # c_AIR_CREEP_EARLY: Mutalisks; Wraiths at twice this
EARLY_TOL_MS = 1500  # under half the stagger: 5 s and 10 s must differ
START_KEYS = (
    "start3Waves",
    "start3Alive",
    "earlyZergMs",
    "earlyTerranMs",
    "start5Zerg",
    "start5Terran",
    "start5WavesZerg",
    "start5WavesTerran",
    "start5BalTerran",
)


def _balance_step(own: int, enemy: int) -> int:
    """REQ-AIR-CREEP R-AIR-16: per formation, +1 behind, -1 ahead, 0 equal."""
    if own < enemy:
        return BALANCE_STEP
    if own > enemy:
        return -BALANCE_STEP
    return 0


def check_timer(checks: Checks) -> None:
    s = "ac_timer"
    keys = (
        "firstMs",
        "firstZerg",
        "firstTerran",
        "firstWavesZerg",
        "firstWavesTerran",
        "zerg2Ms",
        "zerg4Ms",
        "terran2Ms",
        "terran4Ms",
        "at5Zerg",
        "at5Terran",
        "at15Zerg",
        "at15Terran",
        "at25Zerg",
        "at25Terran",
        "at35Zerg",
        "at35Terran",
        "at5AliveZerg",
        "at5AliveTerran",
        "at15AliveZerg",
        "at15AliveTerran",
        "at25AliveZerg",
        "at25AliveTerran",
        "at35AliveZerg",
        "at35AliveTerran",
        "endZerg",
        "endTerran",
        "wavesZerg",
        "wavesTerran",
        "timerDurationMs",
        "timerRemainMs",
    )
    checks.raw(s, "", keys)
    _timer_start(checks, s)
    _timer_slots(checks, s)
    bal = {(side, n): _timer_balance(checks, s, side, n) for side in ("zerg", "terran") for n in (1, 2)}
    _timer_made(checks, s, bal)
    checks.eq(s, "", "timerDurationMs", PHASE_MS)
    # The tick is real time like the reinforcement timer; the wave counters
    # agree with the engine counts.
    checks.eq(s, "", "wavesZerg", 3)
    checks.eq(s, "", "wavesTerran", 3)


def _timer_start(checks: Checks, s: str) -> None:
    """Early waves (operator 2026-11-20): Mutalisks at 5 s, Wraiths at 10 s,
    one each (read at 15 real s; negative: not two). Negative: nothing at
    3 s. The Mutalisks see no air creeps (8..12); the Wraiths see them
    and are behind (+1: 8)."""
    checks.raw(s, "", START_KEYS)
    checks.eq(s, "", "start3Waves", 0)
    checks.eq(s, "", "start3Alive", 0)
    checks.between(s, "", "earlyZergMs", EARLY_MS - EARLY_TOL_MS, EARLY_MS + EARLY_TOL_MS)
    checks.between(s, "", "earlyTerranMs", 2 * EARLY_MS - EARLY_TOL_MS, 2 * EARLY_MS + EARLY_TOL_MS)
    checks.eq(s, "", "start5WavesZerg", 1)
    checks.eq(s, "", "start5WavesTerran", 1)
    checks.between(s, "", "start5Zerg", 2 * ZERG_MIN_PER_DIR, 2 * ZERG_MAX_PER_DIR)
    checks.eq(s, "", "start5Terran", 2 * (TERRAN_PER_DIR + BALANCE_STEP))


def _timer_slots(checks: Checks, s: str) -> None:
    """zerg2Ms / terran2Ms: first wave seen; zerg4Ms / terran4Ms: second wave."""
    # Waves at START (Zerg), START + 10 (Terran), START + 20 (Zerg),
    # START + 30 (Terran) s.
    # The galaxy truncates the fixed shift to whole ms: allow the last ms.
    checks.between(s, "", "shiftMs", S7_START_MS + 1000 - 10000 - 1, S7_START_MS + 1000 - 10000)
    checks.between(s, "", "zerg2Ms", START_MS - WAVE_TOL_MS, START_MS + WAVE_TOL_MS)
    # Inside the first S7, with room for the 1.4 s Birth clip.
    checks.between(s, "", "zerg2Ms", S7_START_MS, S7_END_MS - 2000)
    checks.between(s, "", "terran2Ms", START_MS + PHASE_MS - WAVE_TOL_MS, START_MS + PHASE_MS + WAVE_TOL_MS)
    checks.between(s, "", "zerg4Ms", START_MS + PERIOD_MS - WAVE_TOL_MS, START_MS + PERIOD_MS + WAVE_TOL_MS)
    checks.between(
        s, "", "terran4Ms", START_MS + PHASE_MS + PERIOD_MS - WAVE_TOL_MS, START_MS + PHASE_MS + PERIOD_MS + WAVE_TOL_MS
    )
    times = checks.nums(s, [("", k) for k in ("zerg2Ms", "terran2Ms", "zerg4Ms", "terran4Ms")])
    if times is None or min(times) < 0:
        _report(checks, f"{s} wave times read", False, f"times={times}")
        return
    z2, t2, z4, t4 = times
    _report(checks, f"{s} Zerg period", abs((z4 - z2) - PERIOD_MS) <= WAVE_TOL_MS, f"period={z4 - z2}ms")
    _report(checks, f"{s} Terran period", abs((t4 - t2) - PERIOD_MS) <= WAVE_TOL_MS, f"period={t4 - t2}ms")
    _report(checks, f"{s} phase Terran after Zerg", abs((t2 - z2) - PHASE_MS) <= WAVE_TOL_MS, f"phase={t2 - z2}ms")


def _timer_balance(checks: Checks, s: str, side: str, n: int) -> int | None:
    """Balance of one live wave: the rule applied to the counts it saw. The step, or None if not read."""
    p = f"{side}Bal"
    checks.raw(s, "", [f"{p}{k}{n}" for k in ("", "Own", "Enemy", "SizeA", "SizeB")])
    own, enemy, step = (checks.whole(s, "", f"{p}{k}{n}") for k in ("Own", "Enemy", ""))
    ok = own is not None and enemy is not None and step is not None and step == _balance_step(own, enemy)
    _report(checks, f"{s} {side} wave {n} balance follows the counts", ok, f"own={own} enemy={enemy} step={step}")
    return step


def _zrange(step: int) -> tuple[int, int]:
    return 2 * (ZERG_MIN_PER_DIR + step), 2 * (ZERG_MAX_PER_DIR + step)


def _timer_made(checks: Checks, s: str, bal: dict[tuple[str, int], int | None]) -> None:
    """Units made between the waves (spawn counter, not live units). Negative:
    nothing between the start waves and the first slot, and nothing outside a wave."""
    z0, t0 = checks.need_num(s, "", "start5Zerg"), checks.need_num(s, "", "start5Terran")
    zerg1, terran1, zerg2 = bal[("zerg", 1)], bal[("terran", 1)], bal[("zerg", 2)]
    if z0 is None or t0 is None or zerg1 is None or terran1 is None or zerg2 is None:
        _report(checks, f"{s} start counts and balance read", False, f"z0={z0} t0={t0} bal={bal}")
        return
    checks.eq(s, "", "at5Zerg", z0)
    checks.eq(s, "", "at5Terran", t0)
    zr1 = _zrange(zerg1)
    checks.between(s, "", "at15Zerg", z0 + zr1[0], z0 + zr1[1])
    checks.eq(s, "", "at15Terran", t0)
    checks.eq(s, "", "at25Zerg", checks.value(s, "", "at15Zerg"))
    checks.eq(s, "", "at25Terran", t0 + 2 * (TERRAN_PER_DIR + terran1))
    made = checks.nums(s, [("", "at25Zerg"), ("", "at35Zerg")])
    zr2 = _zrange(zerg2)
    _report(
        checks,
        f"{s} second Zerg wave size",
        made is not None and zr2[0] <= made[1] - made[0] <= zr2[1],
        f"at25,at35={made} want={zr2[0]}..{zr2[1]}",
    )
    checks.eq(s, "", "at35Terran", checks.value(s, "", "at25Terran"))
