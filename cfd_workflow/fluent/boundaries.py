"""Apply the workflow's declared boundary conditions to the bound Fluent zones."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from ..model.solver.boundaries import (
    AdiabaticWall,
    MachBackflowTemperature,
    PressureFarField,
    PressureOutlet,
)
from .hooks import StudyContext

if TYPE_CHECKING:
    from ansys.fluent.core.solver.session.solver import Solver


class TurbulenceMethod(StrEnum):
    INTENSITY_AND_VISCOSITY_RATIO = "Intensity and Viscosity Ratio"


class ThermalCondition(StrEnum):
    HEAT_FLUX = "Heat Flux"


def apply_boundaries(solver: Solver, context: StudyContext) -> None:
    """Use the live names captured during zone binding, scoped by object."""
    zones = solver.settings.setup.boundary_conditions
    for boundary in context.model.boundaries:
        for scope in boundary.scopes:
            name = context.zone(scope)
            if isinstance(boundary, PressureFarField):
                far = zones.pressure_far_field[name]
                far.momentum.gauge_pressure.value.set_state(
                    float(boundary.gauge_pressure.to("Pa").value)
                )
                far.momentum.mach_number.value.set_state(boundary.mach.binding.name)
                for index, value in enumerate(boundary.direction):
                    far.momentum.flow_direction[index].value.set_state(value)
                far.thermal.temperature.value.set_state(
                    float(boundary.static_temperature.to("K").value)
                )
                turbulence = boundary.turbulence
                # A laminar study leaves these model-dependent controls absent.
                if turbulence is not None:
                    far.turbulence.turbulence_specification.set_state(
                        TurbulenceMethod.INTENSITY_AND_VISCOSITY_RATIO.value
                    )
                    far.turbulence.turbulent_intensity.set_state(turbulence.intensity_percent)
                    far.turbulence.turbulent_viscosity_ratio.set_state(turbulence.viscosity_ratio)
            elif isinstance(boundary, PressureOutlet):
                outlet = zones.pressure_outlet[name]
                outlet.momentum.gauge_pressure.value.set_state(
                    float(boundary.gauge_pressure.to("Pa").value)
                )
                backflow = boundary.backflow_temperature
                if isinstance(backflow, MachBackflowTemperature):
                    # Fluent re-evaluates this expression as Workbench updates Mach.
                    temperature = float(backflow.static_temperature.to("K").value)
                    coefficient = (backflow.gamma - 1) / 2
                    outlet.thermal.backflow_total_temperature.value.set_state(
                        f"{temperature} [K] * (1 + {coefficient:.15g} * {backflow.mach.binding.name}^2)"
                    )
                elif backflow is not None:
                    outlet.thermal.backflow_total_temperature.value.set_state(
                        float(backflow.to("K").value)
                    )
                turbulence = boundary.turbulence
                if turbulence is not None:
                    outlet.turbulence.turbulence_specification.set_state(
                        TurbulenceMethod.INTENSITY_AND_VISCOSITY_RATIO.value
                    )
                    outlet.turbulence.backflow_turbulent_intensity.set_state(
                        turbulence.intensity_percent
                    )
                    outlet.turbulence.backflow_turbulent_viscosity_ratio.set_state(
                        turbulence.viscosity_ratio
                    )
            elif isinstance(boundary, AdiabaticWall):
                wall = zones.wall[name]
                wall.thermal.thermal_condition.set_state(ThermalCondition.HEAT_FLUX.value)
                # This generated settings group accepts a scalar in Fluent 26.1.
                wall.thermal.heat_flux.set_state(0.0)  # pyright: ignore[reportArgumentType]
