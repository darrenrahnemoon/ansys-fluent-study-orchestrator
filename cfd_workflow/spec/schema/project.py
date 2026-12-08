"""Wire fields consumed by native project creation and legacy inputs."""

from typing import Annotated, Literal, NotRequired, TypedDict

from pydantic import PositiveInt, StringConstraints, with_config

from .types import Identifier, NonBlank


@with_config(extra="forbid")
class ProjectConfig(TypedDict):
    """Vendor release, geometry mode, and paths relative to the study file."""

    name: Identifier
    release: Annotated[str, StringConstraints(pattern=r"^[0-9]{3}$")]
    cad: NonBlank
    fluent_setup: NotRequired[NonBlank]
    dimension: Literal["planar", "axisymmetric", "3d"]
    processors: PositiveInt
    cad_driver: NotRequired[Literal["workbench", "solidworks"]]
    cad_parameter_prefix: NotRequired[str]
    named_selection_prefix: NotRequired[str]
