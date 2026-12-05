"""Why a dataset cannot answer or bake as asked (dataset.py)."""

from __future__ import annotations

from collections.abc import Sequence

from . import bakes


class DatasetError(LookupError):
    """The game has no such dataset, or the dataset no such texture or owner."""

    def __str__(self) -> str:
        return str(self.args[0])


class NoDataset(DatasetError):
    def __init__(self, game: str, name: str, datasets: Sequence[str]) -> None:
        super().__init__(f"{game} has no dataset {name}; datasets: {', '.join(datasets)}")


class NoTexture(DatasetError):
    def __init__(self, dataset: str, asset: str) -> None:
        super().__init__(f"{dataset} has no texture {asset}")


class NoOwner(DatasetError):
    def __init__(self, dataset: str, owner: str) -> None:
        super().__init__(f"{dataset} has no owner {owner}")


class IndexUnreadable(DatasetError):
    def __init__(self, dataset: str) -> None:
        super().__init__(f"{dataset}: the index is synced but cannot be read")


class OriginalGone(DatasetError):
    def __init__(self, dataset: str, asset: str, error: Exception) -> None:
        super().__init__(
            f"{dataset}: {asset}: its original cannot be read ({error}); "
            "the index is out of date: run index, then this again"
        )


class OriginalNeedsNoBake(bakes.BakeError):
    def __init__(self, owner: str) -> None:
        super().__init__(f"{owner}: Original needs no bake; remove the bake to show the game's textures")


class NotBakeable(bakes.BakeError):
    def __init__(self, owner: str, name: str, problems: list[str]) -> None:
        super().__init__(f"{owner}, skin {name} cannot be baked:\n" + "\n".join(problems))
