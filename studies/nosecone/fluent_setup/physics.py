"""Enable the physical models and set the air properties for this study."""

from __future__ import annotations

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


def configure_physics(solver: Solver, config: NoseconePhysics) -> None:
    """Configure the steady, compressible RANS model before assigning boundaries."""
    setup = solver.settings.setup
    setup.general.solver.type.set_state("pressure-based")
    setup.general.solver.time.set_state("steady")
    # Fluent solves p_absolute = p_operating + p_gauge, rho = p_absolute/(RT).
    # Referencing pressure to freestream gives zero gauge pressure on the open
    # boundaries and improves resolution of small pressure differences at low M.
    setup.general.operating_conditions.operating_pressure.set_state(config["pressure_pa"])
    # The energy equation is needed to obtain the static temperature used by
    # ideal-gas density and temperature-dependent viscosity. SST supplies the
    # turbulent closure throughout the wall layer and the freestream.
    setup.models.energy.enabled.set_state(True)
    setup.models.viscous.model.set_state("k-omega")
    setup.models.viscous.k_omega_model.set_state("sst")
    setup.models.energy.viscous_dissipation.set_state(True)
    air = setup.materials.fluid["air"]
    air.density.option.set_state("ideal-gas")
    # Fluent expects molecular weight in kg/kmol. Divide the universal gas
    # constant in J/(kmol K) by the specific gas constant in J/(kg K).
    air.molecular_weight.value.set_state(8314.462618 / GAS_CONSTANT)
    air.specific_heat.value.set_state(CP)
    # Constant k is a calorically perfect air simplification for this study.
    air.thermal_conductivity.value.set_state(0.0242)
    air.viscosity.option.set_state("sutherland")
    law = air.viscosity.sutherland
    law.option.set_state("three-coefficient-method")
    law.reference_viscosity.set_state(SUTHERLAND_MU0)
    law.reference_temperature.set_state(SUTHERLAND_T0)
    law.effective_temperature.set_state(SUTHERLAND_S)
