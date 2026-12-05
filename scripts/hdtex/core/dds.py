"""DDS container for compressed textures with a mip chain.

One layout is supported: a 124-byte header, a FourCC that names a
registered codec, or the masks of a registered uncompressed codec, and a
mip chain. Anything else is rejected, so a texture in another format is
reported instead of converted wrongly.

Bytes after the last mip are kept as `trailer`. Some games end a file in a
tag of their own, and it is written back unchanged.
"""

from __future__ import annotations

import struct

from .codecs import CODECS  # loading it registers the codecs
from .doc import Frozen
from .interfaces import Codec

MAGIC = b"DDS "
HEADER_SIZE = 124
DATA_OFFSET = 4 + HEADER_SIZE

# DDSD_CAPS | HEIGHT | WIDTH | PIXELFORMAT | MIPMAPCOUNT | LINEARSIZE
HEADER_FLAGS = 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x80000
# The same with PITCH in place of LINEARSIZE: an uncompressed layout.
UNCOMPRESSED_FLAGS = 0x1 | 0x2 | 0x4 | 0x8 | 0x1000 | 0x20000
PIXEL_FORMAT_SIZE = 32
PIXEL_FORMAT_FOURCC = 0x4
PIXEL_FORMAT_ALPHA = 0x1
PIXEL_FORMAT_RGB = 0x40
# DDSCAPS_COMPLEX | TEXTURE | MIPMAP
CAPS = 0x8 | 0x1000 | 0x400000
CUBEMAP = 0x200  # DDSCAPS2_CUBEMAP
ALPHA_MASK = 3  # the place of the alpha mask among the pixel format's masks


class DdsError(ValueError):
    """The file is not a DDS this tool can read."""


class NotDds(DdsError):
    def __init__(self) -> None:
        super().__init__("not a DDS file")


class HeaderSize(DdsError):
    def __init__(self, size: int) -> None:
        super().__init__(f"unexpected DDS header size {size}")


class PixelFormat(DdsError):
    def __init__(self, shown: object) -> None:
        super().__init__(f"unsupported pixel format {shown!r}; only {' and '.join(CODECS.ids())} are supported")


class BadSize(DdsError):
    def __init__(self, width: int, height: int) -> None:
        super().__init__(f"bad size {width}x{height}")


class Truncated(DdsError):
    def __init__(self, mips: int, offset: int, length: int) -> None:
        super().__init__(f"truncated DDS: {mips} mips need {offset} bytes, file has {length}")


class NoCodec(DdsError):
    def __init__(self, format: str) -> None:
        super().__init__(f"unsupported pixel format {format!r}")


class NoMips(DdsError):
    def __init__(self) -> None:
        super().__init__("a DDS needs at least one mip level")


class MipSize(DdsError):
    def __init__(self, index: int, blob: bytes, width: int, height: int, expected: int) -> None:
        super().__init__(f"mip {index} is {len(blob)} bytes, {width}x{height} needs {expected}")


class Level(Frozen):
    width: int
    height: int
    offset: int
    size: int


class Dds(Frozen):
    width: int
    height: int
    levels: tuple[Level, ...]
    trailer: bytes
    data: bytes
    format: str

    @property
    def codec(self) -> Codec:
        return CODECS.get(self.format)

    def level_bytes(self, index: int) -> bytes:
        level = self.levels[index]
        return self.data[level.offset : level.offset + level.size]


def full_mip_count(width: int, height: int) -> int:
    return max(width, height).bit_length()


def level_size(width: int, height: int, format: str = "DXT5") -> int:
    return CODECS.get(format).level_size(width, height)


class Info(Frozen):
    """What the header of any DDS file says, whether or not this tool can decode it."""

    format: str  # FourCC such as DXT1, or RGB<bits>/RGBA<bits> for uncompressed data
    width: int
    height: int
    mips: int
    cube: bool


def describe(data: bytes) -> Info:
    if len(data) < DATA_OFFSET or data[:4] != MAGIC:
        raise NotDds
    _size, _flags, height, width, _linear, _depth, mips = struct.unpack_from("<7I", data, 4)
    _pf_size, pf_flags, fourcc, bits, _red, _green, _blue, alpha_mask = struct.unpack_from("<II4s5I", data, 76)
    caps2 = struct.unpack_from("<I", data, 112)[0]
    if pf_flags & PIXEL_FORMAT_FOURCC:
        name = fourcc.decode("ascii", errors="replace")
    else:
        name = f"{'RGBA' if alpha_mask else 'RGB'}{bits}"
    return Info(format=name, width=width, height=height, mips=max(1, mips), cube=bool(caps2 & CUBEMAP))


def parse(data: bytes) -> Dds:
    if len(data) < DATA_OFFSET or data[:4] != MAGIC:
        raise NotDds
    size, _flags, height, width, _linear, _depth, mips = struct.unpack_from("<7I", data, 4)
    if size != HEADER_SIZE:
        raise HeaderSize(size)
    pf_size, pf_flags, fourcc, bits, *masks = struct.unpack_from("<II4s5I", data, 76)
    layout: tuple[int, int, int, int] | None = None
    if pf_flags & PIXEL_FORMAT_FOURCC:
        name = fourcc.decode("ascii", errors="replace")
    else:
        # An uncompressed layout: named as `describe` names it, and held to the codec's masks.
        name = f"{'RGBA' if masks[ALPHA_MASK] else 'RGB'}{bits}"
        layout = (masks[0], masks[1], masks[2], masks[3])
    if pf_size != PIXEL_FORMAT_SIZE or not CODECS.has(name) or CODECS.get(name).masks != layout:
        raise PixelFormat(fourcc if layout is None else f"{name} with masks {', '.join(f'{m:X}' for m in masks)}")
    if width <= 0 or height <= 0:
        raise BadSize(width, height)
    mips = max(1, mips)
    levels = []
    offset = DATA_OFFSET
    level_w, level_h = width, height
    for _ in range(mips):
        size = level_size(level_w, level_h, name)
        levels.append(Level(width=level_w, height=level_h, offset=offset, size=size))
        offset += size
        level_w, level_h = max(1, level_w // 2), max(1, level_h // 2)
    if offset > len(data):
        raise Truncated(mips, offset, len(data))
    return Dds(width=width, height=height, levels=tuple(levels), trailer=data[offset:], data=data, format=name)


def build(
    width: int,
    height: int,
    mips: list[bytes],
    trailer: bytes = b"",
    format: str = "DXT5",
) -> bytes:
    """Assemble a DDS from encoded mip levels, largest first."""
    if not CODECS.has(format):
        raise NoCodec(format)
    if not mips:
        raise NoMips
    level_w, level_h = width, height
    for index, blob in enumerate(mips):
        expected = level_size(level_w, level_h, format)
        if len(blob) != expected:
            raise MipSize(index, blob, level_w, level_h, expected)
        level_w, level_h = max(1, level_w // 2), max(1, level_h // 2)
    masks = CODECS.get(format).masks
    header = bytearray(HEADER_SIZE)
    struct.pack_into(
        "<7I",
        header,
        0,
        HEADER_SIZE,
        HEADER_FLAGS if masks is None else UNCOMPRESSED_FLAGS,
        height,
        width,
        len(mips[0]) if masks is None else len(mips[0]) // height,
        0,
        len(mips),
    )
    if masks is None:
        struct.pack_into(
            "<II4s",
            header,
            72,
            PIXEL_FORMAT_SIZE,
            PIXEL_FORMAT_FOURCC,
            format.encode("ascii"),
        )
    else:
        bits = sum(mask.bit_count() for mask in masks)
        flags = PIXEL_FORMAT_RGB | (PIXEL_FORMAT_ALPHA if masks[ALPHA_MASK] else 0)
        struct.pack_into("<II4s5I", header, 72, PIXEL_FORMAT_SIZE, flags, b"\0\0\0\0", bits, *masks)
    struct.pack_into("<I", header, 104, CAPS)
    return MAGIC + bytes(header) + b"".join(mips) + trailer
