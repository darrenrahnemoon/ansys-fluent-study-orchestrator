"""Translate study inputs into Workbench expressions and request native updates."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, TypedDict

from ..files import write_json
from ..fluent.setup import parameter_expression
from ..model.project import CadDriver
from ..spec import DesignPoint, ParameterConfig, Study
from .journal import journal

if TYPE_CHECKING:
    from ansys.workbench.core.public_api import ClientWrapper

    from ..workflow.layout import AttemptLayout
    from ..workflow.workspace import ProjectState

LOG = logging.getLogger(__name__)


class DesignPointRequest(DesignPoint, TypedDict):
    expressions: dict[str, str]


def run_design_points(
    client: ClientWrapper,
    study: Study,
    attempt: AttemptLayout,
    state: ProjectState,
    points: list[DesignPoint],
) -> None:
    solve = attempt.stage("solve")
    # Ansys owns update scheduling and the entire associative regeneration chain.
    LOG.info(
        "Updating up to %s native design points in %s", len(points), attempt.asset(state["project"])
    )
    response = solve / "design-points.json"
    try:
        updated = journal(
            client,
            attempt.stage("workbench"),
            "update",
            response_path=response,
            system=state["system"],
            parameters=workbench_parameters(study),
            points=design_point_requests(study, points),
            parameter_table=str(solve / "parameter-set.csv"),
        )
    except Exception as error:
        # The journal saves the design point states in its finally block. Keep
        # attempting collection so an unrelated failed design cannot hide results.
        write_json(solve / "update-failure.json", {"error": str(error)})
        LOG.warning("Workbench update reported an error: %s", error)
    else:
        write_json(response, updated)
        (solve / "update-failure.json").unlink(missing_ok=True)


def design_point_requests(study: Study, points: list[DesignPoint]) -> list[DesignPointRequest]:
    # Retain the numeric values for validation and reporting. Workbench also
    # needs its native text expression for each parameter, including units.
    parameters = workbench_parameters(study)
    return [
        {
            **point,
            "expressions": {
                role: parameter_expression(point["values"][role], parameter)
                for role, parameter in parameters.items()
            },
        }
        for point in points
    ]


def workbench_parameters(study: Study) -> dict[str, ParameterConfig]:
    parameters = study.data["parameters"]
    if study.cad_driver is CadDriver.SOLIDWORKS:
        return {key: value for key, value in parameters.items() if value["source"] == "fluent"}
    return parameters
