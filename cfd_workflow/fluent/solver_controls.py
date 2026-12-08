"""Translate declared solver choices and convergence settings to PyFluent."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from ..model.solver.controls import SolverControls, TurbulenceModel

if TYPE_CHECKING:
    from ansys.fluent.core.generated.v261.solver.settings import discretization_scheme_item
    from ansys.fluent.core.solver.flobject import CreatableNamedObjectMixin
    from ansys.fluent.core.solver.session.solver import Solver


def apply_solver_models(solver: Solver, controls: SolverControls) -> None:
    """Set models first so they expose the settings that later stages use."""
    setup = solver.settings.setup
    if controls.type is not None:
        setup.general.solver.type.set_state(controls.type.value)
    if controls.time is not None:
        setup.general.solver.time.set_state(controls.time.value)
    if controls.turbulence is TurbulenceModel.SST:
        setup.models.viscous.model.set_state("k-omega")
        setup.models.viscous.k_omega_model.set_state(controls.turbulence.value)
    elif controls.turbulence is not None:
        setup.models.viscous.model.set_state(controls.turbulence.value)


def apply_solver_controls(solver: Solver, controls: SolverControls) -> None:
    """Apply numerical methods once materials and zone conditions are in place."""
    solution = solver.settings.solution
    if controls.coupling is not None:
        solution.methods.p_v_coupling.flow_scheme.set_state(controls.coupling.value)
    if controls.schemes:
        # Fluent supports indexed writes even though its generated stub omits them.
        scheme = cast(
            "CreatableNamedObjectMixin[discretization_scheme_item]",
            solution.methods.spatial_discretization.discretization_scheme,
        )
        for group in controls.schemes:
            for equation in group.equations:
                scheme[equation.value] = group.scheme.value
    convergence = controls.convergence
    if convergence is not None:
        residual = solution.monitor.residual
        residual.options.plot.set_state(convergence.plot_residuals)
        residual.options.n_save.set_state(convergence.max_iterations)
        for name in residual.equations.get_object_names():
            equation = residual.equations[name]
            equation.monitor.set_state(True)
            equation.check_convergence.set_state(True)
            limit = convergence.residual_limit
            if name.casefold() == "energy" and convergence.energy_residual_limit is not None:
                limit = convergence.energy_residual_limit
            equation.absolute_criteria.set_state(limit)
        solution.run_calculation.parameters.iter_count.set_state(convergence.max_iterations)
    if controls.initialization is not None:
        solution.initialization.initialization_type.set_state(controls.initialization.value)
