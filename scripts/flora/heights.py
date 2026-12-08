"""Measure how tall each crushable flora family is, for the crush sink.

A crushed plant sinks until it is fully under the ground (operator
2026-12-07, REQ-FLORA-CRUSH 9). Its height is the vertical extent of its
model, the tallest variation of the family, in model units.
Reads the stock models from the game storage and writes
scripts/data/flora_heights.json. The result is committed, so the build
never reads the models.

usage: make measure-flora-heights
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

import workpaths
from hdtex.sc2.casc import Casc
from mapgen.footprints.measure import triangles
from mapgen.waterfeatures.measure import Unmeasurable, stock_files
from project_root import project_root

from . import config

DATA = project_root() / "scripts" / "data" / "flora_heights.json"


def top(path: Path) -> float:
    """Vertical extent of one model: its top above its lowest point, or above
    the origin when the model sits on it (model space). Hanging vines reach
    below the origin, so their whole extent counts."""
    z = np.array(triangles(path)).reshape(-1, 3)[:, 2]
    return float(z.max() - min(float(z.min()), 0.0))


def files_of(kind: str, work: Path) -> list[Path]:
    """The variation models of a family; a one-model family has no _NN suffix."""
    try:
        return list(stock_files(kind, work).values())
    except Unmeasurable:
        casc = Casc()
        stem = kind.lower()
        stored = casc.find([f"\\assets\\doodads\\{stem}\\{stem}.m3"])
        if not stored:
            raise
        return list(casc.extract(stored, work).values())


def measure() -> dict[str, float]:
    work = workpaths.path("SC2_TESTKIT") / "flora_heights"
    out: dict[str, float] = {}
    for kind in config.FAMILIES:
        out[kind] = round(max(top(p) for p in files_of(kind, work)), 3)
    return out


def load() -> dict[str, float]:
    """The measured heights by family."""
    data: dict[str, float] = json.loads(DATA.read_text(encoding="utf-8"))
    return data


def main() -> int:
    heights = measure()
    for kind, h in heights.items():
        print(f"{kind}: top {h}")
    DATA.write_text(json.dumps(heights, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{DATA} bytes={DATA.stat().st_size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
