"""Native export payloads and the legacy on-disk spelling of their recipes."""

from typing import Annotated, Literal, NotRequired, TypedDict

from pydantic import Field, FiniteFloat, PositiveInt, with_config

from .types import Identifier, NonBlank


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
