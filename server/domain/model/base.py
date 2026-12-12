"""Base classes for domain models: values and entities.

A value is what it holds: it never changes, and two values with the same fields are the same.
An entity is who it is: its fields change over time, and two with the same id are the same one.

Both set json_schema_serialization_defaults_required: a field with a default is still always in
the output, so the API schema (and the web types made from it) marks it required in responses.
"""

import uuid

from pydantic import BaseModel, ConfigDict, Field


class ValueObject(BaseModel):
    model_config = ConfigDict(frozen=True, json_schema_serialization_defaults_required=True)


class Entity(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))

    def __eq__(self, other: object) -> bool:
        return type(other) is type(self) and other.id == self.id

    def __hash__(self) -> int:
        return hash(self.id)
