"""Study-specific Fluent hooks for the existing nosecone material and checks."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .config import read_physics
from .geometry import check_body_diameter
from .physics import configure_physics
from .references import BODY_WALL
from .reports import postprocess_study as postprocess_study

if TYPE_CHECKING:
    from ansys.fluent.core.solver.session.solver import Solver

    from cfd_workflow.fluent.hooks import StudyContext


def configure_study(solver: Solver, context: StudyContext) -> None:
    """Check its imported radius and apply the existing material behavior."""
    config = read_physics(context.model.hook_settings)
    check_body_diameter(solver, context.zone(BODY_WALL), config.diameter_m)
    configure_physics(solver, config)
