"""Set Fluent's spatial scheme, convergence monitors, and initialization."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from .config import NoseconePhysics

if TYPE_CHECKING:
    from ansys.fluent.core.generated.v261.solver.settings import discretization_scheme_item
    from ansys.fluent.core.solver.flobject import CreatableNamedObjectMixin
    from ansys.fluent.core.solver.session.solver import Solver


def configure_solution(solver: Solver, config: NoseconePhysics) -> None:
    """Save controls in the native setup so Workbench can run points unattended."""
    solution = solver.settings.solution
    # Couple pressure and velocity within each iteration and use second-order
    # upwind for the transported equations listed below. Fluent supplies the
    # implementations and keeps the remaining scheme defaults.
    solution.methods.p_v_coupling.flow_scheme.set_state("Coupled")
    # The generated stub omits the runtime mixin that supports indexed writes.
    scheme = cast(
        "CreatableNamedObjectMixin[discretization_scheme_item]",
        solution.methods.spatial_discretization.discretization_scheme,
    )
    for equation in ("mom", "k", "omega", "temperature"):
        scheme[equation] = "second-order-upwind"
    # Apply the energy tolerance separately. A completed update only means
    # Fluent produced retained files, so keep convergence history for review.
    residual = solution.monitor.residual
    residual.options.plot.set_state(True)
    residual.options.n_save.set_state(config["max_iterations"])
    for name in residual.equations.get_object_names():
        equation = residual.equations[name]
        equation.monitor.set_state(True)
        equation.check_convergence.set_state(True)
        limit = (
            config["energy_residual_limit"]
            if name.casefold() == "energy"
            else config["residual_limit"]
        )
        equation.absolute_criteria.set_state(limit)
    # Persist the maximum iteration count in the case so Workbench can update
    # solutions using Fluent's own solver. History is needed to verify loads.
    solution.run_calculation.parameters.iter_count.set_state(config["max_iterations"])
    init = solution.initialization
    init.initialization_type.set_state("hybrid")
