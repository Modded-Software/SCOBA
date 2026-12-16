"""Host tests for mapgen.radial_arc: the arc texture of the radial menu
(REQ-RADIAL-MENU R-RAD-7, R-RAD-8). The sizes come from ui/radial_menu.galaxy,
so the texture and the script cannot drift apart. How the arcs look on the
screen is an operator check (O-RAD-1)."""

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
MODULE = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "ui" / "radial_menu.galaxy"
CORE = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "core" / "radial_menu.galaxy"
KEYCAP = project_root() / "src" / "SCOBA.SC2Map" / "scripts" / "app" / "ui" / "keycap.galaxy"
SAMPLES = 9  # points a side of a text box


def galaxy_int(name: str) -> int:
    text = MODULE.read_text(encoding="utf-8") + CORE.read_text(encoding="utf-8")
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


def unturn(ux: float, uy: float, arc: int) -> tuple[float, float]:
    """A point of arc `arc` turned back to arc 0 (the arcs turn clockwise)."""
    a = math.radians(arc * galaxy_int("c_RADIAL_ARC_DEG"))
    # Clockwise on the screen (y down) is +a; undo it.
    x = ux * math.cos(a) + uy * math.sin(a)
    y = -ux * math.sin(a) + uy * math.cos(a)
    return x, y


def keycap_size() -> int:
    match = re.search(r"const int c_KEYCAP_SIZE = (\d+);", KEYCAP.read_text(encoding="utf-8"))
    if match is None:
        raise AssertionError("c_KEYCAP_SIZE")
    return int(match.group(1))


def box(arc: int, dx: float, dy: float, w: float, h: float) -> list[tuple[float, float]]:
    """Sample points of a w x h box at dx, dy from arc `arc`'s text centre,
    UI units from the screen centre."""
    r = galaxy_int("c_RADIAL_TEXT_R")
    a = math.radians(arc * galaxy_int("c_RADIAL_ARC_DEG"))
    cx, cy = r * math.sin(a) + dx, -r * math.cos(a) + dy
    steps = range(SAMPLES)
    return [(cx - w / 2 + w * i / (SAMPLES - 1), cy - h / 2 + h * j / (SAMPLES - 1)) for i in steps for j in steps]


def text_box(arc: int) -> list[tuple[float, float]]:
    """Sample points of arc `arc`'s text box, UI units from the centre."""
    return box(arc, 0, 0, galaxy_int("c_RADIAL_TEXT_W"), galaxy_int("c_RADIAL_TEXT_H"))


class FileTest(unittest.TestCase):
    def test_the_dds_decodes_to_the_pixels(self) -> None:
        data = ra.texture()
        info = dds.describe(data)
        self.assertEqual((info.width, info.height), (ra.SIZE, ra.SIZE))
        level = dds.parse(data).levels[0]
        got = bc3.decode(data[level.offset : level.offset + level.size], ra.SIZE, ra.SIZE)
        diff = np.abs(got[..., 3].astype(np.int64) - ra.pixels()[..., 3].astype(np.int64))
        self.assertLessEqual(int(diff.max()), 20)

    def test_apply_then_check_passes_and_a_change_fails(self) -> None:
        folder = temp_dir(self)
        self.assertEqual(ra.check(folder), [f"radial arc: missing {ra.TEXTURE}"])
        ra.apply(folder)
        self.assertEqual(ra.check(folder), [])
        (folder / ra.TEXTURE).write_bytes(b"x")
        self.assertEqual(len(ra.check(folder)), 1)
