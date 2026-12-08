"""Compatibility schema for legacy study inputs and native journal projections."""

from typing import Annotated, NotRequired, TypedDict

from pydantic import Field, with_config

from .geometry import MeshConfig, SelectionConfig
from .parameters import OperatingPoint, ParameterConfig, SweepValue
from .project import ProjectConfig
from .results import OutputConfig, ResultsConfig
from .types import Identifier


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
