"""The walk pace the engine gives a unit (REQ-UNIT-SCALE R-USC-44).

The engine plays a unit's walk clip at

    unit speed / (WalkAnimMoveSpeed x actor Scale x model scale)

clip seconds per game second. Measured in crushtest/20261208-174406 from
the time between the landings of one foot: Goliath, Queen, Ravager,
SwarmHostMP and LurkerMP fit within 2 %. So a model scaled with its speed
keeps its stock pace by itself, and the unit scale tool writes no
WalkAnimMoveSpeed. Here the law is one function, for the tests that hold
the game to it.
"""

from __future__ import annotations

from records import Frozen
from skillsheet.stack import Stack

WALK = "WalkAnimMoveSpeed"


class Pace(Frozen):
    """What the engine reads to pace one unit actor's walk clip."""

    actor: str
    model: str  # its CModel id
    walk_speed: float  # WalkAnimMoveSpeed: ground covered per clip second at scale 1
    actor_scale: float
    model_low: float  # CModel ScaleMin and ScaleMax: the engine picks between them
    model_high: float
    # AnimSetTimeScaleGlobal the actor sends at UnitBirth: it multiplies every
    # clip, the walk too (Predator 0.5: crushtest/20261209-162210 landed 1.05 s
    # apart where the law without it gave 0.52 s).
    global_scale: float = 1.0

    @property
    def model_scale(self) -> float:
        return (self.model_low + self.model_high) / 2

    @property
    def k(self) -> float:
        """Ground per clip second the clip is sent at: WalkAnimMoveSpeed x actor Scale x model scale."""
        return self.walk_speed * self.actor_scale * self.model_scale

    def rate(self, speed: float) -> float:
        """Clip seconds per game second at this ground speed, the global time scale included."""
        return speed * self.global_scale / self.k


class NoModel(ValueError):
    """The actor's model is not in the model data: its scale cannot be read."""

    def __init__(self, actor: str, model: str) -> None:
        super().__init__(f"actor {actor}: no model entry {model}; the model scale cannot be read")


def _axis(text: str | None) -> float:
    """The first axis of a scale value; 1 when the entry gives none (the engine's default)."""
    return float(text.split(",")[0]) if text else 1.0


def drawn_scale(actors: Stack, models: Stack, actor: str) -> float:
    """How large the actor draws its model: actor Scale x the mean CModel scale.

    A model that is not in the model data is an error (NoModel), never a scale of 1.
    """
    model = model_of(actors, actor)
    if model not in models.entries:
        raise NoModel(actor, model)
    low, high = _axis(models.first(model, "ScaleMin")), _axis(models.first(model, "ScaleMax"))
    return _axis(actors.first(actor, "Scale")) * (low + high) / 2


def model_of(actors: Stack, actor: str) -> str:
    """The actor's CModel id. Stock actors name it by token: `##unitName##`, `##id##`."""
    unit = (actors.attr(actor, "unitName") or actor).split(",")[0]
    return (actors.first(actor, "Model") or actor).replace("##unitName##", unit)


def global_scale(actors: Stack, actor: str) -> float:
    """The AnimSetTimeScaleGlobal the actor sends at UnitBirth; 1 without one.

    Events add up along the chain (map entry, then stock), so all are read; the nearest wins.
    """
    for on in (o for el in actors.chain(actor) for o in el.findall("On")):
        msg, _, value = (on.get("Send") or "").partition(" ")
        if on.get("Terms") == "UnitBirth" and msg == "AnimSetTimeScaleGlobal":
            return float(value)
    return 1.0


def read(actors: Stack, models: Stack, actor: str) -> Pace | None:
    """The pace inputs of a unit actor. None: no such actor, or it has no walk pace.

    A model that is not in the model data is an error (NoModel), never a scale of 1.
    """
    walk = actors.first(actor, WALK) if actor in actors.entries else None
    if not walk or not float(walk):
        return None
    model = model_of(actors, actor)
    if model not in models.entries:
        raise NoModel(actor, model)
    return Pace(
        actor=actor,
        model=model,
        walk_speed=float(walk),
        actor_scale=_axis(actors.first(actor, "Scale")),
        model_low=_axis(models.first(model, "ScaleMin")),
        model_high=_axis(models.first(model, "ScaleMax")),
        global_scale=global_scale(actors, actor),
    )
