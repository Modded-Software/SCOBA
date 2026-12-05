"""Shooting pose checks: combat group pose (R-PNC-80) and tps group pose (R-TPS-17)."""

from __future__ import annotations

from testkit.checks import Checks

from .bank_checks import _delta, _report, _shots, _still

UPPER_NONE = 0  # c_ANIM_UPPER_NONE
UPPER_READY = 2
UPPER_AIM = 4
STEP_SPREAD = 4  # damage steps within this of each other count as equal
AUTO_REPEATS = 3  # Attack auto, standing: at least this many shots
WALK_REPEATS = 2  # Attack auto, strafing
IDLE_SAMPLES = 32  # samples in a no-attack window
SINGLE_SAMPLES = 48  # samples across three single shots and the linger
AUTO_SAMPLES = 64
WALK_SAMPLES = 24
MIN_FACTOR = 0.25  # gf_AnimAttackSpeed floor
FACTOR_TOL = 2  # thousandths
FACTOR_REL_TOL = 0.003


def _pose_held(checks: Checks, section: str, samples: int) -> None:
    """Every sample has a pose state and a pitch pose on the upper bracket."""
    got = checks.num(section, "", "Samples")
    none = checks.num(section, "", "NoneSamples")
    no_pitch = checks.num(section, "", "NoPitchSamples")
    order = checks.num(section, "", "OrderSamples")
    ok = got == samples and none == 0 and no_pitch == 0
    _report(
        checks,
        f"{section} pose held in every sample",
        ok,
        f"samples={got} want={samples} none={none} noPitch={no_pitch} (raw: attackOrder={order})",
    )


def _no_pose(checks: Checks, s: str) -> None:
    """Negative: every one of the IDLE_SAMPLES samples has no pose."""
    got = checks.num(s, "", "Samples")
    none = checks.num(s, "", "NoneSamples")
    ok = got == IDLE_SAMPLES and none == IDLE_SAMPLES
    _report(checks, f"{s} no pose in any sample", ok, f"samples={got} none={none} want={IDLE_SAMPLES}")


def _single_seq(checks: Checks) -> None:
    # R-PNC-80: Tosh holds the shooting pose between shots.
    s = "pose_single_seq"
    checks.true(s, "t0000", "HeroIsTosh")
    checks.eq(s, "t0000", "UpperState", UPPER_NONE)
    for key in ("shot1Seen", "shot2Seen", "shot3Seen"):
        checks.true(s, "", key)
    # Engine state: three commands, three shots, three equal damage steps.
    _shots(checks, s, "t0000", "thold", 3)
    steps = [
        _delta(checks, s, "t0000", "tshot1", "EnemyHp"),
        _delta(checks, s, "tshot1", "tshot2", "EnemyHp"),
        _delta(checks, s, "tshot2", "tshot3", "EnemyHp"),
    ]
    known = [step for step in steps if step is not None]
    # The target regenerates about one point between snapshots.
    ok = len(known) == len(steps) and all(step < 0 for step in known) and max(known) - min(known) <= STEP_SPREAD
    _report(checks, f"{s} three equal damage steps", ok, f"steps={steps}")
    # The attack order ends after each single shot: only the linger holds.
    checks.false(s, "thold", "AttackOrder")
    _pose_held(checks, s, SINGLE_SAMPLES)
    for tag in ("tshot1", "tshot2", "tshot3", "thold"):
        checks.gt(s, tag, "UpperState", UPPER_NONE)
    checks.eq(s, "thold", "UpperState", UPPER_READY)
    clears = _delta(checks, s, "tshot1", "thold", "UpperClears")
    _report(checks, f"{s} upper bracket never cleared between shots", clears == 0, f"clears={clears}")
    # Negative: the pose ends after the linger.
    checks.false(s, "ttail", "AttackOrder")
    checks.eq(s, "ttail", "UpperState", UPPER_NONE)
    checks.eq(s, "ttail", "PitchStep", 0)
    checks.false(s, "ttail", "ReadyHold")
    dropped = _delta(checks, s, "thold", "ttail", "UpperClears")
    _report(checks, f"{s} pose dropped once after the linger", dropped == 1, f"clears={dropped}")
    _shots(checks, s, "thold", "ttail", 0)
    _still(checks, s, "t0000", "ttail")


def check_combat_pose(checks: Checks) -> None:
    # Upper state 0 is none, 2 is ready, 6 is attack.
    _single_seq(checks)

    # Attack auto: held through the whole attack.
    s = "pose_auto"
    checks.true(s, "", "shot1Seen")
    repeat = _delta(checks, s, "t0000", "tend", "Shots")
    _report(checks, f"{s} repeats", repeat is not None and repeat >= AUTO_REPEATS, f"shots={repeat}")
    checks.damage(s, "t0000", "tend")
    _pose_held(checks, s, AUTO_SAMPLES)
    clears = _delta(checks, s, "t0000", "tend", "UpperClears")
    _report(checks, f"{s} upper bracket never cleared", clears == 0, f"clears={clears}")

    # Cancel drops the pose at once.
    s = "pose_cancel"
    checks.true(s, "", "shot1Seen")
    checks.eq(s, "t0000", "UpperState", UPPER_READY)
    checks.true(s, "t0000", "ReadyHold")
    checks.false(s, "tend", "AttackOrder")
    checks.true(s, "tend", "TargetNone")
    checks.eq(s, "tend", "UpperState", UPPER_NONE)
    checks.eq(s, "tend", "PitchStep", 0)
    checks.false(s, "tend", "ReadyHold")
    _shots(checks, s, "t0000", "tend", 0)

    # Negative: no attack, no pose.
    s = "pose_idle"
    checks.true(s, "t0000", "InRange")
    _no_pose(checks, s)
    clears = _delta(checks, s, "t0000", "tend", "UpperClears")
    _report(checks, f"{s} no upper clear", clears == 0, f"clears={clears}")
    _shots(checks, s, "t0000", "tend", 0)
    checks.false(s, "tend", "AttackOrder")

    # Negative: Kerrigan is unchanged. No pose once her attack clip is over.
    s = "pose_kerrigan"
    checks.false(s, "t0000", "HeroIsTosh")
    checks.true(s, "", "shot1Seen")
    _shots(checks, s, "t0000", "tend", 1)
    checks.eq(s, "tend", "UpperState", UPPER_NONE)
    checks.false(s, "tend", "ReadyHold")

    check_attack_rate(checks)


def _period_factor(period_4096: float | None) -> float | None:
    """The weapon-period speed factor, as gf_AnimAttackSpeed computes it.

    The period comes in Galaxy fixed point units (1/4096): 0.15 s is 614,
    which a read in ms would round to 149 or 150. A missing or zero period gives None."""
    if period_4096 is None or period_4096 <= 0:
        return None
    return max(MIN_FACTOR, 4096.0 / period_4096)


def _near(got: float | None, want: float | None) -> bool:
    """The factor is fixed point too (run combat/20261127-111020: 19980
    for 20000 at 0.1 s). 2 thousandths, or 0.3 % of larger factors."""
    return want is not None and got is not None and abs(got - want) <= max(FACTOR_TOL, FACTOR_REL_TOL * want)


def check_attack_rate(checks: Checks) -> None:
    """Tosh plays the attack clip at 2x the weapon-period rate (operator 2026-11-17)."""
    s = "attack_rate"
    factor = _period_factor(checks.num(s, "", "toshPeriod4096"))
    want = None if factor is None else int(factor * 2.0 * 1000)
    got = checks.num(s, "", "toshSpeed1000")
    ok = _near(got, want)
    _report(checks, f"{s} Tosh factor is 2x the weapon factor", ok, f"got={got} want={want}")
    checks.true(s, "", "shotSeen")
    # Engine path: the factor the FSM stored on the real shot.
    stored = checks.num(s, "", "storedSpeed1000")
    ok = _near(stored, want)
    _report(
        checks,
        f"{s} shot stored the 2x factor",
        ok,
        f"stored={stored} want={want} (raw: holdMs={checks.value(s, '', 'holdMs')}"
        f" clipRaw={checks.value(s, '', 'clipRaw')} clipScaled={checks.value(s, '', 'clipScaled')})",
    )
    # The hold is 0.5 / factor: shorter than the old 1x hold.
    if factor is not None:
        checks.lt(s, "", "holdMs", int(500.0 / factor))
    # Negative: Kerrigan keeps the weapon-period factor alone.
    k_factor = _period_factor(checks.num(s, "", "kerriganPeriod4096"))
    k_want = None if k_factor is None else int(k_factor * 1000)
    k_got = checks.num(s, "", "kerriganSpeed1000")
    ok = k_want is not None and k_got is not None and abs(k_got - k_want) <= FACTOR_TOL
    _report(checks, f"{s} Kerrigan factor unchanged", ok, f"got={k_got} want={k_want}")


def check_tps_pose(checks: Checks) -> None:
    """R-TPS-17: TPS, Attack auto, not aiming: Tosh holds the shooting pose."""
    # Upper state 0 is none, 2 is ready, 4 is aim, 6 is attack.
    s = "tps_pose_auto"
    checks.true(s, "", "shot1Seen")
    for tag in ("t0000", "thold", "twalk0", "twalk"):
        checks.true(s, tag, "TpsMode")
        checks.false(s, tag, "AimActive")
        checks.true(s, tag, "Auto")
        checks.gt(s, tag, "UpperState", 0)
        # R-TPS-12: the torso does not follow the camera pitch.
        checks.eq(s, tag, "PitchStep", 0)
    # Standing: the engine keeps firing; the pose is never dropped.
    shots = _delta(checks, s, "t0000", "thold", "Shots")
    _report(checks, f"{s} standing shots repeat", shots is not None and shots >= AUTO_REPEATS, f"shots={shots}")
    checks.damage(s, "t0000", "thold")
    _pose_held(checks, s, AUTO_SAMPLES)
    clears = _delta(checks, s, "t0000", "thold", "UpperClears")
    _report(checks, f"{s} upper bracket never cleared", clears == 0, f"clears={clears}")
    # Strafing: the hero moves, the shots go on, the pose is never dropped.
    checks.displacement(s, "thold", "twalk")
    shots = _delta(checks, s, "twalk0", "twalk", "Shots")
    _report(checks, f"{s} walking shots repeat", shots is not None and shots >= WALK_REPEATS, f"shots={shots}")
    _pose_held(checks, "tps_pose_walk", WALK_SAMPLES)
    clears = _delta(checks, s, "twalk0", "twalk", "UpperClears")
    _report(checks, f"{s} upper bracket never cleared while walking", clears == 0, f"clears={clears}")
    # Negative: aiming owns the upper body; the hold is off.
    checks.true(s, "taim", "AimActive")
    checks.false(s, "taim", "ReadyHold")
    checks.eq(s, "taim", "UpperState", UPPER_AIM)
    # After the aim the hold returns.
    checks.false(s, "trel", "AimActive")
    checks.true(s, "trel", "ReadyHold")
    checks.gt(s, "trel", "UpperState", UPPER_NONE)
    # Negative: Attack single ends the hold inside the 2 s linger.
    checks.false(s, "tsingle", "Auto")
    checks.false(s, "tsingle", "ReadyHold")
    checks.eq(s, "tsingle", "UpperState", UPPER_NONE)
    checks.false(s, "tsingle", "AttackOrder")
    single = _delta(checks, s, "tsingle", "tend", "Shots")
    _report(checks, f"{s} no shot in Attack single", single == 0, f"shots={single}")
    checks.eq(s, "tend", "UpperState", UPPER_NONE)

    # Negative: Attack single, enemy in range: no shot, no pose.
    s = "tps_pose_single"
    checks.true(s, "t0000", "TpsMode")
    checks.false(s, "t0000", "Auto")
    checks.true(s, "t0000", "InRange")
    _no_pose(checks, s)
    idle = _delta(checks, s, "t0000", "tend", "Shots")
    _report(checks, f"{s} no shot", idle == 0, f"shots={idle}")
    checks.false(s, "tend", "ReadyHold")
    checks.false(s, "tend", "AttackOrder")
