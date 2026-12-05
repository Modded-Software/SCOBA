"""The call order of a profile's harness files.

Galaxy needs a function defined or declared above its call, and the build
does not compile Galaxy: such a call shows in the game only. A harness that
is split over files has its include order to get wrong; the host tests of
the profile check it with this.
"""

from __future__ import annotations

import re
from pathlib import Path


def harness_texts(paths: tuple[Path, ...]) -> list[tuple[str, str]]:
    """(file name, text) of each harness file, in the order given."""
    return [(path.name, path.read_text(encoding="utf-8")) for path in paths]


def calls_before_definition(files: list[tuple[str, str]], prefix: str) -> list[str]:
    """Harness calls made above the definition of their function, in include order.

    `files`: (name, text) in include order. `prefix`: the harness's own
    names are `gf_<prefix>...` and `gt_<prefix>...`; no other name is
    looked at. The harness writes a definition or declaration with a space
    before "(" and a call without. A name in a comment line is no call.
    """
    defined = re.compile(rf"^[A-Za-z_][\w\[\]]* (g[ft]_{prefix}\w*) \(")
    called = re.compile(rf"\b(g[ft]_{prefix}\w*)\(")
    known: set[str] = set()
    found: list[str] = []
    for name, text in files:
        for number, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith("//"):
                continue
            match = defined.match(line)
            if match:
                known.add(match.group(1))
            found.extend(f"{name}:{number}: {call}" for call in called.findall(line) if call not in known)
    return found
