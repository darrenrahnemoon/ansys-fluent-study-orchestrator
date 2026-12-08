"""Entry points that the reusable workflow calls for this particular study."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .boundaries import configure_boundaries
from .config import read_physics
from .geometry import check_body_diameter
from .physics import configure_physics
from .reports import configure_drag_reports
from .reports import postprocess as postprocess
from .solution import configure_solution

if TYPE_CHECKING:
    from ansys.fluent.core.solver.session.solver import Solver

    from cfd_workflow.fluent import ZoneNames
    from cfd_workflow.spec import StudyConfig


def configure(solver: Solver, spec: StudyConfig, zones: ZoneNames) -> None:
    """Apply the study's physics after the driver resolves the named CAD zones."""
    config = read_physics(spec)
    check_body_diameter(solver, zones["body"], config["diameter_m"])
    mach = spec["parameters"]["mach"]["name"]
    walls = [zones["cone"], zones["body"]]

    # Enable the physics first because its models control which boundary inputs
    # and residual equations Fluent exposes. The report definitions then follow
    # the same wall order used by the study's exports.
    configure_physics(solver, config)
    configure_boundaries(solver, config, zones, mach, walls)
    configure_solution(solver, config)
    configure_drag_reports(solver, config, walls)
