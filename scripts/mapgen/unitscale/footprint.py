"""Footprints scaled by a whole factor (R-USC-4): each cell becomes f x f cells.

A layer's Area is x0,y0,x1,y1 in cells, x1 and y1 past the end. Rows run
top (+y) first. A layer of odd width is centred on a cell centre: cell i
covers [i - 0.5, i + 0.5]. A layer of even width is centred on a cell
corner: cell i covers [i, i + 1]. Stock Footprint3x3 (Area -1,-1,2,2, Shape
+-1.5) and Footprint4x4 (Area -2,-2,2,2, Shape +-2) show both. A layer
without an Area is centred: x0 = -(width // 2).

The scaled layer covers the same world box times f; a whole f keeps every
cell edge on the grid. The Shape offsets and radius scale by f.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

from . import config


class FootprintError(ValueError):
    """A footprint the tool cannot scale."""


class NotWhole(FootprintError):
    def __init__(self, factor: float) -> None:
        super().__init__(f"footprint factor must be a whole number, got {factor}")


class HasParent(FootprintError):
    def __init__(self, ident: str) -> None:
        super().__init__(f"footprint {ident} has a parent; scale only whole entries")


class RaggedRows(FootprintError):
    def __init__(self, ident: str, layer: str) -> None:
        super().__init__(f"footprint {ident} layer {layer} has rows of different widths")


class AreaMismatch(FootprintError):
    def __init__(self, ident: str, layer: str) -> None:
        super().__init__(f"footprint {ident} layer {layer}: Area does not match its rows")


def scaled_id(ident: str, factor: int) -> str:
    return f"{config.FOOTPRINT_PREFIX}{factor}{ident}"


def whole(factor: float) -> int:
    if factor != int(factor) or factor < 1:
        raise NotWhole(factor)
    return int(factor)


def _span(start: int, end: int, odd: bool) -> tuple[float, float]:
    """World span of cells start..end-1."""
    shift = -0.5 if odd else 0.0
    return start + shift, end + shift


def scale_area(area: str | None, size: tuple[int, int], factor: int, where: tuple[str, str]) -> str:
    """The scaled Area of a layer of size (width, height); where = (footprint, layer)."""
    width, height = size
    if area is None:
        x0, y0 = -(width // 2), -(height // 2)
        x1, y1 = x0 + width, y0 + height
    else:
        x0, y0, x1, y1 = (int(v) for v in area.split(","))
        if x1 - x0 != width or y1 - y0 != height:
            raise AreaMismatch(*where)
    wx0, wx1 = _span(x0, x1, width % 2 == 1)
    wy0, wy1 = _span(y0, y1, height % 2 == 1)
    # The scaled width is even unless factor and width are both odd.
    sx = 0.5 if (width * factor) % 2 == 1 else 0.0
    sy = 0.5 if (height * factor) % 2 == 1 else 0.0
    box = (wx0 * factor + sx, wy0 * factor + sy, wx1 * factor + sx, wy1 * factor + sy)
    return ",".join(str(round(v)) for v in box)


def scale_rows(rows: list[str], factor: int) -> list[str]:
    return [("".join(ch * factor for ch in row)) for row in rows for _ in range(factor)]


def _empty_area(area: str, factor: int) -> str:
    """An all-open layer whose Area is not in cells (stock Pathing layers): the numbers times factor."""
    return ",".join(str(int(v) * factor) for v in area.split(","))


def _layer(el: ET.Element, factor: int, ident: str) -> ET.Element:
    rows = [r.get("value") or "" for r in el.findall("Rows")]
    name = el.get("index") or ""
    out = ET.Element("Layers", {k: v for k, v in el.attrib.items() if k != "Area"})
    if rows:
        widths = {len(r) for r in rows}
        if len(widths) != 1:
            raise RaggedRows(ident, name)
        given = el.get("Area")
        try:
            area = scale_area(given, (widths.pop(), len(rows)), factor, (ident, name))
        except AreaMismatch:
            if given is None or any(set(r) - {"."} for r in rows):
                raise
            area = _empty_area(given, factor)
        # index, then Area, as the stock entries write them.
        rest = {k: v for k, v in el.attrib.items() if k not in ("index", "Area")}
        out.attrib = {"index": name, "Area": area, **rest} if name else {"Area": area, **rest}
    for child in el:
        if child.tag == "Rows":
            continue
        out.append(child)
    for row in scale_rows(rows, factor):
        ET.SubElement(out, "Rows", {"value": row})
    return out


def _shape(el: ET.Element, factor: int) -> ET.Element:
    out = ET.Element("Shape", dict(el.attrib))
    for child in el:
        if child.tag == "Radius":
            ET.SubElement(out, "Radius", {"value": f"{float(child.get('value') or 0) * factor:.4f}"})
        elif child.tag == "Offsets":
            pairs = (p.split(",") for p in (child.get("value") or "").split(";") if p)
            text = ";".join(f"{float(x) * factor:g},{float(y) * factor:g}" for x, y in pairs)
            ET.SubElement(out, "Offsets", {"value": text})
        else:
            out.append(child)
    return out


def scale_footprint(entry: ET.Element, factor: float) -> tuple[str, str]:
    """The scaled copy of one stock CFootprint: its id and its XML."""
    f = whole(factor)
    ident = entry.get("id") or ""
    if entry.get("parent"):
        raise HasParent(ident)
    out = ET.Element("CFootprint", {"id": scaled_id(ident, f)})
    for child in entry:
        if child.tag == "Layers":
            out.append(_layer(child, f, ident))
        elif child.tag == "Shape":
            out.append(_shape(child, f))
        else:
            out.append(child)
    ET.indent(out, space="    ", level=1)
    return out.get("id") or "", "    " + ET.tostring(out, encoding="unicode").rstrip() + "\n"
