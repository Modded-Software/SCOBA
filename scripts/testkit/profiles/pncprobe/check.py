"""pncprobe verdicts: run validity, then the report of the selected group."""

from __future__ import annotations

from collections.abc import Callable

from testkit.bank import BankData
from testkit.checks import Checks
from testkit.runner import TestContext

from .attach import print_attach
from .click import CLICK_PROBE_PRESSES, print_click, print_hit, print_warp
from .hover import print_hover, print_recenter, print_recentre, print_rotate, print_scale
from .ray import check_point, print_ray
from .roach import print_roach
from .shots import print_shots

# A group report: prints the raw lines, may add verdicts to checks.
Report = Callable[[BankData, Checks], None]


def _point(data: BankData, checks: Checks) -> None:
    check_point(data.get("hover", {}), checks)


# Enemy Marine at 1, 2, 4, 8, 13 (d0-d4) and 30 (d5) east of Tosh, weapon
# range 14. The script in-range check ignores the hero facing (the native
# does not: pncprobe 20261116-145031) and measures distance only.
INRANGE_STATES = ("rest", "away", "aim", "shot")
INRANGE_NEAR = 5  # d0-d4 are inside weapon range; d5 is the negative case


def _inrange(data: BankData, checks: Checks) -> None:
    raw = data.get("inrange", {})
    for key in sorted(raw):
        print(f"  {key}: {raw[key]}")
    for d in range(INRANGE_NEAR + 1):
        want = 1 if d < INRANGE_NEAR else 0
        for state in INRANGE_STATES:
            got = _field(checks, f"d{d}{state}", "script")
            checks.report("inrange", f"d{d}{state} script", got == want, f"got={got} want={want}")
        # The probe aimed the crosshair at the Marine: the pick must see it.
        for state in ("rest", "aim"):
            got = _field(checks, f"d{d}{state}", "pick")
            checks.report("inrange", f"d{d}{state} pick", got == 1, f"got={got} want=1")


def _field(checks: Checks, key: str, name: str) -> int | None:
    """One "name value" pair of a banked row ("... script 1 pick 0 ..."); a missing row or pair gives None."""
    text = checks.text("inrange", "", key)
    words = [] if text is None else text.split()
    if name not in words or words.index(name) + 1 >= len(words):
        return None
    value = words[words.index(name) + 1]
    return int(value) if value.lstrip("-").isdigit() else None


def _report(fn: Callable[[BankData], None]) -> Report:
    return lambda data, _checks: fn(data)


# Group -> report. "all" is the shot, walk and spawn-scan run. "picklog" has
# no scenario and no end: it is launched for manual play, never checked.
GROUP_REPORTS: dict[str, Report] = {
    "all": _report(print_shots),
    "hover": _report(print_hover),
    "recenter": _report(print_recenter),
    "click": _report(print_click),
    "warp": _report(print_warp),
    "hit": _report(print_hit),
    "rotate": _report(print_rotate),
    "recentre": _report(print_recentre),
    "scale": _report(print_scale),
    "ray": _report(print_ray),
    "look": _report(print_ray),
    "point": _point,
    "inrange": _inrange,
    "roach": print_roach,
    "attach": _report(print_attach),
}


def check(ctx: TestContext, data: BankData, checks: Checks, group: str) -> None:
    checks.eq("meta", "", "done", 1)
    # Mouse clicks are not asserted (operator 2026-12-05). The click probe
    # presses the left button itself, once per case: raw only.
    want = CLICK_PROBE_PRESSES if group == "click" else 0
    print(f"done raw RealClicks={checks.value('done', 'tend', 'RealClicks')} (probe presses {want})")
    GROUP_REPORTS[group](data, checks)
