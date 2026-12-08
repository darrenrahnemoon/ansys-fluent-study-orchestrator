"""Study parameters, vendor bindings, and object-based references to their values."""

from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from typing import Annotated, Literal

from ansys.units import Quantity
from pydantic import BeforeValidator, Field, PlainSerializer, StrictInt, ValidationInfo

from .types import DefinitionModel, Identifier, PhysicalQuantity


class BindingKind(StrEnum):
    SOLIDWORKS_GLOBAL = "solidworks-global"
    WORKBENCH_PARAMETER = "workbench-parameter"
    FLUENT_EXPRESSION = "fluent-expression"


class ParameterBinding(DefinitionModel):
    name: str
    aliases: tuple[str, ...] = ()
    unit: str | None = None


class SolidWorksGlobal(ParameterBinding):
    kind: Literal[BindingKind.SOLIDWORKS_GLOBAL] = BindingKind.SOLIDWORKS_GLOBAL


class WorkbenchParameter(ParameterBinding):
    kind: Literal[BindingKind.WORKBENCH_PARAMETER] = BindingKind.WORKBENCH_PARAMETER


class FluentExpression(ParameterBinding):
    kind: Literal[BindingKind.FLUENT_EXPRESSION] = BindingKind.FLUENT_EXPRESSION


type Binding = Annotated[
    SolidWorksGlobal | WorkbenchParameter | FluentExpression, Field(discriminator="kind")
]
type Number = StrictInt | Annotated[float, Field(strict=True, allow_inf_nan=False)]
type ParameterValue = Number | PhysicalQuantity


class Parameter(DefinitionModel):
    id: Identifier
    default: ParameterValue
    binding: Binding
    minimum: ParameterValue | None = None
    maximum: ParameterValue | None = None

    def native_value(self, value: ParameterValue) -> Number:
        """Make the parameter's declared vendor unit the numeric boundary."""
        if not isinstance(value, Quantity):
            return value
        try:
            # The Ansys unit registry represents dimensionless values with an
            # empty unit string. A dimensional quantity needs a declared unit.
            magnitude = float(value.to(self.binding.unit or "").value)
        except Exception as error:
            raise ValueError(f"Incompatible units for parameter {self.id!r}: {error}") from error
        if not isfinite(magnitude):
            raise ValueError(f"Parameter {self.id!r} must have a finite value.")
        # Preserve declarations like 20 degrees as 20 even when a unit
        # round-trip through radians introduces floating-point noise.
        if abs(magnitude - round(magnitude)) <= 1e-12 * abs(magnitude):
            return round(magnitude)
        return magnitude


def restore_parameter(value: object, info: ValidationInfo) -> object:
    if isinstance(value, str):
        parameters = (info.context or {}).get("parameters", {})
        if value not in parameters:
            raise ValueError(f"Unknown parameter {value!r}.")
        return parameters[value]
    if not isinstance(value, Parameter):
        raise ValueError("Use a declared Parameter object.")
    return value


type ParameterRef = Annotated[
    Parameter,
    BeforeValidator(restore_parameter),
    PlainSerializer(lambda parameter: parameter.id, return_type=str),
]


class Sweep(DefinitionModel):
    parameter: ParameterRef
    values: tuple[ParameterValue, ...]


class Assignment(DefinitionModel):
    parameter: ParameterRef
    value: ParameterValue


class CasePoint(DefinitionModel):
    overrides: tuple[Assignment, ...] = ()


@dataclass(frozen=True)
class ParameterValues:
    """Read a resolved value using the same Parameter used to declare the sweep."""

    values: dict[str, Number]

    def value(self, parameter: Parameter) -> Number:
        return self.values[parameter.id]
