"""The base of the texture pipeline's typed records: what the store, the index and the state files hold.

A record is frozen and refuses a key it does not name, so a file that holds
another shape is refused where it is read, not where a field is missing.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

type Json = str | int | float | bool | list[Json] | dict[str, Json] | None
"""A value json.loads gives."""


class Frozen(BaseModel):
    """A record of fixed fields that is not changed after it is made."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Arrays(Frozen):
    """A record that holds pictures (numpy arrays): it is made in memory, never read from a file."""

    model_config = ConfigDict(extra="forbid", frozen=True, arbitrary_types_allowed=True)


class Shown(Frozen):
    """A record a reader gets as JSON: its keys are camelCase (webviewer/src/shared/textures.ts).

    Made in Python by field name; read and written by the camelCase key.
    A field left out where it is made, such as a request's `pid`, is left
    out of the JSON too.
    """

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        alias_generator=to_camel,
        validate_by_name=True,
        validate_by_alias=True,
        serialize_by_alias=True,
    )

    def shown(self) -> dict[str, Json]:
        """The JSON object a reader gets."""
        found: dict[str, Json] = self.model_dump(mode="json", exclude_unset=True)
        return found
