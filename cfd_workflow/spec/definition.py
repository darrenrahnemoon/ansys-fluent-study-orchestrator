"""The replay record for study objects and resolved meshing calculations."""

from typing import Literal, TypedDict

from pydantic import FiniteFloat, with_config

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


class GeometryMesh(TypedDict):
    cad: OperatingPoint
    plan: MeshPlan


@with_config(extra="forbid")
class ResolvedDefinition(TypedDict):
    """Keep the authored graph and the evaluated settings used by the driver."""

    version: Literal[3]
    entry: str
    study: StudyConfig
    calculations: dict[str, list[Calculation]]
    geometry_meshes: list[GeometryMesh]
    objects: dict[str, object]
