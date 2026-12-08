"""Wire shape of CAD scopes and meshing requests."""

from typing import Annotated, Literal, NotRequired, TypedDict

from pydantic import Field, PositiveInt, with_config

from .types import Identifier, NonBlank, PositiveLength


@with_config(extra="forbid")
class SelectionConfig(TypedDict):
    """Identify the CAD scope by entity type and named selection."""

    kind: Literal["face", "edge", "body", "vertex"]
    names: Annotated[list[NonBlank], Field(min_length=1)]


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
