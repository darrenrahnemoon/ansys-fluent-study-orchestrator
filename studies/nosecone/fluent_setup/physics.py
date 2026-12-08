"""Configure the existing calorically perfect air and Sutherland transport model."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from .config import NoseconePhysics

if TYPE_CHECKING:
    from ansys.fluent.core.solver.session.solver import Solver

# Perfect-gas air and Sutherland transport. See the study notes for sources.
GAS_CONSTANT = 287.05  # J/(kg K)
CP = 1004.5  # J/(kg K)
GAMMA = CP / (CP - GAS_CONSTANT)
SUTHERLAND_MU0 = 1.716e-5  # Pa s
SUTHERLAND_T0 = 273.15  # K
SUTHERLAND_S = 110.4  # K


class AirSetting(StrEnum):
    MATERIAL = "air"
    IDEAL_GAS = "ideal-gas"
    SUTHERLAND = "sutherland"
    THREE_COEFFICIENTS = "three-coefficient-method"


def configure_physics(solver: Solver, config: NoseconePhysics) -> None:
    """Apply the same material and reference pressure used by the original run."""
    setup = solver.settings.setup
    # Fluent solves p_absolute = p_operating + p_gauge. The operating
    # pressure equals the freestream pressure, so the boundaries use zero gauge.
    setup.general.operating_conditions.operating_pressure.set_state(config.pressure_pa)
    setup.models.energy.enabled.set_state(True)
    setup.models.energy.viscous_dissipation.set_state(True)
    air = setup.materials.fluid[AirSetting.MATERIAL.value]
    air.density.option.set_state(AirSetting.IDEAL_GAS.value)
    air.molecular_weight.value.set_state(8314.462618 / GAS_CONSTANT)
    air.specific_heat.value.set_state(CP)
    air.thermal_conductivity.value.set_state(0.0242)
    air.viscosity.option.set_state(AirSetting.SUTHERLAND.value)
    law = air.viscosity.sutherland
    law.option.set_state(AirSetting.THREE_COEFFICIENTS.value)
    law.reference_viscosity.set_state(SUTHERLAND_MU0)
    law.reference_temperature.set_state(SUTHERLAND_T0)
    law.effective_temperature.set_state(SUTHERLAND_S)
