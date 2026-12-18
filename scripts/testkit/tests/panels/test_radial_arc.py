"""Host tests for mapgen.radial_arc: the arc textures of the radial menu,
one per arc count (REQ-RADIAL-MENU R-RAD-7, R-RAD-8, R-RAD-12). The sizes
come from ui/radial_view.galaxy, so the textures and the script cannot
drift apart. How the arcs look on the screen is an operator check
(O-RAD-1)."""

from __future__ import annotations

import math
import re
import unittest

import numpy as np

from hdtex.core import bc3, dds
from mapgen import radial_arc as ra
from project_root import project_root
from testkit.tests.tempdirs import temp_dir

SOLID = 250  # an alpha at or above this is inside the arc
CLEAR = 5  # an alpha at or below this is outside it
APP = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app"
VIEW = APP / "ui" / "radial_view.galaxy"
CORE = APP / "core" / "radial_menu.galaxy"
KEYCAP = APP / "ui" / "keycap.galaxy"
SAMPLES = 9  # points a side of a box
NAME_LINE = 26  # SCOBARadialName height (Base.SC2Data/UI/FontStyles.SC2Style)


def galaxy_int(name: str) -> int:
    text = VIEW.read_text(encoding="utf-8") + CORE.read_text(encoding="utf-8") + KEYCAP.read_text(encoding="utf-8")
    match = re.search(rf"const int {name} = (-?\d+);", text)
    if match is None:
        raise AssertionError(name)
    return int(match.group(1))


def alpha_at(px: np.ndarray, ux: float, uy: float) -> int:
    """Texture alpha at a point given in dialog UI units from the centre,
    x right, y down."""
    scale = ra.SIZE / galaxy_int("c_RADIAL_SIZE")
    centre = (ra.SIZE - 1) / 2.0
    col = round(centre + ux * scale)
    row = round(centre + uy * scale)
    return int(px[row, col, 3])


def turn(arc: int, arcs: int) -> float:
    return math.radians(arc * 360 / arcs)


def unturn(ux: float, uy: float, arc: int, arcs: int) -> tuple[float, float]:
    """A point of arc `arc` turned back to arc 0 (the arcs turn clockwise)."""
    a = turn(arc, arcs)
    # Clockwise on the screen (y down) is +a; undo it.
    return ux * math.cos(a) + uy * math.sin(a), -ux * math.sin(a) + uy * math.cos(a)


def text_w(arcs: int) -> int:
    """ui/radial_view gf_RadialTextW: one width for 2 to 5 arcs."""
    return galaxy_int(f"c_RADIAL_TEXT_W_{max(arcs, 5)}")


def box(arc: int, arcs: int, dy: float, w: float, h: float) -> list[tuple[float, float]]:
    """Sample points of a w x h box dy below arc `arc`'s text centre, UI
    units from the screen centre."""
    r = galaxy_int("c_RADIAL_TEXT_R")
    a = turn(arc, arcs)
    cx, cy = r * math.sin(a), -r * math.cos(a) + dy
    steps = range(SAMPLES)
    return [(cx - w / 2 + w * i / (SAMPLES - 1), cy - h / 2 + h * j / (SAMPLES - 1)) for i in steps for j in steps]


def outside(px: np.ndarray, points: list[tuple[float, float]], arc: int, arcs: int) -> list[tuple[float, float]]:
    """The points of arc `arc` that are not solid in the arc-0 texture."""
    return [p for p in points if alpha_at(px, *unturn(*p, arc, arcs)) < SOLID]


class FileTest(unittest.TestCase):
    def test_each_dds_decodes_to_its_pixels(self) -> None:
        for arcs in ra.COUNTS:
            with self.subTest(arcs=arcs):
                data = ra.texture(arcs)
                info = dds.describe(data)
                self.assertEqual((info.width, info.height), (ra.SIZE, ra.SIZE))
                level = dds.parse(data).levels[0]
                got = bc3.decode(data[level.offset : level.offset + level.size], ra.SIZE, ra.SIZE)
                want = ra.pixels(arcs)[..., 3].astype(np.int64)
                self.assertLessEqual(int(np.abs(got[..., 3].astype(np.int64) - want).max()), 20)

    def test_counts_match_the_script(self) -> None:
        self.assertEqual(ra.COUNTS.start, galaxy_int("c_RADIAL_MIN_ARCS"))
        self.assertEqual(ra.COUNTS.stop - 1, galaxy_int("c_RADIAL_MAX_ARCS"))

    def test_texture_paths_are_distinct(self) -> None:
        paths = {ra.texture_path(arcs) for arcs in ra.COUNTS}
        self.assertEqual(len(paths), len(ra.COUNTS))
        self.assertEqual(str(ra.texture_path(6)), "Ico/ScobaRadialArc6.dds")

    def test_apply_then_check_passes_and_a_change_fails(self) -> None:
        folder = temp_dir(self)
        self.assertEqual(len(ra.check(folder)), len(ra.COUNTS))
        ra.apply(folder)
        self.assertEqual(ra.check(folder), [])
        (folder / ra.texture_path(3)).write_bytes(b"x")
        self.assertEqual(len(ra.check(folder)), 1)


def block_dy(cost: bool) -> int:
    """ui/radial_view gf_RadialBlockDy: the shift down that centres the
    visible block (keycap, name, and the cost row when it shows)."""
    top = galaxy_int("c_RADIAL_KEYCAP_DY") - galaxy_int("c_KEYCAP_SIZE") // 2
    if cost:
        bottom = galaxy_int("c_RADIAL_COST_DY") + galaxy_int("c_RADIAL_COST_H") // 2
    else:
        bottom = galaxy_int("c_RADIAL_NAME_DY") + galaxy_int("c_RADIAL_NAME_H") // 2
    # Galaxy int division truncates toward 0.
    return -int((top + bottom) / 2)


def block_rows(cost: bool) -> list[tuple[int, int, int]]:
    """(dy, w, h) of the shown boxes; w 0 is the arc's text width. The keycap
    row is checked at its own size."""
    shift = block_dy(cost)
    rows = [(galaxy_int("c_RADIAL_NAME_DY") + shift, 0, galaxy_int("c_RADIAL_NAME_H"))]
    if cost:
        cost_dy = galaxy_int("c_RADIAL_COST_DY") + shift
        rows.append((cost_dy, galaxy_int("c_RADIAL_COST_W"), galaxy_int("c_RADIAL_COST_H")))
    return rows


class GeometryTest(unittest.TestCase):
    def test_name_and_cost_inside_every_arc(self) -> None:
        for cost in (False, True):
            for arcs in ra.COUNTS:
                px = ra.pixels(arcs)
                for arc in range(arcs):
                    for dy, w, h in block_rows(cost):
                        with self.subTest(cost=cost, arcs=arcs, arc=arc, dy=dy):
                            width = min(w, text_w(arcs)) if w else text_w(arcs)
                            self.assertEqual(outside(px, box(arc, arcs, dy, width, h), arc, arcs), [])

    def test_block_is_centred_on_the_arc(self) -> None:
        """Operator 2026-12-17: the texts sat off centre with 7 arcs. The
        shown block's top and bottom are equally far from the arc centre."""
        top = galaxy_int("c_RADIAL_KEYCAP_DY") - galaxy_int("c_KEYCAP_SIZE") // 2
        for cost in (False, True):
            dy, _, h = block_rows(cost)[-1]
            with self.subTest(cost=cost):
                self.assertLessEqual(abs((top + block_dy(cost)) + (dy + h // 2)), 1)

    def test_name_holds_two_lines(self) -> None:
        """Operator 2026-12-16: titles on two lines; the name style's line
        is 26 high, the box takes two with room between."""
        self.assertGreaterEqual(galaxy_int("c_RADIAL_NAME_H"), 2 * NAME_LINE + NAME_LINE // 2)

    def test_rows_do_not_overlap(self) -> None:
        key_bottom = galaxy_int("c_RADIAL_KEYCAP_DY") + galaxy_int("c_KEYCAP_SIZE") // 2
        name_top = galaxy_int("c_RADIAL_NAME_DY") - galaxy_int("c_RADIAL_NAME_H") // 2
        name_bottom = galaxy_int("c_RADIAL_NAME_DY") + galaxy_int("c_RADIAL_NAME_H") // 2
        cost_top = galaxy_int("c_RADIAL_COST_DY") - galaxy_int("c_RADIAL_COST_H") // 2
        self.assertLessEqual(key_bottom, name_top)
        self.assertLessEqual(name_bottom, cost_top)

    def test_keycap_inside_every_arc(self) -> None:
        size = galaxy_int("c_KEYCAP_SIZE")
        for cost in (False, True):
            dy = galaxy_int("c_RADIAL_KEYCAP_DY") + block_dy(cost)
            for arcs in ra.COUNTS:
                px = ra.pixels(arcs)
                for arc in range(arcs):
                    with self.subTest(cost=cost, arcs=arcs, arc=arc):
                        self.assertEqual(outside(px, box(arc, arcs, dy, size, size), arc, arcs), [])

    def test_gap_between_arcs_is_clear(self) -> None:
        """Negative: the border line between two arcs is not drawn."""
        r = galaxy_int("c_RADIAL_TEXT_R")
        for arcs in ra.COUNTS:
            px = ra.pixels(arcs)
            a = math.radians(180 / arcs)
            with self.subTest(arcs=arcs):
                self.assertLessEqual(alpha_at(px, r * math.sin(a), -r * math.cos(a)), CLEAR)
                self.assertLessEqual(alpha_at(px, 0, 0), CLEAR)

    def test_half_angle_leaves_the_gap(self) -> None:
        for arcs in ra.COUNTS:
            with self.subTest(arcs=arcs):
                self.assertAlmostEqual(ra.half_angle(arcs), 180 / arcs - ra.GAP)
