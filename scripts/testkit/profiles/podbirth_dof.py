"""The pb_dof checks of the podbirth profile (REQ-CAMERA-DOF).

Strengths per case, from the engine arm. The blur itself has no engine
getter: operator check.
"""

from __future__ import annotations

from testkit.checks import Checks

from .bank_checks import _report
from .herodrop_parts.herodrop_zoom import _galaxy_const

_CONST = "scripts/app/core/constants.galaxy"
DOF_STRENGTH = _galaxy_const(_CONST, "c_CAM_DOF_STRENGTH")
DOF_NEAR_FLOOR = _galaxy_const(_CONST, "c_CAM_DOF_NEAR_FLOOR")
DOF_K_MAX = _galaxy_const(_CONST, "c_CAM_DOF_K_MAX")
# DOF (REQ-CAMERA-DOF): near grows over the arm 1..40, far over 3..40.
DOF_ARM_MIN, DOF_ARM_MAX, DOF_FAR_START = 1.0, 40.0, 3.0
DOF_TOL = 0.02
DOF_FULL = 0.99
DOF_MIN_ARM = 1.05  # the lowest zoom reads at most this arm
DOF_SLIGHT = (0.05, 0.5)  # a slight near DOF at the lowest zoom


def _dof_cap(k: float) -> float:
    return max(min(k * DOF_STRENGTH, DOF_K_MAX), 0.0)


def _dof_near(d: float) -> float:
    share = (d - DOF_ARM_MIN) / (DOF_ARM_MAX - DOF_ARM_MIN)
    return _dof_cap(DOF_NEAR_FLOOR + (1 - DOF_NEAR_FLOOR) * max(min(share, 1.0), 0.0))


def _dof_far(d: float) -> float:
    share = (d - DOF_FAR_START) / (DOF_ARM_MAX - DOF_FAR_START)
    return _dof_cap(max(min(share, 1.0), 0.0))


def check_dof(checks: Checks) -> None:
    """REQ-CAMERA-DOF strengths per case, from the engine arm. The blur
    itself has no engine getter: operator check."""
    s = "pb_dof"
    rows: dict[str, tuple[float, float, float]] = {}
    for tag in ("d10", "d40", "aim10", "after10", "min2", "min1"):
        raw = checks.need_text(s, "", tag)
        print(f"{s} raw {tag} dist100,near100,far100 = {raw}")
        if raw is None:
            return
        d, n, f = (int(v) / 100.0 for v in raw.split(","))
        rows[tag] = (d, n, f)
    for tag in ("d10", "d40", "after10", "min2", "min1"):
        d, n, f = rows[tag]
        _report(
            checks,
            f"{s} {tag}: near/far follow the arm",
            abs(n - _dof_near(d)) < DOF_TOL and abs(f - _dof_far(d)) < DOF_TOL,
            f"d={d} near={n} far={f}",
        )
    _report(
        checks,
        f"{s} R-DOF-1/3 max arm: full near and far",
        rows["d40"][1] >= DOF_FULL and rows["d40"][2] >= DOF_FULL,
        str(rows["d40"]),
    )
    _report(checks, f"{s} R-DOF-3 negative: no far below arm 3", rows["min2"][2] == 0.0, str(rows["min2"]))
    _report(
        checks,
        f"{s} R-DOF-2/4 aim: full near, no far",
        rows["aim10"][1] >= DOF_FULL and rows["aim10"][2] == 0.0,
        str(rows["aim10"]),
    )
    # R-DOF-1: slight near DOF at the lowest zoom; no far there (negative).
    d1, n1, f1 = rows["min1"]
    _report(
        checks,
        f"{s} R-DOF-1 zoom 1: slight near, no far",
        d1 <= DOF_MIN_ARM and DOF_SLIGHT[0] <= n1 <= DOF_SLIGHT[1] and f1 == 0.0,
        str(rows["min1"]),
    )
