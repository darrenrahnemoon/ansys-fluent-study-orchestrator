"""Result surfaces, typed output recipes, and native reports."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BeforeValidator, Field, PlainSerializer, PositiveInt, ValidationInfo

from .geometry import CadScope, Scope, ScopeRef
from .solver.boundaries import Direction
from .types import DefinitionModel, Identifier, NonBlank


class ScalarField(StrEnum):
    STATIC_PRESSURE = "pressure"
    PRESSURE_COEFFICIENT = "pressure-coefficient"
    VELOCITY_MAGNITUDE = "velocity-magnitude"
    MACH_NUMBER = "Mach Number"
    TEMPERATURE = "temperature"
    WALL_Y_PLUS = "Wall Yplus"


class CustomField(DefinitionModel):
    """A Fluent field supplied by the vendor or created in a study hook."""

    name: NonBlank


class SurfaceKind(StrEnum):
    ZONE = "zone"
    NATIVE = "native"


class ZoneSurface(DefinitionModel):
    id: Identifier
    kind: Literal[SurfaceKind.ZONE] = SurfaceKind.ZONE
    name: NonBlank
    scope: ScopeRef


class NamedSurface(DefinitionModel):
    """An existing Fluent surface, including surfaces created by advanced hooks."""

    id: Identifier
    kind: Literal[SurfaceKind.NATIVE] = SurfaceKind.NATIVE
    name: NonBlank


type ResultSurface = Annotated[ZoneSurface | NamedSurface, Field(discriminator="kind")]


def restore_surface(value: object, info: ValidationInfo) -> object:
    if isinstance(value, str):
        surfaces = (info.context or {}).get("result_surfaces", {})
        if value not in surfaces:
            raise ValueError(f"Unknown result surface or CAD scope {value!r}.")
        return surfaces[value]
    if not isinstance(value, (CadScope, ZoneSurface, NamedSurface)):
        raise ValueError("Use a declared CAD scope or result surface object.")
    return value


type SurfaceRef = Annotated[
    Scope | ResultSurface,
    BeforeValidator(restore_surface),
    PlainSerializer(lambda surface: surface.id, return_type=str),
]
type FieldRef = ScalarField | CustomField


class OutputKind(StrEnum):
    CONTOUR = "contour"
    VECTOR = "vector"
    WALL_TABLE = "wall_table"


class SurfaceOutput(DefinitionModel):
    name: Identifier
    surfaces: tuple[SurfaceRef, ...] = Field(min_length=1)


class Contour(SurfaceOutput):
    kind: Literal[OutputKind.CONTOUR] = OutputKind.CONTOUR
    field: FieldRef
    view: NonBlank | None = None


class VectorScale(DefinitionModel):
    auto_scale: bool | None = None
    scale_f: float | None = None


class VectorPlot(SurfaceOutput):
    kind: Literal[OutputKind.VECTOR] = OutputKind.VECTOR
    field: FieldRef | None = None
    view: NonBlank | None = None
    skip: int = Field(default=0, ge=0)
    scale: VectorScale | None = None


class Column(DefinitionModel):
    name: NonBlank
    field: FieldRef


class WallTable(SurfaceOutput):
    kind: Literal[OutputKind.WALL_TABLE] = OutputKind.WALL_TABLE
    fields: tuple[Column, ...] = Field(min_length=1)


type Output = Annotated[Contour | VectorPlot | WallTable, Field(discriminator="kind")]


class DragReport(DefinitionModel):
    name: Identifier
    scopes: tuple[ScopeRef, ...] = Field(min_length=1)
    direction: Direction
    publish: bool = True


def restore_report(value: object, info: ValidationInfo) -> object:
    if isinstance(value, str):
        reports = (info.context or {}).get("reports", {})
        if value not in reports:
            raise ValueError(f"Unknown report {value!r}.")
        return reports[value]
    if not isinstance(value, DragReport):
        raise ValueError("Use a declared report object.")
    return value


type ReportRef = Annotated[
    DragReport,
    BeforeValidator(restore_report),
    PlainSerializer(lambda report: report.name, return_type=str),
]


class ReportHistory(DefinitionModel):
    name: Identifier
    file_name: str
    reports: tuple[ReportRef, ...] = Field(min_length=1)
    sample_every: PositiveInt


class ResultSettings(DefinitionModel):
    residuals: bool = False
    image_size: tuple[PositiveInt, PositiveInt] | None = None
