"""Finite solver choices and convergence controls shared by study definitions."""

from enum import StrEnum

from pydantic import Field, PositiveInt

from ..types import DefinitionModel


class SolverType(StrEnum):
    PRESSURE_BASED = "pressure-based"
    DENSITY_BASED = "density-based"


class TimeModel(StrEnum):
    STEADY = "steady"
    TRANSIENT = "unsteady-2nd-order"


class TurbulenceModel(StrEnum):
    LAMINAR = "laminar"
    SST = "sst"


class Coupling(StrEnum):
    COUPLED = "Coupled"
    SIMPLE = "SIMPLE"
    SIMPLEC = "SIMPLEC"
    PISO = "PISO"


class Equation(StrEnum):
    MOMENTUM = "mom"
    TURBULENT_KINETIC_ENERGY = "k"
    SPECIFIC_DISSIPATION_RATE = "omega"
    ENERGY = "temperature"


class Discretization(StrEnum):
    FIRST_ORDER_UPWIND = "first-order-upwind"
    SECOND_ORDER_UPWIND = "second-order-upwind"


class Initialization(StrEnum):
    HYBRID = "hybrid"
    STANDARD = "standard"


class SpatialScheme(DefinitionModel):
    equations: tuple[Equation, ...] = Field(min_length=1)
    scheme: Discretization


class Convergence(DefinitionModel):
    max_iterations: PositiveInt
    residual_limit: float = Field(gt=0)
    energy_residual_limit: float | None = Field(default=None, gt=0)
    plot_residuals: bool = True


class SolverControls(DefinitionModel):
    """Optional native controls. Omitted settings can be supplied by the study hook."""

    type: SolverType | None = None
    time: TimeModel | None = None
    turbulence: TurbulenceModel | None = None
    coupling: Coupling | None = None
    schemes: tuple[SpatialScheme, ...] = ()
    convergence: Convergence | None = None
    initialization: Initialization | None = None
