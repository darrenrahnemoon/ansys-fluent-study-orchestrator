"""Python types and Pydantic constraints for the study file."""

from typing import Annotated, Literal, NotRequired, TypedDict

from pydantic import Field, FiniteFloat, PositiveInt, StringConstraints, with_config

type Identifier = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]*$")]
type NonBlank = Annotated[str, StringConstraints(pattern=r"\S")]
type PositiveLength = Annotated[float, Field(gt=0, allow_inf_nan=False)]
# Keep integer sweep inputs as integers. Workbench and SolidWorks receive their
# original spelling as a vendor expression (for example, "10" or "10 [m/s]").
type SweepValue = int | FiniteFloat
type OperatingPoint = dict[Identifier, SweepValue]


@with_config(extra="forbid")
class ProjectConfig(TypedDict):
    """Vendor release, geometry mode, and paths relative to the study file."""

    name: Identifier
    release: Annotated[str, StringConstraints(pattern=r"^[0-9]{3}$")]
    cad: NonBlank
    fluent_setup: NonBlank
    dimension: Literal["planar", "axisymmetric", "3d"]
    processors: PositiveInt
    cad_driver: NotRequired[Literal["workbench", "solidworks"]]
    cad_parameter_prefix: NotRequired[str]
    named_selection_prefix: NotRequired[str]


@with_config(extra="forbid")
class ParameterConfig(TypedDict):
    """Bind a study role to a published CAD or Fluent input and its units."""

    source: Literal["cad", "fluent"]
    name: NonBlank
    unit: NotRequired[Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_/*^ .-]+$")]]
    aliases: NotRequired[list[NonBlank]]
    min: NotRequired[SweepValue]
    max: NotRequired[SweepValue]


@with_config(extra="forbid")
class SelectionConfig(TypedDict):
    """Describe the CAD scope and its optional role as a Fluent zone."""

    kind: Literal["face", "edge", "body", "vertex"]
    names: Annotated[list[NonBlank], Field(min_length=1)]
    fluent_type: NotRequired[NonBlank]


@with_config(extra="forbid")
class InflationConfig(TypedDict):
    """Settings for layers growing from named walls into a named fluid region."""

    domain: Identifier
    walls: Annotated[list[Identifier], Field(min_length=1)]
    height_m: PositiveLength
    layers: PositiveInt
    growth: Annotated[float, Field(gt=1, le=2)]


@with_config(extra="forbid")
class MeshConfig(TypedDict):
    """Global size and optional controls passed through to Ansys Meshing."""

    size_m: PositiveLength
    sizing_m: NotRequired[dict[Identifier, PositiveLength]]
    inflation: NotRequired[InflationConfig]


@with_config(extra="forbid")
class ResultsConfig(TypedDict, total=False):
    residuals: bool
    image_size: Annotated[list[PositiveInt], Field(min_length=2, max_length=2)]


class OutputSurfaceConfig(TypedDict):
    name: Identifier
    surfaces: Annotated[list[NonBlank], Field(min_length=1)]


@with_config(extra="forbid")
class VectorScaleConfig(TypedDict, total=False):
    auto_scale: bool
    scale_f: FiniteFloat


@with_config(extra="forbid")
class ContourOutputConfig(OutputSurfaceConfig):
    kind: Literal["contour"]
    field: NonBlank
    view: NotRequired[NonBlank]


@with_config(extra="forbid")
class VectorOutputConfig(OutputSurfaceConfig):
    kind: Literal["vector"]
    field: NotRequired[NonBlank]
    view: NotRequired[NonBlank]
    skip: NotRequired[int]
    scale: NotRequired[VectorScaleConfig]


@with_config(extra="forbid")
class WallTableOutputConfig(OutputSurfaceConfig):
    kind: Literal["wall_table"]
    fields: Annotated[dict[NonBlank, NonBlank], Field(min_length=1)]


type PlotOutputConfig = ContourOutputConfig | VectorOutputConfig
# The kind decides which fields apply and gives Pydantic one schema to report
# against when, for example, a contour is missing its scalar field.
type OutputConfig = Annotated[
    ContourOutputConfig | VectorOutputConfig | WallTableOutputConfig,
    Field(discriminator="kind"),
]


@with_config(extra="forbid")
class StudyConfig(TypedDict):
    """Shared workflow inputs. Study hooks interpret their own physics table."""

    project: ProjectConfig
    parameters: Annotated[dict[Identifier, ParameterConfig], Field(min_length=1)]
    matrix: dict[Identifier, Annotated[list[SweepValue], Field(min_length=1)]]
    selections: dict[Identifier, SelectionConfig]
    mesh: Annotated[dict[Identifier, MeshConfig], Field(min_length=1)]
    smoke: NotRequired[list[OperatingPoint]]
    results: NotRequired[ResultsConfig]
    outputs: NotRequired[list[OutputConfig]]
    # Each study owns the physics schema consumed by its hooks.
    physics: NotRequired[dict[str, object]]


class DesignPoint(TypedDict):
    id: str
    values: OperatingPoint
