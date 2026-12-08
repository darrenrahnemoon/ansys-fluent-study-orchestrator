"""The Python authoring contract and the serializable record of its calculations."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal, NotRequired, TypedDict

from pydantic import FiniteFloat

from .schema import MeshConfig, OperatingPoint, StudyConfig


class Calculation(TypedDict):
    """One derived value with the equation and the actual inputs used."""

    quantity: str
    equation: str
    substituted: str
    value: FiniteFloat
    unit: str


class MeshPlan(TypedDict):
    recipes: dict[str, MeshConfig]
    calculations: dict[str, list[Calculation]]


@dataclass(frozen=True)
class StudyDefinition:
    """Return this from define_study() after converting quantities to vendor units.

    The optional mesh callback receives only the numeric CAD parameters for
    one geometry. Resolve every geometry up front so resumed builds use the
    same controls even if the Python policy or its dependencies later change.
    """

    config: StudyConfig
    calculations: dict[str, list[Calculation]] = field(default_factory=dict)
    mesh_for_geometry: Callable[[OperatingPoint], MeshPlan] | None = None


class GeometryMesh(TypedDict):
    cad: OperatingPoint
    plan: MeshPlan


class ResolvedDefinition(TypedDict):
    version: Literal[1, 2]
    entry: str
    study: StudyConfig
    calculations: dict[str, list[Calculation]]
    geometry_meshes: list[GeometryMesh]
    objects: NotRequired[dict[str, object]]
