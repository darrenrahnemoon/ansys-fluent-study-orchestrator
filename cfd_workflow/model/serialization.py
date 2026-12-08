"""Rehydrate archived references in declaration order without importing study code."""

from pydantic import TypeAdapter

from .geometry import Scope
from .parameters import Parameter
from .results import DragReport, ResultSurface
from .study import StudyModel, registry

SCOPES = TypeAdapter(tuple[Scope, ...])
PARAMETERS = TypeAdapter(tuple[Parameter, ...])
SURFACES = TypeAdapter(tuple[ResultSurface, ...])
REPORTS = TypeAdapter(tuple[DragReport, ...])


def restore_model(payload: dict[str, object]) -> StudyModel:
    """Restore declarations first so every link points to one canonical object."""
    scopes = SCOPES.validate_python(payload["scopes"])
    parameters = PARAMETERS.validate_python(payload["parameters"])
    context = {
        "scopes": registry((scope.id, scope) for scope in scopes),
        "parameters": registry((parameter.id, parameter) for parameter in parameters),
    }
    surfaces = SURFACES.validate_python(payload["surfaces"], context=context)
    reports = REPORTS.validate_python(payload["reports"], context=context)
    return StudyModel.model_validate(
        {
            **payload,
            "scopes": scopes,
            "parameters": parameters,
            "surfaces": surfaces,
            "reports": reports,
        },
        context={
            **context,
            "result_surfaces": registry(
                [(scope.id, scope) for scope in scopes]
                + [(surface.id, surface) for surface in surfaces]
            ),
            "reports": registry((report.name, report) for report in reports),
        },
    )
