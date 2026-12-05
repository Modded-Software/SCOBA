"""baseai hall group: the measured Command Center footprint (R-BASE-30, R-FP-10).

The build slices the scaled CC model at feet height and links the blocked
cells as the CC Footprint (scripts/mapgen/footprints/hall.py). The harness
records the engine pathing of the 19x19 whole cells around the hall; this
compares it with the same cells. Built, killed, created, mined, lifted,
landed 20 or more away, killed; and the starting hall. Scenarios in scripts/testkit/galaxy/baseai/baseai_hall.galaxy.
"""

from __future__ import annotations

from functools import cache

import workpaths
from mapgen import player_slots
from mapgen.footprints import config as footprint_config
from mapgen.footprints.hall import Hall, hall_footprint_id, hall_scale, hall_shape
from mapgen.footprints.slices import load_slices
from testkit.checks import Checks

from .baseai_common import _ok

GRID = 18  # c_BH_SUB: 36x36 sub-cells of 0.5 (9 cells each way)
LEGS = 4  # leg centres probed with a Barracks
HALL_MODEL = "CommandCenter"
HALL_PLACE = "FootprintSCOBAHall1x1"
# The footprint is turned by this unit Facing (footprints.config); every
# grounded CC must face it, or its drawn feet leave the blocked ones.
HALL_FACING = round(footprint_config.HALL_FACING[HALL_MODEL])
MORPHS = (("oc", "OrbitalCommand"), ("pf", "PlanetaryFortress"))
SNAPS = (
    "t0",
    "built",
    "builtDead",
    "made",
    "lifted",
    "landed",
    "dead",
    *(k + t for k, _ in MORPHS for t in ("Morph", "", "Dead")),
)
# Terran lane owners 1-3 (scripts/mapgen/player_slots.py).
START_OWNERS = tuple(player_slots.LANES[lane][1] for lane in range(1, 4))
# Start points sit on cell corners, the footprint on a cell centre: up to half a cell per axis.
START_SNAP_100 = 50
# Paint tags per hall: O, four F, four A.
TAGS_PER_HALL = 9
# A bank point the harness could not find.
NO_POINT = "null"


class GridTooSmall(ValueError):
    def __init__(self, rows: int) -> None:
        super().__init__(f"hall footprint {rows} wider than the {2 * GRID} grid")


@cache
def hall_rows() -> Hall:
    """The CC rows the build generates, at the built map's drawn scale."""
    actors = workpaths.path("SC2_BUILT_MAP") / "Base.SC2Data" / "GameData" / "ActorData.xml"
    data = load_slices()
    return hall_shape(data, HALL_MODEL, hall_scale(data, actors.read_text(encoding="utf-8"), HALL_MODEL, HALL_MODEL))


def expected_grid() -> tuple[str, ...]:
    """The sub-cell rows of hall_rows() padded to the harness grid, top (+y) first."""
    rows = hall_rows().sub
    pad = GRID - len(rows) // 2
    if pad < 0:
        raise GridTooSmall(len(rows))
    edge = "." * (2 * GRID)
    return (edge,) * pad + tuple("." * pad + r + "." * pad for r in rows) + (edge,) * pad


def open_grid() -> tuple[str, ...]:
    return ("." * (2 * GRID),) * (2 * GRID)


def _offset(at: str | None, start: str | None) -> int | None:
    """Largest per-axis distance, in 1/100 cells, of two "x,y" bank points."""
    if not at or not start:
        return None
    a = [int(v) for v in at.split(",")]
    b = [int(v) for v in start.split(",")]
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def _grid(checks: Checks, s: str, k: str) -> tuple[str, ...]:
    """The grid rows of k; empty when any row is missing (no grid compares equal to it)."""
    rows = [checks.text(s, k, f"Grid{n}") for n in range(2 * GRID)]
    found = tuple(row for row in rows if row is not None)
    return found if len(found) == len(rows) else ()


def _show(name: str, grid: tuple[str, ...]) -> str:
    return f"{name}:\n" + "\n".join(f"    {row}" for row in grid)


def show_grid(checks: Checks, s: str, k: str, name: str) -> str:
    """The raw engine sub-cell grid of k, for the run log."""
    return _show(name, _grid(checks, s, k))


def check_grid(checks: Checks, s: str, k: str, want: tuple[str, ...], exact: bool = True) -> None:
    """Engine sub-cell grid of k against want. exact: every sub-cell; else every 'x' of want is blocked."""
    got = _grid(checks, s, k)
    if exact:
        ok = got == want
    else:
        ok = len(got) == len(want) and all(
            g == "x" for gr, wr in zip(got, want, strict=True) for g, w in zip(gr, wr, strict=True) if w == "x"
        )
    _ok(
        checks,
        s,
        f"{k} grid {'equals' if exact else 'covers'} the measured footprint"
        if want != open_grid()
        else f"{k} grid open",
        ok,
        "" if ok else "\n" + _show("got", got) + "\n" + _show("want", want),
    )


def check_legs(checks: Checks, s: str, k: str, exact: bool = True) -> None:
    """A grounded CC at its point: the measured cells blocked, the legs refuse a Barracks, the origin open."""
    check_grid(checks, s, k, expected_grid(), exact)
    checks.eq(s, k, "Refused", LEGS)
    checks.eq(s, k, "Hub", 0)


def check_paint(checks: Checks) -> None:
    """R-FP-11: Alt+0 marks every engine-blocked 0.5 sub-cell, nothing else; off clears."""
    s = "ba_hall_paint"
    print(
        f"{s} raw: "
        + " ".join(
            f"{n}={checks.value(s, '', n)!r}" for n in ("At100", "ActorScale", "Model", "ModelScaleMax", "Scale100")
        )
    )
    for tag in ("before", "on", "off"):
        print(
            f"{s} raw {tag}: "
            + " ".join(f"{n}={checks.value(s, tag, n)}" for n in ("Hit", "Miss", "Extra", "Halls", "Cells", "Tags"))
        )
    # The F marks use actor x model scale: 3.6 x 0.8.
    checks.eq(s, "", "Scale100", 288)
    # Negative: no marks before and after.
    for tag in ("before", "off"):
        checks.eq(s, tag, "Hit", 0)
        checks.eq(s, tag, "Extra", 0)
    checks.eq(s, "off", "Cells", 0)
    checks.eq(s, "off", "Tags", 0)
    # On: every blocked cell marked, no open cell marked; tags: one per
    # marked cell plus 9 per hall (O, four F, four A).
    checks.gt(s, "on", "Hit", 0)
    checks.eq(s, "on", "Miss", 0)
    checks.eq(s, "on", "Extra", 0)
    checks.gt(s, "on", "Halls", 0)
    got = checks.nums(s, [("on", "Halls"), ("on", "Cells"), ("on", "Tags")])
    if got is None:
        _ok(checks, s, "on tags = 9 per hall + cells", False, "Halls, Cells or Tags missing")
    else:
        halls, cells, tags = got
        want = TAGS_PER_HALL * halls + cells
        _ok(checks, s, "on tags = 9 per hall + cells", tags == want, f"tags={tags} want={want}")


def check_open(checks: Checks, s: str, k: str) -> None:
    """No hall at this point: every cell open, a Barracks fits at each leg centre."""
    check_grid(checks, s, k, open_grid())
    checks.eq(s, k, "Refused", 0)
    checks.eq(s, k, "Hub", 0)


def _start_halls(checks: Checks, s: str) -> None:
    """The starting halls of the Terran lanes, by the game's lane start: on
    their start point, every measured cell blocked."""
    for p in START_OWNERS:
        k = f"p{p}Hall"
        checks.raw(s, k, ("Type", "Facing", "At100", "Foot"))
        checks.raw(s, f"p{p}", ("Start100",))
        print(_show(f"start hall p{p} grid", _grid(checks, s, k)))
        checks.eq(s, k, "Type", "CommandCenter")
        checks.eq(s, k, "Facing", HALL_FACING)
        # The engine puts an odd footprint on a cell centre; start points
        # sit on cell corners, so up to half a cell per axis is the snap.
        offset = _offset(checks.text(s, k, "At100"), checks.text(s, f"p{p}", "Start100"))
        ok = offset is not None and 0 <= offset <= START_SNAP_100
        _ok(checks, s, f"{k} start offset", ok, f"offset100={offset} want=0..{START_SNAP_100}")
        check_legs(checks, s, k, exact=False)


def clear_points(checks: Checks, s: str) -> None:
    """A100 and B100 are "x,y" text points; NO_POINT when the harness found none."""
    a, b = checks.text(s, "", "A100"), checks.text(s, "", "B100")
    _ok(checks, s, "clear test points found", a not in (None, NO_POINT) and b not in (None, NO_POINT), f"a={a} b={b}")


def check_hall(checks: Checks) -> None:
    s = "ba_hall"
    keys = (
        "Player",
        "A100",
        "B100",
        "Foot",
        "buildIssued",
        "buildScvOrder",
        "buildFound",
        "landIssued",
        "landSeconds",
        "madeMined",
        "madeMineOrder",
        "madeMineScvAt100",
    )
    checks.raw(s, "", keys)
    for t in SNAPS:
        checks.raw(s, t, ("Type", "Facing", "Alive", "At100", "Blocked10"))
    _start_halls(checks, s)
    clear_points(checks, s)
    checks.eq(s, "", "Foot", hall_footprint_id(hall_rows()))
    _hall_life(checks, s)
    _morphs(checks, s)
    check_paint(checks)


def _hall_life(checks: Checks, s: str) -> None:
    """Built, killed, created, mined, lifted, landed 20 or more away, killed."""
    # Positive control: before any hall both points are open and a Barracks fits.
    check_open(checks, s, "t0A")
    check_open(checks, s, "t0B")
    # Built by an SCV: the footprint from the construction start.
    checks.eq(s, "", "buildFound", 1)
    checks.eq(s, "built", "Alive", 1)
    checks.eq(s, "built", "Facing", HALL_FACING)
    check_legs(checks, s, "builtA")
    checks.eq(s, "built", "Blocked10", 0)
    # Killed under construction: nothing left.
    check_open(checks, s, "builtDeadA")
    # Created complete; the landing point still open.
    checks.eq(s, "made", "Type", "CommandCenter")
    checks.eq(s, "made", "Facing", HALL_FACING)
    check_legs(checks, s, "madeA")
    checks.eq(s, "made", "Blocked10", 0)
    check_open(checks, s, "madeB")
    # The hall stays a drop-off.
    checks.gt(s, "", "madeMined", 0)
    # Flying: nothing anywhere.
    checks.eq(s, "lifted", "Type", "CommandCenterFlying")
    check_open(checks, s, "liftedA")
    check_open(checks, s, "liftedB")
    # Landed 20 or more away: the footprint there; nothing left at the old point.
    checks.eq(s, "", "landIssued", 1)
    checks.eq(s, "landed", "Type", "CommandCenter")
    checks.eq(s, "landed", "Facing", HALL_FACING)
    checks.eq(s, "landed", "At100", checks.value(s, "", "B100"))
    check_legs(checks, s, "landedB")
    checks.eq(s, "landed", "Blocked10", 0)
    check_open(checks, s, "landedA")
    # Killed: nothing left.
    check_open(checks, s, "deadB")


def _morphs(checks: Checks, s: str) -> None:
    """R-FP-10: the Orbital Command and the Planetary Fortress keep the legs,
    from the morph start on; the middle stays open; dead: nothing left."""
    for k, kind in MORPHS:
        checks.raw(s, "", tuple(k + n for n in ("Issued", "MorphOrder", "Seconds", "Foot")))
        checks.eq(s, "", k + "Issued", 1)
        checks.eq(s, k + "Morph", "Type", "CommandCenter")
        check_legs(checks, s, k + "MorphA")
        checks.eq(s, k, "Type", kind)
        checks.eq(s, k, "Facing", HALL_FACING)
        checks.eq(s, "", k + "Foot", hall_footprint_id(hall_rows()))
        check_legs(checks, s, k + "A")
        checks.eq(s, k, "Blocked10", 0)
        check_open(checks, s, k + "B")
        check_open(checks, s, k + "DeadA")
