"""Lines of a slow death copy beyond its model file (R-USC-8, R-USC-52).

Sound events: a model's event times are clip times. The slow file plays
each clip `stretch` times longer, so each event of the copy fires at its
stock time times the stretch (the hand Goliath copy did this; operator
2026-11-17). The copy names each inherited event by its index and sets its
Time only.

Size: a death actor that does not take the live model's scale
(`Inherits BaseModelScale 0`, the Goliath) sizes the wreck by the death
model alone. It would also take the unit actor's scale, a second layer on
top of the death model's own (operator 2026-12-10: the Goliath wreck too
large). For such an actor the tool turns the actor scale off and gives the
copy the live look's size: the live model's stock scale times the visual
factor, the same number as the placement copy. One owner, one number.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

from skillsheet.stack import Stack

from .config import Rule, Vec3
from .entries import Field
from .links import Data, expand
from .values import num, vec, vec_text

BASE_MODEL_SCALE = "Inherits[@index='BaseModelScale']"
SIZE_WHY = "death size: the live look (stock live model scale x visual)"


class IndexedEvents(ValueError):
    def __init__(self, model: str) -> None:
        super().__init__(f"model {model}: indexed Events lines; the copy's event indexes would be unknown")


def _time(event: ET.Element) -> float | None:
    found = event.find("Time")
    text = event.get("Time") if found is None else found.get("value")
    return None if text is None else float(text)


def event_fields(models: Stack, model: str, stretch: int) -> list[Field]:
    """Each event of the model with a time, at its time times the stretch.

    Events add up along the chain, root first (class default, parents, the
    model; each id's entries in load order), so an event's index in the copy
    is its place in that order."""
    out: list[Field] = []
    index = 0
    for el in reversed(models.chain(model)):
        for event in el.findall("Events"):
            if event.get("index") is not None:
                raise IndexedEvents(model)
            time = _time(event)
            if time is not None:
                attrs = (("index", str(index)), ("Time", num(round(time * stretch, 6))))
                out.append(Field(tag="Events", attrs=attrs, stock=num(time), why=f"death /{stretch} (event time)"))
            index += 1
    return out


def death_actor(data: Data, actor: str) -> str | None:
    link = data.actor.first(actor, "DeathActorModel")
    death = expand(link, data.tokens(actor)) if link else None
    return death if death is not None and death in data.actor.entries else None


def own_size_actor(data: Data, actor: str) -> str | None:
    """The unit actor's death actor when it sizes the wreck by the death model alone."""
    death = death_actor(data, actor)
    return death if death is not None and data.actor.first(death, BASE_MODEL_SCALE) == "0" else None


def death_actor_users(data: Data) -> dict[str, set[str]]:
    """Death actor -> the unit actors that show their deaths with it."""
    out: dict[str, set[str]] = {}
    for ident in data.actor.entries:
        if data.actor.cls(ident).startswith("CActorUnit") and (death := death_actor(data, ident)) is not None:
            out.setdefault(death, set()).add(ident)
    return out


def live_size(data: Data, actor: str, rule: Rule) -> Vec3 | None:
    """The live look's size: the unit model's stock scale times the visual factor."""
    link = data.actor.first(actor, "Model")
    model = expand(link, data.tokens(actor)) if link else None
    if model is None or model not in data.model.entries:
        return None
    base = vec(data.model.first(model, "ScaleMax"))
    return (base[0] * rule.visual[0], base[1] * rule.visual[1], base[2] * rule.visual[2])


def size_fields(size: Vec3, stock: str | None) -> list[Field]:
    value = vec_text(size)
    return [Field(tag=t, attrs=(("value", value),), stock=stock or "1", why=SIZE_WHY) for t in ("ScaleMin", "ScaleMax")]


def no_actor_scale() -> Field:
    return Field(tag="Inherits", attrs=(("index", "Scale"), ("value", "0")), stock="1", why=SIZE_WHY)
