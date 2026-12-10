"""Group `jitter`: the operator's stuck spot (114.81, 106.57), walking north east (operator 2026-12-10).

Each walk must keep going: no step back against the heading, at least
ALONG_LEAST travel in 3 s. Raw: every loop's position, order point and
path cost (combat_jitter.galaxy).
"""

from __future__ import annotations

from testkit.checks import Checks

LOOPS = 48
ALONG_LEAST = 6000  # x1000, 3 s at speed 3.1: ~9.3
WALKS = ("jit_strafe", "jit_engine30", "jit_engine12")


def check_jitter(checks: Checks) -> None:
    for walk in WALKS:
        checks.raw(walk, "", ["strafe", "noTurn", *[f"l{100 + k}" for k in range(LOOPS)]])
        checks.eq(walk, "", "backSteps", 0)
        # The X region gate gives the hero no lane attack order (lanegates.gf_GateControlled).
        checks.eq(walk, "", "heroAttackLoops", 0)
        checks.at_least(walk, "", "along1000", ALONG_LEAST)
    checks.true("jit_strafe", "", "strafe")
    # Negative: a wave Marine of the same player still takes the gate order.
    checks.at_least("jit_marine", "", "attackLoops", 1)
