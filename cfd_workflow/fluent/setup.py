"""Configure a Workbench-generated mesh and hand native settings back to Workbench."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, cast

from ..files import require_file
from ..model.parameters import ParameterValues
from ..model.solver.boundaries import BoundaryType
from ..spec import OperatingPoint, Study
from .boundaries import apply_boundaries
from .fields import resolve_name
from .hooks import FluentHooks, StudyContext, ZoneNames
from .native_reports import configure_reports
from .session import launch_fluent
from .solver_controls import apply_solver_controls, apply_solver_models

if TYPE_CHECKING:
    from ansys.fluent.core.fields.field_data import LiveFieldData
    from ansys.fluent.core.generated.v261.solver.settings import named_expressions_item
    from ansys.fluent.core.services.text_interface import TUIMethod
    from ansys.fluent.core.solver.flobject import Command, Group, NamedObject
    from ansys.fluent.core.solver.session.solver import Solver


def prepare_linked_setup(
    study: Study, directory: Path, mesh: Path, baseline: OperatingPoint, hook: FluentHooks
) -> ZoneNames:
    """Publish the setup files required by the native Workbench Setup cell.

    The case captures the setup alongside the baseline mesh for inspection.
    The settings file transfers physics and inputs to Workbench while its
    Geometry and Mesh cells stay linked to the regenerating CAD source.
    """
    solver = launch_fluent(study, directory)
    setup_case = directory / "fluent-setup.cas.h5"
    setup_file = directory / "fluent-setup.set"
    try:
        solver.settings.file.read(file_type="mesh", file_name=str(mesh))
        zones = configure(solver, study, baseline, hook)
        solver.settings.file.write_case(file_name=str(setup_case))
        # The TUI tokenizes filenames. Its working directory already points
        # to this build attempt, so pass the space-free basename.
        cast("TUIMethod", solver.tui.file.write_settings)(setup_file.name)
        require_file(setup_case)
        require_file(setup_file)
        return zones
    finally:
        solver.exit()


def configure(
    solver: Solver, study: Study, baseline: OperatingPoint, hook: FluentHooks
) -> ZoneNames:
    """Configure the Fluent session that already owns the Workbench mesh."""
    setup = solver.settings.setup
    if study.dimension == 2:
        setup.general.solver.two_dim_space.set_state(study.data["project"]["dimension"])
    # Match vendor names before changing zone types. CAD aliases are allowed,
    # but two study roles must never assign different settings to one zone.
    boundaries = setup.boundary_conditions
    # A live Solver constructs LiveFieldData. The session annotation is the
    # more general FieldDataSource, which omits the surface metadata helpers.
    names = cast("LiveFieldData", solver.fields.field_data).surfaces()
    cell_zone_types = {BoundaryType.FLUID, BoundaryType.SOLID}
    if study.model is not None:
        selections = [
            (scope.id, list(scope.selection.names), boundary.zone_type.value)
            for boundary in study.model.boundaries
            for scope in boundary.scopes
        ]
    else:
        selections = [
            (role, selection["names"], selection["fluent_type"])
            for role, selection in study.data["selections"].items()
            if "fluent_type" in selection
        ]
    resolved = {}
    for role, aliases, kind in selections:
        if not kind:
            continue
        available = names
        if kind == BoundaryType.FLUID:
            available = setup.cell_zone_conditions.fluid.get_object_names()
        elif kind == BoundaryType.SOLID:
            available = setup.cell_zone_conditions.solid.get_object_names()
        zone = resolve_name(available, aliases, role)
        resolved[role] = zone
        if kind not in cell_zone_types:
            collection = cast("NamedObject[Group]", getattr(boundaries, kind.replace("-", "_")))
            if zone not in collection.get_object_names():
                # The generated stub resolves 'list' to a Fluent command class.
                set_zone_type = cast("Command", boundaries.set_zone_type)
                set_zone_type(zone_list=[zone], new_type=kind)
            if zone not in collection.get_object_names():
                raise RuntimeError(f"Fluent did not assign {kind!r} to {zone!r}.")
    if len(set(resolved.values())) != len(resolved):
        raise RuntimeError("Multiple selection roles resolved to the same Fluent zone.")

    # The definition includes units for physical inputs. Workbench receives the
    # published expression as an input parameter and applies each design point.
    expressions = setup.named_expressions
    for role, parameter in study.data["parameters"].items():
        if parameter["source"] == "fluent":
            name = parameter["name"]
            # Named-object creation returns the settings proxy in PyFluent.
            expression = cast("named_expressions_item", expressions.create(name=name))
            expression.definition.set_state(parameter_expression(baseline[role], parameter))
            expression.input_parameter.set_state(True)
    if study.model is not None:
        context = StudyContext(study.model, resolved, ParameterValues(baseline))
        controls = study.model.solver
        if controls is not None:
            apply_solver_models(solver, controls)
        if hook.configure_study is not None:
            hook.configure_study(solver, context)
        elif hook.configure is not None:
            hook.configure(solver, study.data, resolved)
        apply_boundaries(solver, context)
        if controls is not None:
            apply_solver_controls(solver, controls)
        configure_reports(solver, context)
    elif hook.configure is not None:
        hook.configure(solver, study.data, resolved)
    else:
        raise ValueError("This legacy study requires a configure(solver, spec, zones) hook.")
    # PyFluent binds the generated TUI class to a callable menu item at runtime.
    cast("TUIMethod", solver.tui.mesh.check)()
    return resolved


def parameter_expression(value: float, parameter: Mapping[str, object]) -> str:
    # repr preserves a binary float round-trip and never uses locale separators.
    unit = parameter.get("unit")
    return f"{value!r} [{unit}]" if unit else repr(value)
