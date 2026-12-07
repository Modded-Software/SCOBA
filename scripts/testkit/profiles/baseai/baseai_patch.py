"""baseai profile: the A/B data patches of the probe map, chosen by the environment
(baseai_env.py): the base AI lane mode, the stock 2x2 Supply Depot, and the gas radius
scan (baseai_scan.py)."""

from __future__ import annotations

import re
from pathlib import Path

from mapgen.base_mode import patch_mode

from .baseai_env import base_mode, depot_mode
from .baseai_scan import gas_scan, patch_scan

# The unit scale tool (scripts/mapgen/unitscale) writes the x2 depot footprints.
DEPOT_MAP = (
    '<Footprint value="FootprintScobaX2Footprint2x2Contour"/>',
    '<PlacementFootprint value="FootprintScobaX2Footprint2x2"/>',
)
DEPOT_STOCK = (
    '<Footprint value="Footprint2x2Contour"/>',
    '<PlacementFootprint value="Footprint2x2"/>',
)
DEPOT_ENTRY = re.compile(r'<CUnit id="SupplyDepot"[^>]*>.*?</CUnit>', re.DOTALL)


class NotOneEntry(SystemExit):
    def __init__(self, path: Path, what: str) -> None:
        super().__init__(f"{path}: expected one {what} entry")


def swap_depot(text: str, path: Path) -> str:
    """The UnitData text with the SupplyDepot footprints set back to stock."""
    found = list(DEPOT_ENTRY.finditer(text))
    if len(found) != 1:
        raise NotOneEntry(path, "SupplyDepot")
    body = found[0].group(0)
    for old, new in zip(DEPOT_MAP, DEPOT_STOCK, strict=True):
        if body.count(old) != 1:
            raise NotOneEntry(path, f"SupplyDepot {old}")
        body = body.replace(old, new)
    return text[: found[0].start()] + body + text[found[0].end() :]


def patch_depot(map_dir: Path) -> None:
    path = map_dir / "Base.SC2Data" / "GameData" / "UnitData.xml"
    raw = path.read_bytes()
    newline = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    path.write_bytes(swap_depot(text, path).replace("\n", newline).encode("utf-8"))


def wanted() -> bool:
    """A data patch is asked for by the environment."""
    return depot_mode() == "stock" or gas_scan() is not None or base_mode() is not None


def patch_ab(map_dir: Path) -> None:
    """The A/B data probes asked for by the environment."""
    mode = base_mode()
    if mode is not None:
        patch_mode(map_dir, mode)
    if depot_mode() == "stock":
        patch_depot(map_dir)
    scan = gas_scan()
    if scan is not None:
        patch_scan(map_dir, scan)
