"""Why a texture request failed or was refused (requests.py)."""

from __future__ import annotations

from pathlib import Path

from . import dds, variants
from .interfaces import Texture
from .progress import Refused, RequestError


class UpscalerFailed(RequestError):
    def __init__(self, output: Path, job: str, error: str) -> None:
        super().__init__(f"the upscaler failed on {output.name} (job {job}): {error or 'it gave no reason'}")


class JobGone(RequestError):
    """A job in a state that is neither open, done nor failed: its error says why (LOST)."""

    def __init__(self, error: str) -> None:
        super().__init__(error)


class WroteNothing(RequestError):
    def __init__(self, job: str, output: Path) -> None:
        super().__init__(f"job {job} is done and wrote nothing: {output} is not there")


class WaitedIdle(RequestError):
    def __init__(self, jobs: int, quiet: float, reason: str) -> None:
        super().__init__(f"{jobs} jobs waited {quiet:.0f} s and {reason}")


class BrokenOutputs(RequestError):
    def __init__(self, broken: list[str]) -> None:
        super().__init__(f"the upscaler left {len(broken)} broken files; ask again: {'; '.join(broken)}")


class KeptStep(RequestError):
    def __init__(self, index: int, prefix: str) -> None:
        super().__init__(
            f"step {index + 1}, {prefix}, is kept and does not serve this request; a kept variant is not made again"
        )


class EditMissing(RequestError):
    def __init__(self, index: int, prefix: str) -> None:
        super().__init__(f"step {index + 1}, {prefix}, is a person's edit that is not there; transfer the edit again")


class AboveCap(RequestError):
    def __init__(self, texture: Texture, variant: str, size: int, cap: int) -> None:
        super().__init__(
            f"{texture.asset}, {variant}: {size} is above the largest side, {cap} ({variants.MAX_SIDE_ENV})"
        )


class Traced(RequestError):
    def __init__(self, texture: Texture, recipe: str, reason: str, log: Path) -> None:
        super().__init__(f"{texture.asset}, {recipe}: {reason}; the trace is in {log}")


class NoSteps(RequestError):
    def __init__(self, recipe: str) -> None:
        super().__init__(f"{recipe} names no step")


class OriginalUnreadable(Refused):
    def __init__(self, texture: Texture, error: dds.DdsError) -> None:
        super().__init__(f"its original cannot be read: {error}", texture.asset)


class OriginalNotMade(Refused):
    def __init__(self, texture: Texture) -> None:
        super().__init__("the original is not made; it is there", texture.asset)


class CapUnreadable(RequestError):
    def __init__(self, error: variants.VariantError) -> None:
        super().__init__(str(error))
