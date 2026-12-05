# Type declarations of mpyq 0.2.5 (no py.typed): the MPQArchive API the project uses.
#
# Typed by hand from mpyq.py. The header values are the unpacked header
# numbers, the magic bytes, and the user data header of an SC2 archive.

from typing import IO

type HeaderValue = int | bytes | dict[str, int | bytes]

class MPQArchive:
    file: IO[bytes]
    header: dict[str, HeaderValue]
    files: list[bytes] | None
    def __init__(self, filename: str | IO[bytes], listfile: bool = True) -> None: ...
    def read_file(self, filename: str, force_decompress: bool = False) -> bytes | None: ...
    def extract(self) -> dict[bytes, bytes | None] | None: ...
