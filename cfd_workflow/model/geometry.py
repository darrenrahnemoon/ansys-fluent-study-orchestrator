"""CAD scopes and the references that connect them to later stages."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BeforeValidator, Field, PlainSerializer, ValidationInfo

from .types import DefinitionModel, Identifier


class ScopeKind(StrEnum):
    EDGE = "edge"
    FACE = "face"
    BODY = "body"
    VERTEX = "vertex"


class NamedSelection(DefinitionModel):
    name: str
    aliases: tuple[str, ...] = ()

    @property
    def names(self) -> tuple[str, ...]:
        return (self.name, *self.aliases)


class CadScope(DefinitionModel):
    id: Identifier
    selection: NamedSelection


class Edge(CadScope):
    kind: Literal[ScopeKind.EDGE] = ScopeKind.EDGE


class Face(CadScope):
    kind: Literal[ScopeKind.FACE] = ScopeKind.FACE


class Body(CadScope):
    kind: Literal[ScopeKind.BODY] = ScopeKind.BODY


class Vertex(CadScope):
    kind: Literal[ScopeKind.VERTEX] = ScopeKind.VERTEX


type Scope = Annotated[Edge | Face | Body | Vertex, Field(discriminator="kind")]


def restore_scope(value: object, info: ValidationInfo) -> object:
    if isinstance(value, str):
        scopes = (info.context or {}).get("scopes", {})
        if value not in scopes:
            raise ValueError(f"Unknown CAD scope {value!r}.")
        return scopes[value]
    if not isinstance(value, CadScope):
        raise ValueError("Use a declared CAD scope object.")
    return value


type ScopeRef = Annotated[
    Scope, BeforeValidator(restore_scope), PlainSerializer(lambda scope: scope.id, return_type=str)
]
