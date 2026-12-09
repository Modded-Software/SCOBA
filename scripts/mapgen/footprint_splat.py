"""The footprint splat (REQ-FLORA-CRUSH 19; systems/footfall/footprint.galaxy).

Operator 2026-12-09: the stock BurrowedSplat draws a black crater, "not
suitable as footsteps; need something more subtle; build our own splat
textures if needed". The game data holds no footprint decal, so the build
makes one: a copy of the stock burrow splat model (one standard material:
diffuse, specular, alpha mask) whose layers name our own textures.

- Mask: a heel pad and three toe pads, soft edged, at most MASK_MAX opaque,
  with a faint soil grain. Toes point to +y: the script turns the splat's y
  along the walker's facing.
- Diffuse: a little darker than dry soil, pressed earth, the same grain.
- Specular: black, so the print does not shine.

DXT5 with mips down to 4 x 4. `generate` writes the textures and the model
into the built map; `check` holds the built map to them.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import numpy as np

from hdtex.core import bc3, dds
from hdtex.sc2 import m3tex

ENTRY = r"mods\liberty.sc2mod\base.sc2assets\assets\splats\splat_zerglingburrowed\splat_zerglingburrowed_00.m3"
STOCK = (ENTRY,)
MODEL = Path("Assets") / "Splats" / "ScobaFootprint" / "ScobaFootprint.m3"
TEXTURES = Path("Assets") / "Textures"
DIFFUSE = "ScobaFootprint_Diffuse.dds"
SPECULAR = "ScobaFootprint_Specular.dds"
MASK = "ScobaFootprint_Mask.dds"
# Stock layer path (lower case, backslashes) -> ours, as the model names it.
PATHS = {
    "assets\\textures\\cracks00_diffuse.dds": f"Assets/Textures/{DIFFUSE}",
    "assets\\textures\\cracks00_specular.dds": f"Assets/Textures/{SPECULAR}",
    "assets\\textures\\cracks_diffuse.dds": f"Assets/Textures/{MASK}",
}

SIZE = 128  # texels a side
SMALLEST = 4  # the last mip: one DXT block
MASK_MAX = 0.45  # the most a print covers the ground: subtle
EDGE = 0.12  # soft edge width, in pad radii
GRAIN = 0.12  # soil grain, a share of the mask
SEED = 20261209
SOIL = (74, 56, 42)  # pressed earth, a little darker than the map's dry soil
# Pads: (centre x, centre y, radius x, radius y), the texture spanning -1..1.
HEEL = (0.0, -0.3, 0.34, 0.42)
TOES = ((-0.36, 0.45, 0.16, 0.2), (0.0, 0.6, 0.17, 0.22), (0.36, 0.45, 0.16, 0.2))


def _grid() -> tuple[np.ndarray, np.ndarray]:
    """Texel centres, -1..1; y grows up (row 0 is the top: the toes)."""
    c = (np.arange(SIZE) + 0.5) / SIZE * 2.0 - 1.0
    return np.meshgrid(c, -c)


def _pad(x: np.ndarray, y: np.ndarray, pad: tuple[float, float, float, float]) -> np.ndarray:
    """1 inside the pad, 0 outside, a soft edge between; deeper towards the middle."""
    cx, cy, rx, ry = pad
    d = np.sqrt(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)
    edge = np.clip((1.0 - d) / EDGE, 0.0, 1.0)
    edge = edge * edge * (3.0 - 2.0 * edge)  # smoothstep
    return edge * (0.75 + 0.25 * np.clip(1.0 - d, 0.0, 1.0))


def _grain() -> np.ndarray:
    return np.random.default_rng(SEED).uniform(-1.0, 1.0, (SIZE, SIZE))


def mask() -> np.ndarray:
    """How much the print covers each texel, 0..1."""
    x, y = _grid()
    pads: np.ndarray = np.maximum.reduce([_pad(x, y, pad) for pad in (HEEL, *TOES)])
    out: np.ndarray = np.clip(pads * MASK_MAX * (1.0 + GRAIN * _grain()), 0.0, MASK_MAX)
    return out


def _rgba(rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    out = np.empty((SIZE, SIZE, 4), dtype=np.uint8)
    out[:, :, :3] = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
    out[:, :, 3] = np.clip(np.rint(alpha * 255.0), 0, 255).astype(np.uint8)
    return out


def images() -> dict[str, np.ndarray]:
    """Our three textures, (SIZE, SIZE, 4) RGBA each."""
    m = mask()
    shade = 1.0 + 0.08 * _grain()
    soil = np.stack([np.full((SIZE, SIZE), c, dtype=np.float64) * shade for c in SOIL], axis=-1)
    grey = np.repeat((m * 255.0)[:, :, None], 3, axis=2)
    return {
        DIFFUSE: _rgba(soil, m),
        SPECULAR: _rgba(np.zeros((SIZE, SIZE, 3)), np.ones((SIZE, SIZE))),
        # The mask in every channel: whichever channel the layer reads.
        MASK: _rgba(grey, m),
    }


def _mips(image: np.ndarray) -> list[bytes]:
    levels = [bc3.encode(image)]
    level = image.astype(np.float64)
    while level.shape[0] > SMALLEST:
        h, w = level.shape[0] // 2, level.shape[1] // 2
        level = level.reshape(h, 2, w, 2, 4).mean(axis=(1, 3))
        levels.append(bc3.encode(np.rint(level).astype(np.uint8)))
    return levels


def textures() -> dict[str, bytes]:
    return {name: dds.build(SIZE, SIZE, _mips(image)) for name, image in images().items()}


def generate(root: Path, stock: Mapping[str, Path]) -> None:
    for name, data in textures().items():
        path = root / TEXTURES / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    changed = m3tex.rewrite(stock[ENTRY], root / MODEL, PATHS)
    if changed != len(PATHS):
        raise LayersChanged(changed)


class LayersChanged(RuntimeError):
    """The stock splat no longer names the three textures this copy replaces."""

    def __init__(self, changed: int) -> None:
        super().__init__(f"footprint splat: {changed} layers retargeted, want {len(PATHS)}")


def check(root: Path) -> list[str]:
    out = []
    for name, data in textures().items():
        path = root / TEXTURES / name
        if not path.is_file() or path.read_bytes() != data:
            out.append(f"footprint splat: {TEXTURES / name} is not the texture of scripts/mapgen/footprint_splat.py")
    model = root / MODEL
    if not model.is_file():
        out.append(f"footprint splat: missing {MODEL}")
    else:
        names = {layer.path.replace("\\", "/") for layer in m3tex.layers(m3tex.load(model))}
        out.extend(f"footprint splat: {MODEL} does not name {p}" for p in PATHS.values() if p not in names)
    return out
