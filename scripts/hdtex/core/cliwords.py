"""The rules a hd_textures command's words keep (cli.py); a command that breaks one is refused with it."""

from __future__ import annotations

STATES_ALONE = "index --states takes no --asset"
REQUEST_WORDS = "a request is --variant, or --input, --model and --factor"
SET_WORDS = "skin set takes --variant, or --clear"
BAKE_WORDS = "bake takes --owner and --skin, or --asset and --variant"
BAKE_OWNER_WORDS = "bake --owner takes --skin"
BAKE_ASSET_WORDS = "bake --asset takes --variant"
UNBAKE_WORDS = "unbake takes --owner or --asset"
REQUEST_SKIN_WORDS = "request takes --owner and --skin together, or neither"
RENAME_WORDS = "skin rename takes --new"
SET_ASSET_WORDS = "skin set takes --asset"
UPSCALE_WORDS = "skin upscale takes --model and --factor"
OPEN_WORDS = "edit open takes --asset, and --variant for a variant; no --session"
NAMED_ACTIONS = ("rename", "delete", "set")  # the skin actions that take --name


class UsageError(ValueError):
    """The words of a command do not fit together."""


class NeedsName(UsageError):
    def __init__(self, action: str) -> None:
        super().__init__(f"skin {action} takes --name")


class NeedsSession(UsageError):
    def __init__(self, action: str) -> None:
        super().__init__(f"edit {action} takes --session, and no --asset or --variant")
