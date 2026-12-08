"""Fluent zone classification and boundary conditions with declarative inputs."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import Field

from ..geometry import ScopeRef
from ..parameters import ParameterRef
from ..types import DefinitionModel, PhysicalQuantity


class BoundaryType(StrEnum):
    FLUID = "fluid"
    SOLID = "solid"
    WALL = "wall"
    AXIS = "axis"
    SYMMETRY = "symmetry"
    PRESSURE_FAR_FIELD = "pressure-far-field"
    PRESSURE_INLET = "pressure-inlet"
    PRESSURE_OUTLET = "pressure-outlet"
    VELOCITY_INLET = "velocity-inlet"
    MASS_FLOW_INLET = "mass-flow-inlet"
    MASS_FLOW_OUTLET = "mass-flow-outlet"
    OUTFLOW = "outflow"
    INTERFACE = "interface"
    INTERIOR = "interior"


class BoundaryModel(StrEnum):
    NATIVE = "native"
    ADIABATIC_WALL = "adiabatic-wall"
    FAR_FIELD = "far-field"
    OUTLET = "outlet"


type Direction = tuple[float, float] | tuple[float, float, float]


class TurbulenceInputs(DefinitionModel):
    intensity_percent: float = Field(ge=0)
    viscosity_ratio: float = Field(gt=0)


class NativeZone(DefinitionModel):
    """Assign a vendor zone type. A study hook can supply custom settings."""

    model: Literal[BoundaryModel.NATIVE] = BoundaryModel.NATIVE
    scopes: tuple[ScopeRef, ...] = Field(min_length=1)
    zone_type: BoundaryType


class AdiabaticWall(DefinitionModel):
    model: Literal[BoundaryModel.ADIABATIC_WALL] = BoundaryModel.ADIABATIC_WALL
    scopes: tuple[ScopeRef, ...] = Field(min_length=1)
    zone_type: Literal[BoundaryType.WALL] = BoundaryType.WALL


class PressureFarField(DefinitionModel):
    model: Literal[BoundaryModel.FAR_FIELD] = BoundaryModel.FAR_FIELD
    scopes: tuple[ScopeRef, ...] = Field(min_length=1)
    zone_type: Literal[BoundaryType.PRESSURE_FAR_FIELD] = BoundaryType.PRESSURE_FAR_FIELD
    gauge_pressure: PhysicalQuantity
    static_temperature: PhysicalQuantity
    mach: ParameterRef
    direction: Direction
    turbulence: TurbulenceInputs | None = None


class MachBackflowTemperature(DefinitionModel):
    """A total-temperature expression that follows a published Mach parameter."""

    static_temperature: PhysicalQuantity
    mach: ParameterRef
    gamma: float = Field(gt=1)


class PressureOutlet(DefinitionModel):
    model: Literal[BoundaryModel.OUTLET] = BoundaryModel.OUTLET
    scopes: tuple[ScopeRef, ...] = Field(min_length=1)
    zone_type: Literal[BoundaryType.PRESSURE_OUTLET] = BoundaryType.PRESSURE_OUTLET
    gauge_pressure: PhysicalQuantity
    backflow_temperature: PhysicalQuantity | MachBackflowTemperature | None = None
    turbulence: TurbulenceInputs | None = None


type Boundary = Annotated[
    NativeZone | AdiabaticWall | PressureFarField | PressureOutlet, Field(discriminator="model")
]
