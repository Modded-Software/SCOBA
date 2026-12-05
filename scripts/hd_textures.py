"""The texture pipeline's command line: status, request, pick, default, package.

    make hd-textures ARGS="status --game sc2 --dataset stock --kind terrain"
    make hd-textures ARGS="status --game sc2 --dataset scoba --layer src/SCOBA.SC2Map"

Every command prints one JSON value. The commands are those of
hdtex/core/cli.py. This file only names the games that exist.
See docs/specifications/SPEC-HD-TEXTURES.md.
"""

from __future__ import annotations

from hdtex.core import cli, registry
from hdtex.ghost.game import GAME as GHOST
from hdtex.sc2.game import GAME as SC2


class NotRegistered(SystemExit):
    def __init__(self) -> None:
        super().__init__("hd_textures: a game did not register")


# The games this tool knows: each registers itself when its module loads (hdtex.core.registry).
GAMES = (SC2, GHOST)
if not all(registry.GAMES.has(game.id) for game in GAMES):
    raise NotRegistered

if __name__ == "__main__":
    raise SystemExit(cli.run())
