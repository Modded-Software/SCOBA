"""Show the MapInfo wait-for-key flag of the built map; `clear` turns it off.

The header parse and the check value are mapgen.loading_screen's
(REQ-LOADING-SCREEN R-LOAD-5).
"""

import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import workpaths
from mapgen import loading_screen


def main() -> None:
    path = workpaths.path("SC2_BUILT_MAP") / "MapInfo"
    data = path.read_bytes()
    at = loading_screen.header(data)
    width, height = struct.unpack_from("<II", data, loading_screen.SIZE_OFF)
    bounds = struct.unpack_from("<4i", data, at.bounds_off)
    flags = struct.unpack_from("<I", data, at.flags_off)[0]
    print("version", at.version, "w,h", width, height, "bounds", bounds)
    print("flags_off", at.flags_off, "flags", hex(flags), "wait_for_key", loading_screen.wait_for_key(data))

    if len(sys.argv) > 1 and sys.argv[1] == "clear":
        cleared = loading_screen.set_wait_for_key(data, False)
        path.write_bytes(cleared)
        new_flags = struct.unpack_from("<I", cleared, at.flags_off)[0]
        print("cleared; new flags", hex(new_flags), "hash", loading_screen.map_hash(cleared))


if __name__ == "__main__":
    main()
