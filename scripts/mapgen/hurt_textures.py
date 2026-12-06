"""The screen textures of the damage indicators (REQ-DAMAGE-FX R-HURT-9).

Two sets of three full-screen overlays, revealed stage by stage as the
health share rises (ui/hurt_overlay): blood for a biological hero, cracked
glass for a mechanical one. The blood set is three CC0 overlays as downloaded
(`assets/ui/hurt-sources.txt`). The crack set is keyed from three HD photos
of broken glass whose originals stay outside the repository, in
$SC2_WORK/hurt-sources (their licence forbids sharing the files); the grey
or black background becomes transparency and the crack lines keep their
colour. Each overlay is stretched to SIZE square here and stretched back to
the screen by its full-screen frame, so the screen sees the source aspect.
The arc of the hit direction is made here: a blurred ring segment at the top
of its texture, white, tinted by the layout and turned by the script.

`apply` writes them into the built map; `check` holds the built map to them.
"""

from __future__ import annotations

import hashlib
import io
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

import workpaths
from hdtex.core import bc3, dds
from mapgen.texels import resize_rgba
from project_root import project_root

STAGES = 3  # overlays a set; ui/hurt_overlay: c_HURT_STAGES
SIZE = 1024  # texels a side
BLOOD_SOURCES = (
    Path("assets") / "ui" / "hurt-blood0.png",
    Path("assets") / "ui" / "hurt-blood1.png",
    Path("assets") / "ui" / "hurt-blood2.png",
)
# The files as downloaded (assets/ui/hurt-sources.txt).
BLOOD_SHA256 = {
    BLOOD_SOURCES[0]: "e372e4240c08afa8c98c16931291790986f937106428b38f92459bcda75dce8b",
    BLOOD_SOURCES[1]: "b995e05678a6e2213358fee70546af48ea99d7bee1dae630f535bf9397a38f70",
    BLOOD_SOURCES[2]: "d90d82beb3e7f3201ab83744b0932394e7dbf435dadc2d56afae922100502756",
}
CRACK_STORE = "hurt-sources"  # below SC2_WORK, outside the repository
CRACK_FILES = (
    "Texturelabs_Glass_165L.jpg",
    "Texturelabs_Glass_148L.jpg",
    "Texturelabs_Glass_166L.jpg",
)
CRACK_SHA256 = {
    CRACK_FILES[0]: "7dde21944cd2d9282088bc008f0149724cbd157d2bea700635a9a3cd029610be",
    CRACK_FILES[1]: "feddfa2cd0444bfb8300ad363cbbc518cbf9e2848597a19fb064e45825643e10",
    CRACK_FILES[2]: "b99d67a222f1fa7921e96e1070e6efcbaedc188fb65222a77a88081889f5256b",
}
# Where each crack impact sits on the screen, x then y as a share: off the
# centre, so the middle of the view stays readable.
CRACK_AT = ((0.30, 0.34), (0.70, 0.62), (0.50, 0.22))
CRACK_GAIN = 2.5  # how far a line must leave the background to be solid
# The downloaded overlays are bright red; the game's own blood is dark
# maroon. Operator 2026-12-06: match it, so the screen set is darkened here.
BLOOD_GAIN = 0.45
ARC_SIZE = 256
ARC_RADIUS = 0.74  # ring centre, share of the half side
ARC_BLUR = 0.09  # ring falloff, share of the half side
ARC_HALF_ANGLE = 50.0  # degrees each side of the top
WHITE = 255
FOLDER = Path("Ico")


class SourceChanged(ValueError):
    def __init__(self, path: Path) -> None:
        super().__init__(f"hurt textures: {path} is not the file of assets/ui/hurt-sources.txt")


class MissingCrackSource(SystemExit):
    def __init__(self, path: Path) -> None:
        super().__init__(f"hurt textures: {path} is missing; see assets/ui/hurt-sources.txt for the store")


class NoSuchStage(ValueError):
    def __init__(self, index: int) -> None:
        super().__init__(f"hurt textures: no stage {index}, a set has {STAGES}")


def blood_name(index: int) -> Path:
    return FOLDER / f"ScobaHurtBlood{index}.dds"


def crack_name(index: int) -> Path:
    return FOLDER / f"ScobaHurtCrack{index}.dds"


ARC_NAME = FOLDER / "ScobaHurtArc.dds"


def asset(name: Path) -> str:
    """The name the layout and the script use."""
    return str(name).replace("/", "\\")


def _index(index: int) -> int:
    if not 0 <= index < STAGES:
        raise NoSuchStage(index)
    return index


def _read(path: Path, digest: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise SourceChanged(path)
    return data


@lru_cache(maxsize=3)
def blood_source(index: int) -> np.ndarray:
    """(H, W, 4) uint8 RGBA of a blood overlay as downloaded."""
    path = BLOOD_SOURCES[_index(index)]
    with Image.open(io.BytesIO(_read(project_root() / path, BLOOD_SHA256[path]))) as image:
        return np.asarray(image.convert("RGBA"), dtype=np.uint8)


def crack_path(index: int) -> Path:
    return workpaths.path("SC2_WORK") / CRACK_STORE / CRACK_FILES[_index(index)]


@lru_cache(maxsize=3)
def crack_source(index: int) -> np.ndarray:
    """(H, W, 3) uint8 RGB of a broken glass photo as downloaded."""
    path = crack_path(index)
    if not path.is_file():
        raise MissingCrackSource(path)
    with Image.open(io.BytesIO(_read(path, CRACK_SHA256[CRACK_FILES[index]]))) as image:
        return np.asarray(image.convert("RGB"), dtype=np.uint8)


def key_crack(rgb: np.ndarray) -> np.ndarray:
    """(H, W, 4) RGBA: the background goes clear, the lines keep their colour.

    The background is the median brightness of the border: black on the
    bullet-hole photo, mid grey on the others. A line's distance from it is
    its alpha, so dark and light cracks both show.
    """
    px = rgb.astype(np.float64)
    lum = px.mean(axis=2)
    border = np.concatenate([lum[0, :], lum[-1, :], lum[:, 0], lum[:, -1]])
    back = float(np.median(border))
    out = np.empty((rgb.shape[0], rgb.shape[1], 4), dtype=np.float64)
    out[..., :3] = px
    out[..., 3] = np.clip(np.abs(lum - back) * CRACK_GAIN, 0.0, 255.0)
    return np.rint(out).astype(np.uint8)


def place(rgba: np.ndarray, at: tuple[float, float]) -> np.ndarray:
    """The same image rolled so its centre lands at `at` of the screen."""
    h, w = rgba.shape[:2]
    dy = round((at[1] - 0.5) * h)
    dx = round((at[0] - 0.5) * w)
    out: np.ndarray = np.roll(rgba, (dy, dx), axis=(0, 1))
    return out


def blood(index: int) -> np.ndarray:
    """(SIZE, SIZE, 4) RGBA of blood overlay `index`, full screen, darkened."""
    px = resize_rgba(blood_source(index), SIZE, SIZE, "hurt blood").astype(np.float64)
    px[..., :3] *= BLOOD_GAIN
    return np.rint(px).astype(np.uint8)


def crack(index: int) -> np.ndarray:
    """(SIZE, SIZE, 4) RGBA of crack overlay `index`, full screen."""
    keyed = key_crack(crack_source(index))
    return resize_rgba(place(keyed, CRACK_AT[_index(index)]), SIZE, SIZE, "hurt crack")


def _radius(size: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Per pixel: distance from the centre as a share of the half side (1 at
    the middle of an edge), x right, y up."""
    centre = (size - 1) / 2.0
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    dx = x - centre
    dy = centre - y
    return np.hypot(dx, dy) / centre, dx, dy


def _smooth(t: np.ndarray) -> np.ndarray:
    t = np.clip(t, 0.0, 1.0)
    out: np.ndarray = t * t * (3.0 - 2.0 * t)
    return out


def arc() -> np.ndarray:
    """(ARC_SIZE, ARC_SIZE, 4) RGBA: white, the blurred ring segment in the alpha."""
    r, dx, dy = _radius(ARC_SIZE)
    ring = np.exp(-(((r - ARC_RADIUS) / ARC_BLUR) ** 2))
    off_top = np.abs(np.degrees(np.arctan2(dx, dy)))
    image = np.full((ARC_SIZE, ARC_SIZE, 4), WHITE, dtype=np.uint8)
    image[..., 3] = np.rint(255.0 * ring * _smooth(1.0 - off_top / ARC_HALF_ANGLE)).astype(np.uint8)
    return image


def _dds(rgba: np.ndarray) -> bytes:
    return dds.build(rgba.shape[1], rgba.shape[0], [bc3.encode(rgba)])


@lru_cache(maxsize=1)
def textures() -> dict[Path, bytes]:
    """Every texture, by its path in the map."""
    out = {ARC_NAME: _dds(arc())}
    for i in range(STAGES):
        out[blood_name(i)] = _dds(blood(i))
        out[crack_name(i)] = _dds(crack(i))
    return out


def apply(map_dir: Path) -> None:
    for name, data in textures().items():
        path = map_dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def check(map_dir: Path) -> list[str]:
    problems = []
    for name, data in textures().items():
        path = map_dir / name
        if not path.is_file():
            problems.append(f"hurt textures: missing {name}")
        elif path.read_bytes() != data:
            problems.append(f"hurt textures: {name} is not the texture of scripts/mapgen/hurt_textures.py")
    return problems
