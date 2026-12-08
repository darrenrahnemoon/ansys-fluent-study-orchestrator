"""Resolved study settings consumed by the workflow and native journals."""

from typing import Annotated, NotRequired, TypedDict

from pydantic import Field, with_config

from .geometry import MeshConfig, SelectionConfig
from .parameters import OperatingPoint, ParameterConfig, SweepValue
from .project import ProjectConfig
from .types import Identifier


@with_config(extra="forbid")
class StudyConfig(TypedDict):
    """Native inputs and design-point values resolved from a study object graph."""

    project: ProjectConfig
    parameters: Annotated[dict[Identifier, ParameterConfig], Field(min_length=1)]
    matrix: dict[Identifier, Annotated[list[SweepValue], Field(min_length=1)]]
    selections: dict[Identifier, SelectionConfig]
    mesh: Annotated[dict[Identifier, MeshConfig], Field(min_length=1)]
    smoke: NotRequired[list[OperatingPoint]]
