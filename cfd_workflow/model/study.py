"""Assemble a study and validate object references before any vendor runs."""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from itertools import chain
from typing import TypeVar

from pydantic import BaseModel, Field, JsonValue, SerializeAsAny, model_validator

from .geometry import CadScope, Scope, ScopeKind
from .mesh import MeshRecipe
from .parameters import CasePoint, Parameter, ParameterValues, Sweep
from .project import Dimension, Project
from .results import (
    DragReport,
    Output,
    ReportHistory,
    ResultSettings,
    ResultSurface,
    WallTable,
    ZoneSurface,
)
from .solver.boundaries import (
    Boundary,
    BoundaryType,
    MachBackflowTemperature,
    PressureFarField,
    PressureOutlet,
)
from .solver.controls import SolverControls
from .types import DefinitionModel

T = TypeVar("T")


class StudyModel(DefinitionModel):
    project: Project
    scopes: tuple[Scope, ...]
    parameters: tuple[Parameter, ...] = Field(min_length=1)
    sweeps: tuple[Sweep, ...] = ()
    smoke: tuple[CasePoint, ...] = ()
    boundaries: tuple[Boundary, ...] = ()
    mesh: tuple[MeshRecipe, ...] = Field(min_length=1)
    surfaces: tuple[ResultSurface, ...] = ()
    outputs: tuple[Output, ...] = ()
    reports: tuple[DragReport, ...] = ()
    report_histories: tuple[ReportHistory, ...] = ()
    results: ResultSettings = Field(default_factory=ResultSettings)
    solver: SolverControls | None = None
    hook_settings: SerializeAsAny[BaseModel] | dict[str, JsonValue] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_graph(self) -> "StudyModel":
        """Check registration and dimensional scope rules across concerns."""
        scopes = registry((scope.id, scope) for scope in self.scopes)
        parameters = registry((parameter.id, parameter) for parameter in self.parameters)
        surfaces = registry((surface.id, surface) for surface in chain(self.scopes, self.surfaces))
        reports = registry((report.name, report) for report in self.reports)
        registry((item.name, item) for item in self.outputs)
        registry((item.name, item) for item in self.report_histories)
        registry((recipe.id, recipe) for recipe in self.mesh)
        registry((axis.parameter.id, axis) for axis in self.sweeps)
        for sweep in self.sweeps:
            check_reference(sweep.parameter.id, sweep.parameter, parameters)
            if not sweep.values:
                raise ValueError(f"Sweep {sweep.parameter.id!r} needs at least one value.")
        for point in self.smoke:
            registry((item.parameter.id, item) for item in point.overrides)
            for item in point.overrides:
                check_reference(item.parameter.id, item.parameter, parameters)

        volume_kind, boundary_kind = self.scope_kinds()
        zone_types: dict[str, BoundaryType] = {}
        fluid_cell_types = {BoundaryType.FLUID, BoundaryType.SOLID}
        for boundary in self.boundaries:
            expected = volume_kind if boundary.zone_type in fluid_cell_types else boundary_kind
            for scope in boundary.scopes:
                check_reference(scope.id, scope, scopes)
                if scope.kind != expected:
                    raise ValueError(f"Zone {scope.id!r} needs a {expected.value} scope.")
                if scope.id in zone_types:
                    raise ValueError(f"Scope {scope.id!r} has multiple zone assignments.")
                zone_types[scope.id] = boundary.zone_type
            if (
                boundary.zone_type is BoundaryType.AXIS
                and self.project.dimension is not Dimension.AXISYMMETRIC
            ):
                raise ValueError("An axis zone requires an axisymmetric project.")
            if isinstance(boundary, PressureFarField):
                check_reference(boundary.mach.id, boundary.mach, parameters)
            if isinstance(boundary, PressureOutlet) and isinstance(
                boundary.backflow_temperature, MachBackflowTemperature
            ):
                mach = boundary.backflow_temperature.mach
                check_reference(mach.id, mach, parameters)
        self.validate_mesh(self.mesh)

        for surface in self.surfaces:
            if isinstance(surface, ZoneSurface):
                check_reference(surface.scope.id, surface.scope, scopes)
                if surface.scope.id not in zone_types:
                    raise ValueError(f"Surface {surface.id!r} needs a Fluent zone.")
        for output in self.outputs:
            for surface in output.surfaces:
                check_reference(surface.id, surface, surfaces)
                if isinstance(surface, CadScope) and surface.id not in zone_types:
                    raise ValueError(
                        f"Output {output.name!r} references a scope without a Fluent zone."
                    )
            if isinstance(output, WallTable):
                registry((column.name, column) for column in output.fields)
        for report in self.reports:
            for scope in report.scopes:
                check_reference(scope.id, scope, scopes)
                if zone_types.get(scope.id) is not BoundaryType.WALL:
                    raise ValueError(f"Drag report {report.name!r} needs a wall scope.")
        for history in self.report_histories:
            for report in history.reports:
                check_reference(report.name, report, reports)
        return self

    def scope_kinds(self) -> tuple[ScopeKind, ScopeKind]:
        if self.project.dimension is Dimension.THREE_D:
            return ScopeKind.BODY, ScopeKind.FACE
        return ScopeKind.FACE, ScopeKind.EDGE

    def validate_mesh(self, recipes: tuple[MeshRecipe, ...]) -> None:
        scopes = registry((scope.id, scope) for scope in self.scopes)
        volume_kind, boundary_kind = self.scope_kinds()
        registry((recipe.id, recipe) for recipe in recipes)
        for recipe in recipes:
            registry((setting.scope.id, setting) for setting in recipe.sizing)
            for setting in recipe.sizing:
                check_reference(setting.scope.id, setting.scope, scopes)
            layer = recipe.inflation
            if layer is None:
                continue
            check_reference(layer.domain.id, layer.domain, scopes)
            if layer.domain.kind != volume_kind:
                raise ValueError(f"Inflation in {recipe.id!r} needs a {volume_kind.value} domain.")
            for scope in layer.walls:
                check_reference(scope.id, scope, scopes)
                if scope.kind != boundary_kind:
                    raise ValueError(
                        f"Inflation in {recipe.id!r} needs {boundary_kind.value} walls."
                    )


@dataclass(frozen=True)
class ObjectStudy:
    """A validated object graph and an optional per-CAD-state mesh rule."""

    model: StudyModel
    mesh_for_geometry: Callable[[ParameterValues], tuple[MeshRecipe, ...]] | None = None


def registry(items: Iterable[tuple[str, T]]) -> dict[str, T]:
    by_id: dict[str, T] = {}
    for key, item in items:
        if key in by_id:
            raise ValueError(f"Duplicate object ID {key!r}.")
        by_id[key] = item
    return by_id


def check_reference(key: str, reference: object, by_id: dict[str, T]) -> None:
    if by_id.get(key) is not reference:
        raise ValueError(f"Reference {key!r} must use the registered object.")
