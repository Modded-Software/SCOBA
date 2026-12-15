"""Minimap hero arrow and panel border checks (operator 2026-12-13, 2026-12-14).

Group `minimap` (harness: galaxy/weapons/weapons_minimap.galaxy). The arrow sits
at the controlled unit's spot, turned to its facing (rot = 180 - facing), moves
with it, and hides on death. Engine visibility and the placed spot/turn; the
texture and the 50% scene-through fade are operator checks. The border is hooked,
visible and uses the build's hollow texture; its centre and z-order are the host
test's (test_minimap_border).
"""

from __future__ import annotations

from testkit.checks import Checks

MINIMAP = "wp_minimap"
MM_SIZE = 270  # c_ZONE_MINIMAP_SIZE (90% of the 300 panel)
MM_INSET = 15  # c_ZONE_MINIMAP_INSET
MM_ARROW = 29  # c_MMHERO_SIZE
BORDER_RAW = ("Hooked", "MinimapShown")
MINIMAP_RAW = (
    "Hooked",
    "Shown",
    "X",
    "Y",
    "Rot",
    "Facing",
    "HeroX100",
    "HeroY100",
    "LoX100",
    "LoY100",
    "HiX100",
    "HiY100",
    "Visible",
    "FrustumHooked",
    "FrustumVisible",
)


def _mm_px(v: float, lo: float, length: float, span: float) -> float:
    scale = MM_SIZE / span
    pad = (span - length) * scale / 2.0
    return pad + (v - lo) * scale


def _mm_spot(checks: Checks, tag: str) -> None:
    """The arrow's top-left spot equals the unit's minimap spot (the zone-flag
    math: long side full, short side centred, y flipped), within a pixel."""
    reads = checks.nums(
        MINIMAP,
        [(tag, k) for k in ("HeroX100", "HeroY100", "LoX100", "LoY100", "HiX100", "HiY100")],
    )
    if reads is None:
        checks.report(MINIMAP, f"{tag} spot inputs", False, "missing")
        return
    hx, hy, lox, loy, hix, hiy = (r / 100.0 for r in reads)
    w = hix - lox
    h = hiy - loy
    span = max(w, h)
    ex = MM_INSET + _mm_px(hx, lox, w, span) - MM_ARROW // 2
    ey = MM_INSET + MM_SIZE - _mm_px(hy, loy, h, span) - MM_ARROW // 2
    checks.between(MINIMAP, tag, "X", ex - 2, ex + 2)
    checks.between(MINIMAP, tag, "Y", ey - 2, ey + 2)


def check_minimap(checks: Checks) -> None:
    """The minimap hero arrow sits at the controlled unit's spot, turned to its
    facing (rot = 180 - facing), moves with it, and hides on death (operator
    2026-12-13). Engine visibility and the placed spot/turn; the texture and the
    50% scene-through fade are operator checks."""
    for tag in ("north", "east", "moved", "dead"):
        checks.raw(MINIMAP, tag, MINIMAP_RAW)
    # The panel border (operator 2026-12-14): the layout frame is present in the
    # running UI and the minimap panel is shown. The border is a pure layout
    # frame the script never initializes, so its property getters error; the
    # hollow texture, outset and z-order are the host test's (test_minimap_border).
    checks.raw(MINIMAP, "border", BORDER_RAW)
    checks.true(MINIMAP, "border", "Hooked")
    checks.true(MINIMAP, "border", "MinimapShown")
    checks.true(MINIMAP, "north", "Hooked")
    # The stock camera view projection is hooked and hidden (operator 2026-12-13).
    checks.true(MINIMAP, "north", "FrustumHooked")
    checks.false(MINIMAP, "north", "FrustumVisible")
    # Alive: shown, visible, at the unit's spot.
    for tag in ("north", "east", "moved"):
        checks.true(MINIMAP, tag, "Shown")
        checks.true(MINIMAP, tag, "Visible")
        _mm_spot(checks, tag)
    # The turn follows the facing: rot = 180 - facing.
    checks.eq(MINIMAP, "north", "Facing", 90)
    checks.eq(MINIMAP, "north", "Rot", 90)
    checks.eq(MINIMAP, "east", "Facing", 0)
    checks.eq(MINIMAP, "east", "Rot", 180)
    # The spot moves with the unit (east -> moved, +6 along x).
    east_x = checks.num(MINIMAP, "east", "X")
    moved_x = checks.num(MINIMAP, "moved", "X")
    checks.report(
        MINIMAP,
        "spot moves with the unit",
        east_x is not None and moved_x is not None and moved_x > east_x,
        f"east={east_x} moved={moved_x}",
    )
    # Negative: a dead unit hides the arrow.
    checks.false(MINIMAP, "dead", "Shown")
    checks.false(MINIMAP, "dead", "Visible")
