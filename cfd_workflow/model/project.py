"""Project settings common to planar, axisymmetric, and 3D studies."""

from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal

from pydantic import PositiveInt, StringConstraints

from .types import DefinitionModel, Identifier


class Dimension(StrEnum):
    PLANAR = "planar"
    AXISYMMETRIC = "axisymmetric"
    THREE_D = "3d"

    @property
    def spatial(self) -> Literal[2, 3]:
        return 3 if self is Dimension.THREE_D else 2


class CadDriver(StrEnum):
    SOLIDWORKS = "solidworks"
    WORKBENCH = "workbench"


class Project(DefinitionModel):
    name: Identifier
    release: Annotated[str, StringConstraints(pattern=r"^[0-9]{3}$")]
    cad: Path
    fluent_setup: Path | None = None
    dimension: Dimension
    processors: PositiveInt
    cad_driver: CadDriver = CadDriver.WORKBENCH
    cad_parameter_prefix: str = ""
    named_selection_prefix: str = ""
