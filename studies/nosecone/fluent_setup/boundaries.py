"""Bind the freestream, outflow, and wall conditions to named solver zones."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .config import NoseconePhysics
from .physics import GAMMA

if TYPE_CHECKING:
    from ansys.fluent.core.solver.session.solver import Solver

    from cfd_workflow.fluent import ZoneNames


def configure_boundaries(
    solver: Solver, config: NoseconePhysics, zones: ZoneNames, mach: str, walls: list[str]
) -> None:
    """Use the published Mach expression so Workbench can drive each solution."""
    bc = solver.settings.setup.boundary_conditions
    # The inlet and outer edge have separate CAD scopes but share the same
    # freestream state. Referencing the expression by name lets the solver
    # re-evaluate boundary values at every Workbench design point.
    for role in ("inlet", "farfield"):
        far = bc.pressure_far_field[zones[role]]
        # Characteristic boundaries are supplied with static freestream state.
        # The CAD profile widens towards negative X; positive Y is radial.
        far.momentum.gauge_pressure.value.set_state(0.0)
        far.momentum.mach_number.value.set_state(mach)
        far.momentum.flow_direction[0].value.set_state(-1.0)
        far.momentum.flow_direction[1].value.set_state(0.0)
        far.thermal.temperature.value.set_state(config["temperature_k"])
        far.turbulence.turbulence_specification.set_state("Intensity and Viscosity Ratio")
        far.turbulence.turbulent_intensity.set_state(config["turbulence_intensity_percent"])
        far.turbulence.turbulent_viscosity_ratio.set_state(config["turbulent_viscosity_ratio"])
    outlet = bc.pressure_outlet[zones["outlet"]]
    outlet.momentum.gauge_pressure.value.set_state(0.0)
    # Subsonic outflow uses the prescribed static pressure. Supersonic outflow
    # extrapolates from inside. If local flow reverses, use freestream total
    # temperature T0 = T[1+(gamma-1)M^2/2] and the freestream turbulence inputs.
    outlet.thermal.backflow_total_temperature.value.set_state(
        f"{config['temperature_k']} [K] * (1 + {(GAMMA - 1) / 2:.15g} * {mach}^{2})"
    )
    outlet.turbulence.turbulence_specification.set_state("Intensity and Viscosity Ratio")
    outlet.turbulence.backflow_turbulent_intensity.set_state(config["turbulence_intensity_percent"])
    outlet.turbulence.backflow_turbulent_viscosity_ratio.set_state(
        config["turbulent_viscosity_ratio"]
    )
    for zone in walls:
        wall = bc.wall[zone]
        # Keep the Fluent stationary no-slip wall defaults. Zero heat flux is
        # adiabatic and does not solve conduction inside the SolidWorks part.
        wall.thermal.thermal_condition.set_state("Heat Flux")
        # Fluent accepts a scalar for this group at runtime.
        wall.thermal.heat_flux.set_state(0.0)  # pyright: ignore[reportArgumentType]
