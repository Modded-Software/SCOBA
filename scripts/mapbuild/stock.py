"""The stock models the assets layer reads, out of the game storage at once.

Each model generator names its CASC entries in `STOCK` and takes the
extracted files as a mapping, entry -> file. One stormex call extracts them
all (R-BLD-20, SPEC-BUILD F4); before, each model cost a call of its own.
"""

from __future__ import annotations

import tempfile
from collections.abc import Iterable
from pathlib import Path

import workpaths
from hdtex.sc2.casc import Casc

from .pipeline import BuildContext


def extract(ctx: BuildContext, entries: Iterable[str]) -> None:
    """Extract `entries` into a folder of $SC2_TMP; `ctx.close` removes it."""
    root = workpaths.path("SC2_TMP")
    root.mkdir(parents=True, exist_ok=True)
    ctx.stock_dir = Path(tempfile.mkdtemp(prefix="stock-", dir=root))
    ctx.stock = Casc().extract(sorted(set(entries)), ctx.stock_dir)
    print(f"stock models: {len(ctx.stock)} files in one extraction", flush=True)
