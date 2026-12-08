"""Create native reports and result surfaces from the graph restored for a run."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

from ..model.results import ZoneSurface
from .hooks import StudyContext

if TYPE_CHECKING:
    from ansys.fluent.core.generated.v261.solver.settings import (
        drag_item,
        report_files_item,
        zone_surface_item,
    )
    from ansys.fluent.core.solver.session.solver import Solver


def configure_reports(solver: Solver, context: StudyContext) -> None:
    """Use the same scoped objects for force definitions and history subscriptions."""
    solution = solver.settings.solution
    for report in context.model.reports:
        native = cast("drag_item", solution.report_definitions.drag.create(name=report.name))
        native.zones.set_state([context.zone(scope) for scope in report.scopes])
        native.force_vector.set_state(list(report.direction))
        native.report_output_type.set_state("Drag Force")
        native.output_parameter.set_state(report.publish)
    for history in context.model.report_histories:
        monitor = cast("report_files_item", solution.monitor.report_files.create(name=history.name))
        monitor.file_name.set_state(history.file_name)
        monitor.report_defs.set_state([report.name for report in history.reports])
        monitor.frequency.set_state(history.sample_every)
        monitor.active.set_state(True)


def setup_result_surfaces(solver: Solver, context: StudyContext) -> None:
    """Materialize case-owned display surfaces before invoking postprocessing."""
    for definition in context.model.surfaces:
        if isinstance(definition, ZoneSurface):
            surfaces = solver.settings.results.surfaces.zone_surface
            name = definition.name
            native = (
                surfaces[name]
                if name in surfaces
                else cast("zone_surface_item", surfaces.create(name=name))
            )
            native.zone_name.set_state(context.zone(definition.scope))
