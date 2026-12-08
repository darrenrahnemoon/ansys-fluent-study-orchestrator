"""Study objects for boundary conditions and numerical controls."""

from ansys.units import Quantity

from cfd_workflow.model.solver.boundaries import (
    AdiabaticWall,
    BoundaryType,
    MachBackflowTemperature,
    NativeZone,
    PressureFarField,
    PressureOutlet,
    TurbulenceInputs,
)
from cfd_workflow.model.solver.controls import (
    Convergence,
    Coupling,
    Discretization,
    Equation,
    Initialization,
    SolverControls,
    SolverType,
    SpatialScheme,
    TimeModel,
    TurbulenceModel,
)

from .fluent_setup.physics import GAMMA
from .fluent_setup.references import AIR, AXIS, FARFIELD, INLET, MACH, OUTLET, WALLS

DIAMETER = Quantity(127, "mm")
FREESTREAM_PRESSURE = Quantity(101325, "Pa")
FREESTREAM_TEMPERATURE = Quantity(288.15, "K")
# The operating pressure is the freestream static pressure. This makes the
# specified gauge pressure zero for both open-boundary conditions.
GAUGE_FREESTREAM_PRESSURE = Quantity(0, "Pa")
FLOW_DIRECTION = (-1.0, 0.0)
FREESTREAM_TURBULENCE = TurbulenceInputs(intensity_percent=1.0, viscosity_ratio=10.0)

BOUNDARIES = (
    NativeZone(scopes=(AIR,), zone_type=BoundaryType.FLUID),
    PressureFarField(
        scopes=(INLET, FARFIELD),
        gauge_pressure=GAUGE_FREESTREAM_PRESSURE,
        static_temperature=FREESTREAM_TEMPERATURE,
        mach=MACH,
        direction=FLOW_DIRECTION,
        turbulence=FREESTREAM_TURBULENCE,
    ),
    PressureOutlet(
        scopes=(OUTLET,),
        gauge_pressure=GAUGE_FREESTREAM_PRESSURE,
        backflow_temperature=MachBackflowTemperature(
            static_temperature=FREESTREAM_TEMPERATURE, mach=MACH, gamma=GAMMA
        ),
        turbulence=FREESTREAM_TURBULENCE,
    ),
    NativeZone(scopes=(AXIS,), zone_type=BoundaryType.AXIS),
    AdiabaticWall(scopes=WALLS),
)

CONVERGENCE = Convergence(max_iterations=2500, residual_limit=1e-4, energy_residual_limit=1e-6)
SOLVER = SolverControls(
    type=SolverType.PRESSURE_BASED,
    time=TimeModel.STEADY,
    turbulence=TurbulenceModel.SST,
    coupling=Coupling.COUPLED,
    schemes=(
        SpatialScheme(
            equations=(
                Equation.MOMENTUM,
                Equation.TURBULENT_KINETIC_ENERGY,
                Equation.SPECIFIC_DISSIPATION_RATE,
                Equation.ENERGY,
            ),
            scheme=Discretization.SECOND_ORDER_UPWIND,
        ),
    ),
    convergence=CONVERGENCE,
    initialization=Initialization.HYBRID,
)
