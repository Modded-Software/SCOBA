"""Record bases for the map tools: fixed fields, compared and hashed by value.

`Frozen` holds plain values. `Arrays` may also hold numpy arrays and other
objects pydantic cannot check; such a record is made in memory only.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class Frozen(BaseModel):
    """A record of fixed fields that is not changed after it is made."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Arrays(BaseModel):
    """A fixed record that holds numpy arrays: made in memory, never read from a file."""

    model_config = ConfigDict(extra="forbid", frozen=True, arbitrary_types_allowed=True)


def replaced[M: BaseModel](record: M, **fields: object) -> M:
    """A new record of the same kind with the given fields set; checked as any new record."""
    # A model iterates as (field name, value) pairs, values as they are. An
    # iterator, not the record: dict() reads a record with a field named keys
    # as a mapping.
    kept = dict(iter(record))
    return type(record).model_validate({**kept, **fields})
