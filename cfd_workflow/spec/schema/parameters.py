"""Numeric parameters and design-point records at the vendor boundary."""

from typing import Annotated, Literal, NotRequired, TypedDict

from pydantic import FiniteFloat, StringConstraints, with_config

from .types import Identifier, NonBlank

# Keep integer sweep inputs as integers. Workbench and SolidWorks receive their
# original spelling as a vendor expression (for example, "10" or "10 [m/s]").
type SweepValue = int | FiniteFloat
type OperatingPoint = dict[Identifier, SweepValue]


@with_config(extra="forbid")
class ParameterConfig(TypedDict):
    """Bind a study role to a published CAD or Fluent input and its units."""

    source: Literal["cad", "fluent"]
    name: NonBlank
    unit: NotRequired[Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_/*^ .-]+$")]]
    aliases: NotRequired[list[NonBlank]]
    min: NotRequired[SweepValue]
    max: NotRequired[SweepValue]


class DesignPoint(TypedDict):
    id: str
    values: OperatingPoint
