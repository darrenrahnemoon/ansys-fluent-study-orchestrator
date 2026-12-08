"""Mesh recipes reference CAD scopes directly and carry their derivations."""

from pydantic import Field, PositiveInt

from .geometry import ScopeRef
from .types import DefinitionModel, Identifier, PhysicalQuantity


class ScopedSizing(DefinitionModel):
    scope: ScopeRef
    size: PhysicalQuantity


class Inflation(DefinitionModel):
    domain: ScopeRef
    walls: tuple[ScopeRef, ...] = Field(min_length=1)
    first_height: PhysicalQuantity
    layers: PositiveInt
    growth: float = Field(gt=1, le=2)


class MeshCalculation(DefinitionModel):
    quantity: str
    equation: str
    substituted: str
    value: float
    unit: str


class MeshRecipe(DefinitionModel):
    id: Identifier
    global_size: PhysicalQuantity
    sizing: tuple[ScopedSizing, ...] = ()
    inflation: Inflation | None = None
    calculations: tuple[MeshCalculation, ...] = ()
