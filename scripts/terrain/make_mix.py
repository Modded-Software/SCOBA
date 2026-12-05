"""Copy the built map to SCOBA256_mix and swap in NOTD refs from SC2_TMP/notd_<name>."""

import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import workpaths

MIN_REF_BYTES = 100  # a smaller ref file is an empty or failed extract


class NoRef(SystemExit):
    def __init__(self, name: str) -> None:
        super().__init__(f"no notd ref for {name}")


def main() -> None:
    dst = workpaths.path("SC2_OUT") / "SCOBA256_mix.SC2Map"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(workpaths.path("SC2_BUILT_MAP"), dst)
    for name in sys.argv[1:]:
        ref = workpaths.path("SC2_TMP") / f"notd_{name}"
        if not ref.exists() or ref.stat().st_size < MIN_REF_BYTES:
            raise NoRef(name)
        shutil.copyfile(ref, dst / name)
        print("swapped in NOTD", name)
    print("built", dst)


if __name__ == "__main__":
    main()
