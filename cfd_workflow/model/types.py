"""Shared validation for immutable study objects and unit-bearing values."""

from typing import Annotated

from ansys.units import Quantity
from pydantic import BaseModel, BeforeValidator, ConfigDict, PlainSerializer, StringConstraints

type Identifier = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]*$")]
type NonBlank = Annotated[str, StringConstraints(pattern=r"\S")]


class DefinitionModel(BaseModel):
    model_config = ConfigDict(
        frozen=True, extra="forbid", arbitrary_types_allowed=True, allow_inf_nan=False
    )


def restore_quantity(value: object) -> object:
    # Quantities cross the archive boundary with their original units. Using
    # the same unit registry on replay keeps vendor conversions in one place.
    if isinstance(value, dict):
        if value.keys() != {"value", "unit"}:
            raise ValueError("Quantity must contain value and unit.")
        return Quantity(value["value"], value["unit"])
    return value


type PhysicalQuantity = Annotated[
    Quantity,
    BeforeValidator(restore_quantity),
    PlainSerializer(lambda value: {"value": value.value, "unit": value.units.name}),
]
